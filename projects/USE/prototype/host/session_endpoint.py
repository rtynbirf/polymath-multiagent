"""Authenticated host endpoint: session → issue_capability → short-lived browser grant.

Security model (aligned with existing ingress):
- No public unauthenticated mint route.
- Host authenticates session first, then calls in-process issue_capability.
- Token is opaque; only SHA-256 hash is stored by ingress.
- CORS allowlist (never * for credentialed capability routes).
- Per-session and per-IP rate limits.
- Explicit revoke + TTL cleanup.
- Monitor counters for ops.

TLS is a deployment concern: document HSTS / redirect; this module refuses
to advertise Secure cookies over plain HTTP when require_https=True.

Union note (USE-023, agent zai-USE-host-endpoint): revoke/cleanup additionally
delegate to the durable ingress store when it exposes the USE-023 revocation
API (`revoke_capability_by_hash` / `purge_expired_capabilities`). Before the
union, host-registry revocation left the capability row valid inside
`ingress_capabilities`. The production-hardened contract (TLS policy,
signed-cookie sessions, credentialed CORS with server-side rejection,
monitoring snapshot) lives in `use/host.py`; this module keeps its
`/v1/session` dev bootstrap and HTTP surface unchanged.
"""
from __future__ import annotations

import json
import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import parse_qs


# ---- session ---------------------------------------------------------------

@dataclass
class Session:
    session_id: str
    user_id: str
    created_at: float
    expires_at: float
    meta: dict = field(default_factory=dict)


class SessionStore:
    """In-process session store. Production swaps for signed cookie / Redis."""

    def __init__(self, *, ttl_seconds: int = 3600, clock: Callable[[], float] = time.time):
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

    def create(self, user_id: str, **meta) -> Session:
        now = self.clock()
        sid = secrets.token_urlsafe(32)
        sess = Session(sid, user_id, now, now + self.ttl_seconds, meta)
        with self._lock:
            self._sessions[sid] = sess
        return sess

    def get(self, session_id: str | None) -> Session | None:
        if not session_id:
            return None
        with self._lock:
            sess = self._sessions.get(session_id)
            if sess is None:
                return None
            if self.clock() > sess.expires_at:
                del self._sessions[session_id]
                return None
            return sess

    def revoke(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def cleanup_expired(self) -> int:
        now = self.clock()
        with self._lock:
            dead = [k for k, s in self._sessions.items() if now > s.expires_at]
            for k in dead:
                del self._sessions[k]
            return len(dead)


# ---- rate limit ------------------------------------------------------------

class RateLimiter:
    """Sliding-window rate limiter (per key)."""

    def __init__(self, *, max_events: int = 30, window_seconds: float = 60.0, clock: Callable[[], float] = time.time):
        self.max_events = max_events
        self.window_seconds = window_seconds
        self.clock = clock
        self._events: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self.clock()
        with self._lock:
            q = self._events[key]
            cutoff = now - self.window_seconds
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_events:
                return False
            q.append(now)
            return True


# ---- monitoring ------------------------------------------------------------

class CapabilityMonitor:
    def __init__(self):
        self._lock = threading.Lock()
        self.counters = defaultdict(int)
        self.last_events: deque = deque(maxlen=100)

    def record(self, event: str, **fields):
        with self._lock:
            self.counters[event] += 1
            self.last_events.append({"event": event, "t": time.time(), **fields})

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "counters": dict(self.counters),
                "recent": list(self.last_events),
            }


# ---- pure issue helper -----------------------------------------------------

def issue_for_session(
    ingress,
    session: Session,
    request_id: str,
    source_evidence_id: str,
    *,
    ttl_seconds: int = 120,
) -> dict:
    """Call in-process issue_capability after session is already authenticated."""
    if not request_id or not source_evidence_id:
        raise ValueError("request_id and source_evidence_id required")
    token = ingress.issue_capability(request_id, source_evidence_id, ttl_seconds=ttl_seconds)
    return {
        "capability": token,
        "request_id": request_id,
        "source_evidence_id": source_evidence_id,
        "expires_in": ttl_seconds,
        "token_type": "Bearer",
        "user_id": session.user_id,
    }


# ---- WSGI host app ---------------------------------------------------------

