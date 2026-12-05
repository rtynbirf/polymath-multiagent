"""Read-only adapter for the curated RUVSON meaning catalogue.

The catalogue contains song-level meaning references, not line-level annotations.
This adapter deliberately preserves that boundary: a song association never
becomes a claim about a particular lyric span without a separately verified
anchor.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any


class RuvsonCorpusError(ValueError):
    """The supplied RUVSON catalogue or text asset is invalid."""


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class MeaningUnit:
    unit_id: str
    class_code: str
    class_name: str
    group_name: str
    essence: str
    meaning: str
    songs: tuple[int, ...]
    axes: tuple[str, ...]
    catalogue_ref: str
    catalogue_sha256: str

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["songs"] = list(self.songs)
        value["axes"] = list(self.axes)
        return value


@dataclass(frozen=True)
class TextAsset:
    song_number: int
    path: str
    encoding: str
    text: str
    source_sha256: str
    utf8_sha256: str
    media_type: str = "text/plain"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SongMeaningReference:
    song_number: int
    units: tuple[MeaningUnit, ...]
    catalogue_ref: str
    catalogue_sha256: str
    coverage_level: str = "song"
    line_level_status: str = "UNKNOWN"

    def to_dict(self) -> dict[str, Any]:
        return {
            "song_number": self.song_number,
            "unit_ids": [unit.unit_id for unit in self.units],
            "catalogue_ref": self.catalogue_ref,
            "catalogue_sha256": self.catalogue_sha256,
            "coverage_level": self.coverage_level,
            "line_level_status": self.line_level_status,
        }


class RuvsonCorpusAdapter:
    """Parse and query RUVSON's existing catalogue without modifying its canon."""

    def __init__(
        self,
        raw_catalogue: bytes,
        *,
        catalogue_ref: str,
        expected_sha256: str | None = None,
    ) -> None:
        if not isinstance(raw_catalogue, bytes):
            raise TypeError("raw_catalogue must be bytes")
        if not isinstance(catalogue_ref, str) or not catalogue_ref.strip():
            raise ValueError("catalogue_ref is required")
        self.catalogue_sha256 = sha256_bytes(raw_catalogue)
        if expected_sha256 and self.catalogue_sha256 != expected_sha256:
            raise RuvsonCorpusError("RUVSON catalogue SHA-256 mismatch")
        try:
            document = json.loads(raw_catalogue.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuvsonCorpusError("catalogue must be valid UTF-8 JSON") from exc
        if not isinstance(document, dict):
            raise RuvsonCorpusError("catalogue root must be an object")

        meta = document.get("meta")
        if not isinstance(meta, dict):
            raise RuvsonCorpusError("catalogue meta object is missing")
        self.catalogue_ref = catalogue_ref
        self.version = str(meta.get("version", "UNKNOWN"))
        corpus = meta.get("corpus", {})
        self.declared_track_count = corpus.get("tracks") if isinstance(corpus, dict) else None

        axes = document.get("axes", [])
        if not isinstance(axes, list):
            raise RuvsonCorpusError("axes must be an array")
        self.axes = {
            item["code"]: item
            for item in axes
            if isinstance(item, dict) and isinstance(item.get("code"), str)
        }

        classes = document.get("classes")
        if not isinstance(classes, list):
            raise RuvsonCorpusError("classes must be an array")
        units: dict[str, MeaningUnit] = {}
        for class_item in classes:
            if not isinstance(class_item, dict):
                raise RuvsonCorpusError("class entry must be an object")
            class_code = class_item.get("code")
            class_name = class_item.get("name", "")
            groups = class_item.get("groups", [])
            if not isinstance(class_code, str) or not isinstance(groups, list):
                raise RuvsonCorpusError("class code/groups have invalid shape")
            for group in groups:
                if not isinstance(group, dict) or not isinstance(group.get("units"), list):
                    raise RuvsonCorpusError(f"invalid group in class {class_code}")
                group_name = str(group.get("name", ""))
                for item in group["units"]:
                    if not isinstance(item, dict):
                        raise RuvsonCorpusError("meaning unit must be an object")
                    unit_id = item.get("id")
                    essence = item.get("essence")
                    meaning = item.get("meaning")
                    songs = item.get("songs")
                    unit_axes = item.get("axes", [])
                    if not all(isinstance(v, str) and v.strip() for v in (unit_id, essence, meaning)):
                        raise RuvsonCorpusError("unit id, essence and meaning are required")
                    if unit_id in units:
                        raise RuvsonCorpusError(f"duplicate meaning unit id: {unit_id}")
                    if not isinstance(songs, list) or not all(
                        isinstance(n, int) and not isinstance(n, bool) and n > 0 for n in songs
                    ):
                        raise RuvsonCorpusError(f"invalid songs list for {unit_id}")
                    if len(set(songs)) != len(songs):
                        raise RuvsonCorpusError(f"duplicate song number in {unit_id}")
                    if not isinstance(unit_axes, list) or not all(
                        isinstance(code, str) and code in self.axes for code in unit_axes
                    ):
                        raise RuvsonCorpusError(f"unknown axis in {unit_id}")
                    units[unit_id] = MeaningUnit(
                        unit_id=unit_id,
                        class_code=class_code,
                        class_name=str(class_name),
                        group_name=group_name,
                        essence=essence,
                        meaning=meaning,
                        songs=tuple(songs),
                        axes=tuple(unit_axes),
                        catalogue_ref=catalogue_ref,
                        catalogue_sha256=self.catalogue_sha256,
                    )
        self.units = units
        self._by_song: dict[int, list[MeaningUnit]] = {}
        for unit in units.values():
            for song_number in unit.songs:
                self._by_song.setdefault(song_number, []).append(unit)

    @classmethod
    def from_file_bytes(
        cls,
        raw_catalogue: bytes,
        *,
        repository_path: str = "data/RUVSON_vse_smysly.json",
        repository: str = "rtynbirf/ruvson-lyrics",
        expected_sha256: str | None = None,
    ) -> "RuvsonCorpusAdapter":
        return cls(
            raw_catalogue,
            catalogue_ref=f"https://github.com/{repository}/blob/main/{repository_path}",
            expected_sha256=expected_sha256,
        )

    @property
    def unit_count(self) -> int:
        return len(self.units)

    @property
    def referenced_song_numbers(self) -> tuple[int, ...]:
        return tuple(sorted(self._by_song))

    def get_unit(self, unit_id: str) -> MeaningUnit:
        try:
            return self.units[unit_id]
        except KeyError as exc:
            raise KeyError(f"unknown RUVSON meaning unit: {unit_id}") from exc

    def units_for_song(self, song_number: int) -> tuple[MeaningUnit, ...]:
        if not isinstance(song_number, int) or isinstance(song_number, bool) or song_number <= 0:
            raise ValueError("song_number must be a positive integer")
        return tuple(self._by_song.get(song_number, ()))

    def reference_for_song(self, song_number: int) -> SongMeaningReference:
        return SongMeaningReference(
            song_number=song_number,
            units=self.units_for_song(song_number),
            catalogue_ref=self.catalogue_ref,
            catalogue_sha256=self.catalogue_sha256,
        )

    def attach_text(
        self,
        *,
        song_number: int,
        path: str,
        source_bytes: bytes,
        encoding: str = "utf-8",
    ) -> TextAsset:
        """Attach an exact lyric file; no inferred line-to-meaning alignment."""
        if song_number <= 0:
            raise ValueError("song_number must be positive")
        if not isinstance(path, str) or not path.strip():
            raise ValueError("path is required")
        if not isinstance(source_bytes, bytes):
            raise TypeError("source_bytes must be bytes")
        try:
            text = source_bytes.decode(encoding, errors="strict")
        except (LookupError, UnicodeDecodeError) as exc:
            raise RuvsonCorpusError(f"lyric bytes cannot be decoded strictly as {encoding!r}") from exc
        return TextAsset(
            song_number=song_number,
            path=path,
            encoding=encoding,
            text=text,
            source_sha256=sha256_bytes(source_bytes),
            utf8_sha256=sha256_bytes(text.encode("utf-8")),
        )

    def coverage_manifest(self) -> dict[str, Any]:
        return {
            "schema": "ruvson-coverage/1",
            "catalogue_ref": self.catalogue_ref,
            "catalogue_sha256": self.catalogue_sha256,
            "catalogue_version": self.version,
            "declared_track_count": self.declared_track_count,
            "meaning_unit_count": self.unit_count,
            "song_numbers_with_meaning_references": list(self.referenced_song_numbers),
            "coverage_granularity": "song",
            "line_level_alignment": "UNKNOWN",
            "limitations": [
                "The catalogue contains meaning formulations and song-number references, not lyric lines.",
                "A song-level reference does not prove that a meaning unit aligns to any particular line or span.",
                "Text assets must be supplied with their exact repository path and original bytes.",
            ],
        }
