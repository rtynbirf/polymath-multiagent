"""USE-026 tests: backend-neutral Qwen3-ASR processor behind use.transcript/1.

The suite keeps the honesty gates explicit: two scripted backends must yield
byte-identical transcripts except for the backend's own reported label,
word-level timing is either recorded or explicitly absent (never fabricated),
latency is measured, and WER is only ever computed on caller-provided data.
"""
import dataclasses
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from use import (
    USE,
    AsrBackend,
    AsrTranscription,
    BinarySourceAdapter,
    ContentAddressedStore,
    Qwen3AsrProcessor,
    TransformationPipeline,
    wer,
)
from use.qwen_asr import WordTiming, validate_transcription, wer_own_data

TIMING = (WordTiming("hello", 0.0, 0.3), WordTiming("world", 0.4, 0.9))


class _ScriptedBackend:
    """Duck-typed scripted backend: deterministic output, no model weights."""

    def __init__(self, label, text="hello world", language="en", timing=TIMING):
        self._label = label
        self._text = text
        self._language = language
        self._timing = timing
        self.last_audio = None

    def transcribe(self, audio, *, language=None):
        self.last_audio = audio
        return AsrTranscription(
            text=self._text,
            backend_reported=self._label,
            language=self._language,
            word_level_timing=self._timing,
        )


class _ExplodingBackend:
    def transcribe(self, audio, *, language=None):
        raise RuntimeError("scripted backend failure")


