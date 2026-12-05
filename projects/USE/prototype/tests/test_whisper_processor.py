import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from use import (
    USE, ContentAddressedStore, BinarySourceAdapter,
    TransformationPipeline, FasterWhisperProcessor,
)


FAKE_SCRIPT = r"""
import argparse, json, pathlib
p = argparse.ArgumentParser()
p.add_argument("--audio", required=True)
p.add_argument("--model")
p.add_argument("--device")
p.add_argument("--compute-type")
p.add_argument("--cpu-threads")
p.add_argument("--language")
p.add_argument("--beam-size")
p.add_argument("--vad-filter", action="store_true")
p.add_argument("--no-word-timestamps", action="store_true")
p.add_argument("--output")
a = p.parse_args()
assert pathlib.Path(a.audio).is_file()
print(json.dumps({
  "schema": "use.transcript/1",
  "language": "en",
  "language_probability": 0.99,
  "segments": [{"start": 0.0, "end": 1.0, "text": "hello", "words": []}],
  "engine": {"name": "faster-whisper", "model": a.model}
}))
"""


class TestFasterWhisperProcessor(unittest.TestCase):
    def _script(self, directory):
        path = Path(directory) / "fake_whisper.py"
        path.write_text(FAKE_SCRIPT, encoding="utf-8")
        return path

    def test_processor_returns_stable_transcript_result(self):
        with tempfile.TemporaryDirectory() as directory:
            processor = FasterWhisperProcessor(
                self._script(directory), model_name_or_path="/models/whisper-small"
            )
            result = processor.process(
                b"audio fixture", context={"source_media_type": "audio/wav"}
            )
            transcript = json.loads(result.payload)
            self.assertEqual(result.media_type, "application/vnd.use.transcript+json")
            self.assertEqual(result.language, "en")
            self.assertEqual(result.alignment[0]["text"], "hello")
            self.assertEqual(transcript["engine"]["model"], "/models/whisper-small")

    def test_processor_integrates_with_transformation_pipeline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = USE(ledger_path=root / "events.jsonl")
            cas = ContentAddressedStore(root / "cas")
            source = BinarySourceAdapter().ingest(
                runtime, cas, BytesIO(b"audio fixture"),
                media_type="audio/wav", source_ref="capture://audio/1",
            )
            processor = FasterWhisperProcessor(self._script(directory))
            receipt = TransformationPipeline(runtime, cas).transform(
                source.evidence_id, processor,
                target_media_type="application/vnd.use.transcript+json",
            )
            derived = runtime.evidence[receipt.output_evidence_id]
            transcript = json.loads(cas.get("sha256:" + derived.content_hash))
            self.assertEqual(transcript["schema"], "use.transcript/1")
            self.assertEqual(runtime.context[derived.evidence_id]["derived_from"], source.evidence_id)
            self.assertEqual(runtime.context[derived.evidence_id]["processor_id"],
                             "voice-atlas-llm.faster-whisper")

    def test_asr_rejects_non_audio_and_target_language(self):
        with tempfile.TemporaryDirectory() as directory:
            processor = FasterWhisperProcessor(self._script(directory))
            with self.assertRaisesRegex(ValueError, "audio/"):
                processor.process(b"x", context={"source_media_type": "image/png"})
            with self.assertRaisesRegex(ValueError, "does not accept target_language"):
                processor.process(b"x", target_language="fr",
                                  context={"source_media_type": "audio/wav"})

    def test_upstream_voice_atlas_checkout_exposes_the_processor(self):
        peer = os.environ.get("USE_VOICE_ATLAS_PATH")
        if not peer:
            self.skipTest("voice-atlas peer checkout is not configured in this run")
        processor = FasterWhisperProcessor.from_voice_atlas_checkout(peer)
        self.assertTrue(processor.script_path.is_file())
        self.assertEqual(processor.processor_id, "voice-atlas-llm.faster-whisper")

    def test_invalid_upstream_schema_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "invalid.py"
            script.write_text("print('not a transcript')", encoding="utf-8")
            processor = FasterWhisperProcessor(script)
            with self.assertRaisesRegex(ValueError, "invalid JSON"):
                processor.process(b"x", context={"source_media_type": "audio/wav"})


if __name__ == "__main__":
    unittest.main()
