"""Authenticated Singulyar -> USE human-review HTTP bridge.

The bearer token is verified against Singulyar's existing /api/me endpoint.
The actor is derived only from that authenticated response; request JSON cannot
supply an actor. Decisions are persisted by ReviewDecisionIngress before any
Discipline side effect. This module is a WSGI application mounted by the USE
service, not a new route inside the Singulyar Node process.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable
from urllib.parse import quote

from .ingress import IngressError, wsgi_read_body, wsgi_request_headers, wsgi_respond
from .review_choice import ReviewChoiceError, ReviewDecisionIngress, ReviewPackageRegistry
from integrations.human_choice_gateway import HumanChoiceDisciplineNemoyGateway


class SingulyarBearerAuthenticator:
    """Validate a Singulyar bearer token by calling its authenticated /api/me."""

    def __init__(self, base_url: str, *, opener: Callable = urllib.request.urlopen, timeout: float = 5.0):
        self.base_url = base_url.rstrip("/")
        self.opener = opener
        self.timeout = timeout

    def authenticate(self, headers: dict[str, str]) -> dict[str, str]:
        authorization = headers.get("authorization", "")
        if not authorization.lower().startswith("bearer ") or not authorization[7:].strip():
            raise IngressError(401, "AUTH_REQUIRED", "Singulyar bearer token required")
        request = urllib.request.Request(
            self.base_url + "/api/me",
            headers={"Authorization": authorization, "Accept": "application/json"},
            method="GET",
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                if response.status != 200:
                    raise IngressError(401, "AUTH_DENIED", "Singulyar rejected the session")
                payload = json.loads(response.read().decode("utf-8"))
        except ReviewChoiceError:
            raise
        except urllib.error.HTTPError:
            raise ReviewChoiceError(401, "AUTH_DENIED", "Singulyar rejected the session") from None
        except Exception as exc:
            raise IngressError(503, "AUTH_UNAVAILABLE", f"Singulyar session check failed: {type(exc).__name__}") from exc
        user = payload.get("user") if isinstance(payload, dict) else None
        user_id = user.get("id") if isinstance(user, dict) else None
        if not isinstance(user_id, str) or not user_id:
            raise IngressError(401, "AUTH_IDENTITY_MISSING", "Singulyar response has no user identity")
        return {"user_id": user_id, "session_id": "singulyar:" + user_id}


class SingulyarReviewWSGI:
    """WSGI route for a real authenticated human review submission and readback."""

    def __init__(self, ingress: ReviewDecisionIngress, *, route: str = "/v1/review-decisions",
                 max_body_bytes: int = 262_144):
        if not isinstance(ingress, ReviewDecisionIngress):
            raise TypeError("ingress must be ReviewDecisionIngress")
        self.ingress = ingress
        self.route = route.rstrip("/")
        self.max_body_bytes = max_body_bytes

    def __call__(self, environ: dict, start_response: Callable):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        headers = wsgi_request_headers(environ)
        if path == "/v1/human-choices" and method == "POST":
            body, error = wsgi_read_body(environ, self.max_body_bytes)
            if error is not None:
                return wsgi_respond(*error, start_response)
            try:
                envelope = json.loads(body.decode("utf-8"))
                status, response_headers, payload = self.ingress.submit_human_choice(headers, envelope)
            except (UnicodeDecodeError, json.JSONDecodeError):
                status, response_headers, payload = 400, {"content-type": "application/json", "cache-control": "no-store"}, {
                    "status": "rejected", "error": {"code": "JSON_INVALID", "message": "body must be valid UTF-8 JSON"}
                }
            except ReviewChoiceError as exc:
                status, response_headers, payload = exc.status, {"content-type": "application/json", "cache-control": "no-store"}, {
                    "status": "rejected", "error": {"code": exc.code, "message": exc.message}
                }
            return wsgi_respond(status, response_headers, payload, start_response)
        human_choice_prefix = "/v1/human-choices/"
        if method == "GET" and path.startswith(human_choice_prefix):
            choice_id = path[len(human_choice_prefix):]
            try:
                receipt = self.ingress.replay_human_choice(headers, choice_id)
                status, payload = 200, {"status": "found", "receipt": receipt}
            except ReviewChoiceError as exc:
                status, payload = exc.status, {
                    "status": "rejected", "error": {"code": exc.code, "message": exc.message}
                }
            return wsgi_respond(status, {"content-type": "application/json", "cache-control": "no-store"},
                                payload, start_response)
        if path == self.route and method == "POST":
            body, error = wsgi_read_body(environ, self.max_body_bytes)
            if error is not None:
                return wsgi_respond(*error, start_response)
            try:
                status, response_headers, payload = self.ingress.submit(headers, body)
            except ReviewChoiceError as exc:
                status = exc.status
                response_headers = {"content-type": "application/json", "cache-control": "no-store"}
                payload = {"status": "rejected", "error": {"code": exc.code, "message": exc.message}}
            return wsgi_respond(status, response_headers, payload, start_response)
        package_prefix = "/v1/review-packages/"
        if method == "GET" and path.startswith(package_prefix):
            package_sha = path[len(package_prefix):]
            try:
                session = self.ingress._authenticate(headers)
                package = self.ingress.registry.authorize(
                    package_sha, session["user_id"], now=self.ingress.clock()
                )
                if package is None:
                    status, payload = 404, {"status": "not_found"}
                else:
                    status, payload = 200, {
                        "status": "found",
                        "package_sha256": package_sha,
                        "package": package,
                    }
            except ReviewChoiceError as exc:
                status, payload = exc.status, {
                    "status": "rejected",
                    "error": {"code": exc.code, "message": exc.message},
                }
            return wsgi_respond(
                status,
                {"content-type": "application/json", "cache-control": "no-store"},
                payload,
                start_response,
            )
        prefix = self.route + "/"
        if method == "GET" and path.startswith(prefix):
            package_sha = path[len(prefix):]
            try:
                # Authenticate before exposing whether a package/choice exists.
                session = self.ingress._authenticate(headers)
                self.ingress.registry.authorize(
                    package_sha, session["user_id"], now=self.ingress.clock()
                )
                choice = self.ingress.stored_choice(package_sha)
                if choice is None:
                    status, payload = 404, {"status": "not_found"}
                else:
                    status, payload = 200, {"status": "found", "receipt": choice}
            except ReviewChoiceError as exc:
                status, payload = exc.status, {"status": "rejected", "error": {"code": exc.code, "message": exc.message}}
            return wsgi_respond(status, {"content-type": "application/json", "cache-control": "no-store"}, payload, start_response)
        return wsgi_respond(404, {"content-type": "application/json"}, {"error": "not_found"}, start_response)



def build_human_review_app(
    *,
    database: str,
    singulyar_base_url: str,
    thinking_model: Any,
    nemoy_append: Callable[[dict, str], dict] | None = None,
) -> SingulyarReviewWSGI:
    """Compose the deployable WSGI application with real peer adapters.

    The caller supplies the existing Discipline ThinkingModel instance. In
    production, omit nemoy_append so the adapter resolves the installed
    nemoy-svidetel peer and performs its real append + verification path.
    """
    if not isinstance(database, str) or not database:
        raise ValueError("database path is required")
    registry = ReviewPackageRegistry(database)
    authenticator = SingulyarBearerAuthenticator(singulyar_base_url)
    decision_gateway = HumanChoiceDisciplineNemoyGateway(
        thinking_model, nemoy_append=nemoy_append
    )
    ingress = ReviewDecisionIngress(
        database,
        authenticator,
        registry,
        discipline_gateway=decision_gateway,
    )
    return SingulyarReviewWSGI(ingress)