class TestQwen3AsrProcessor(unittest.TestCase):
    def test_processor_contract_matches_shared_transcript(self):
        backend = _ScriptedBackend("qwen3-asr-0.6B (scripted)")
        processor = Qwen3AsrProcessor(backend)
        self.assertEqual(processor.processor_id, "use.qwen3-asr")
        self.assertEqual(processor.version, "use.transcript/1")
        result = processor.process(b"audio-bytes")
        self.assertEqual(result.media_type, "application/vnd.use.transcript+json")
        self.assertEqual(result.language, "en")
        self.assertEqual(backend.last_audio, b"audio-bytes")
        transcript = json.loads(result.payload)
        self.assertEqual(transcript["schema"], "use.transcript/1")
        self.assertEqual(transcript["engine"]["backend_reported"], "qwen3-asr-0.6B (scripted)")

    def test_backend_neutrality_gate_over_two_scripted_backends(self):
        backend_a = _ScriptedBackend("qwen3-asr-0.6B (scripted)")
        backend_b = _ScriptedBackend("injected-stand-in-engine")
        result_a = Qwen3AsrProcessor(backend_a).process(b"same-audio")
        result_b = Qwen3AsrProcessor(backend_b).process(b"same-audio")
        # Structural protocol: both duck-typed backends satisfy it without inheritance.
        self.assertIsInstance(backend_a, AsrBackend)
        self.assertIsInstance(backend_b, AsrBackend)
        transcript_a = json.loads(result_a.payload)
        transcript_b = json.loads(result_b.payload)
        self.assertEqual(transcript_a["engine"]["backend_reported"], "qwen3-asr-0.6B (scripted)")
        self.assertEqual(transcript_b["engine"]["backend_reported"], "injected-stand-in-engine")
        del transcript_a["engine"]["backend_reported"]
        del transcript_b["engine"]["backend_reported"]
        # latency_ms is per-call wall time, not backend identity; strip it too.
        del transcript_a["engine"]["latency_ms"]
        del transcript_b["engine"]["latency_ms"]
        self.assertEqual(transcript_a, transcript_b)
        self.assertEqual(result_a.alignment, result_b.alignment)
        self.assertEqual(result_a.quality["latency_ms"] >= 0.0, True)
        self.assertEqual(result_b.quality["latency_ms"] >= 0.0, True)

    def test_word_level_timing_recorded_flows_into_segment_words(self):
        result = Qwen3AsrProcessor(_ScriptedBackend("qwen3-asr-0.6B")).process(b"audio")
        segment = result.alignment[0]
        self.assertEqual(segment["start"], 0.0)
        self.assertEqual(segment["end"], 0.9)
        self.assertEqual(
            segment["words"],
            [{"word": "hello", "start": 0.0, "end": 0.3},
             {"word": "world", "start": 0.4, "end": 0.9}],
        )
        self.assertTrue(result.quality["word_level_timing_recorded"])
        self.assertEqual(result.quality["engine"]["word_level_timing"], "recorded")

    def test_word_level_timing_absent_is_not_fabricated(self):
        backend = _ScriptedBackend("qwen3-asr-0.6B", timing=None)
        result = Qwen3AsrProcessor(backend).process(b"audio")
        segment = result.alignment[0]
        self.assertIsNone(segment["start"])
        self.assertIsNone(segment["end"])
        self.assertEqual(segment["words"], [])
        self.assertEqual(segment["text"], "hello world")
        self.assertFalse(result.quality["word_level_timing_recorded"])
        self.assertEqual(result.quality["engine"]["word_level_timing"], "absent")

    def test_empty_word_level_timing_is_rejected(self):
        bad = AsrTranscription(text="x", backend_reported="b", word_level_timing=())
        with self.assertRaisesRegex(ValueError, "non-empty tuple"):
            validate_transcription(bad)
        processor = Qwen3AsrProcessor(_ScriptedBackend("b"))
        processor.backend.transcribe = lambda audio, *, language=None: bad
        with self.assertRaisesRegex(ValueError, "non-empty tuple"):
            processor.process(b"audio")

    def test_latency_is_measured_and_reported(self):
        result = Qwen3AsrProcessor(_ScriptedBackend("qwen3-asr-0.6B")).process(b"audio")
        latency = result.quality["latency_ms"]
        self.assertIsInstance(latency, float)
        self.assertGreaterEqual(latency, 0.0)
        self.assertEqual(result.quality["engine"]["latency_ms"], latency)

    def test_asr_rejects_target_language_and_wrong_media_type(self):
        processor = Qwen3AsrProcessor(_ScriptedBackend("qwen3-asr-0.6B"))
        with self.assertRaisesRegex(ValueError, "does not accept target_language"):
            processor.process(b"x", target_language="fr")
        with self.assertRaisesRegex(
            ValueError, r"ASR output media type is application/vnd\.use\.transcript\+json"
        ):
            processor.process(b"x", target_media_type="text/plain")

    def test_processor_rejects_non_bytes_payload(self):
        processor = Qwen3AsrProcessor(_ScriptedBackend("qwen3-asr-0.6B"))
        with self.assertRaisesRegex(TypeError, "payload must be bytes"):
            processor.process("not-bytes")
        with self.assertRaisesRegex(TypeError, "requires an AsrBackend"):
            Qwen3AsrProcessor(object())

    def test_transcription_value_object_is_frozen_and_type_checked(self):
        transcription = AsrTranscription(text="x", backend_reported="b")
        with self.assertRaises(dataclasses.FrozenInstanceError):
            transcription.text = "y"
        with self.assertRaisesRegex(ValueError, "AsrTranscription, got dict"):
            validate_transcription({"text": "not a dataclass"})

    def test_validate_transcription_rejects_invalid_fields(self):
        cases = [
            AsrTranscription(text="   ", backend_reported="b"),
            AsrTranscription(text="x", backend_reported="  "),
            AsrTranscription(text="x", backend_reported="b", language=42),
            AsrTranscription(
                text="x", backend_reported="b", word_level_timing=(WordTiming("", 0.0, 0.1),)
            ),
            AsrTranscription(
                text="x", backend_reported="b", word_level_timing=(WordTiming("w", 0.5, 0.2),)
            ),
            AsrTranscription(
                text="x", backend_reported="b", word_level_timing=(WordTiming("w", -1.0, 0.2),)
            ),
        ]
        for bad in cases:
            with self.assertRaises(ValueError):
                validate_transcription(bad)

    def test_failed_backend_records_transformation_failed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = USE(ledger_path=root / "events.jsonl")
            cas = ContentAddressedStore(root / "cas")
            source = BinarySourceAdapter().ingest(
                runtime, cas, BytesIO(b"audio fixture"),
                media_type="audio/wav", source_ref="capture://audio/qwen-fail",
            )
            pipeline = TransformationPipeline(runtime, cas)
            processor = Qwen3AsrProcessor(_ExplodingBackend())
            with self.assertRaisesRegex(RuntimeError, "scripted backend failure"):
                pipeline.transform(
                    source.evidence_id, processor,
                    target_media_type="application/vnd.use.transcript+json",
                )
            kinds = [event["kind"] for event in pipeline.history]
            self.assertIn("transformation.failed", kinds)
            self.assertNotIn("transformation.completed", kinds)

    def test_transformation_pipeline_publishes_qwen_transcript(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = USE(ledger_path=root / "events.jsonl")
            cas = ContentAddressedStore(root / "cas")
            source = BinarySourceAdapter().ingest(
                runtime, cas, BytesIO(b"audio fixture"),
                media_type="audio/wav", source_ref="capture://audio/qwen-ok",
            )
            processor = Qwen3AsrProcessor(_ScriptedBackend("qwen3-asr-0.6B"))
            receipt = TransformationPipeline(runtime, cas).transform(
                source.evidence_id, processor,
                target_media_type="application/vnd.use.transcript+json",
            )
            derived = runtime.evidence[receipt.output_evidence_id]
            context = runtime.context[derived.evidence_id]
            self.assertEqual(context["processor_id"], "use.qwen3-asr")
            self.assertEqual(context["derived_from"], source.evidence_id)
            transcript = json.loads(cas.get("sha256:" + derived.content_hash))
            self.assertEqual(transcript["schema"], "use.transcript/1")
            self.assertEqual(transcript["engine"]["backend_reported"], "qwen3-asr-0.6B")

    def test_wer_hand_computed_one_third_and_own_data_provenance(self):
        self.assertEqual(wer("hello world foo", "hello world foo"), 0.0)
        # Hand-computed: one substitution over a three-word reference -> 1/3.
        self.assertAlmostEqual(wer("hello world bar", "hello world foo"), 1 / 3)
        self.assertAlmostEqual(wer("a b c", "a b"), 0.5)  # one deletion over two words
        self.assertAlmostEqual(wer("a b c", "a b c d"), 1 / 4)  # one insertion
        with self.assertRaisesRegex(ValueError, "at least one word"):
            wer("anything", "   ")
        record = wer_own_data(
            "hello world bar", "hello world foo", dataset_ref="own-2026-12-06-session-01"
        )
        self.assertEqual(record["wer"], 1 / 3)
        self.assertEqual(record["dataset_ref"], "own-2026-12-06-session-01")
        self.assertIn("caller-provided reference", record["provenance"])
        with self.assertRaisesRegex(ValueError, "dataset_ref"):
            wer_own_data("a", "a", dataset_ref="   ")


if __name__ == "__main__":
    unittest.main()
