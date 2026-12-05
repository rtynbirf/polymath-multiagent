"""Host application boundary for capability issuance.

The host application authenticates the user session (reference implementation:
HMAC-signed session cookie), optionally verifies that the requested source
evidence exists, applies rate limit, TLS and CORS policy, and only then calls
the in-process BrowserResultIngress.issue_capability. The opaque short-lived
capability travels to the browser once, with Cache-Control: no-store, and the
browser posts its translation result with it (Singulyar use-result-transport).

Tokens are stored only as SHA-256 hashes inside the ingress database and can be
revoked per token, per request or per issuing host session; expired rows are
purged automatically on issuance. Monitoring is exposed as counters plus an
optional JSON-line event hook — the same contract as the outbox worker uses.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any

from .ingress import (
    BrowserResultIngress,
    IngressError,
    IngressMetrics,
    _error_body,
    _json_bytes,
    cors_preflight_response,
    cors_response_headers,
    validate_allowed_origins,
    wsgi_read_body,
    wsgi_request_headers,
    wsgi_respond,
)

SESSION_COOKIE_NAME = "use_session"

# Addresses at which plain-HTTP capability issuance stays allowed for local
# development; the browser sender policy mirrors exactly these loopback forms.
LOOPBACK_ADDRESSES = frozenset({"127.0.0.1", "::1", "localhost"})


def _is_loopback(client_addr: str) -> bool:
    return client_addr in LOOPBACK_ADDRESSES


class SignedSessionAuthenticator:
    """Reference session authentication for the host capability endpoint.

    The host signs a session at login time with ``sign_session`` (from any web
    framework or auth stack it already runs) and sets the returned cookie. The
    capability endpoint only verifies cookies; it never mints sessions itself.
    Cookie value format: ``base64url(payload).hex-hmac-sha256`` where the
    payload carries ``{"sid", "uid", "exp"}``. Signatures are compared in
    constant time; expired sessions are rejected explicitly.
    """

    def __init__(
        self,
        secret: bytes,
        *,
        cookie_name: str = SESSION_COOKIE_NAME,
        max_session_age_seconds: int = 3600,
        clock: Callable[[], float] = time.time,
        secure_cookies: bool = True,
    ):
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError("secret must contain at least 32 bytes")
        if type(max_session_age_seconds) is not int or max_session_age_seconds < 1:
            raise ValueError("max_session_age_seconds must be a positive integer")
        if not cookie_name or not isinstance(cookie_name, str):
            raise ValueError("cookie_name must be a non-empty string")
        self.secret = secret
        self.cookie_name = cookie_name
        self.max_session_age_seconds = max_session_age_seconds
        self.clock = clock
        self.secure_cookies = secure_cookies

    def sign_session(
        self, user_id: str, session_id: str | None = None, *, ttl_seconds: int | None = None
    ) -> tuple[str, dict[str, Any]]:
        """Return (Set-Cookie header value, session claims) for one login."""
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id is required")
        sid = session_id or secrets.token_urlsafe(16)
        if not isinstance(sid, str) or not sid:
            raise ValueError("session_id must be a non-empty string")
        ttl = self.max_session_age_seconds if ttl_seconds is None else ttl_seconds
        if type(ttl) is not int or ttl < 1:
            raise ValueError("ttl_seconds must be a positive integer")
        expires_at = int(self.clock()) + ttl
        payload = _json_bytes({"sid": sid, "uid": user_id, "exp": expires_at})
        encoded = base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")
        signature = hmac.new(self.secret, encoded.encode("ascii"), hashlib.sha256).hexdigest()
        attributes = ["Path=/", "HttpOnly", "SameSite=Strict"]
        if self.secure_cookies:
            attributes.append("Secure")
        cookie = f"{self.cookie_name}={encoded}.{signature}; " + "; ".join(attributes)
        return cookie, {"session_id": sid, "user_id": user_id, "expires_at": expires_at}

    def authenticate(self, headers: dict[str, str]) -> dict[str, Any]:
        """Verify the session cookie from request headers; raise IngressError."""
        header = headers.get("cookie", "")
        token = None
        for part in header.split(";"):
            name, _, value = part.strip().partition("=")
            if name == self.cookie_name and value:
                token = value
                break
        if not token:
            raise IngressError(401, "SESSION_MISSING", "host session cookie is required")
        encoded, _, signature = token.rpartition(".")
        if not encoded or not signature:
            raise IngressError(401, "SESSION_INVALID", "session cookie is malformed")
        expected = hmac.new(self.secret, encoded.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise IngressError(401, "SESSION_INVALID", "session cookie signature verification failed")
        padded = encoded + "=" * (-len(encoded) % 4)
        try:
            payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
        except (ValueError, UnicodeDecodeError):
            raise IngressError(401, "SESSION_INVALID", "session cookie payload is malformed") from None
        if not isinstance(payload, dict) or any(key not in payload for key in ("sid", "uid", "exp")):
            raise IngressError(401, "SESSION_INVALID", "session cookie payload is malformed")
        if not isinstance(payload["exp"], int) or isinstance(payload["exp"], bool) or self.clock() > payload["exp"]:
            raise IngressError(401, "SESSION_EXPIRED", "host session has expired")
        return {"session_id": payload["sid"], "user_id": payload["uid"], "expires_at": payload["exp"]}


class RateLimiter:
    """Thread-safe fixed-window rate limiter with an injectable clock.

    Windows are keyed per caller-supplied key (host session id or client
    address). The key space is bounded by the deployment's active sessions;
    use ``reset`` to clear one key or the whole table manually.
    """

    def __init__(self, max_events: int, window_seconds: int, *, clock: Callable[[], float] = time.time):
        if type(max_events) is not int or max_events < 1:
            raise ValueError("max_events must be a positive integer")
        if type(window_seconds) is not int or window_seconds < 1:
            raise ValueError("window_seconds must be a positive integer")
        self.max_events = max_events
        self.window_seconds = window_seconds
        self.clock = clock
        self._lock = threading.Lock()
        self._windows: dict[str, tuple[int, int]] = {}

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds) and count the attempt."""
        window = int(self.clock() // self.window_seconds)
        with self._lock:
            count, seen = self._windows.get(key, (0, window))
            if seen != window:
                count, seen = 0, window
            if count >= self.max_events:
                remaining = int((seen + 1) * self.window_seconds - self.clock())
                return False, max(remaining, 1)
            self._windows[key] = (count + 1, seen)
            return True, 0

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._windows.clear()
            else:
                self._windows.pop(key, None)


class HostCapabilityEndpoint:
    """POST /v1/capabilities — session-authenticated capability issuance.

    Flow: route check → TLS policy (HTTPS required outside loopback) → CORS
    origin allowlist → session authentication → per-session rate limit → body
    validation → optional source-evidence verification → ingress.issue_capability.
    The response carries the opaque token once and is marked no-store.
    """

    def __init__(
        self,
        ingress: BrowserResultIngress,
        session_authenticator: Any,
        *,
        allowed_origins: Sequence[str] = (),
        rate_limiter: RateLimiter | None = None,
        require_tls: bool = True,
        trusted_proxy_headers: bool = False,
        default_ttl_seconds: int = 120,
        verify_source: Callable[[str], bool] | None = None,
        max_body_bytes: int = 16384,
        clock: Callable[[], float] = time.time,
        on_event: Callable[[dict[str, Any]], None] | None = None,
        metrics: IngressMetrics | None = None,
    ):
        if not isinstance(ingress, BrowserResultIngress):
            raise TypeError("ingress must be a BrowserResultIngress")
        if not callable(getattr(session_authenticator, "authenticate", None)):
            raise TypeError("session_authenticator must provide authenticate(headers)")
        if max_body_bytes < 1:
            raise ValueError("max_body_bytes must be positive")
        if type(default_ttl_seconds) is not int or not 1 <= default_ttl_seconds <= ingress.max_capability_ttl_seconds:
            raise ValueError("default_ttl_seconds outside the ingress capability lifetime")
        if verify_source is not None and not callable(verify_source):
            raise TypeError("verify_source must be callable")
        self.ingress = ingress
        self.session_authenticator = session_authenticator
        self.allowed_origins = validate_allowed_origins(allowed_origins)
        self.rate_limiter = rate_limiter
        self.require_tls = require_tls
        self.trusted_proxy_headers = trusted_proxy_headers
        self.default_ttl_seconds = default_ttl_seconds
        self.verify_source = verify_source
        self.max_body_bytes = max_body_bytes
        self.clock = clock
        self.metrics = metrics if metrics is not None else IngressMetrics(on_event)
        self.route = "/v1/capabilities"

    def _record(self, event: str, **fields: Any) -> None:
        self.metrics.record(event, clock=self.clock, **fields)

    def _reject(self, exc: IngressError) -> tuple[int, dict[str, str], dict[str, Any]]:
        self._record("request.rejected", code=exc.code, status=exc.status)
        return exc.status, {"content-type": "application/json", "cache-control": "no-store"}, _error_body(exc.code, exc.message)

    def handle(self, method: str, path: str, headers: dict[str, str], body: bytes, *, scheme: str = "https", client_addr: str = ""):
        normalized = {str(k).lower(): str(v) for k, v in headers.items()}
        origin = normalized.get("origin")
        method = method.upper()
        try:
            if method == "OPTIONS" and path == self.route:
                return cors_preflight_response(
                    origin, self.allowed_origins,
                    allow_credentials=True, allow_headers="Content-Type",
                )
            status, headers_out, payload = self._handle_post(normalized, method, path, body, scheme, client_addr)
            if origin is not None and origin in self.allowed_origins:
                headers_out = {
                    **headers_out,
                    **cors_response_headers(origin, self.allowed_origins, allow_credentials=True),
                }
            return status, headers_out, payload
        except IngressError as exc:
            return self._reject(exc)

    def _handle_post(self, normalized: dict[str, str], method: str, path: str, body: bytes, scheme: str, client_addr: str):
        if method != "POST" or path != self.route:
            raise IngressError(404, "NOT_FOUND", "unknown host route")
        if self.require_tls and scheme != "https" and not _is_loopback(client_addr):
            raise IngressError(403, "TLS_REQUIRED", "capability issuance requires HTTPS outside loopback")
        origin = normalized.get("origin")
        if origin is not None and origin not in self.allowed_origins:
            raise IngressError(403, "ORIGIN_NOT_ALLOWED", "origin is not in the configured allowlist")
        session = self.session_authenticator.authenticate(normalized)
        if self.rate_limiter is not None:
            allowed, _retry_after = self.rate_limiter.check(session["session_id"])
            if not allowed:
                raise IngressError(429, "RATE_LIMITED", "capability issuance rate limit exceeded; retry later")
        if not isinstance(body, bytes):
            raise IngressError(400, "BODY_INVALID", "body must be raw bytes")
        if len(body) > self.max_body_bytes:
            raise IngressError(413, "BODY_TOO_LARGE", "request body exceeds configured limit")
        try:
            envelope = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise IngressError(400, "JSON_INVALID", "body must be valid UTF-8 JSON") from None
        if not isinstance(envelope, dict):
            raise IngressError(422, "INVALID_ENVELOPE", "JSON body must be an object")
        request_id = envelope.get("request_id")
        source_evidence_id = envelope.get("source_evidence_id")
        missing = [
            key for key in ("request_id", "source_evidence_id")
            if not isinstance(envelope.get(key), str) or not envelope.get(key)
        ]
        if missing:
            raise IngressError(422, "MISSING_FIELDS", "missing fields: " + ", ".join(missing))
        ttl_seconds = envelope.get("ttl_seconds", self.default_ttl_seconds)
        if (isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int)
                or not 1 <= ttl_seconds <= self.ingress.max_capability_ttl_seconds):
            raise IngressError(422, "FIELD_INVALID", "ttl_seconds outside configured capability lifetime")
        if self.verify_source is not None and not self.verify_source(source_evidence_id):
            raise IngressError(403, "SOURCE_EVIDENCE_UNKNOWN", "source evidence is not known to this host")
        token = self.ingress.issue_capability(
            request_id, source_evidence_id,
            ttl_seconds=ttl_seconds, issued_by_session=session["session_id"],
        )
        self._record("capability.issued", request_id=request_id, session=session["session_id"])
        return 201, {"content-type": "application/json", "cache-control": "no-store"}, {
            "status": "issued",
            "capability": token,
            "request_id": request_id,
            "source_evidence_id": source_evidence_id,
            "ttl_seconds": ttl_seconds,
            "expires_at": int(self.clock() + ttl_seconds),
            "one_use": True,
            "transport": {
                "method": "POST",
                "path": self.ingress.route,
                "authorization": "bearer",
                "idempotency_header": "Idempotency-Key",
            },
        }

    def __call__(self, environ, start_response):
        scheme = environ.get("wsgi.url_scheme", "http")
        if self.trusted_proxy_headers:
            forwarded = environ.get("HTTP_X_FORWARDED_PROTO", "")
            candidate = forwarded.split(",", 1)[0].strip().lower()
            if candidate:
                scheme = candidate
        body, error = wsgi_read_body(environ, self.max_body_bytes)
        if error is not None:
            status, headers, payload = error
        else:
            status, headers, payload = self.handle(
                environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/"),
                wsgi_request_headers(environ), body,
                scheme=scheme, client_addr=environ.get("REMOTE_ADDR", ""),
            )
        return wsgi_respond(status, headers, payload, start_response)


