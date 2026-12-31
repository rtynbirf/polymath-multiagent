"""Authenticate HumanChoice requests against the existing Singulyar session API.

The browser's bearer token is forwarded only to Singulyar /api/me. USE never
interprets client-supplied actor identity and never persists the bearer token.
"""
from __future__ import annotations

import hashlib
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from use.ingress import IngressError


class _NoRedirectHandler(HTTPRedirectHandler):
    """Never forward a bearer credential to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_DEFAULT_OPENER = build_opener(_NoRedirectHandler()).open


class SingulyarSessionAuthenticator:
    """Resolve the current bearer session through Singulyar's authenticated /api/me."""

    def __init__(self, base_url: str, *, timeout: float = 5.0, opener=None):
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"https", "http"} or not parsed.netloc:
            raise ValueError("base_url must be an absolute HTTP(S) URL")
        if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Singulyar session API must use HTTPS outside loopback")
        if parsed.query or parsed.fragment:
            raise ValueError("base_url must not contain query or fragment")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("base_url must not contain embedded credentials")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)
        self.opener = opener or _DEFAULT_OPENER

    def authenticate(self, headers: dict[str, str]) -> dict[str, str]:
        normalized = {str(key).lower(): str(value) for key, value in headers.items()}
        authorization = normalized.get("authorization", "")
        if not authorization:
            raise IngressError(401, "AUTH_REQUIRED", "a Singulyar bearer session is required")
        scheme, separator, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not separator or not token or any(ch.isspace() for ch in token):
            raise IngressError(401, "AUTH_DENIED", "a Singulyar bearer session is required")

        request = Request(
            self.base_url + "/api/me",
            headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
            method="GET",
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                raw = response.read(65537)
                if len(raw) > 65536:
                    raise IngressError(503, "AUTH_UPSTREAM_INVALID", "Singulyar identity response exceeds limit")
                data = json.loads(raw.decode("utf-8"))
        except HTTPError as exc:
            if exc.code in {401, 403}:
                raise IngressError(401, "AUTH_DENIED", "Singulyar rejected the bearer session") from None
            if exc.code == 429:
                raise IngressError(429, "AUTH_RATE_LIMITED", "Singulyar session API is rate limited") from None
            raise IngressError(503, "AUTH_UPSTREAM_UNAVAILABLE", "Singulyar session API request failed") from None
        except (URLError, TimeoutError, OSError):
            raise IngressError(503, "AUTH_UPSTREAM_UNAVAILABLE", "Singulyar session API is unavailable") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise IngressError(503, "AUTH_UPSTREAM_INVALID", "Singulyar returned invalid identity JSON") from None

        user = data.get("user") if isinstance(data, dict) else None
        user_id = user.get("id") if isinstance(user, dict) else None
        if not isinstance(user_id, str) or not user_id:
            raise IngressError(503, "AUTH_IDENTITY_MISSING", "Singulyar response contains no authenticated user id")

        # Singulyar currently exposes no stable session id. Derive a non-reversible
        # correlation handle; never return or persist the bearer token itself.
        session_id = "singulyar-session-sha256:" + hashlib.sha256(token.encode("utf-8")).hexdigest()
        return {"user_id": user_id, "session_id": session_id}
