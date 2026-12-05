import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from use import USE, ContentAddressedStore
from use.sources import (
    BinarySourceAdapter,
    ChunkedSourceAdapter,
    StructuredSourceAdapter,
    TextSourceAdapter,
)


class TestSourceAdapters(unittest.TestCase):
    def test_text_source_preserves_exact_utf8_bytes_and_language_hint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cas = ContentAddressedStore(root / "cas")
            runtime = USE(ledger_path=root / "events.jsonl")
            text = "source text with several scripts"
            evidence = TextSourceAdapter().ingest(
                runtime, cas, text, source_ref="capture://text/1", language_hint="und"
            )
            self.assertEqual(evidence.content_hash, cas.describe(
                "sha256:" + evidence.content_hash
            )["sha256"])
            self.assertEqual(cas.get("sha256:" + evidence.content_hash), text.encode("utf-8"))
            self.assertEqual(runtime.context[evidence.evidence_id]["language_hint"], "und")

    def test_structured_source_uses_canonical_json(self):
        with tempfile.TemporaryDirectory() as directory:
            cas = ContentAddressedStore(Path(directory) / "cas")
            runtime = USE()
            evidence = StructuredSourceAdapter().ingest(
                runtime, cas, {"z": 1, "a": ["x", "y"]}, source_ref="urn:source:json"
            )
            raw = cas.get("sha256:" + evidence.content_hash)
            self.assertEqual(raw, b'{"a":["x","y"],"z":1}')
            self.assertEqual(evidence.media_type, "application/json")

    def test_binary_source_streams_without_inline_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            cas = ContentAddressedStore(Path(directory) / "cas")
            runtime = USE()
            payload = bytes(range(256)) * 1024
            evidence = BinarySourceAdapter().ingest(
                runtime, cas, BytesIO(payload), media_type="application/octet-stream",
                source_ref="capture://binary/1", chunk_size=4093,
            )
            self.assertEqual(cas.get("sha256:" + evidence.content_hash), payload)
            self.assertLess(len(str(evidence.payload)), 512)
            self.assertEqual(runtime.context[evidence.evidence_id]["byte_length"], len(payload))

    def test_chunked_source_out_of_order_duplicate_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cas = ContentAddressedStore(root / "cas")
            runtime = USE(ledger_path=root / "events.jsonl")
            adapter = ChunkedSourceAdapter(runtime, cas)
            last = adapter.ingest_chunk(
                "stream-A", 1, b"world", media_type="audio/example", offset=5, is_final=True,
                timestamp_start_ms=500, timestamp_end_ms=1000
            )
            first = adapter.ingest_chunk(
                "stream-A", 0, b"hello", media_type="audio/example", offset=0,
                timestamp_start_ms=0, timestamp_end_ms=500
            )
            duplicate = adapter.ingest_chunk(
                "stream-A", 0, b"hello", media_type="audio/example", offset=0,
                timestamp_start_ms=0, timestamp_end_ms=500
            )
            self.assertEqual(first.evidence_id, duplicate.evidence_id)
            manifest_evidence = adapter.finalize("stream-A")
            manifest_again = adapter.finalize("stream-A")
            self.assertEqual(manifest_evidence.evidence_id, manifest_again.evidence_id)
            manifest = json.loads(cas.get("sha256:" + manifest_evidence.content_hash))
            self.assertEqual(manifest["total_size"], 10)
            self.assertEqual([item["sequence"] for item in manifest["chunks"]], [0, 1])
            self.assertEqual([item["offset"] for item in manifest["chunks"]], [0, 5])
            self.assertTrue(manifest["chunks"][-1]["is_final"])
            self.assertEqual(manifest["chunks"][0]["timestamp_start_ms"], 0)
            self.assertEqual(manifest["chunks"][1]["timestamp_end_ms"], 1000)
            self.assertEqual(adapter.reassemble("stream-A"), b"helloworld")

    def test_chunk_manifest_reconstructs_after_runtime_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cas = ContentAddressedStore(root / "cas")
            ledger = root / "events.jsonl"
            first_runtime = USE(ledger_path=ledger)
            first_adapter = ChunkedSourceAdapter(first_runtime, cas)
            first_adapter.ingest_chunk(
                "stream-B", 0, b"part-1", media_type="video/example", offset=0
            )

            restarted = USE(ledger_path=ledger)
            resumed_adapter = ChunkedSourceAdapter(restarted, cas)
            resumed_adapter.ingest_chunk(
                "stream-B", 1, b"part-2", media_type="video/example",
                offset=6, is_final=True,
            )
            manifest_evidence = resumed_adapter.finalize("stream-B")
            manifest = json.loads(cas.get("sha256:" + manifest_evidence.content_hash))
            self.assertEqual(manifest["total_size"], 12)
            self.assertEqual(len(manifest["chunks"]), 2)
            self.assertEqual(resumed_adapter.reassemble("stream-B"), b"part-1part-2")

    def test_missing_chunk_and_conflicting_duplicate_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            cas = ContentAddressedStore(Path(directory) / "cas")
            runtime = USE()
            adapter = ChunkedSourceAdapter(runtime, cas)
            adapter.ingest_chunk("stream-C", 0, b"a", media_type="image/example")
            with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
                adapter.ingest_chunk("stream-C", 0, b"different", media_type="image/example")
            with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
                adapter.ingest_chunk("stream-C", 0, b"a", media_type="image/example", offset=9)
            adapter.ingest_chunk(
                "stream-C", 2, b"c", media_type="image/example", is_final=True
            )
            with self.assertRaisesRegex(ValueError, "missing chunk"):
                adapter.finalize("stream-C")


if __name__ == "__main__":
    unittest.main()