class HostApplication:
    """Single WSGI deployment unit: capability issuance + result ingress.

    Routes /v1/capabilities to the HostCapabilityEndpoint and everything else to
    the BrowserResultIngress, with an optional per-client-IP rate limit guarding
    the ingress route. ``monitoring()`` returns one JSON-safe snapshot for
    operators (counters plus capability lifecycle summary).
    """

    def __init__(
        self,
        ingress: BrowserResultIngress,
        endpoint: HostCapabilityEndpoint,
        results_rate_limiter: RateLimiter | None = None,
        *,
        metrics: IngressMetrics | None = None,
    ):
        self.ingress = ingress
        self.endpoint = endpoint
        self.results_rate_limiter = results_rate_limiter
        self.metrics = metrics if metrics is not None else IngressMetrics()

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "/")
        if path != self.endpoint.route:
            if self.results_rate_limiter is not None and environ.get("REQUEST_METHOD", "").upper() == "POST":
                allowed, retry_after = self.results_rate_limiter.check(environ.get("REMOTE_ADDR", "") or "unknown")
                if not allowed:
                    self.metrics.record("results.rate_limited", clock=self.endpoint.clock)
                    headers = {"content-type": "application/json", "cache-control": "no-store", "retry-after": str(retry_after)}
                    origin = wsgi_request_headers(environ).get("origin")
                    if origin:
                        headers = {**headers, **cors_response_headers(origin, self.endpoint.allowed_origins)}
                    return wsgi_respond(
                        429,
                        headers,
                        _error_body("RATE_LIMITED", "ingress rate limit exceeded; retry later"),
                        start_response,
                    )
            return self.ingress(environ, start_response)
        return self.endpoint(environ, start_response)

    def monitoring(self) -> dict[str, Any]:
        return {
            "ingress_metrics": self.ingress.metrics.snapshot(),
            "host_metrics": self.endpoint.metrics.snapshot(),
            "app_metrics": self.metrics.snapshot(),
            "capabilities": self.ingress.capabilities_summary(),
        }


