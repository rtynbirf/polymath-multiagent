from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from use import ContentAddressedStore, ProcessingResult, ReviewPackageBuilder, TextSourceAdapter, TransformationPipeline, USE
from use.review_choice import ReviewDecisionIngress, ReviewPackageRegistry
from integrations.human_choice_gateway import HumanChoiceDisciplineNemoyGateway
from use.singulyar_review import SingulyarReviewWSGI


class Upper:
    processor_id = "test.upper"
    version = "1"
    def process(self, payload, **kwargs):
        return ProcessingResult(payload=payload.upper(), media_type="text/plain")


class CanonicalHumanChoiceDurabilityTests(unittest.TestCase):
    def test_choice_id_survives_durable_ingress_discipline_nemoy_and_restart(self):
        class Store:
            def __init__(self): self.rows = []
            def events(self): return list(self.rows)
            def append(self, kind, payload):
                row = {"event_id": f"d-{len(self.rows)+1}", "kind": kind,
                       "payload": payload, "hash": hashlib.sha256(
                           json.dumps(payload, sort_keys=True).encode()).hexdigest()}
                self.rows.append(row)
                return row
        class Model:
            def __init__(self): self.store = Store()
            def state(self): return {"ledger_head": self.store.rows[-1]["hash"] if self.store.rows else None}
        class Auth:
            def authenticate(self, headers):
                if headers.get("authorization") != "Bearer singulyar-session":
                    from use.ingress import IngressError
                    raise IngressError(401, "AUTH_DENIED", "invalid session")
                return {"user_id": "person-42", "session_id": "session-42"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = USE(ledger_path=root / "use.jsonl")
            cas = ContentAddressedStore(root / "cas")
            source = TextSourceAdapter().ingest(runtime, cas, "hello", source_ref="capture://human-choice")
            transformed = TransformationPipeline(runtime, cas).transform(source.evidence_id, Upper())
            builder = ReviewPackageBuilder(runtime)
            builder.candidate_from_receipt(transformed)
            package = builder.build(
                review_id="review-64", run_id="run-64", review_revision=1,
                authorized_reviewer_subjects=["person-42"],
            )
            database = root / "review.sqlite"
            registry = ReviewPackageRegistry(database)
            registered = registry.register_package(package.to_dict())
            candidate = package.to_dict()["candidates"][0]
            witness_rows = []
            def nemoy_append(snapshot, finding_id):
                witness = {"finding_id": finding_id, "observation": snapshot, "truth_attested": False}
                witness_rows.append(witness)
                return {"finding_id": finding_id, "record": witness, "truth_attested": False}
            model = Model()
            gateway = HumanChoiceDisciplineNemoyGateway(model, nemoy_append=nemoy_append)
            ingress = ReviewDecisionIngress(database, Auth(), registry, discipline_gateway=gateway)
            event = {
                "schema": "singulyar.review.choice/1",
                "choice_id": "choice-64-001",
                "review_id": "review-64",
                "review_revision": 1,
                "run_id": "run-64",
                "source_evidence_id": source.evidence_id,
                "source_sha256": source.content_hash,
                "action": "ACCEPT_CANDIDATE",
                "candidate_id": candidate["candidate_id"],
                "candidate_sha256": candidate["sha256"],
                "edited_text_evidence_id": None,
                "actor_ref": "person:person-42",
                "context_refs": [],
                "rationale": "Human reviewed the candidate",
                "idempotency_key": "idempotency-choice-64-001",
                "occurred_at": "2026-12-08T11:00:00+00:00",
            }
            app = SingulyarReviewWSGI(ingress)
            raw = json.dumps(event, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            environ = {
                "REQUEST_METHOD": "POST", "PATH_INFO": "/v1/human-choices",
                "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw),
                "HTTP_AUTHORIZATION": "Bearer singulyar-session",
            }
            response_meta = {}
            def start_response(status, headers): response_meta["status"] = status
            accepted = json.loads(b"".join(app(environ, start_response)))
            self.assertTrue(response_meta["status"].startswith("202"))
            receipt = accepted["receipt"]
            self.assertEqual(receipt["choice_id"], event["choice_id"])
            self.assertEqual(receipt["discipline_status"], "SYNCED")
            self.assertEqual(receipt["nemoy_status"], "WITNESSED")
            discipline_event = model.store.events()[0]
            self.assertEqual(discipline_event["payload"]["choice_id"], event["choice_id"])
            self.assertEqual(discipline_event["payload"]["action"], "ACCEPT_CANDIDATE")
            self.assertEqual(witness_rows[0]["finding_id"], event["choice_id"])
            self.assertEqual(witness_rows[0]["observation"]["discipline_event_id"], discipline_event["event_id"])

            # A fresh ingress object simulates USE process restart; readback and
            # exact retry retain the caller's choice_id and do not append again.
            restarted = ReviewDecisionIngress(database, Auth(), registry, discipline_gateway=gateway)
            restarted_app = SingulyarReviewWSGI(restarted)
            read_environ = {
                "REQUEST_METHOD": "GET", "PATH_INFO": "/v1/human-choices/" + event["choice_id"],
                "CONTENT_LENGTH": "0", "wsgi.input": io.BytesIO(b""),
                "HTTP_AUTHORIZATION": "Bearer singulyar-session",
            }
            read_meta = {}
            def read_start(status, headers): read_meta["status"] = status
            readback = json.loads(b"".join(restarted_app(read_environ, read_start)))
            self.assertTrue(read_meta["status"].startswith("200"))
            stored = readback["receipt"]
            self.assertEqual(stored["choice_id"], event["choice_id"])
            self.assertEqual(stored["event"], event)
            replay_status, replay_headers, replay = restarted.submit_human_choice(
                {"authorization": "Bearer singulyar-session"}, event
            )
            self.assertEqual(replay_status, 200)
            self.assertEqual(replay_headers["x-review-replayed"], "true")
            self.assertEqual(replay["receipt"]["choice_id"], event["choice_id"])
            self.assertEqual(len(model.store.events()), 1)
            self.assertEqual(len(witness_rows), 1)


if __name__ == "__main__":
    unittest.main()
