from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from use.review_choice import ReviewDecisionIngress, ReviewPackageRegistry
from use.singulyar_review import SingulyarBearerAuthenticator, SingulyarReviewWSGI


class FakeResponse:
    status = 200
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return json.dumps(self.payload).encode()


class SingulyarReviewTests(unittest.TestCase):
    def test_singulyar_bearer_is_resolved_to_server_side_human_identity(self):
        calls = []
        def opener(request, timeout):
            calls.append((request.full_url, request.get_header("Authorization"), timeout))
            return FakeResponse({"user": {"id": "person-42", "name": "Human"}})
        auth = SingulyarBearerAuthenticator("https://singulyar.example", opener=opener)
        session = auth.authenticate({"authorization": "Bearer real-session-token"})
        self.assertEqual(session["user_id"], "person-42")
        self.assertEqual(calls[0][0], "https://singulyar.example/api/me")
        self.assertEqual(calls[0][1], "Bearer real-session-token")

    def test_wsgi_post_persists_human_choice_and_get_reads_it_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "review.sqlite")
            registry = ReviewPackageRegistry(db)
            package_sha = "a" * 64
            registry.register(package_sha, revision=1)
            class Auth:
                def authenticate(self, headers):
                    if headers.get("authorization") != "Bearer valid":
                        from use.ingress import IngressError
                        raise IngressError(401, "AUTH_DENIED", "bad token")
                    return {"user_id": "person-42", "session_id": "session-1"}
            ingress = ReviewDecisionIngress(db, Auth(), registry)
            app = SingulyarReviewWSGI(ingress)
            envelope = {
                "schema": "singulyar.review.choice/1",
                "package_sha256": package_sha,
                "revision": 1,
                "action": "APPROVE",
                "note": "Reviewed by the authenticated person",
            }
            body = json.dumps(envelope, separators=(",", ":")).encode()
            def call(method, path, raw=b"", authorization="Bearer valid"):
                environ = {
                    "REQUEST_METHOD": method, "PATH_INFO": path,
                    "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw),
                    "HTTP_AUTHORIZATION": authorization,
                }
                captured = {}
                def start_response(status, headers):
                    captured["status"] = status
                    captured["headers"] = dict(headers)
                output = b"".join(app(environ, start_response))
                return captured, json.loads(output) if output else {}
            posted, result = call("POST", "/v1/review-decisions", body)
            self.assertTrue(posted["status"].startswith("202"))
            self.assertEqual(result["actor"], "human:person-42")
            self.assertEqual(result["receipt"]["d_sync_status"], "NOT_CONFIGURED")
            readback, stored = call("GET", "/v1/review-decisions/" + package_sha)
            self.assertTrue(readback["status"].startswith("200"))
            self.assertEqual(stored["receipt"]["choice_id"], result["receipt"]["choice_id"])
            denied, _ = call("GET", "/v1/review-decisions/" + package_sha, authorization="Bearer forged")
            self.assertTrue(denied["status"].startswith("401"))


if __name__ == "__main__":
    unittest.main()