class HostCapabilityApp:
    """WSGI app mounted by the host.

    Routes:
      POST /v1/session          body: {"user_id": "..."}  → session_id (dev/test)
      POST /v1/capability/issue  session + body → capability
      POST /v1/capability/revoke body: {"capability_token_hash" or session cleanup}
      POST /v1/capability/cleanup
      GET  /v1/health
      GET  /v1/metrics
    """

    def __init__(
        self,
        ingress,
        sessions: SessionStore | None = None,
        *,
        cors_allowlist: list[str] | None = None,
        rate_limiter: RateLimiter | None = None,
        monitor: CapabilityMonitor | None = None,
        require_https: bool = False,
        default_ttl: int = 120,
        clock: Callable[[], float] = time.time,
    ):
        self.ingress = ingress
        self.sessions = sessions or SessionStore(clock=clock)
        self.cors_allowlist = set(cors_allowlist or [])
        self.rate_limiter = rate_limiter or RateLimiter(max_events=30, window_seconds=60, clock=clock)
        self.monitor = monitor or CapabilityMonitor()
        self.require_https = require_https
        self.default_ttl = default_ttl
        self.clock = clock
        # host-side registry of issued tokens for revoke/cleanup (hash only)
        self._issued: dict[str, dict] = {}
        self._lock = threading.Lock()

    # -- helpers --

    def _json_response(self, start_response, status: int, body: dict, extra_headers: list | None = None):
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(payload))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ]
        if extra_headers:
            headers.extend(extra_headers)
        start_response(f"{status} {'OK' if status < 400 else 'ERR'}", headers)
        return [payload]

    def _cors_headers(self, origin: str | None) -> list[tuple[str, str]]:
        if not origin:
            return []
        if origin not in self.cors_allowlist:
            self.monitor.record("cors_rejected", origin=origin)
            return []
        return [
            ("Access-Control-Allow-Origin", origin),
            ("Access-Control-Allow-Credentials", "true"),
            ("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Session-Id"),
            ("Access-Control-Allow-Methods", "GET, POST, OPTIONS"),
            ("Vary", "Origin"),
        ]

    def _read_body(self, environ) -> bytes:
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        if length < 0 or length > 65_536:
            return b""
        return environ["wsgi.input"].read(length) if length else b""

    def _session_from(self, environ, headers_in: dict) -> Session | None:
        sid = headers_in.get("x-session-id") or ""
        if not sid:
            cookie = headers_in.get("cookie", "")
            for part in cookie.split(";"):
                part = part.strip()
                if part.startswith("use_session="):
                    sid = part.split("=", 1)[1]
                    break
        return self.sessions.get(sid)

    def _client_key(self, environ) -> str:
        return environ.get("HTTP_X_FORWARDED_FOR", environ.get("REMOTE_ADDR", "unknown")).split(",")[0].strip()

    # -- routes --

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        origin = environ.get("HTTP_ORIGIN")
        cors = self._cors_headers(origin)

        # HTTPS enforcement (deployment must terminate TLS; we only check scheme)
        scheme = environ.get("wsgi.url_scheme", "http")
        if self.require_https and scheme != "https":
            self.monitor.record("https_required")
            return self._json_response(
                start_response, 403,
                {"error": {"code": "HTTPS_REQUIRED", "message": "capability endpoints require HTTPS"}},
                cors,
            )

        if method == "OPTIONS":
            # preflight
            if origin and origin not in self.cors_allowlist:
                return self._json_response(start_response, 403, {"error": {"code": "CORS_DENIED", "message": "origin not allowed"}}, [])
            start_response("204 No Content", cors + [("Content-Length", "0")])
            return [b""]

        headers_in = {k[5:].replace("_", "-").lower(): v for k, v in environ.items() if k.startswith("HTTP_")}
        if "content-type" in environ:
            headers_in["content-type"] = environ["content-type"]

        try:
            if path == "/v1/health" and method == "GET":
                return self._json_response(start_response, 200, {"status": "ok", "ts": self.clock()}, cors)

            if path == "/v1/metrics" and method == "GET":
                snap = self.monitor.snapshot()
                snap["issued_active"] = len(self._issued)
                return self._json_response(start_response, 200, snap, cors)

            # rate limit by IP for all mutating routes
            if method == "POST" and not self.rate_limiter.allow(f"ip:{self._client_key(environ)}"):
                self.monitor.record("rate_limited", key="ip")
                return self._json_response(
                    start_response, 429,
                    {"error": {"code": "RATE_LIMITED", "message": "too many requests"}},
                    cors + [("Retry-After", "30")],
                )

            if path == "/v1/session" and method == "POST":
                return self._handle_create_session(environ, start_response, cors)

            if path == "/v1/capability/issue" and method == "POST":
                return self._handle_issue(environ, start_response, headers_in, cors)

            if path == "/v1/capability/revoke" and method == "POST":
                return self._handle_revoke(environ, start_response, headers_in, cors)

            if path == "/v1/capability/cleanup" and method == "POST":
                return self._handle_cleanup(environ, start_response, headers_in, cors)

            return self._json_response(start_response, 404, {"error": {"code": "NOT_FOUND", "message": path}}, cors)
        except Exception as exc:
            self.monitor.record("handler_error", error=str(exc))
            return self._json_response(
                start_response, 500,
                {"error": {"code": "INTERNAL", "message": "handler failure"}},
                cors,
            )

    def _handle_create_session(self, environ, start_response, cors):
        body = self._read_body(environ)
        try:
            data = json.loads(body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return self._json_response(start_response, 400, {"error": {"code": "BAD_JSON"}}, cors)
        user_id = data.get("user_id")
        if not user_id or not isinstance(user_id, str):
            return self._json_response(start_response, 400, {"error": {"code": "USER_REQUIRED"}}, cors)
        sess = self.sessions.create(user_id)
        self.monitor.record("session_created", user_id=user_id)
        return self._json_response(
            start_response, 201,
            {"session_id": sess.session_id, "user_id": sess.user_id, "expires_at": sess.expires_at},
            cors + [("Set-Cookie", f"use_session={sess.session_id}; Path=/; HttpOnly; SameSite=Strict" + ("; Secure" if self.require_https else ""))],
        )

    def _handle_issue(self, environ, start_response, headers_in, cors):
        session = self._session_from(environ, headers_in)
        if session is None:
            self.monitor.record("issue_unauthenticated")
            return self._json_response(
                start_response, 401,
                {"error": {"code": "SESSION_REQUIRED", "message": "authenticate session before issuing capability"}},
                cors,
            )
        if not self.rate_limiter.allow(f"session:{session.session_id}"):
            self.monitor.record("rate_limited", key="session")
            return self._json_response(
                start_response, 429,
                {"error": {"code": "RATE_LIMITED", "message": "session rate limit"}},
                cors + [("Retry-After", "30")],
            )
        body = self._read_body(environ)
        try:
            data = json.loads(body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return self._json_response(start_response, 400, {"error": {"code": "BAD_JSON"}}, cors)
        request_id = data.get("request_id")
        source_evidence_id = data.get("source_evidence_id")
        ttl = int(data.get("ttl_seconds") or self.default_ttl)
        try:
            result = issue_for_session(
                self.ingress, session, request_id, source_evidence_id, ttl_seconds=ttl
            )
        except ValueError as exc:
            return self._json_response(start_response, 400, {"error": {"code": "INVALID_ARGS", "message": str(exc)}}, cors)
        # track hash for host-side revoke/cleanup (never store raw token beyond response)
        import hashlib
        token_hash = hashlib.sha256(result["capability"].encode("utf-8")).hexdigest()
        with self._lock:
            self._issued[token_hash] = {
                "user_id": session.user_id,
                "request_id": request_id,
                "source_evidence_id": source_evidence_id,
                "expires_at": self.clock() + ttl,
                "issued_at": self.clock(),
            }
        self.monitor.record("capability_issued", user_id=session.user_id, request_id=request_id)
        return self._json_response(start_response, 200, result, cors)

    def _handle_revoke(self, environ, start_response, headers_in, cors):
        session = self._session_from(environ, headers_in)
        if session is None:
            return self._json_response(start_response, 401, {"error": {"code": "SESSION_REQUIRED"}}, cors)
        body = self._read_body(environ)
        try:
            data = json.loads(body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return self._json_response(start_response, 400, {"error": {"code": "BAD_JSON"}}, cors)
        token_hash = data.get("token_sha256")
        revoked_hashes = []
        with self._lock:
            if token_hash and token_hash in self._issued:
                del self._issued[token_hash]
                revoked_hashes.append(token_hash)
            elif data.get("all"):
                dead = [k for k, v in self._issued.items() if v["user_id"] == session.user_id]
                for k in dead:
                    del self._issued[k]
                revoked_hashes.extend(dead)
        # USE-023 union: durable revocation — the host registry alone never
        # invalidated the capability row inside ingress_capabilities.
        durable_revoke = getattr(self.ingress, "revoke_capability_by_hash", None)
        ingress_revoked = sum(1 for h in revoked_hashes if durable_revoke(h))
        self.monitor.record("capability_revoked", count=len(revoked_hashes), user_id=session.user_id)
        response = {"revoked": len(revoked_hashes)}
        if durable_revoke is not None:
            response["ingress_revoked"] = ingress_revoked
        return self._json_response(start_response, 200, response, cors)

    def _handle_cleanup(self, environ, start_response, headers_in, cors):
        # operator route: still requires session in this minimal host
        session = self._session_from(environ, headers_in)
        if session is None:
            return self._json_response(start_response, 401, {"error": {"code": "SESSION_REQUIRED"}}, cors)
        now = self.clock()
        with self._lock:
            dead = [k for k, v in self._issued.items() if now > v["expires_at"]]
            for k in dead:
                del self._issued[k]
        sess_cleaned = self.sessions.cleanup_expired()
        # USE-023 union: expired capability rows are purged from the durable
        # ingress store too, not only from the host-side registry.
        durable_purge = getattr(self.ingress, "purge_expired_capabilities", None)
        ingress_purged = durable_purge() if durable_purge else 0
        self.monitor.record("cleanup", capabilities=len(dead), sessions=sess_cleaned)
        response = {
            "expired_capabilities_removed": len(dead),
            "expired_sessions_removed": sess_cleaned,
        }
        if durable_purge is not None:
            response["ingress_purged"] = ingress_purged
        return self._json_response(start_response, 200, response, cors)
