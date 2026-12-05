"""Authenticated, bounded and idempotent browser-to-USE result ingress.

Browser clients use request-scoped bearer capabilities minted by an authenticated
host session. Trusted server relays may use HMAC. No shared HMAC key belongs in
browser code. This module transports result envelopes; it does not execute models.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Callable, Any


class IngressError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


class BrowserResultIngress:
    """WSGI ingress supporting scoped one-use capabilities and trusted-relay HMAC.

    A capability is bound to request_id + source_evidence_id, stored only as a
    SHA-256 hash, expires quickly, and is consumed only after downstream success.
    Identical retries replay the durable receipt; changed payloads conflict.
    issue_capability is an in-process host API: call it only after authenticating
    the host user/session. It is intentionally not exposed as an HTTP route.
    """

    def __init__(
        self,
        database: str | Path,
        secret: bytes,
        accept_result: Callable[[dict], Any],
        *,
        max_body_bytes: int = 1_048_576,
        max_clock_skew_seconds: int = 300,
        max_capability_ttl_seconds: int = 300,
        clock: Callable[[], float] = time.time,
    ):
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError("secret must contain at least 32 bytes")
        if max_body_bytes < 1 or max_clock_skew_seconds < 1 or max_capability_ttl_seconds < 1:
            raise ValueError("body, clock and capability limits must be positive")
        if not callable(accept_result):
            raise TypeError("accept_result must be callable")
        self.database = str(database)
        self.secret = secret
        self.accept_result = accept_result
        self.max_body_bytes = max_body_bytes
        self.max_clock_skew_seconds = max_clock_skew_seconds
        self.max_capability_ttl_seconds = max_capability_ttl_seconds
        self.clock = clock
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS ingress_receipts (
                    request_id TEXT PRIMARY KEY,
                    payload_sha256 TEXT NOT NULL,
                    response_json BLOB NOT NULL,
                    accepted_at REAL NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS ingress_capabilities (
                    token_sha256 TEXT PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    source_evidence_id TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    consumed_payload_sha256 TEXT
                )
            """)

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=30, isolation_level=None)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def issue_capability(self, request_id: str, source_evidence_id: str, *, ttl_seconds: int = 120) -> str:
        """Mint one opaque capability after the host authenticates its user/session."""
        if not isinstance(request_id, str) or not request_id or not isinstance(source_evidence_id, str) or not source_evidence_id:
            raise ValueError("request_id and source_evidence_id are required")
        if not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= self.max_capability_ttl_seconds:
            raise ValueError("ttl_seconds outside configured capability lifetime")
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        with self._connect() as db:
            db.execute(
                "INSERT INTO ingress_capabilities(token_sha256,request_id,source_evidence_id,expires_at) VALUES(?,?,?,?)",
                (token_hash, request_id, source_evidence_id, self.clock() + ttl_seconds),
            )
        return token

    def _authenticate_hmac(self, headers: dict[str, str], body: bytes) -> None:
        timestamp = headers.get("x-use-timestamp", "")
        signature = headers.get("x-use-signature", "")
        try:
            if not timestamp.isascii() or not timestamp.isdigit():
                raise ValueError("timestamp must be ASCII decimal")
            ts = int(timestamp)
        except (TypeError, ValueError):
            raise IngressError(401, "AUTH_TIMESTAMP_INVALID", "missing or invalid timestamp")
        if abs(self.clock() - ts) > self.max_clock_skew_seconds:
            raise IngressError(401, "AUTH_TIMESTAMP_STALE", "request timestamp outside allowed clock skew")
        expected = hmac.new(self.secret, timestamp.encode("ascii") + b"\n" + body, hashlib.sha256).hexdigest()
        supplied = signature.removeprefix("sha256=")
        if not hmac.compare_digest(expected, supplied):
            raise IngressError(401, "AUTH_SIGNATURE_INVALID", "signature verification failed")

    @staticmethod
    def _validate_envelope(envelope: Any) -> str:
        if not isinstance(envelope, dict):
            raise IngressError(400, "INVALID_ENVELOPE", "JSON body must be an object")
        required = (
            "schema", "request_id", "source_evidence_id", "processor_id",
            "processor_version", "status", "source_language", "target_language",
            "translated_text", "media_type", "alignment", "warnings", "quality",
        )
        missing = [key for key in required if key not in envelope]
        if missing:
            raise IngressError(422, "MISSING_FIELDS", "missing fields: " + ", ".join(missing))
        if envelope["schema"] != "use.translation.result/1":
            raise IngressError(422, "SCHEMA_UNSUPPORTED", "unsupported result schema")
        for key in ("request_id", "source_evidence_id", "processor_id", "processor_version", "status", "media_type"):
            if not isinstance(envelope[key], str) or not envelope[key]:
                raise IngressError(422, "FIELD_INVALID", f"{key} must be a non-empty string")
        allowed = {"translated", "same", "no-api", "no-source", "downloadable", "downloading",
                   "unavailable", "need-action", "error", "invalid-request", "unsupported-target",
                   "unsupported-source", "source-mismatch"}
        if envelope["status"] not in allowed:
            raise IngressError(422, "FIELD_INVALID", "unknown translation status")
        if envelope["source_language"] is not None and not isinstance(envelope["source_language"], str):
            raise IngressError(422, "FIELD_INVALID", "source_language must be a string or null")
        if not isinstance(envelope["target_language"], str) or not envelope["target_language"]:
            raise IngressError(422, "FIELD_INVALID", "target_language must be a non-empty string")
        if envelope["translated_text"] is not None and not isinstance(envelope["translated_text"], str):
            raise IngressError(422, "FIELD_INVALID", "translated_text must be a string or null")
        if (not isinstance(envelope["alignment"], list) or not isinstance(envelope["warnings"], list)
                or not all(isinstance(v, str) for v in envelope["warnings"]) or not isinstance(envelope["quality"], dict)):
            raise IngressError(422, "FIELD_INVALID", "alignment/warnings/quality have invalid types")
        return envelope["request_id"]

    def handle(self, method: str, path: str, headers: dict[str, str], body: bytes):
        try:
            if method.upper() != "POST" or path != "/v1/translation-results":
                raise IngressError(404, "NOT_FOUND", "unknown ingress route")
            if not isinstance(body, bytes):
                raise IngressError(400, "BODY_INVALID", "body must be raw bytes")
            if len(body) > self.max_body_bytes:
                raise IngressError(413, "BODY_TOO_LARGE", "request body exceeds configured limit")
            normalized = {str(k).lower(): str(v) for k, v in headers.items()}
            content_type = normalized.get("content-type", "application/json").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                raise IngressError(415, "CONTENT_TYPE_UNSUPPORTED", "application/json required")
            authorization = normalized.get("authorization", "")
            bearer = authorization[7:].strip() if authorization.lower().startswith("bearer ") else None
            if bearer is None:
                self._authenticate_hmac(normalized, body)
            try:
                envelope = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise IngressError(400, "JSON_INVALID", "body must be valid UTF-8 JSON")
            request_id = self._validate_envelope(envelope)
            header_id = normalized.get("idempotency-key")
            if header_id and header_id != request_id:
                raise IngressError(409, "CORRELATION_MISMATCH", "Idempotency-Key differs from request_id")
            payload_hash = hashlib.sha256(body).hexdigest()

            db = self._connect()
            try:
                db.execute("BEGIN IMMEDIATE")
                token_hash = None
                if bearer is not None:
                    token_hash = hashlib.sha256(bearer.encode("utf-8")).hexdigest()
                    capability = db.execute(
                        "SELECT request_id,source_evidence_id,expires_at,consumed_payload_sha256 "
                        "FROM ingress_capabilities WHERE token_sha256=?", (token_hash,),
                    ).fetchone()
                    if (not capability or capability[0] != request_id
                            or capability[1] != envelope["source_evidence_id"]):
                        db.rollback()
                        raise IngressError(401, "CAPABILITY_INVALID", "capability is invalid or bound to another request")
                    if self.clock() > capability[2]:
                        db.rollback()
                        raise IngressError(401, "CAPABILITY_EXPIRED", "capability has expired")
                    if capability[3] is not None and not hmac.compare_digest(capability[3], payload_hash):
                        db.rollback()
                        raise IngressError(409, "CAPABILITY_CONSUMED", "capability was consumed by a different payload")

                row = db.execute(
                    "SELECT payload_sha256,response_json FROM ingress_receipts WHERE request_id=?", (request_id,)
                ).fetchone()
                if row:
                    if not hmac.compare_digest(row[0], payload_hash):
                        db.rollback()
                        raise IngressError(409, "IDEMPOTENCY_CONFLICT", "request_id was already used with a different payload")
                    response = json.loads(bytes(row[1]).decode("utf-8"))
                    if bearer is not None and capability[3] is None:
                        # A second valid capability for an already-accepted request is
                        # consumed by its first exact replay as well.
                        db.execute(
                            "UPDATE ingress_capabilities SET consumed_payload_sha256=? WHERE token_sha256=?",
                            (payload_hash, token_hash),
                        )
                    db.commit()
                    return 200, {"content-type": "application/json", "x-use-replayed": "true"}, response

                try:
                    receipt = self.accept_result(envelope)
                except Exception:
                    db.rollback()
                    return 503, {"content-type": "application/json", "retry-after": "2"}, {
                        "status": "retry", "request_id": request_id,
                        "error": {"code": "DOWNSTREAM_UNAVAILABLE", "message": "result handler failed; retry with the same request_id"},
                    }
                response = {"status": "accepted", "request_id": request_id,
                            "payload_sha256": payload_hash, "receipt": receipt}
                encoded = _json_bytes(response)
                db.execute(
                    "INSERT INTO ingress_receipts(request_id,payload_sha256,response_json,accepted_at) VALUES(?,?,?,?)",
                    (request_id, payload_hash, encoded, self.clock()),
                )
                if bearer is not None:
                    db.execute(
                        "UPDATE ingress_capabilities SET consumed_payload_sha256=? WHERE token_sha256=?",
                        (payload_hash, token_hash),
                    )
                db.commit()
                return 202, {"content-type": "application/json", "x-use-replayed": "false"}, response
            except IngressError:
                raise
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()
        except IngressError as exc:
            return exc.status, {"content-type": "application/json"}, {
                "status": "rejected", "error": {"code": exc.code, "message": exc.message}
            }

    def __call__(self, environ, start_response):
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            length = -1
        if length < 0:
            status, headers, payload = 400, {"content-type": "application/json"}, {
                "status": "rejected", "error": {"code": "CONTENT_LENGTH_INVALID", "message": "valid Content-Length required"}
            }
        elif length > self.max_body_bytes:
            status, headers, payload = 413, {"content-type": "application/json"}, {
                "status": "rejected", "error": {"code": "BODY_TOO_LARGE", "message": "request body exceeds configured limit"}
            }
        else:
            body = environ["wsgi.input"].read(length)
            request_headers = {
                key[5:].replace("_", "-").lower(): value
                for key, value in environ.items() if key.startswith("HTTP_")
            }
            if environ.get("CONTENT_TYPE"):
                request_headers["content-type"] = environ["CONTENT_TYPE"]
            status, headers, payload = self.handle(
                environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/"), request_headers, body
            )
        encoded = _json_bytes(payload)
        phrases = {200: "OK", 202: "Accepted", 400: "Bad Request", 401: "Unauthorized",
                   404: "Not Found", 409: "Conflict", 413: "Payload Too Large", 415: "Unsupported Media Type",
                   422: "Unprocessable Entity", 503: "Service Unavailable"}
        start_response(f"{status} {phrases.get(status, 'Error')}", [
            ("Content-Type", headers["content-type"]), ("Content-Length", str(len(encoded))),
            *[(k.title(), v) for k, v in headers.items() if k != "content-type"],
        ])
        return [encoded]


