import tempfile
from io import BytesIO
import unittest
from pathlib import Path

from use import BlobStore, USE


class TestContentAddressedBlobStore(unittest.TestCase):
    def test_put_get_and_deduplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            store = BlobStore(Path(directory) / "blobs")
            payload = (b"multi-modal-source\x00" * 4096)
            first = store.put(payload, "application/octet-stream")
            second = store.put(payload, "application/octet-stream")
            self.assertEqual(first.sha256, second.sha256)
            self.assertEqual(first.uri, f"urn:sha256:{first.sha256}")
            self.assertEqual(first.size, len(payload))
            self.assertEqual(store.get(first), payload)
            self.assertEqual(store.blob_path(first.sha256), store.blob_path(second.sha256))

    def test_streaming_put_hashes_without_changing_content(self):
        with tempfile.TemporaryDirectory() as directory:
            store = BlobStore(directory)
            payload = bytes(range(256)) * 8192
            ref = store.put_stream(BytesIO(payload), "application/octet-stream", chunk_size=997)
            self.assertEqual(ref.size, len(payload))
            self.assertEqual(store.get(ref), payload)
            self.assertTrue(store.verify(ref)["valid"])

    def test_range_reads_are_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            store = BlobStore(directory)
            payload = b"0123456789"
            ref = store.put(payload, "text/plain")
            self.assertEqual(store.read_range(ref, 2, 4), b"2345")
            self.assertEqual(store.read_range(ref, 10, 0), b"")
            with self.assertRaises(ValueError):
                store.read_range(ref, 9, 2)
            with self.assertRaises(ValueError):
                store.read_range(ref, -1, 1)

    def test_corrupted_blob_fails_integrity_check(self):
        with tempfile.TemporaryDirectory() as directory:
            store = BlobStore(directory)
            ref = store.put(b"immutable payload", "application/octet-stream")
            store.blob_path(ref.sha256).write_bytes(b"tampered payload")
            with self.assertRaisesRegex(ValueError, "integrity failure"):
                store.get(ref)

    def test_reference_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = BlobStore(directory)
            bad = {
                "uri": "urn:sha256:../outside",
                "sha256": "../outside",
                "size": 1,
                "media_type": "application/octet-stream",
            }
            with self.assertRaises(ValueError):
                store.get(bad)

    def test_blob_reference_enters_durable_use_evidence_without_inline_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = BlobStore(root / "blobs")
            raw = b"audio-frame-data" * 65536
            ref = store.put(raw, "audio/example")
            runtime = USE(ledger_path=root / "use-events.jsonl")
            evidence = runtime.ingest_blob(ref, source_ref="capture://frame/42")
            self.assertEqual(evidence.content_hash, ref.sha256)
            self.assertEqual(evidence.media_type, "audio/example")
            self.assertEqual(evidence.payload["uri"], ref.uri)
            self.assertLess(len(str(evidence.payload)), 512)
            reopened = USE(ledger_path=root / "use-events.jsonl")
            stored = reopened.evidence[evidence.evidence_id]
            self.assertEqual(stored.content_hash, ref.sha256)
            self.assertEqual(store.get(stored.payload), raw)


if __name__ == "__main__":
    unittest.main()
