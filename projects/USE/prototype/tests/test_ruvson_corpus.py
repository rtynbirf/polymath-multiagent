from __future__ import annotations

import hashlib
import json
import os
import unittest
from pathlib import Path

from use.ruvson import RuvsonCorpusAdapter, RuvsonCorpusError


def catalogue_fixture() -> bytes:
    value = {
        "meta": {"version": "fixture-1", "corpus": {"tracks": 2}},
        "axes": [{"code": "time", "name": "Time", "essence": "Temporal axis"}],
        "classes": [{
            "code": "I", "name": "Time", "groups": [{
                "name": "Irreversibility", "units": [{
                    "id": "I-01",
                    "essence": "Time cannot be borrowed",
                    "meaning": "Time cannot be borrowed or returned.",
                    "songs": [1, 2],
                    "axes": ["time"],
                }]
            }]
        }],
    }
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


class RuvsonCorpusAdapterTests(unittest.TestCase):
    def setUp(self):
        self.raw = catalogue_fixture()
        self.adapter = RuvsonCorpusAdapter(
            self.raw,
            catalogue_ref="urn:test:ruvson-catalogue",
        )

    def test_catalogue_hash_and_song_level_reference_are_stable(self):
        ref = self.adapter.reference_for_song(1)
        self.assertEqual(self.adapter.catalogue_sha256, hashlib.sha256(self.raw).hexdigest())
        self.assertEqual([unit.unit_id for unit in ref.units], ["I-01"])
        self.assertEqual(ref.coverage_level, "song")
        self.assertEqual(ref.line_level_status, "UNKNOWN")

    def test_one_unit_can_reference_multiple_songs_without_duplication(self):
        self.assertEqual(self.adapter.unit_count, 1)
        self.assertEqual(self.adapter.units_for_song(1), self.adapter.units_for_song(2))

    def test_text_asset_preserves_original_and_utf8_hashes(self):
        raw = "Строка текста".encode("windows-1251")
        asset = self.adapter.attach_text(
            song_number=1,
            path="data/lyrics/track-01.lrc",
            source_bytes=raw,
            encoding="windows-1251",
        )
        self.assertEqual(asset.source_sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(asset.utf8_sha256, hashlib.sha256(asset.text.encode("utf-8")).hexdigest())
        self.assertEqual(asset.text, "Строка текста")

    def test_bad_encoding_and_catalogue_hash_fail_closed(self):
        with self.assertRaises(RuvsonCorpusError):
            self.adapter.attach_text(
                song_number=1, path="track.lrc", source_bytes=b"\xff", encoding="utf-8"
            )
        with self.assertRaises(RuvsonCorpusError):
            RuvsonCorpusAdapter(self.raw, catalogue_ref="urn:test", expected_sha256="0" * 64)

    def test_manifest_never_claims_line_level_coverage(self):
        manifest = self.adapter.coverage_manifest()
        self.assertEqual(manifest["coverage_granularity"], "song")
        self.assertEqual(manifest["line_level_alignment"], "UNKNOWN")

    def test_registry_enforces_exact_path_and_file_hash(self):
        lyric = "Текст песни".encode("utf-8")
        registry = {
            "schema": "lrc-registry/1",
            "counts": {"tracks": 1},
            "tracks": [{
                "num": 1, "title": "Track 1", "lrc": "data/lyrics/01_track.lrc",
                "sha256_lrc": hashlib.sha256(lyric).hexdigest(),
                "source_txt": None, "sha256_txt": None, "sections": 1, "sync": "unsynced",
            }],
        }
        adapter = RuvsonCorpusAdapter(
            self.raw,
            catalogue_ref="urn:test:catalogue",
            raw_registry=json.dumps(registry).encode("utf-8"),
        )
        asset = adapter.attach_text(
            song_number=1, path="data/lyrics/01_track.lrc", source_bytes=lyric
        )
        self.assertEqual(asset.source_sha256, hashlib.sha256(lyric).hexdigest())
        with self.assertRaises(RuvsonCorpusError):
            adapter.attach_text(song_number=1, path="wrong.lrc", source_bytes=lyric)
        with self.assertRaises(RuvsonCorpusError):
            adapter.attach_text(
                song_number=1, path="data/lyrics/01_track.lrc", source_bytes=b"tampered"
            )

    def test_duplicate_unit_ids_are_rejected(self):
        value = json.loads(self.raw)
        duplicate = dict(value["classes"][0]["groups"][0]["units"][0])
        value["classes"][0]["groups"][0]["units"].append(duplicate)
        with self.assertRaises(RuvsonCorpusError):
            RuvsonCorpusAdapter(
                json.dumps(value).encode(), catalogue_ref="urn:test"
            )


class TestRealRuvsonCatalogue(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("USE_RUVSON_CATALOGUE_PATH"), "RUVSON peer checkout not configured")
    def test_real_catalogue_registry_and_all_lrc_hashes(self):
        path = Path(os.environ["USE_RUVSON_CATALOGUE_PATH"])
        raw = path.read_bytes()
        registry_path = path.parent / "lyrics" / "registry.json"
        registry_raw = registry_path.read_bytes()
        adapter = RuvsonCorpusAdapter(
            raw,
            catalogue_ref="https://github.com/rtynbirf/ruvson-lyrics/blob/main/data/RUVSON_vse_smysly.json",
            expected_sha256="6165cdd7f20060b6bd9160b5ef45b855f7f32b6ba791a8ba33924edf7490b3ee",
            raw_registry=registry_raw,
            expected_registry_sha256="4a74da5a274eb35f5d2eb2acd685fcbf7496b471d6553f0b3dc008357ae47640",
        )
        self.assertEqual(adapter.unit_count, 70)
        self.assertEqual(len(adapter.referenced_song_numbers), 70)
        self.assertEqual(len(adapter.registered_song_numbers), 68)
        manifest = adapter.coverage_manifest()
        self.assertEqual(manifest["line_level_alignment"], "UNKNOWN")
        self.assertEqual(manifest["meaning_references_without_registered_lrc"], [69, 70])
        repository_root = path.parent.parent
        for track in adapter.tracks.values():
            lyric_path = repository_root / track.lrc_path
            adapter.attach_text(
                song_number=track.song_number,
                path=track.lrc_path,
                source_bytes=lyric_path.read_bytes(),
            )


if __name__ == "__main__":
    unittest.main()
