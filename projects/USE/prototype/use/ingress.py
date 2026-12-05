"""Authenticated, bounded and idempotent browser-to-USE result ingress.

Browser clients use request-scoped bearer capabilities minted by an authenticated
host session. Trusted server relays may use HMAC. No shared HMAC key belongs in
browser code. This module transports result envelopes; it does not execute models.

Deployment hardening that belongs to the transport boundary lives here: a CORS
origin allowlist (preflight plus per-response headers), capability revocation
(per token, per request, per issuing host session), expired-capability purge and
monitoring counters/JSON-line events. TLS termination itself stays a deployment
responsibility; see projects/USE/prototype/README.md.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any


class IngressError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _error_body(code: str, message: str) -> dict[str, Any]:
    return {"status": "rejected", "error": {"code": code, "message": message}}


def validate_allowed_origins(allowed_origins: Sequence[str]) -> tuple[str, ...]:
    """Validate a CORS origin allowlist; wildcards are forbidden on purpose.

    These endpoints transport one-use bearer capabilities and session cookies,
    so ``Access-Control-Allow-Origin: *`` can never be part of the contract.
    """
    origins = tuple(allowed_origins)
    for origin in origins:
        if not isinstance(origin, str) or not origin:
            raise ValueError("allowed_origins must contain non-empty strings")
        if origin == "*":
            raise ValueError("wildcard origin is forbidden for capability/session endpoints")
    if len(set(origins)) != len(origins):
        raise ValueError("allowed_origins must not contain duplicates")
    return origins


def cors_preflight_response(
    origin: str | None,
    allowed_origins: tuple[str, ...],
    *,
    allow_credentials: bool = False,
    allow_headers: str = "Authorization, Content-Type, Idempotency-Key",
    max_age_seconds: int = 600,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    """Answer a CORS preflight (OPTIONS) for an allowlisted origin, else reject."""
    if not origin:
        raise IngressError(400, "ORIGIN_REQUIRED", "CORS preflight requires an Origin header")
    if origin not in allowed_origins:
        raise IngressError(403, "ORIGIN_NOT_ALLOWED", "origin is not in the configured allowlist")
    headers = {
        "access-control-allow-origin": origin,
        "access-control-allow-methods": "POST, OPTIONS",
        "access-control-allow-headers": allow_headers,
        "access-control-max-age": str(max_age_seconds),
        "vary": "Origin",
    }
    if allow_credentials:
        headers["access-control-allow-credentials"] = "true"
    return 204, headers, {}


def cors_response_headers(
    origin: str,
    allowed_origins: tuple[str, ...],
    *,
    allow_credentials: bool = False,
) -> dict[str, str]:
    """CORS headers for actual responses to an allowlisted origin."""
    if origin not in allowed_origins:
        return {}
    headers = {"access-control-allow-origin": origin, "vary": "Origin"}
    if allow_credentials:
        headers["access-control-allow-credentials"] = "true"
    return headers


class IngressMetrics:
    """Thread-safe monotone counters plus an optional JSON-line event hook.

    ``snapshot()`` feeds dashboards; ``record()`` emits one JSON line per event
    with operational fields only (request ids, error codes, counts) and never
    tokens, payloads or secrets. A failing hook must not break ingress traffic,
    so its failures surface as the ``monitoring_hook_failed`` counter instead.
    """

    def __init__(self, on_event: Callable[[dict[str, Any]], None] | None = None):
        self._lock = threading.Lock()
        self._counters: dict[str, int] = {}
        self._on_event = on_event

    def inc(self, name: str, n: int = 1) -> None:
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + n

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(sorted(self._counters.items()))

    def record(self, event: str, *, clock: Callable[[], float], **fields: Any) -> None:
        self.inc(event.replace(".", "_"))
        if self._on_event is None:
            return
        try:
            self._on_event({"event": event, "ts": int(clock()), **fields})
        except Exception:  # noqa: BLE001 — an operator hook must never break transport
            # A failing monitoring hook stays visible through this counter.
            self.inc("monitoring_hook_failed")


WSGI_STATUS_PHRASES = {
    200: "OK", 201: "Created", 202: "Accepted", 204: "No Content", 400: "Bad Request",
    401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 409: "Conflict",
    413: "Payload Too Large", 415: "Unsupported Media Type", 422: "Unprocessable Entity",
    429: "Too Many Requests", 503: "Service Unavailable",
}


def wsgi_read_body(environ: dict, max_body_bytes: int) -> tuple[bytes | None, tuple[int, dict[str, str], dict[str, Any]] | None]:
    """Read a bounded WSGI request body; return (body, error) with exactly one None."""
    try:
        length = int(environ.get("CONTENT_LENGTH") or "0")
    except ValueError:
        length = -1
    if length < 0:
        return None, (400, {"content-type": "application/json", "cache-control": "no-store"}, _error_body(
            "CONTENT_LENGTH_INVALID", "valid Content-Length required"))
    if length > max_body_bytes:
        return None, (413, {"content-type": "application/json", "cache-control": "no-store"}, _error_body(
            "BODY_TOO_LARGE", "request body exceeds configured limit"))
    return environ["wsgi.input"].read(length), None


def wsgi_respond(
    status: int,
    headers: dict[str, str],
    payload: Any,
    start_response: Callable[[str, list[tuple[str, str]]], Any],
) -> list[bytes]:
    """Serialize a (status, headers, payload) triple into a WSGI response."""
    encoded = b"" if status == 204 else _json_bytes(payload)
    response_headers = []
    if status != 204:
        response_headers.append(("Content-Type", headers.get("content-type", "application/json")))
    response_headers.append(("Content-Length", str(len(encoded))))
    response_headers.extend((k.title(), v) for k, v in headers.items() if k != "content-type")
    start_response(f"{status} {WSGI_STATUS_PHRASES.get(status, 'Error')}", response_headers)
    return [encoded]


def wsgi_request_headers(environ: dict) -> dict[str, str]:
    """Lowercased request headers from a WSGI environ, including CONTENT_TYPE."""
    headers = {
        key[5:].replace("_", "-").lower(): value
        for key, value in environ.items() if key.startswith("HTTP_")
    }
    if environ.get("CONTENT_TYPE"):
        headers["content-type"] = environ["CONTENT_TYPE"]
    return headers


class BrowserResultIngress:
    """WSGI ingress supporting scoped one-use capabilities and trusted-relay HMAC.

    A capability is bound to request_id + source_evidence_id, stored only as a
    SHA-256 hash, expires quickly, and is consumed only after downstream success.
    Identical retries replay the durable receipt; changed payloads conflict.
    issue_capability is an in-process host API: call it only after authenticating
    the host user/session (use.host.HostCapabilityEndpoint does exactly that).
    It is intentionally not exposed as an HTTP route by this class itself.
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
        allowed_origins: Sequence[str] = (),
        route: str = "/v1/translation-results",
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ):
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError("secret must contain at least 32 bytes")
        if max_body_bytes < 1 or max_clock_skew_seconds < 1 or max_capability_ttl_seconds < 1:
            raise ValueError("body, clock and capability limits must be positive")
        if not callable(accept_result):
            raise TypeError("accept_result must be callable")
        if not isinstance(route, str) or not route.startswith("/") or len(route) > 200:
            raise ValueError("route must be an absolute path")
        self.database = str(database)
        self.secret = secret
        self.accept_result = accept_result
        self.max_body_bytes = max_body_bytes
        self.max_clock_skew_seconds = max_clock_skew_seconds
        self.max_capability_ttl_seconds = max_capability_ttl_seconds
        self.clock = clock
        self.allowed_origins = validate_allowed_origins(allowed_origins)
        self.route = route
        self.metrics = IngressMetrics(on_event)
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
            self._migrate(db)

    def _migrate(self, db: sqlite3.Connection) -> None:
        """Idempotent in-place migration; never drops or rewrites existing rows."""
        columns = {row[1] for row in db.execute("PRAGMA table_info(ingress_capabilities)")}
        if "revoked_at" not in columns:
            db.execute("ALTER TABLE ingress_capabilities ADD COLUMN revoked_at REAL")
        if "issued_by_session" not in columns:
            db.execute("ALTER TABLE ingress_capabilities ADD COLUMN issued_by_session TEXT")
        db.execute(
            "CREATE INDEX IF NOT EXISTS idx_capabilities_expires ON ingress_capabilities(expires_at)"
        )

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def _record(self, event: str, **fields: Any) -> None:
        self.metrics.record(event, clock=self.clock, **fields)

    def issue_capability(
        self,
        request_id: str,
        source_evidence_id: str,
        *,
        ttl_seconds: int = 120,
        issued_by_session: str | None = None,
    ) -> str:
        """Mint one opaque capability after the host authenticates its user/session."""
        if not isinstance(request_id, str) or not request_id or not isinstance(source_evidence_id, str) or not source_evidence_id:
            raise ValueError("request_id and source_evidence_id are required")
        if not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= self.max_capability_ttl_seconds:
            raise ValueError("ttl_seconds outside configured capability lifetime")
        if issued_by_session is not None and (not isinstance(issued_by_session, str) or not issued_by_session):
            raise ValueError("issued_by_session must be a non-empty string when given")
        self.purge_expired_capabilities()
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        with self._connect() as db:
            db.execute(
                "INSERT INTO ingress_capabilities"
                "(token_sha256,request_id,source_evidence_id,expires_at,revoked_at,issued_by_session) "
                "VALUES(?,?,?,?,NULL,?)",
                (token_hash, request_id, source_evidence_id, self.clock() + ttl_seconds, issued_by_session),
            )
        self._record("capability.issued", request_id=request_id, session=issued_by_session)
        return token

    def revoke_capability(self, token: str) -> bool:
        """Revoke one unconsumed capability by its opaque token value."""
        if not isinstance(token, str) or not token:
            raise ValueError("token is required")
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return self.revoke_capability_by_hash(token_hash)

    def revoke_capability_by_hash(self, token_sha256: str) -> bool:
        """Revoke one unconsumed capability by its SHA-256 hash.

        Host applications track issued tokens as hashes only, so durable
        revocation must accept the hash form as well as the raw token form.
        """
        if not isinstance(token_sha256, str) or not token_sha256:
            raise ValueError("token_sha256 is required")
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE ingress_capabilities SET revoked_at=? "
                "WHERE token_sha256=? AND revoked_at IS NULL AND consumed_payload_sha256 IS NULL",
                (self.clock(), token_sha256),
            )
            revoked = cursor.rowcount > 0
        if revoked:
            self._record("capability.revoked", mode="token_hash", count=1)
        return revoked

    def revoke_request(self, request_id: str) -> int:
        """Revoke every unconsumed capability bound to one request id."""
        if not isinstance(request_id, str) or not request_id:
            raise ValueError("request_id is required")
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE ingress_capabilities SET revoked_at=? "
                "WHERE request_id=? AND revoked_at IS NULL AND consumed_payload_sha256 IS NULL",
                (self.clock(), request_id),
            )
            revoked = cursor.rowcount
        if revoked:
            self._record("capability.revoked", mode="request", count=revoked)
        return revoked

    def revoke_session(self, session_id: str) -> int:
        """Revoke every unconsumed capability issued under one host session."""
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("session_id is required")
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE ingress_capabilities SET revoked_at=? "
                "WHERE issued_by_session=? AND revoked_at IS NULL AND consumed_payload_sha256 IS NULL",
                (self.clock(), session_id),
            )
            revoked = cursor.rowcount
        if revoked:
            self._record("capability.revoked", mode="session", count=revoked)
        return revoked

    def purge_expired_capabilities(self) -> int:
        """Delete expired capability rows; receipts are never deleted by this."""
        cutoff = self.clock()
        with self._connect() as db:
            cursor = db.execute("DELETE FROM ingress_capabilities WHERE expires_at <= ?", (cutoff,))
            purged = cursor.rowcount
        if purged:
            self._record("capability.purged", count=purged)
        return purged

    def capabilities_summary(self) -> dict[str, int]:
        """Lifecycle counts for monitoring: total, revoked, consumed, active."""
        now = self.clock()
        with self._connect() as db:
            row = db.execute(
                "SELECT COUNT(*),"
                "COALESCE(SUM(revoked_at IS NOT NULL),0),"
                "COALESCE(SUM(consumed_payload_sha256 IS NOT NULL),0),"
                "COALESCE(SUM(expires_at > ? AND revoked_at IS NULL AND consumed_payload_sha256 IS NULL),0) "
                "FROM ingress_capabilities",
                (now,),
            ).fetchone()
        return {"total": row[0], "revoked": row[1], "consumed": row[2], "active": row[3]}

    def _authenticate_hmac(self, headers: dict[str, str], body: bytes) -> None:
        timestamp = headers.get("x-use-timestamp", "")
        signature = headers.get("x-use-signature", "")
        try:
            if not timestamp.isascii() or not timestamp.isdigit():
                raise ValueError("timestamp must be ASCII decimal")
            ts = int(timestamp)
        except (TypeError, ValueError):
            raise IngressError(401, "AUTH_TIMESTAMP_INVALID", "missing or invalid timestamp") from None
        if abs(self.clock() - ts) > self.max_clock_skew_seconds:
            raise IngressError(401, "AUTH_TIMESTAMP_STALE", "request timestamp outside allowed clock skew")
        expected = hmac.new(self.secret, timestamp.encode("ascii") + b"\n" + body, hashlib.sha256).hexdigest()
        supplied = signature.removeprefix("sha256=")
        if not hmac.compare_digest(expected, supplied):
            raise IngressError(401, "AUTH_SIGNATURE_INVALID", "signature verification failed")

    @staticmethod
    def _validate_envelope(envelope: Any) -> str:
        if not isinstance(envelope, dict):
            raise IngressError(422, "INVALID_ENVELOPE", "JSON body must be an object")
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

    def _reject(self, exc: IngressError) -> tuple[int, dict[str, str], dict[str, Any]]:
        self._record("request.rejected", code=exc.code, status=exc.status)
        return exc.status, {"content-type": "application/json", "cache-control": "no-store"}, _error_body(exc.code, exc.message)

    def handle(self, method: str, path: str, headers: dict[str, str], body: bytes):
        normalized = {str(k).lower(): str(v) for k, v in headers.items()}
        origin = normalized.get("origin")
        method = method.upper()
        try:
            if method == "OPTIONS" and path == self.route:
                return cors_preflight_response(origin, self.allowed_origins)
            status, headers_out, payload = self._handle_post(normalized, method, path, body)
            if origin is not None and origin in self.allowed_origins:
                headers_out = {**headers_out, **cors_response_headers(origin, self.allowed_origins)}
            return status, headers_out, payload
        except IngressError as exc:
            return self._reject(exc)

    def _handle_post(self, normalized: dict[str, str], method: str, path: str, body: bytes):
        if method != "POST" or path != self.route:
            raise IngressError(404, "NOT_FOUND", "unknown ingress route")
        origin = normalized.get("origin")
        if origin is not None and origin not in self.allowed_origins:
            raise IngressError(403, "ORIGIN_NOT_ALLOWED", "origin is not in the configured allowlist")
        if not isinstance(body, bytes):
            raise IngressError(400, "BODY_INVALID", "body must be raw bytes")
        if len(body) > self.max_body_bytes:
            raise IngressError(413, "BODY_TOO_LARGE", "request body exceeds configured limit")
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
            raise IngressError(400, "JSON_INVALID", "body must be valid UTF-8 JSON") from None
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
                    "SELECT request_id,source_evidence_id,expires_at,consumed_payload_sha256,revoked_at "
                    "FROM ingress_capabilities WHERE token_sha256=?", (token_hash,),
                ).fetchone()
                if (not capability or capability["request_id"] != request_id
                        or capability["source_evidence_id"] != envelope["source_evidence_id"]):
                    db.rollback()
                    raise IngressError(401, "CAPABILITY_INVALID", "capability is invalid or bound to another request")
                if self.clock() > capability["expires_at"]:
                    db.rollback()
                    raise IngressError(401, "CAPABILITY_EXPIRED", "capability has expired")
                if capability["revoked_at"] is not None and capability["consumed_payload_sha256"] is None:
                    db.rollback()
                    raise IngressError(401, "CAPABILITY_REVOKED", "capability was revoked by the host")
                if (capability["consumed_payload_sha256"] is not None
                        and not hmac.compare_digest(capability["consumed_payload_sha256"], payload_hash)):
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
                if bearer is not None and capability["consumed_payload_sha256"] is None:
                    # A second valid capability for an already-accepted request is
                    # consumed by its first exact replay as well.
                    db.execute(
                        "UPDATE ingress_capabilities SET consumed_payload_sha256=? WHERE token_sha256=?",
                        (payload_hash, token_hash),
                    )
                db.commit()
                self._record("result.replayed", request_id=request_id)
                return 200, {"content-type": "application/json", "x-use-replayed": "true", "cache-control": "no-store"}, response

            try:
                receipt = self.accept_result(envelope)
            except Exception:
                db.rollback()
                return 503, {"content-type": "application/json", "retry-after": "2", "cache-control": "no-store"}, {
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
            self._record("result.accepted", request_id=request_id)
            return 202, {"content-type": "application/json", "x-use-replayed": "false", "cache-control": "no-store"}, response
        except IngressError:
            raise
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def __call__(self, environ, start_response):
        body, error = wsgi_read_body(environ, self.max_body_bytes)
        if error is not None:
            status, headers, payload = error
        else:
            status, headers, payload = self.handle(
                environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/"),
                wsgi_request_headers(environ), body,
            )
        return wsgi_respond(status, headers, payload, start_response)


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
