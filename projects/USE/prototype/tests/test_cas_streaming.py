import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from use import USE
from use.blobstore import ContentAddressedStore, _fanout_path


class TestExistingCASStreaming(unittest.TestCase):
    def test_streaming_put_dedup_and_verify(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ContentAddressedStore(directory)
            payload = bytes(range(256)) * 8192
            digest = store.put_stream(
                BytesIO(payload), media_type="video/example", chunk_size=997
            )
            self.assertTrue(digest.startswith("sha256:"))
            self.assertEqual(store.get(digest), payload)
            self.assertTrue(store.verify(digest))
            duplicate = store.put(payload, media_type="video/example")
            self.assertEqual(duplicate, digest)
            self.assertEqual(store.stats()["blobs"], 1)

    def test_verified_byte_ranges_and_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ContentAddressedStore(directory)
            digest = store.put(b"0123456789")
            self.assertEqual(store.get_range(digest, 2, 4), b"2345")
            self.assertEqual(store.get_range(digest, 10, 0), b"")
            with self.assertRaises(ValueError):
                store.get_range(digest, 9, 2)
            with self.assertRaises(ValueError):
                store.get_range(digest, -1, 1)

    def test_bad_digest_cannot_escape_cas_root(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ContentAddressedStore(directory)
            with self.assertRaises(ValueError):
                store.get("sha256:../outside")
            with self.assertRaises(ValueError):
                _fanout_path(Path(directory), "sha256:" + "G" * 64)

    def test_corruption_detected_by_range_and_verify(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ContentAddressedStore(directory)
            digest = store.put(b"immutable payload")
            path = _fanout_path(store.root, digest)
            path.write_bytes(b"corrupted payload")
            self.assertFalse(store.verify(digest))
            with self.assertRaisesRegex(ValueError, "integrity failure"):
                store.get_range(digest, 0, 3)

    def test_cas_reference_is_ingested_as_evidence_without_inline_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ContentAddressedStore(root / "cas")
            raw = b"large binary media payload" * 32768
            digest = store.put_stream(BytesIO(raw), media_type="audio/example")
            ref = store.describe(digest)
            runtime = USE(ledger_path=root / "events.jsonl")
            evidence = runtime.ingest_blob(ref, source_ref="capture://audio/segment/8")
            self.assertEqual(evidence.content_hash, digest.split(":", 1)[1])
            self.assertEqual(evidence.payload["uri"], ref["uri"])
            self.assertLess(len(str(evidence.payload)), 512)
            reopened = USE(ledger_path=root / "events.jsonl")
            stored = reopened.evidence[evidence.evidence_id]
            self.assertEqual(stored.content_hash, evidence.content_hash)
            self.assertEqual(store.get_range(digest, 0, 16), raw[:16])


if __name__ == "__main__":
    unittest.main()
