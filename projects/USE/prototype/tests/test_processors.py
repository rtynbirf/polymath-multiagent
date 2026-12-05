import tempfile
import unittest
from pathlib import Path

from use import (
    USE, ContentAddressedStore, TextSourceAdapter,
    ProcessingResult, TransformationPipeline,
)


class UppercaseProcessor:
    processor_id = "test.uppercase"
    version = "1.0"

    def process(self, payload, *, target_language=None, target_media_type=None, context=None):
        return ProcessingResult(
            payload=payload.upper(),
            media_type=target_media_type or "text/plain",
            language=target_language or "und",
            alignment=[{"source_start": 0, "source_end": len(payload),
                        "target_start": 0, "target_end": len(payload)}],
            warnings=["test processor; not a translation model"],
            quality={"roundtrip_test": True},
        )


class FailingProcessor:
    processor_id = "test.failure"
    version = "0.1"

    def process(self, payload, **kwargs):
        raise RuntimeError("backend unavailable")


class InvalidProcessor:
    processor_id = "test.invalid"
    version = "0.1"

    def process(self, payload, **kwargs):
        return {"payload": payload, "media_type": "text/plain"}


class TestTransformationPipeline(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.runtime = USE(ledger_path=self.root / "events.jsonl")
        self.cas = ContentAddressedStore(self.root / "cas")
        self.source = TextSourceAdapter().ingest(
            self.runtime, self.cas, "source bytes", source_ref="capture://text/1"
        )
        self.pipeline = TransformationPipeline(self.runtime, self.cas)

    def tearDown(self):
        self.temp.cleanup()

    def test_transform_creates_derived_evidence_without_mutating_source(self):
        source_before = self.cas.get("sha256:" + self.source.content_hash)
        receipt = self.pipeline.transform(
            self.source.evidence_id,
            UppercaseProcessor(),
            target_language="x-test",
            target_media_type="text/plain",
            context={"operation": "fixture"},
        )
        self.assertEqual(self.cas.get("sha256:" + self.source.content_hash), source_before)
        output = self.runtime.evidence[receipt.output_evidence_id]
        self.assertEqual(self.cas.get("sha256:" + output.content_hash), b"SOURCE BYTES")
        metadata = self.runtime.context[output.evidence_id]
        self.assertEqual(metadata["derived_from"], self.source.evidence_id)
        self.assertEqual(metadata["processor_id"], "test.uppercase")
        self.assertEqual(metadata["target_language"], "x-test")
        self.assertEqual(metadata["warnings"], ["test processor; not a translation model"])
        self.assertEqual(metadata["quality"], {"roundtrip_test": True})
        self.assertEqual([e["kind"] for e in self.pipeline.history],
                         ["transformation.started", "transformation.completed"])

    def test_transformation_history_and_output_survive_restart(self):
        receipt = self.pipeline.transform(self.source.evidence_id, UppercaseProcessor())
        restarted = USE(ledger_path=self.root / "events.jsonl")
        pipeline = TransformationPipeline(restarted, self.cas)
        self.assertIn(receipt.output_evidence_id, restarted.evidence)
        self.assertEqual([e["kind"] for e in pipeline.history],
                         ["transformation.started", "transformation.completed"])

    def test_processor_failure_is_recorded_and_rethrown(self):
        with self.assertRaisesRegex(RuntimeError, "backend unavailable"):
            self.pipeline.transform(self.source.evidence_id, FailingProcessor())
        self.assertEqual([e["kind"] for e in self.pipeline.history],
                         ["transformation.started", "transformation.failed"])
        self.assertEqual(len(self.runtime.evidence), 1)

    def test_invalid_processor_contract_is_recorded(self):
        with self.assertRaisesRegex(TypeError, "ProcessingResult"):
            self.pipeline.transform(self.source.evidence_id, InvalidProcessor())
        self.assertEqual(self.pipeline.history[-1]["kind"], "transformation.failed")

    def test_missing_source_does_not_start_a_transformation(self):
        with self.assertRaises(KeyError):
            self.pipeline.transform("missing-evidence", UppercaseProcessor())
        self.assertEqual(self.pipeline.history, [])

    def test_target_media_type_mismatch_is_not_silently_accepted(self):
        with self.assertRaisesRegex(ValueError, "different from requested"):
            self.pipeline.transform(
                self.source.evidence_id, UppercaseProcessor(),
                target_media_type="application/json",
            )
        self.assertEqual(self.pipeline.history[-1]["kind"], "transformation.failed")


if __name__ == "__main__":
    unittest.main()
