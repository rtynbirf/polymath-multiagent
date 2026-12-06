from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
import unittest
from pathlib import Path


TRACK64_ID = "rWpYxmFjm9g"
TRACK64_SOURCE_NAME = "64_Когда_теряем_feat_OutShadow_ЧИСТОВИК.txt"
TRACK64_MANIFEST_NAME = "RUVSON_ТЕКСТЫ_71_ПЛОМБЫ.json"
TRACK64_SHA256 = "f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591"
SINGULYAR_PAGE32 = "СИНГУЛЯР_32_СЦЕНА.html"
S32_ASSIGNMENT = re.compile(r"window\.S32_КОРПУС\s*=\s*(\{[\s\S]*?\});")


def _normalise_line(value: str) -> str:
    value = unicodedata.normalize("NFC", value).replace("\ufeff", "")
    return " ".join(value.split()).casefold()


def _canonical_lyric_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("\ufeff")
        if not line:
            continue
        if line.startswith("№64") or line.startswith(("http://", "https://")):
            continue
        if re.match(r"^(Куплет|Припев|Бридж|Аутро|Интро)\b", line, re.IGNORECASE):
            continue
        lines.append(_normalise_line(line))
    return lines


class Track64SourceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        ruvson_root = os.environ.get("USE_RUVSON_PATH")
        singulyar_root = os.environ.get("USE_SINGULYAR_PATH")
        if not ruvson_root or not singulyar_root:
            raise unittest.SkipTest(
                "USE_RUVSON_PATH and USE_SINGULYAR_PATH peer checkouts are required"
            )

        cls.ruvson_root = Path(ruvson_root)
        cls.singulyar_root = Path(singulyar_root)
        cls.manifest_path = cls.ruvson_root / "download" / TRACK64_MANIFEST_NAME
        cls.source_path = cls.ruvson_root / "download" / TRACK64_SOURCE_NAME
        cls.page32_path = cls.singulyar_root / SINGULYAR_PAGE32

        cls.manifest = json.loads(cls.manifest_path.read_text(encoding="utf-8"))
        cls.source_bytes = cls.source_path.read_bytes()
        cls.source_text = cls.source_bytes.decode("utf-8")
        page32_html = cls.page32_path.read_text(encoding="utf-8")
        match = S32_ASSIGNMENT.search(page32_html)
        if not match:
            raise AssertionError(f"S32 corpus assignment not found in {cls.page32_path}")
        cls.page32_corpus = json.loads(match.group(1))

        cls.manifest_entry = next(
            (item for item in cls.manifest.get("songs", []) if item.get("n") == 64),
            None,
        )
        cls.page32_song = next(
            (
                item
                for item in cls.page32_corpus.get("songs", [])
                if item.get("id") == TRACK64_ID
            ),
            None,
        )

    def test_manifest_points_to_canonical_track64_source_and_hash(self) -> None:
        self.assertIsNotNone(self.manifest_entry, "RUVSON manifest must contain track 64")
        assert self.manifest_entry is not None
        self.assertEqual(self.manifest_entry.get("youtube"), TRACK64_ID)
        self.assertEqual(
            self.manifest_entry.get("title"), "Когда теряем (feat OutShadow)"
        )
        self.assertEqual(
            self.manifest_entry.get("sha256_source"), TRACK64_SHA256
        )
        self.assertTrue(
            str(self.manifest_entry.get("source", "")).endswith(TRACK64_SOURCE_NAME)
        )
        self.assertEqual(
            hashlib.sha256(self.source_bytes).hexdigest(), TRACK64_SHA256
        )

    def test_singulyar_page32_track64_matches_canonical_lyrics_in_order(self) -> None:
        self.assertIsNotNone(
            self.page32_song,
            "Singulyar page32 must contain the RUVSON track64 songId",
        )
        assert self.page32_song is not None

        page_lines = []
        for row in self.page32_song.get("lines", []):
            self.assertIsInstance(row, list)
            self.assertGreaterEqual(len(row), 2)
            page_lines.append(_normalise_line(str(row[1])))

        source_lines = _canonical_lyric_lines(self.source_text)
        self.assertEqual(
            len(source_lines),
            48,
            "Track64 canonical source line count changed; review mapping before updating fixture",
        )
        self.assertEqual(
            len(page_lines),
            48,
            "Singulyar page32 track64 line count changed",
        )
        self.assertEqual(
            page_lines,
            source_lines,
            "Singulyar page32 track64 snapshot diverges from canonical RUVSON source",
        )


if __name__ == "__main__":
    unittest.main()
