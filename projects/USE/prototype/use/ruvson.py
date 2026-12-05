"""Read-only adapters for RUVSON's meaning catalogue and lyric registry.

The meaning catalogue links units to song numbers, not lyric spans. The LRC
registry supplies exact file paths and per-file SHA-256 digests. This module
joins those records without inventing line-level semantic alignments.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any


class RuvsonCorpusError(ValueError):
    """The supplied RUVSON catalogue, registry or text asset is invalid."""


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
class TrackRecord:
    song_number: int
    title: str
    lrc_path: str
    lrc_sha256: str
    source_text_path: str | None
    source_text_sha256: str | None
    sections: int | None
    sync: str | None
    registry_ref: str
    registry_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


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
    track: TrackRecord | None = None
    coverage_level: str = "song"
    line_level_status: str = "UNKNOWN"

    def to_dict(self) -> dict[str, Any]:
        return {
            "song_number": self.song_number,
            "unit_ids": [unit.unit_id for unit in self.units],
            "meaning_units": [unit.to_dict() for unit in self.units],
            "catalogue_ref": self.catalogue_ref,
            "catalogue_sha256": self.catalogue_sha256,
            "track": self.track.to_dict() if self.track else None,
            "coverage_level": self.coverage_level,
            "line_level_status": self.line_level_status,
        }


class RuvsonCorpusAdapter:
    """Parse and query RUVSON catalogue/registry bytes without modifying canon."""

    def __init__(
        self,
        raw_catalogue: bytes,
        *,
        catalogue_ref: str,
        expected_sha256: str | None = None,
        raw_registry: bytes | None = None,
        registry_ref: str = "https://github.com/rtynbirf/ruvson-lyrics/blob/main/data/lyrics/registry.json",
        expected_registry_sha256: str | None = None,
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
        self.axes: dict[str, dict] = {}
        for axis in axes:
            if not isinstance(axis, dict) or not isinstance(axis.get("code"), str):
                raise RuvsonCorpusError("axis entries require a string code")
            if axis["code"] in self.axes:
                raise RuvsonCorpusError(f"duplicate axis code: {axis['code']}")
            self.axes[axis["code"]] = axis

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
                    unit_id, essence, meaning = item.get("id"), item.get("essence"), item.get("meaning")
                    songs, unit_axes = item.get("songs"), item.get("axes", [])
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

        self.registry_ref = registry_ref if raw_registry is not None else None
        self.registry_sha256 = sha256_bytes(raw_registry) if raw_registry is not None else None
        self.tracks: dict[int, TrackRecord] = {}
        if raw_registry is not None:
            if not isinstance(raw_registry, bytes):
                raise TypeError("raw_registry must be bytes")
            if expected_registry_sha256 and self.registry_sha256 != expected_registry_sha256:
                raise RuvsonCorpusError("RUVSON lyric registry SHA-256 mismatch")
            try:
                registry = json.loads(raw_registry.decode("utf-8", errors="strict"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RuvsonCorpusError("lyric registry must be valid UTF-8 JSON") from exc
            if not isinstance(registry, dict) or registry.get("schema") != "lrc-registry/1":
                raise RuvsonCorpusError("unsupported RUVSON lyric registry schema")
            records = registry.get("tracks")
            if not isinstance(records, list):
                raise RuvsonCorpusError("lyric registry tracks must be an array")
            for record in records:
                if not isinstance(record, dict):
                    raise RuvsonCorpusError("lyric registry track must be an object")
                number, title, lrc_path, lrc_hash = (
                    record.get("num"), record.get("title"), record.get("lrc"), record.get("sha256_lrc")
                )
                if type(number) is not int or number <= 0 or not isinstance(title, str) or not title.strip():
                    raise RuvsonCorpusError("track number/title are invalid")
                if number in self.tracks:
                    raise RuvsonCorpusError(f"duplicate lyric registry track: {number}")
                if not isinstance(lrc_path, str) or not lrc_path.strip():
                    raise RuvsonCorpusError(f"track {number} has no LRC path")
                if not isinstance(lrc_hash, str) or len(lrc_hash) != 64 or any(
                    ch not in "0123456789abcdef" for ch in lrc_hash
                ):
                    raise RuvsonCorpusError(f"track {number} has invalid LRC SHA-256")
                source_path, source_hash = record.get("source_txt"), record.get("sha256_txt")
                if source_path is not None and not isinstance(source_path, str):
                    raise RuvsonCorpusError(f"track {number} source_txt path is invalid")
                if source_hash is not None and (
                    not isinstance(source_hash, str) or len(source_hash) != 64
                    or any(ch not in "0123456789abcdef" for ch in source_hash)
                ):
                    raise RuvsonCorpusError(f"track {number} source text SHA-256 is invalid")
                self.tracks[number] = TrackRecord(
                    song_number=number,
                    title=title,
                    lrc_path=lrc_path,
                    lrc_sha256=lrc_hash,
                    source_text_path=source_path,
                    source_text_sha256=source_hash,
                    sections=record.get("sections"),
                    sync=record.get("sync"),
                    registry_ref=registry_ref,
                    registry_sha256=self.registry_sha256,
                )
            counts = registry.get("counts", {})
            if isinstance(counts, dict) and counts.get("tracks") != len(self.tracks):
                raise RuvsonCorpusError("lyric registry track count does not match records")

    @classmethod
    def from_file_bytes(
        cls,
        raw_catalogue: bytes,
        *,
        repository_path: str = "data/RUVSON_vse_smysly.json",
        repository: str = "rtynbirf/ruvson-lyrics",
        expected_sha256: str | None = None,
        raw_registry: bytes | None = None,
        registry_path: str = "data/lyrics/registry.json",
        expected_registry_sha256: str | None = None,
    ) -> "RuvsonCorpusAdapter":
        return cls(
            raw_catalogue,
            catalogue_ref=f"https://github.com/{repository}/blob/main/{repository_path}",
            expected_sha256=expected_sha256,
            raw_registry=raw_registry,
            registry_ref=f"https://github.com/{repository}/blob/main/{registry_path}",
            expected_registry_sha256=expected_registry_sha256,
        )

    @property
    def unit_count(self) -> int:
        return len(self.units)

    @property
    def referenced_song_numbers(self) -> tuple[int, ...]:
        return tuple(sorted(self._by_song))

    @property
    def registered_song_numbers(self) -> tuple[int, ...]:
        return tuple(sorted(self.tracks))

    def get_unit(self, unit_id: str) -> MeaningUnit:
        try:
            return self.units[unit_id]
        except KeyError as exc:
            raise KeyError(f"unknown RUVSON meaning unit: {unit_id}") from exc

    def units_for_song(self, song_number: int) -> tuple[MeaningUnit, ...]:
        if not isinstance(song_number, int) or isinstance(song_number, bool) or song_number <= 0:
            raise ValueError("song_number must be a positive integer")
        return tuple(self._by_song.get(song_number, ()))

    def track_for_song(self, song_number: int) -> TrackRecord | None:
        if not isinstance(song_number, int) or isinstance(song_number, bool) or song_number <= 0:
            raise ValueError("song_number must be a positive integer")
        return self.tracks.get(song_number)

    def reference_for_song(self, song_number: int) -> SongMeaningReference:
        return SongMeaningReference(
            song_number=song_number,
            units=self.units_for_song(song_number),
            catalogue_ref=self.catalogue_ref,
            catalogue_sha256=self.catalogue_sha256,
            track=self.track_for_song(song_number),
        )

    def attach_text(
        self,
        *,
        song_number: int,
        path: str,
        source_bytes: bytes,
        encoding: str = "utf-8",
    ) -> TextAsset:
        """Attach exact registered lyric/source bytes; never infer a line alignment."""
        if not isinstance(song_number, int) or isinstance(song_number, bool) or song_number <= 0:
            raise ValueError("song_number must be a positive integer")
        if not isinstance(path, str) or not path.strip():
            raise ValueError("path is required")
        if not isinstance(source_bytes, bytes):
            raise TypeError("source_bytes must be bytes")
        expected_hash = None
        track = self.tracks.get(song_number)
        if self.registry_ref is not None:
            if track is None:
                raise RuvsonCorpusError(f"song {song_number} has no registered lyric text")
            if path == track.lrc_path:
                expected_hash = track.lrc_sha256
            elif path == track.source_text_path and track.source_text_sha256:
                expected_hash = track.source_text_sha256
            else:
                raise RuvsonCorpusError(
                    f"path {path!r} is not registered for RUVSON song {song_number}"
                )
            if sha256_bytes(source_bytes) != expected_hash:
                raise RuvsonCorpusError(
                    f"RUVSON text bytes do not match registry SHA-256 for song {song_number}"
                )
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
        referenced = set(self.referenced_song_numbers)
        registered = set(self.registered_song_numbers)
        return {
            "schema": "ruvson-coverage/2",
            "catalogue_ref": self.catalogue_ref,
            "catalogue_sha256": self.catalogue_sha256,
            "catalogue_version": self.version,
            "declared_track_count": self.declared_track_count,
            "meaning_unit_count": self.unit_count,
            "song_numbers_with_meaning_references": sorted(referenced),
            "lyric_registry_ref": self.registry_ref,
            "lyric_registry_sha256": self.registry_sha256,
            "registered_lrc_track_count": len(registered),
            "meaning_references_without_registered_lrc": sorted(referenced - registered),
            "registered_lrc_without_meaning_reference": sorted(registered - referenced),
            "coverage_granularity": "song",
            "line_level_alignment": "UNKNOWN",
            "limitations": [
                "The meaning catalogue contains meaning formulations and song-number references, not lyric lines.",
                "The LRC registry verifies file identity and path, not semantic alignment to a meaning unit.",
                "A song-level reference does not prove that a meaning unit aligns to any particular line or span.",
            ],
        }
