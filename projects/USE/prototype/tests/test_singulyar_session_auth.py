from __future__ import annotations

import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from integrations.singulyar_session_auth import (
    SingulyarSessionAuthenticator,
    _NoRedirectHandler,
)
from use.ingress import IngressError


class Response:
    def __init__(self, value):
        self.data = value
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, size=-1): return self.data[:size]


class SingulyarSessionAuthenticatorTests(unittest.TestCase):
    def test_resolves_actor_from_singulyar_me_not_request_body(self):
        captured = {}
        def opener(request, timeout):
            captured["url"] = request.full_url
            captured["authorization"] = request.get_header("Authorization")
            captured["timeout"] = timeout
            return Response(json.dumps({"user": {"id": "singulyar-user-uuid"}}).encode())
        auth = SingulyarSessionAuthenticator("https://singulyar.example", opener=opener)
        result = auth.authenticate({"Authorization": "Bearer opaque-live-token"})
        self.assertEqual(captured["url"], "https://singulyar.example/api/me")
        self.assertEqual(captured["authorization"], "Bearer opaque-live-token")
        self.assertEqual(result["user_id"], "singulyar-user-uuid")
        self.assertTrue(result["session_id"].startswith("singulyar-session-sha256:"))
        self.assertNotIn("opaque-live-token", result["session_id"])

    def test_missing_or_malformed_bearer_fails_closed(self):
        auth = SingulyarSessionAuthenticator("https://singulyar.example", opener=lambda *a, **k: self.fail())
        for headers in ({}, {"authorization": "Basic abc"}, {"authorization": "Bearer "},
                        {"authorization": "Bearer two words"}):
            with self.subTest(headers=headers), self.assertRaises(IngressError) as caught:
                auth.authenticate(headers)
            self.assertEqual(caught.exception.status, 401)
            self.assertEqual(
                caught.exception.code,
                "AUTH_REQUIRED" if not headers else "AUTH_DENIED",
            )

    def test_singulyar_401_maps_to_auth_denied(self):
        def opener(*args, **kwargs):
            raise HTTPError("https://singulyar.example/api/me", 401, "unauthorized", {}, io.BytesIO())
        auth = SingulyarSessionAuthenticator("https://singulyar.example", opener=opener)
        with self.assertRaises(IngressError) as caught:
            auth.authenticate({"authorization": "Bearer expired"})
        self.assertEqual(caught.exception.code, "AUTH_DENIED")

    def test_upstream_outage_is_not_misreported_as_invalid_user(self):
        def opener(*args, **kwargs):
            raise OSError("offline")
        auth = SingulyarSessionAuthenticator("https://singulyar.example", opener=opener)
        with self.assertRaises(IngressError) as caught:
            auth.authenticate({"authorization": "Bearer token"})
        self.assertEqual(caught.exception.status, 503)

    def test_non_loopback_http_is_rejected(self):
        with self.assertRaises(ValueError):
            SingulyarSessionAuthenticator("http://singulyar.example")

    def test_embedded_credentials_in_base_url_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "embedded credentials"):
            SingulyarSessionAuthenticator("https://user:password@singulyar.example")

    def test_redirect_handler_never_forwards_bearer_request(self):
        handler = _NoRedirectHandler()
        request = Request("https://singulyar.example/api/me")
        redirected = handler.redirect_request(
            request,
            None,
            302,
            "Found",
            {},
            "http://attacker.example/collect",
        )
        self.assertIsNone(redirected)

    def test_malformed_identity_response_fails_closed(self):
        auth = SingulyarSessionAuthenticator("https://singulyar.example",
                                             opener=lambda *a, **k: Response(b'{"user":{}}'))
        with self.assertRaises(IngressError) as caught:
            auth.authenticate({"authorization": "Bearer token"})
        self.assertEqual(caught.exception.code, "AUTH_IDENTITY_MISSING")


if __name__ == "__main__":
    unittest.main()
