"""Read-only adapter for the existing RUVSON semantic corpus.

The catalog, canonical LRC registry, ASR transcripts and OPE-1 candidates remain
owned by RUVSON. This adapter reports their actual granularity and provenance;
it never upgrades a song reference into a line annotation or UNKNOWN relation.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class RuvsonCorpusError(ValueError):
    """The corpus snapshot is malformed or internally inconsistent."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class RuvsonCorpusAdapter:
    def __init__(self, corpus_root: str | Path):
        self.root = Path(corpus_root).resolve()
        if not self.root.is_dir():
            raise RuvsonCorpusError("RUVSON corpus root is not a directory")
        self.catalog_path = self.root / "data" / "RUVSON_vse_smysly.json"
        self.registry_path = self.root / "data" / "lyrics" / "registry.json"
        self.summary_path = self.root / "data" / "ope1_bridge_v011" / "bridge_summary.json"
        self.source_commit = "d848e304890b01998585da0a293c9041bb4d0ea7"
        self.catalog = self._load_json(self.catalog_path)
        self.registry = self._load_json(self.registry_path)
        self.bridge_summary = self._load_json(self.summary_path)
        self.catalog_sha256 = _sha256(self.catalog_path.read_bytes())
        self.registry_sha256 = _sha256(self.registry_path.read_bytes())
        self.summary_sha256 = _sha256(self.summary_path.read_bytes())
        self._units: dict[str, dict[str, Any]] = {}
        for class_record in self.catalog.get("classes", []):
            for group in class_record.get("groups", []):
                for unit in group.get("units", []):
                    unit_id = unit.get("id")
                    if not isinstance(unit_id, str) or not unit_id:
                        raise RuvsonCorpusError("semantic unit has no stable id")
                    if unit_id in self._units:
                        raise RuvsonCorpusError(f"duplicate semantic unit id: {unit_id}")
                    self._units[unit_id] = {
                        **unit,
                        "class_code": class_record.get("code"),
                        "class_name": class_record.get("name"),
                        "group_name": group.get("name"),
                    }
        self._tracks = {
            int(item["num"]): item
            for item in self.registry.get("tracks", [])
            if isinstance(item.get("num"), int)
        }

    @staticmethod
    def _load_json(path: Path) -> dict[str, Any]:
        if not path.is_file():
            raise RuvsonCorpusError(f"required RUVSON file is missing: {path.name}")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuvsonCorpusError(f"invalid JSON in {path.name}") from exc
        if not isinstance(value, dict):
            raise RuvsonCorpusError(f"{path.name} must contain a JSON object")
        return value

    def _inside_root(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        if not candidate.is_relative_to(self.root):
            raise RuvsonCorpusError("corpus path escapes the selected RUVSON snapshot")
        return candidate

    def _file_record(self, relative_path: str | None, expected_sha256: str | None) -> dict[str, Any]:
        if not relative_path:
            return {"path": None, "status": "NOT_DECLARED", "sha256": None}
        path = self._inside_root(relative_path)
        if not path.is_file():
            return {"path": relative_path, "status": "NOT_FOUND_WITHIN_SNAPSHOT", "sha256": None}
        actual = _sha256(path.read_bytes())
        if expected_sha256 and actual != expected_sha256:
            status = "HASH_MISMATCH"
        else:
            status = "PRESENT_HASH_VERIFIED" if expected_sha256 else "PRESENT_HASH_UNPINNED"
        return {"path": relative_path, "status": status, "sha256": actual}

    def resolve_song(self, song_number: int) -> dict[str, Any]:
        if not isinstance(song_number, int) or song_number < 1:
            raise ValueError("song_number must be a positive integer")
        track = self._tracks.get(song_number)
        if track is not None:
            lrc = self._file_record(track.get("lrc"), track.get("sha256_lrc"))
            source_text = self._file_record(track.get("source_txt"), track.get("sha256_txt"))
            status = "CANONICAL_REGISTRY_TRACK" if lrc["status"] == "PRESENT_HASH_VERIFIED" else "CANONICAL_REGISTRY_TRACK_WITH_SOURCE_GAP"
            return {
                "song_number": song_number,
                "title": track.get("title"),
                "status": status,
                "granularity": "track_level",
                "registry_sha256": self.registry_sha256,
                "lrc": lrc,
                "source_text": source_text,
                "sync_status": track.get("sync"),
            }

        prefix = f"{song_number:02d}_"
        asr_candidates = sorted((self.root / "download").glob(prefix + "*ТРАНСКРИПЦИЯ.txt"))
        if asr_candidates:
            asr_path = asr_candidates[0]
            asr_bytes = asr_path.read_bytes()
            asr_text = asr_bytes.decode("utf-8", errors="replace")
            title = None
            first_line = asr_text.splitlines()[0] if asr_text.splitlines() else ""
            if "—" in first_line:
                title = first_line.split("—", 1)[1].split("—", 1)[0].strip()
            lrc_relative = f"karaoke/lrc/n{song_number}.lrc"
            lrc_path = self._inside_root(lrc_relative)
            lrc_status = "NOT_FOUND_WITHIN_SNAPSHOT"
            lrc_sha = None
            if lrc_path.is_file():
                lrc_content = lrc_path.read_text(encoding="utf-8", errors="replace")
                lrc_sha = _sha256(lrc_path.read_bytes())
                lrc_status = "ASR_LABELLED_NOT_CLEAN" if "ASR-транскрипция (НЕ ЧИСТОВИК)" in lrc_content else "PRESENT_UNPINNED"
            return {
                "song_number": song_number,
                "title": title,
                "status": "ASR_TRANSCRIPT_NOT_CANONICAL",
                "granularity": "transcript_level_unverified",
                "source_text": {
                    "path": str(asr_path.relative_to(self.root)),
                    "status": "ASR_TRANSCRIPT_NOT_SOUND_VERIFIED",
                    "sha256": _sha256(asr_bytes),
                },
                "karaoke_lrc": {
                    "path": lrc_relative if lrc_path.is_file() else None,
                    "status": lrc_status,
                    "sha256": lrc_sha,
                },
                "canonical_registry_entry": False,
            }
        return {
            "song_number": song_number,
            "title": None,
            "status": "UNKNOWN_WITHIN_SNAPSHOT",
            "granularity": "unknown",
            "canonical_registry_entry": False,
        }

    def resolve_unit(self, unit_id: str) -> dict[str, Any]:
        unit = self._units.get(unit_id)
        if unit is None:
            return {
                "unit_id": unit_id,
                "status": "NOT_FOUND_WITHIN_CATALOG",
                "catalog_sha256": self.catalog_sha256,
            }
        songs = [self.resolve_song(int(number)) for number in unit.get("songs", [])]
        return {
            "unit_id": unit_id,
            "status": "CATALOG_ENTRY",
            "essence": unit.get("essence"),
            "meaning": unit.get("meaning"),
            "class_code": unit.get("class_code"),
            "class_name": unit.get("class_name"),
            "group_name": unit.get("group_name"),
            "axes": list(unit.get("axes", [])),
            "song_references": songs,
            "granularity": "song_level_reference_not_line_annotation",
            "semantic_quality": "catalogued_not_independently_assessed",
            "catalog_version": self.catalog.get("meta", {}).get("version"),
            "catalog_sha256": self.catalog_sha256,
        }

    def dossier_inventory(self) -> list[dict[str, Any]]:
        """Inventory the five existing song-reconciliation dossiers without flattening their verdicts."""
        directory = self.root / "сверка"
        records = []
        for json_path in sorted(directory.glob("*.json")):
            raw = json_path.read_bytes()
            try:
                dossier = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RuvsonCorpusError(f"invalid reconciliation dossier: {json_path.name}") from exc
            if not isinstance(dossier, dict):
                raise RuvsonCorpusError(f"reconciliation dossier must be an object: {json_path.name}")
            md_path = json_path.with_suffix(".md")
            song_label = dossier.get("песня")
            first_token = song_label.split(" ", 1)[0] if isinstance(song_label, str) else ""
            song_number = int(first_token) if first_token.isdigit() else None
            records.append({
                "song_number": song_number,
                "song_label": song_label,
                "json": {
                    "path": str(json_path.relative_to(self.root)),
                    "sha256": _sha256(raw),
                    "status": "PRESENT_AT_PINNED_COMMIT",
                },
                "markdown": {
                    "path": str(md_path.relative_to(self.root)) if md_path.is_file() else None,
                    "sha256": _sha256(md_path.read_bytes()) if md_path.is_file() else None,
                    "status": "PRESENT_AT_PINNED_COMMIT" if md_path.is_file() else "NOT_FOUND_WITHIN_SNAPSHOT",
                },
                "reference_text": dossier.get("эталон"),
                "audio_reference": dossier.get("аудио"),
                "chunks": dossier.get("кусков"),
                "words_in_text": dossier.get("слов_в_тексте"),
                "words_in_audio": dossier.get("слов_в_аудио"),
                "word_match_percent": dossier.get("совпадение_слов_%"),
                "asr_noise_percent": dossier.get("asr_шум_%"),
                "filtered_chunks": dossier.get("кусков_фильтр"),
                "transliterated_words": dossier.get("слов_из_транслита"),
                "discrepancy_count": dossier.get("расхождений"),
                "reconciliation_entries": len(dossier.get("реестр", [])),
                "verdict_as_recorded": dossier.get("вердикт", "NOT_DECLARED"),
                "granularity": "song_dossier_with_recorded_ASR_differences",
            })
        return records

    def relation_candidates(self) -> list[dict[str, Any]]:
        """Return OPE-1 candidates with actual package hash checks; never promote UNKNOWN."""
        records = []
        for item in self.bridge_summary.get("packages", []):
            declared = item.get("package_sha256")
            expected = declared.removeprefix("sha256:") if isinstance(declared, str) else None
            relative_path = f"data/ope1_bridge_v011/{item.get('file')}" if item.get("file") else None
            package = self._file_record(relative_path, expected)
            records.append({
                "pool_record": item.get("pool_record"),
                "pair": item.get("pair"),
                "package_file": item.get("file"),
                "declared_package_sha256": declared,
                "package": package,
                "verifier_verdict": item.get("verifier_verdict", "UNKNOWN"),
                "reason_codes": list(item.get("reason_codes", [])),
                "state": item.get("state", "UNKNOWN"),
                "direction": "UNDETERMINED",
            })
        return records

    def quote_checks(self) -> list[dict[str, Any]]:
        """Expose OPE-1 quote-check output verbatim, including its declared scope/status."""
        return [
            {
                **item,
                "status_as_recorded": item.get("status", "UNKNOWN"),
                "interpretation": "RAW_VERIFIER_OUTPUT_NOT_PROMOTED_TO_GLOBAL_ABSENCE_OR_TRUTH",
            }
            for item in self.bridge_summary.get("quote_checks", [])
        ]

    def coverage_manifest(self) -> dict[str, Any]:
        """Machine-readable inventory of catalog, registry, dossiers and OPE-1 artifacts."""
        inventory = self.inventory()
        tracks = [
            self.resolve_song(number)
            for number in sorted(self._tracks)
        ]
        catalog_references = [
            self.resolve_song(number)
            for number in inventory["catalog_song_references"]
        ]
        dossiers = self.dossier_inventory()
        packages = self.relation_candidates()
        summary_record = {
            "path": "data/ope1_bridge_v011/bridge_summary.json",
            "sha256": self.summary_sha256,
            "status": "PRESENT_AT_PINNED_COMMIT",
            "probe_sha256": self.bridge_summary.get("probe_sha256"),
            "history_head_sha256": self.bridge_summary.get("history_head_sha256"),
            "lineage_chain": self.bridge_summary.get("lineage_chain", []),
            "honest_note": self.bridge_summary.get("honest_note"),
        }
        return {
            "schema": "ruvson.coverage-manifest/1",
            "repository": "rtynbirf/ruvson",
            "commit": self.source_commit,
            "inventory": inventory,
            "catalog": {
                "path": "data/RUVSON_vse_smysly.json",
                "sha256": self.catalog_sha256,
                "version": self.catalog.get("meta", {}).get("version"),
                "units": [
                    {
                        "unit_id": unit_id,
                        "class_code": unit.get("class_code"),
                        "class_name": unit.get("class_name"),
                        "group_name": unit.get("group_name"),
                        "song_numbers": list(unit.get("songs", [])),
                        "axes": list(unit.get("axes", [])),
                        "granularity": "song_level_reference_not_line_annotation",
                    }
                    for unit_id, unit in sorted(self._units.items())
                ],
            },
            "registry": {
                "path": "data/lyrics/registry.json",
                "sha256": self.registry_sha256,
                "canonical_tracks": tracks,
            },
            "catalog_song_references": catalog_references,
            "reconciliation_dossiers": dossiers,
            "ope1": {
                "summary": summary_record,
                "packages": packages,
                "quote_checks": self.quote_checks(),
                "verifier_boundary": "UNKNOWN/UNVERIFIED/UNDETERMINED and raw quote-check statuses are preserved; no relation or global absence is inferred",
            },
            "coverage_gaps": {
                "catalog_song_numbers_without_canonical_registry_track": [
                    number for number in inventory["catalog_song_references"]
                    if number not in self._tracks
                ],
                "dossiers_without_markdown_pair": [
                    item["song_number"] for item in dossiers
                    if item["markdown"]["status"] != "PRESENT_AT_PINNED_COMMIT"
                ],
                "ope_packages_without_hash_verified_file": [
                    item["pool_record"] for item in packages
                    if item["package"]["status"] != "PRESENT_HASH_VERIFIED"
                ],
            },
        }

    def inventory(self) -> dict[str, Any]:
        referenced_songs = sorted({
            int(song)
            for unit in self._units.values()
            for song in unit.get("songs", [])
        })
        track_records = [self.resolve_song(number) for number in sorted(self._tracks)]
        dossier_records = self.dossier_inventory()
        package_records = self.relation_candidates()
        file_statuses = [
            record[key]["status"]
            for record in track_records
            for key in ("lrc", "source_text")
        ]
        package_statuses = [item["package"]["status"] for item in package_records]
        return {
            "source_commit": self.source_commit,
            "catalog_version": self.catalog.get("meta", {}).get("version"),
            "catalog_sha256": self.catalog_sha256,
            "registry_sha256": self.registry_sha256,
            "summary_sha256": self.summary_sha256,
            "semantic_unit_count": len(self._units),
            "class_count": len(self.catalog.get("classes", [])),
            "group_count": sum(len(item.get("groups", [])) for item in self.catalog.get("classes", [])),
            "canonical_registry_track_count": len(self._tracks),
            "catalog_song_reference_count": len(referenced_songs),
            "catalog_song_references": referenced_songs,
            "unresolved_song_references": [
                number for number in referenced_songs
                if self.resolve_song(number)["status"] == "UNKNOWN_WITHIN_SNAPSHOT"
            ],
            "catalog_references_without_canonical_track": [
                number for number in referenced_songs if number not in self._tracks
            ],
            "track_source_file_integrity": {
                status: file_statuses.count(status)
                for status in sorted(set(file_statuses))
            },
            "reconciliation_dossier_count": len(dossier_records),
            "reconciliation_dossier_song_numbers": [
                item["song_number"] for item in dossier_records
            ],
            "reconciliation_dossiers_without_markdown_pair": sum(
                item["markdown"]["status"] != "PRESENT_AT_PINNED_COMMIT"
                for item in dossier_records
            ),
            "relation_candidate_count": len(package_records),
            "relation_candidate_verdicts": sorted({
                str(item.get("verifier_verdict", "UNKNOWN"))
                for item in package_records
            }),
            "relation_candidate_file_integrity": {
                status: package_statuses.count(status)
                for status in sorted(set(package_statuses))
            },
            "quote_check_count": len(self.bridge_summary.get("quote_checks", [])),
            "quote_check_statuses_as_recorded": sorted({
                str(item.get("status", "UNKNOWN"))
                for item in self.bridge_summary.get("quote_checks", [])
            }),
        }

    def record_unit_observation(self, runtime: Any, unit_id: str) -> dict[str, Any]:
        """Append a catalog lookup to USE as OBSERVATION_ONLY, never as a claim.

        This records what the pinned RUVSON catalog says about a unit. It does
        not assert that the unit applies to a particular song line or source.
        A caller must establish any such mapping separately and explicitly.
        """
        unit = self.resolve_unit(unit_id)
        if unit.get("status") != "CATALOG_ENTRY":
            raise RuvsonCorpusError(f"unknown RUVSON semantic unit: {unit_id}")
        if not callable(getattr(runtime, "add_observation", None)):
            raise TypeError("runtime must expose USE.add_observation")
        if not callable(getattr(runtime, "semantic_state", None)):
            raise TypeError("runtime must expose USE.semantic_state")

        payload = {
            "kind": "RUVSON_CATALOG_UNIT",
            "source_system": "RUVSON",
            "source_ref": f"ruvson://semantic-catalog/{self.catalog_sha256}/{unit_id}",
            "unit_id": unit_id,
            "catalog_version": unit.get("catalog_version"),
            "catalog_sha256": self.catalog_sha256,
            "registry_sha256": self.registry_sha256,
            "class_code": unit.get("class_code"),
            "class_name": unit.get("class_name"),
            "group_name": unit.get("group_name"),
            "essence": unit.get("essence"),
            "meaning": unit.get("meaning"),
            "axes": unit.get("axes", []),
            "song_references": unit.get("song_references", []),
            "granularity": unit.get("granularity"),
            "semantic_quality": unit.get("semantic_quality"),
            "epistemic_status": "OBSERVATION_ONLY",
            "promotion_requires_evidence": True,
            "mapping_to_source": "NOT_ESTABLISHED",
        }
        spec_sha256 = _sha256(json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8"))
        observation_id = _sha256(
            f"{self.catalog_sha256}\\0{unit_id}".encode("utf-8")
        )
        payload["observation_id"] = observation_id
        payload["spec_sha256"] = spec_sha256

        runtime.semantic_state()
        existing = next((
            item for item in runtime.observations
            if item.get("observation_id") == observation_id
        ), None)
        if existing is not None:
            if existing.get("spec_sha256") != spec_sha256:
                raise RuvsonCorpusError(
                    "the same RUVSON catalog/unit identity already has a different observation"
                )
            return {"status": "REPLAYED", "observation": existing}
        recorded = runtime.add_observation(payload)
        return {"status": "RECORDED", "observation": recorded}

    def ingest_song_sources(self, runtime: Any, cas: Any, song_number: int) -> dict[str, Any]:
        """Ingest verified transcript/LRC bytes and link catalog units at track scope.

        The RUVSON catalog's song-number reference is the only mapping basis.
        No line, timestamp, audio, translation-equivalence or semantic-truth
        relation is inferred. Existing USE evidence and observation events are
        reused on exact retries.
        """
        song = self.resolve_song(song_number)
        if song.get("status") != "CANONICAL_REGISTRY_TRACK":
            raise RuvsonCorpusError(
                f"song {song_number} is not a canonical registry track: {song.get('status')}"
            )
        if song["source_text"]["status"] != "PRESENT_HASH_VERIFIED":
            raise RuvsonCorpusError("canonical source text is missing or not hash-verified")
        if song["lrc"]["status"] != "PRESENT_HASH_VERIFIED":
            raise RuvsonCorpusError("canonical LRC is missing or not hash-verified")
        if not callable(getattr(runtime, "add_observation", None)):
            raise TypeError("runtime must expose USE.add_observation")
        if not callable(getattr(runtime, "semantic_state", None)):
            raise TypeError("runtime must expose USE.semantic_state")
        if not callable(getattr(cas, "put", None)) or not callable(getattr(cas, "describe", None)):
            raise TypeError("cas must expose ContentAddressedStore.put/describe")

        from use.sources import TextSourceAdapter

        runtime.semantic_state()
        evidence_refs: dict[str, str] = {}
        for role, record in (("source_text", song["source_text"]), ("lrc", song["lrc"])):
            relative_path = record["path"]
            raw = self._inside_root(relative_path).read_bytes()
            actual = _sha256(raw)
            if actual != record["sha256"]:
                raise RuvsonCorpusError(f"{role} changed after registry verification")
            source_ref = f"ruvson://track/{song_number}/{role}"
            existing = next((
                item for item in runtime.evidence.values()
                if item.source_ref == source_ref
            ), None)
            if existing is not None:
                if existing.content_hash != actual:
                    raise RuvsonCorpusError(
                        f"existing USE evidence for {source_ref} has a different content hash"
                    )
                evidence = existing
            else:
                evidence = TextSourceAdapter().ingest(
                    runtime, cas, raw, source_ref=source_ref,
                    language_hint=None,
                    context={
                        "ruvson_song_number": song_number,
                        "ruvson_role": role,
                        "ruvson_registry_sha256": self.registry_sha256,
                        "ruvson_expected_sha256": actual,
                        "ruvson_path": relative_path,
                    },
                )
            evidence_refs[role] = evidence.evidence_id

        unit_ids = sorted(
            unit_id for unit_id, unit in self._units.items()
            if song_number in [int(number) for number in unit.get("songs", [])]
        )
        payload = {
            "kind": "RUVSON_TRACK_CATALOG_LINK",
            "source_system": "RUVSON",
            "source_ref": f"ruvson://track/{song_number}",
            "song_number": song_number,
            "title": song.get("title"),
            "registry_sha256": self.registry_sha256,
            "catalog_sha256": self.catalog_sha256,
            "evidence_refs": evidence_refs,
            "unit_ids": unit_ids,
            "mapping_basis": "catalog song-number reference",
            "granularity": "track_level_only_no_line_or_timestamp_alignment",
            "semantic_quality": "catalogued_not_independently_assessed",
            "epistemic_status": "OBSERVATION_ONLY",
            "promotion_requires_evidence": True,
        }
        spec_sha256 = _sha256(json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8"))
        observation_id = _sha256(
            f"{self.registry_sha256}\\0{self.catalog_sha256}\\0{song_number}".encode("utf-8")
        )
        payload["observation_id"] = observation_id
        payload["spec_sha256"] = spec_sha256
        runtime.semantic_state()
        existing_observation = next((
            item for item in runtime.observations
            if item.get("observation_id") == observation_id
        ), None)
        if existing_observation is not None:
            if existing_observation.get("spec_sha256") != spec_sha256:
                raise RuvsonCorpusError(
                    "the same RUVSON track identity already has a different catalog-link observation"
                )
            return {
                "status": "REPLAYED",
                "song": song,
                "evidence_refs": evidence_refs,
                "observation": existing_observation,
            }
        observation = runtime.add_observation(payload)
        return {
            "status": "RECORDED",
            "song": song,
            "evidence_refs": evidence_refs,
            "observation": observation,
        }
