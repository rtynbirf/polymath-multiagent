from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from use.review_choice import ReviewDecisionIngress, ReviewPackageRegistry
from use.singulyar_review import SingulyarBearerAuthenticator, SingulyarReviewWSGI, build_human_review_app


class FakeResponse:
    status = 200
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size=-1):
        payload = json.dumps(self.payload).encode()
        return payload if size < 0 else payload[:size]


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

    def test_composed_review_app_rejects_non_tls_remote_singulyar(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "must use HTTPS outside loopback"):
                build_human_review_app(
                    database=str(Path(tmp) / "review.sqlite"),
                    singulyar_base_url="http://singulyar.example",
                    thinking_model=object(),
                )


    def test_composed_app_syncs_choice_to_discipline_and_nemoy(self):
        class Store:
            def __init__(self): self.items = []
            def events(self): return list(self.items)
            def append(self, kind, payload):
                event = {"event_id": f"discipline-{len(self.items)+1}", "kind": kind,
                         "payload": payload, "hash": "c" * 64}
                self.items.append(event)
                return event
        class Model:
            def __init__(self): self.store = Store()
            def state(self):
                return {"ledger_head": "c" * 64, "claims": [], "evidence_count": 0, "conflicts": []}
        with tempfile.TemporaryDirectory() as tmp:
            witnesses = []
            def nemoy_append(snapshot, finding_id):
                witness = {
                    "finding_id": finding_id,
                    "observation": snapshot,
                    "truth_attested": False,
                }
                witnesses.append(witness)
                return {"record": witness, "truth_attested": False}
            app = build_human_review_app(
                database=str(Path(tmp) / "review.sqlite"),
                singulyar_base_url="https://singulyar.example",
                thinking_model=Model(), nemoy_append=nemoy_append,
            )
            app.ingress.session_authenticator = type("Auth", (), {
                "authenticate": lambda self, headers: {"user_id": "person-42", "session_id": "session-42"}
            })()
            package = {
                "schema": "singulyar.review.request/1",
                "review_id": "review-live-64",
                "review_revision": 2,
                "run_id": "run-track64",
                "source": {"evidence_id": "source-64", "sha256": "a" * 64},
                "candidates": [],
                "allowed_actions": ["DEFER"],
                "authorization": {
                    "schema": "singulyar.review.authorization/1",
                    "reviewer_subjects": ["person-42"],
                },
            }
            package_sha = app.ingress.registry.register_package(package)["package_sha256"]
            envelope = {"schema": "singulyar.review.choice/1", "package_sha256": package_sha,
                        "revision": 2, "action": "APPROVE", "note": "Human reviewed"}
            raw = json.dumps(envelope, separators=(",", ":")).encode()
            environ = {"REQUEST_METHOD": "POST", "PATH_INFO": "/v1/review-decisions",
                       "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw),
                       "HTTP_AUTHORIZATION": "Bearer session"}
            captured = {}
            def start_response(status, headers): captured["status"] = status
            result = json.loads(b"".join(app(environ, start_response)))
            self.assertTrue(captured["status"].startswith("202"))
            self.assertEqual(result["receipt"]["d_sync_status"], "SYNCED")
            self.assertTrue(result["receipt"]["discipline_ref"].startswith("discipline-event:"))
            events = app.ingress.discipline_gateway.model.store.events()
            self.assertEqual(events[0]["kind"], "USE_HUMAN_REVIEW_DECISION")
            self.assertEqual(events[0]["payload"]["choice_id"], result["receipt"]["choice_id"])
            self.assertEqual(witnesses[0]["finding_id"], result["receipt"]["choice_id"])
            self.assertEqual(witnesses[0]["observation"]["discipline_event_id"], events[0]["event_id"])


    def test_authenticated_review_package_readback_verifies_canonical_payload_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "review.sqlite")
            registry = ReviewPackageRegistry(db)
            package = {
                "schema": "singulyar.review.request/1",
                "review_id": "review-live-64",
                "review_revision": 1,
                "run_id": "run-track64",
                "source": {"evidence_id": "source-64", "sha256": "a" * 64},
                "candidates": [],
                "allowed_actions": ["DEFER"],
                "authorization": {
                    "schema": "singulyar.review.authorization/1",
                    "reviewer_subjects": ["singulyar-person"],
                },
            }
            registered = registry.register_package(package)
            class Auth:
                def authenticate(self, headers):
                    if headers.get("authorization") != "Bearer live":
                        from use.ingress import IngressError
                        raise IngressError(401, "AUTH_DENIED", "bad token")
                    return {"user_id": "singulyar-person", "session_id": "session-live"}
            app = SingulyarReviewWSGI(ReviewDecisionIngress(db, Auth(), registry))
            captured = {}
            def start_response(status, headers): captured["status"] = status
            environ = {
                "REQUEST_METHOD": "GET",
                "PATH_INFO": "/v1/review-packages/" + registered["package_sha256"],
                "CONTENT_LENGTH": "0",
                "wsgi.input": io.BytesIO(b""),
                "HTTP_AUTHORIZATION": "Bearer live",
            }
            result = json.loads(b"".join(app(environ, start_response)))
            self.assertEqual(captured["status"], "200 OK")
            self.assertEqual(result["package_sha256"], registered["package_sha256"])
            self.assertEqual(result["package"], package)
            self.assertIsNone(registry.get_package("b" * 64))

    def test_wsgi_post_persists_human_choice_and_get_reads_it_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "review.sqlite")
            registry = ReviewPackageRegistry(db)
            package = {
                "schema": "singulyar.review.request/1",
                "review_id": "review-legacy-post",
                "review_revision": 1,
                "run_id": "run-legacy-post",
                "source": {"evidence_id": "source-legacy", "sha256": "a" * 64},
                "candidates": [],
                "allowed_actions": ["DEFER"],
                "authorization": {
                    "schema": "singulyar.review.authorization/1",
                    "reviewer_subjects": ["person-42"],
                },
            }
            package_sha = registry.register_package(package)["package_sha256"]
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


    def test_two_user_authorization_blocks_package_read_choice_and_receipt_replay(self):
        class Store:
            def __init__(self): self.items = []
            def events(self): return list(self.items)
            def append(self, kind, payload):
                event = {"event_id": f"discipline-{len(self.items)+1}", "kind": kind,
                         "payload": payload, "hash": "c" * 64}
                self.items.append(event)
                return event
        class Model:
            def __init__(self): self.store = Store()
            def state(self):
                return {"ledger_head": "c" * 64, "claims": [], "evidence_count": 0, "conflicts": []}
        with tempfile.TemporaryDirectory() as tmp:
            witnesses = []
            def nemoy_append(snapshot, finding_id):
                witness = {"finding_id": finding_id, "observation": snapshot, "truth_attested": False}
                witnesses.append(witness)
                return {"record": witness, "truth_attested": False}
            app = build_human_review_app(
                database=str(Path(tmp) / "review.sqlite"),
                singulyar_base_url="https://singulyar.example",
                thinking_model=Model(), nemoy_append=nemoy_append,
            )
            class Auth:
                def authenticate(self, headers):
                    token = headers.get("authorization")
                    if token == "Bearer reviewer-a":
                        return {"user_id": "reviewer-a", "session_id": "session-a"}
                    if token == "Bearer reviewer-b":
                        return {"user_id": "reviewer-b", "session_id": "session-b"}
                    from use.ingress import IngressError
                    raise IngressError(401, "AUTH_DENIED", "bad token")
            app.ingress.session_authenticator = Auth()
            package = {
                "schema": "singulyar.review.request/1",
                "review_id": "review-two-users",
                "review_revision": 1,
                "run_id": "run-two-users",
                "source": {"evidence_id": "source-two-users", "sha256": "a" * 64},
                "candidates": [{
                    "candidate_id": "candidate-one",
                    "evidence_id": "output-one",
                    "sha256": "b" * 64,
                    "target_language": "en",
                    "processor_id": "fixture",
                    "processor_version": "1",
                    "evaluation_refs": [],
                }],
                "allowed_actions": ["DEFER"],
                "authorization": {
                    "schema": "singulyar.review.authorization/1",
                    "reviewer_subjects": ["reviewer-a"],
                },
            }
            package_sha = app.ingress.registry.register_package(package)["package_sha256"]
            def call(method, path, token, body=b""):
                environ = {
                    "REQUEST_METHOD": method, "PATH_INFO": path,
                    "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body),
                    "HTTP_AUTHORIZATION": token,
                }
                captured = {}
                def start_response(status, headers): captured["status"] = status
                payload = b"".join(app(environ, start_response))
                return captured["status"], json.loads(payload) if payload else {}
            status, _ = call(
                "POST", "/v1/review-decisions", "Bearer reviewer-b",
                json.dumps({
                    "schema": "singulyar.review.choice/1",
                    "package_sha256": package_sha,
                    "revision": 1,
                    "action": "APPROVE",
                    "note": None,
                }, separators=(",", ":")).encode(),
            )
            self.assertEqual(status, "404 Not Found")
            status, _ = call(
                "GET", "/v1/review-decisions/" + package_sha, "Bearer reviewer-b"
            )
            self.assertEqual(status, "404 Not Found")
            db = app.ingress._connect()
            try:
                count = db.execute("SELECT COUNT(*) FROM review_receipts").fetchone()[0]
                self.assertEqual(count, 0)
            finally:
                db.close()
            status, found = call("GET", "/v1/review-packages/" + package_sha, "Bearer reviewer-a")
            self.assertEqual(status, "200 OK")
            self.assertEqual(found["package"]["review_id"], "review-two-users")
            status, _ = call("GET", "/v1/review-packages/" + package_sha, "Bearer reviewer-b")
            self.assertEqual(status, "404 Not Found")
            event = {
                "schema": "singulyar.review.choice/1",
                "choice_id": "choice-reviewer-a",
                "review_id": "review-two-users",
                "review_revision": 1,
                "run_id": "run-two-users",
                "source_evidence_id": "source-two-users",
                "source_sha256": "a" * 64,
                "action": "DEFER",
                "candidate_id": "candidate-one",
                "candidate_sha256": "b" * 64,
                "edited_text_evidence_id": None,
                "actor_ref": "person:reviewer-a",
                "context_refs": [],
                "rationale": None,
                "idempotency_key": "idempotency-reviewer-a",
                "occurred_at": "2026-12-19T10:00:00Z",
            }
            raw = json.dumps(event, separators=(",", ":")).encode()
            status, accepted = call("POST", "/v1/human-choices", "Bearer reviewer-a", raw)
            self.assertTrue(status.startswith("202"))
            self.assertEqual(
                accepted["receipt"]["authorization_policy"],
                "singulyar.review.authorization/1",
            )
            self.assertEqual(accepted["receipt"]["authorization_subject"], "reviewer-a")
            def receipt_count():
                db = app.ingress._connect()
                try:
                    return db.execute("SELECT COUNT(*) FROM human_choice_receipts").fetchone()[0]
                finally:
                    db.close()
            before_receipts = receipt_count()
            discipline_count = len(app.ingress.discipline_gateway.model.store.events())
            witness_count = len(witnesses)
            event_b = dict(
                event,
                choice_id="choice-reviewer-b",
                idempotency_key="idempotency-reviewer-b",
                actor_ref="person:reviewer-b",
            )
            denied_status, denied = call(
                "POST", "/v1/human-choices", "Bearer reviewer-b",
                json.dumps(event_b, separators=(",", ":")).encode(),
            )
            self.assertEqual(denied_status, "404 Not Found")
            self.assertEqual(denied["error"]["code"], "REVIEW_NOT_FOUND")
            status, _ = call(
                "GET", "/v1/human-choices/choice-reviewer-a", "Bearer reviewer-b"
            )
            self.assertEqual(status, "404 Not Found")
            self.assertEqual(receipt_count(), before_receipts)
            self.assertEqual(
                len(app.ingress.discipline_gateway.model.store.events()),
                discipline_count,
            )
            self.assertEqual(len(witnesses), witness_count)


if __name__ == "__main__":
    unittest.main()
