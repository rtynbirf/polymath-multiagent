"""Authenticated, bounded and idempotent browser-to-USE result ingress.

This module transports result envelopes; it does not execute browser APIs or models.
"""
from __future__ import annotations

import hashlib
import hmac
import json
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
    """WSGI-compatible ingress with HMAC authentication and SQLite idempotency.

    Signature = hex(HMAC-SHA256(secret, ASCII(timestamp) + b"\\n" + raw_body)).
    The callback runs inside a SQLite IMMEDIATE transaction: concurrent retries
    serialize, and a failed callback leaves no success receipt so the sender may retry.
    """

    def __init__(
        self,
        database: str | Path,
        secret: bytes,
        accept_result: Callable[[dict], Any],
        *,
        max_body_bytes: int = 1_048_576,
        max_clock_skew_seconds: int = 300,
        clock: Callable[[], float] = time.time,
    ):
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError("secret must contain at least 32 bytes")
        if max_body_bytes < 1 or max_clock_skew_seconds < 1:
            raise ValueError("body and clock limits must be positive")
        if not callable(accept_result):
            raise TypeError("accept_result must be callable")
        self.database = str(database)
        self.secret = secret
        self.accept_result = accept_result
        self.max_body_bytes = max_body_bytes
        self.max_clock_skew_seconds = max_clock_skew_seconds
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

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=30, isolation_level=None)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def _authenticate(self, headers: dict[str, str], body: bytes) -> None:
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
        expected = hmac.new(self.secret, timestamp.encode("ascii") + b"\\n" + body, hashlib.sha256).hexdigest()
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
        if envelope["status"] not in {"translated", "same", "no-api", "no-source", "downloadable", "downloading", "unavailable", "need-action", "error", "invalid-request", "unsupported-target", "unsupported-source", "source-mismatch"}:
            raise IngressError(422, "FIELD_INVALID", "unknown translation status")
        if envelope["source_language"] is not None and not isinstance(envelope["source_language"], str):
            raise IngressError(422, "FIELD_INVALID", "source_language must be a string or null")
        if not isinstance(envelope["target_language"], str) or not envelope["target_language"]:
            raise IngressError(422, "FIELD_INVALID", "target_language must be a non-empty string")
        if envelope["translated_text"] is not None and not isinstance(envelope["translated_text"], str):
            raise IngressError(422, "FIELD_INVALID", "translated_text must be a string or null")
        if not isinstance(envelope["alignment"], list) or not isinstance(envelope["warnings"], list) or not all(isinstance(v, str) for v in envelope["warnings"]) or not isinstance(envelope["quality"], dict):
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
            self._authenticate(normalized, body)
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
                row = db.execute(
                    "SELECT payload_sha256, response_json FROM ingress_receipts WHERE request_id=?",
                    (request_id,),
                ).fetchone()
                if row:
                    if not hmac.compare_digest(row[0], payload_hash):
                        db.rollback()
                        raise IngressError(409, "IDEMPOTENCY_CONFLICT", "request_id was already used with a different payload")
                    response = json.loads(bytes(row[1]).decode("utf-8"))
                    db.commit()
                    return 200, {"content-type": "application/json", "x-use-replayed": "true"}, response

                # Callback must return JSON-serializable receipt. Exceptions roll back.
                try:
                    receipt = self.accept_result(envelope)
                except Exception:
                    db.rollback()
                    return 503, {"content-type": "application/json", "retry-after": "2"}, {
                        "status": "retry", "request_id": request_id,
                        "error": {"code": "DOWNSTREAM_UNAVAILABLE", "message": "result handler failed; retry with the same request_id"},
                    }
                response = {
                    "status": "accepted",
                    "request_id": request_id,
                    "payload_sha256": payload_hash,
                    "receipt": receipt,
                }
                encoded = _json_bytes(response)
                db.execute(
                    "INSERT INTO ingress_receipts(request_id,payload_sha256,response_json,accepted_at) VALUES(?,?,?,?)",
                    (request_id, payload_hash, encoded, self.clock()),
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
                environ.get("REQUEST_METHOD", "GET"),
                environ.get("PATH_INFO", "/"),
                request_headers,
                body,
            )
        encoded = _json_bytes(payload)
        phrases = {200: "OK", 202: "Accepted", 400: "Bad Request", 401: "Unauthorized",
                   404: "Not Found", 409: "Conflict", 413: "Payload Too Large", 415: "Unsupported Media Type",
                   422: "Unprocessable Entity", 503: "Service Unavailable"}
        start_response(f"{status} {phrases.get(status, 'Error')}", [
            ("Content-Type", headers["content-type"]),
            ("Content-Length", str(len(encoded))),
            *[(k.title(), v) for k, v in headers.items() if k != "content-type"],
        ])
        return [encoded]