def make_singulyar_acceptor(runtime, cas):
    """Build the real ingress callback with request-id idempotency across stores.

    The browser bridge performs translation; this callback only ingests its
    result through SingulyarTranslationResultProcessor + TransformationPipeline.
    The runtime ledger is checked so a crash after pipeline completion but before
    the ingress receipt commit does not duplicate derived evidence on retry.
    """
    import hashlib
    from .processors import TransformationPipeline
    from .singulyar import SingulyarTranslationResultProcessor

    pipeline = TransformationPipeline(runtime, cas)

    def accept(envelope: dict) -> dict:
        request_id = envelope["request_id"]
        source_id = envelope["source_evidence_id"]
        payload_hash = hashlib.sha256(_json_bytes(envelope)).hexdigest()
        events = runtime.ledger.reload() if runtime.ledger.path is not None else runtime.ledger.events
        started = {}
        for event in events:
            if event["kind"] == "transformation.started":
                context = event["data"].get("context") or {}
                if context.get("ingress_request_id") == request_id:
                    if context.get("ingress_payload_sha256") != payload_hash:
                        raise ValueError("ingress request_id already transformed with a different payload")
                    started[event["data"]["transformation_id"]] = event["data"]
            elif event["kind"] == "transformation.completed":
                transformation_id = event["data"].get("transformation_id")
                if transformation_id in started:
                    return {
                        "transformation_id": transformation_id,
                        "source_evidence_id": event["data"]["source_evidence_id"],
                        "output_evidence_id": event["data"]["output_evidence_id"],
                        "processor_id": event["data"]["processor_id"],
                        "processor_version": event["data"]["processor_version"],
                        "source_content_hash": event["data"]["source_content_hash"],
                        "output_content_hash": event["data"]["output_content_hash"],
                    }

        processor = SingulyarTranslationResultProcessor(
            envelope, expected_request_id=request_id
        )
        receipt = pipeline.transform(
            source_id,
            processor,
            target_language=envelope["target_language"],
            target_media_type="text/plain",
            context={
                "ingress_request_id": request_id,
                "ingress_payload_sha256": payload_hash,
            },
        )
        return receipt.to_dict()

    return accept
