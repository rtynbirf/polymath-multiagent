import tempfile
import json
import os
import subprocess
import unittest
from pathlib import Path

from use import (
    USE, ContentAddressedStore, TextSourceAdapter, TransformationPipeline,
    SingulyarTranslationResultProcessor, SingulyarTranslationStatusError,
)


def envelope(source_id, **overrides):
    result = {
        "schema": "use.translation.result/1",
        "request_id": "req-123",
        "source_evidence_id": source_id,
        "processor_id": "singulyar.browser-translator",
        "processor_version": "0.7.0",
        "status": "translated",
        "source_language": "en",
        "target_language": "es",
        "translated_text": "hola mundo",
        "media_type": "text/plain",
        "alignment": [{"source_start": 0, "source_end": 11,
                       "target_start": 0, "target_end": 10}],
        "warnings": [],
        "quality": {
            "engine": "Browser Translator API",
            "on_device": True,
            "semantic_quality": "not_independently_assessed",
        },
    }
    result.update(overrides)
    return result


class TestSingulyarTranslationResultProcessor(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.runtime = USE(ledger_path=self.root / "events.jsonl")
        self.cas = ContentAddressedStore(self.root / "cas")
        self.source = TextSourceAdapter().ingest(
            self.runtime, self.cas, "hello world", source_ref="capture://text/1"
        )
        self.pipeline = TransformationPipeline(self.runtime, self.cas)

    def tearDown(self):
        self.temp.cleanup()

    def test_browser_translation_result_becomes_derived_evidence(self):
        result = envelope(self.source.evidence_id)
        processor = SingulyarTranslationResultProcessor(
            result, expected_request_id="req-123"
        )
        receipt = self.pipeline.transform(
            self.source.evidence_id, processor,
            target_language="es", target_media_type="text/plain",
        )
        output = self.runtime.evidence[receipt.output_evidence_id]
        self.assertEqual(self.cas.get("sha256:" + output.content_hash), "hola mundo".encode())
        metadata = self.runtime.context[output.evidence_id]
        self.assertEqual(metadata["derived_from"], self.source.evidence_id)
        self.assertEqual(metadata["processor_id"], "singulyar.browser-translator")
        self.assertEqual(metadata["quality"]["semantic_quality"], "not_independently_assessed")
        self.assertEqual(self.cas.get("sha256:" + self.source.content_hash), b"hello world")

    def test_same_language_preserves_source_bytes(self):
        result = envelope(
            self.source.evidence_id,
            status="same",
            source_language="en",
            target_language="en",
            translated_text="hello world",
        )
        processor = SingulyarTranslationResultProcessor(result)
        output = processor.process(
            b"hello world",
            target_language="en",
            context={"source_evidence_id": self.source.evidence_id},
        )
        self.assertEqual(output.payload, b"hello world")
        self.assertIn("no translation was performed", output.warnings[-1])

    def test_unavailable_browser_status_is_not_fabricated_as_translation(self):
        result = envelope(
            self.source.evidence_id,
            status="need-action",
            translated_text=None,
            warnings=["user activation required"],
        )
        processor = SingulyarTranslationResultProcessor(result)
        with self.assertRaises(SingulyarTranslationStatusError) as raised:
            self.pipeline.transform(
                self.source.evidence_id, processor, target_language="es"
            )
        self.assertEqual(raised.exception.status, "need-action")
        self.assertEqual(self.pipeline.history[-1]["kind"], "transformation.failed")

    def test_source_target_and_request_correlation_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "source_evidence_id mismatch"):
            SingulyarTranslationResultProcessor(
                envelope("another-evidence")
            ).process(b"hello world", target_language="es",
                      context={"source_evidence_id": self.source.evidence_id})
        with self.assertRaisesRegex(ValueError, "target_language mismatch"):
            SingulyarTranslationResultProcessor(
                envelope(self.source.evidence_id)
            ).process(b"hello world", target_language="fr",
                      context={"source_evidence_id": self.source.evidence_id})
        with self.assertRaisesRegex(ValueError, "request_id mismatch"):
            SingulyarTranslationResultProcessor(
                envelope(self.source.evidence_id), expected_request_id="different"
            ).process(b"hello world", target_language="es",
                      context={"source_evidence_id": self.source.evidence_id})

    def test_actual_upstream_singulyar_bridge_result_enters_use_pipeline(self):
        peer = os.environ.get("USE_SINGULYAR_PATH")
        if not peer:
            self.skipTest("Singulyar peer checkout is not configured in this run")
        script = Path(__file__).with_name("peer_singulyar_bridge.mjs")
        completed = subprocess.run(
            ["node", str(script), peer, self.source.evidence_id],
            capture_output=True, text=True, timeout=30, check=True,
        )
        result = json.loads(completed.stdout)
        processor = SingulyarTranslationResultProcessor(
            result, expected_request_id="peer-req-1"
        )
        receipt = self.pipeline.transform(
            self.source.evidence_id, processor,
            target_language="es", target_media_type="text/plain",
        )
        output = self.runtime.evidence[receipt.output_evidence_id]
        self.assertEqual(self.cas.get("sha256:" + output.content_hash), b"hola mundo")
        self.assertEqual(self.runtime.context[output.evidence_id]["processor_id"],
                         "singulyar.browser-translator")

    def test_invalid_success_payload_is_rejected(self):
        result = envelope(self.source.evidence_id, translated_text=None)
        with self.assertRaisesRegex(ValueError, "must include translated_text"):
            SingulyarTranslationResultProcessor(result).process(
                b"hello world", target_language="es",
                context={"source_evidence_id": self.source.evidence_id},
            )


if __name__ == "__main__":
    unittest.main()