def make_host_app(
    ingress: BrowserResultIngress,
    session_authenticator: Any,
    *,
    allowed_origins: Sequence[str] = (),
    capability_rate_limiter: RateLimiter | None = None,
    results_rate_limiter: RateLimiter | None = None,
    require_tls: bool = True,
    trusted_proxy_headers: bool = False,
    default_ttl_seconds: int = 120,
    verify_source: Callable[[str], bool] | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    clock: Callable[[], float] = time.time,
) -> HostApplication:
    """Compose the host application WSGI app around an existing ingress.

    ``on_event`` configures the shared JSON-line monitoring hook used by both
    the capability endpoint and the app-level rate limiter; the ingress carries
    its own hook configured at construction time.
    """
    shared_metrics = IngressMetrics(on_event)
    endpoint = HostCapabilityEndpoint(
        ingress,
        session_authenticator,
        allowed_origins=allowed_origins,
        rate_limiter=capability_rate_limiter,
        require_tls=require_tls,
        trusted_proxy_headers=trusted_proxy_headers,
        default_ttl_seconds=default_ttl_seconds,
        verify_source=verify_source,
        clock=clock,
        metrics=shared_metrics,
    )
    return HostApplication(ingress, endpoint, results_rate_limiter, metrics=shared_metrics)
