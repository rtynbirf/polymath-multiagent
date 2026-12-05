import json
import tempfile
import unittest
from pathlib import Path

from use import (
    USE, BrowserResultIngress, ContentAddressedStore, TextSourceAdapter,
    make_singulyar_acceptor, JsonLdReceiver, JsonReceiver, MarkdownReceiver,
    CloudEventsReceiver, deliver_all,
)


class BrowserToRuntimeFanoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.runtime = USE(ledger_path=self.root / "events.jsonl")
        self.cas = ContentAddressedStore(self.root / "cas")
        self.source = TextSourceAdapter().ingest(
            self.runtime, self.cas, "hello world", source_ref="capture://browser/e2e"
        )
        self.now = 1_800_000_000
        self.accept_result = make_singulyar_acceptor(self.runtime, self.cas)
        self.ingress = BrowserResultIngress(
            self.root / "ingress.sqlite3", b"e" * 32,
            self.accept_result,
            clock=lambda: self.now,
        )
        self.envelope = {
            "schema": "use.translation.result/1",
            "request_id": "browser-e2e-001",
            "source_evidence_id": self.source.evidence_id,
            "processor_id": "singulyar.browser-translator",
            "processor_version": "0.7.0",
            "status": "translated",
            "source_language": "en",
            "target_language": "es",
            "translated_text": "hola mundo",
            "media_type": "text/plain",
            "alignment": [{"source_start": 0, "source_end": 11, "target_start": 0, "target_end": 10}],
            "warnings": [],
            "quality": {"engine": "browser-test-double", "semantic_quality": "not_independently_assessed"},
        }
        self.body = json.dumps(self.envelope, separators=(",", ":")).encode()

    def tearDown(self):
        self.temp.cleanup()

    def test_browser_capability_to_pipeline_to_three_receivers(self):
        token = self.ingress.issue_capability(
            self.envelope["request_id"], self.source.evidence_id, ttl_seconds=90
        )
        headers = {
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Idempotency-Key": self.envelope["request_id"],
        }
        status, _, response = self.ingress.handle(
            "POST", "/v1/translation-results", headers, self.body
        )
        self.assertEqual(status, 202)
        receipt = response["receipt"]
        output = self.runtime.evidence[receipt["output_evidence_id"]]
        self.assertEqual(self.cas.get("sha256:" + output.content_hash), b"hola mundo")
        self.assertEqual(self.cas.get("sha256:" + self.source.content_hash), b"hello world")
        self.assertEqual(self.runtime.context[output.evidence_id]["derived_from"], self.source.evidence_id)

        state = self.runtime.semantic_state()
        projections = deliver_all(state, [JsonReceiver(), JsonLdReceiver(), MarkdownReceiver(), CloudEventsReceiver()])
        self.assertEqual([item["receiver"] for item in projections],
                         ["json-canonical", "jsonld-graph", "markdown-human", "cloudevents-wire"])
        self.assertEqual([item["format"] for item in projections],
                         ["application/json", "application/ld+json", "text/markdown", "application/cloudevents+json"])
        self.assertEqual(projections[0]["body"]["evidence_count"], 2)
        self.assertEqual(projections[1]["format"], "application/ld+json")
        self.assertIn("USE Semantic State", projections[2]["body"])
        self.assertEqual(projections[3]["body"]["data"]["evidence_count"], 2)

        # The same bearer capability can replay the exact durable receipt, but cannot rerun the pipeline.
        replay_status, replay_headers, replay = self.ingress.handle(
            "POST", "/v1/translation-results", headers, self.body
        )
        self.assertEqual(replay_status, 200)
        self.assertEqual(replay_headers["x-use-replayed"], "true")
        self.assertEqual(replay["receipt"], receipt)
        self.assertEqual(self.runtime.semantic_state()["evidence_count"], 2)
        # Simulate the process-crash window after pipeline completion but before ingress receipt commit.
        recovered = self.accept_result(self.envelope)
        self.assertEqual(recovered, receipt)
        self.assertEqual(self.runtime.semantic_state()["evidence_count"], 2)


if __name__ == "__main__":
    unittest.main()
