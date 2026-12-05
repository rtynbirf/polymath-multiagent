"""Read-only adapters for TMX translation memories, TBX termbases and ICU.

Resources are suggestions/evidence, not automatic replacements for text.
Original input bytes remain owned by USE; this module never rewrites them.
"""
from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from typing import Any


class ResourceFormatError(ValueError):
    """A TMX/TBX resource is malformed, unsafe or outside the supported profile."""


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _safe_xml(raw: bytes, label: str, max_bytes: int = 32 * 1024 * 1024) -> ET.Element:
    if not isinstance(raw, bytes):
        raise TypeError(f"{label} must be bytes")
    if len(raw) > max_bytes:
        raise ResourceFormatError(f"{label} exceeds {max_bytes} bytes")
    upper = raw[: min(len(raw), 1024 * 1024)].upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ResourceFormatError(f"{label} must not contain DTD or entity declarations")
    try:
        return ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ResourceFormatError(f"{label} is not well-formed XML") from exc


def _xml_lang(element: ET.Element) -> str | None:
    value = element.attrib.get("{http://www.w3.org/XML/1998/namespace}lang")
    value = value or element.attrib.get("lang")
    return value.replace("_", "-").lower() if value else None


@dataclass(frozen=True)
class TranslationUnit:
    index: int
    unit_id: str | None
    variants: dict[str, tuple[str, ...]]
    properties: dict[str, tuple[str, ...]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "unit_id": self.unit_id,
            "variants": {k: list(v) for k, v in self.variants.items()},
            "properties": {k: list(v) for k, v in self.properties.items()},
        }


class TmxMemoryAdapter:
    """Exact-match, read-only TMX 1.4-compatible memory adapter."""

    def __init__(
        self,
        raw_bytes: bytes,
        *,
        source_ref: str,
        expected_sha256: str | None = None,
    ) -> None:
        self.sha256 = _sha256(raw_bytes)
        if expected_sha256 and self.sha256 != expected_sha256:
            raise ResourceFormatError("TMX SHA-256 mismatch")
        if not isinstance(source_ref, str) or not source_ref.strip():
            raise ValueError("TMX source_ref is required")
        root = _safe_xml(raw_bytes, "TMX")
        if _local(root.tag) != "tmx":
            raise ResourceFormatError("TMX root element must be <tmx>")
        self.source_ref = source_ref
        self.version = root.attrib.get("version", "UNKNOWN")
        body = next((child for child in root if _local(child.tag) == "body"), None)
        if body is None:
            raise ResourceFormatError("TMX body is missing")
        units = []
        for index, tu in enumerate((node for node in body if _local(node.tag) == "tu"), start=1):
            variants: dict[str, list[str]] = {}
            properties: dict[str, list[str]] = {}
            for child in tu:
                kind = _local(child.tag)
                if kind == "tuv":
                    language = _xml_lang(child)
                    if not language:
                        raise ResourceFormatError(f"TMX unit {index} has a TUV without xml:lang")
                    seg = next((node for node in child.iter() if _local(node.tag) == "seg"), None)
                    if seg is None:
                        raise ResourceFormatError(f"TMX unit {index} has a TUV without SEG")
                    variants.setdefault(language, []).append("".join(seg.itertext()))
                elif kind == "prop":
                    prop_type = child.attrib.get("type", "UNKNOWN")
                    properties.setdefault(prop_type, []).append("".join(child.itertext()))
            units.append(TranslationUnit(
                index=index,
                unit_id=tu.attrib.get("tuid"),
                variants={k: tuple(v) for k, v in variants.items()},
                properties={k: tuple(v) for k, v in properties.items()},
            ))
        self.units = tuple(units)

    def lookup(self, source_text: str, source_language: str, target_language: str) -> list[dict[str, Any]]:
        source_language = source_language.replace("_", "-").lower()
        target_language = target_language.replace("_", "-").lower()
        matches = []
        for unit in self.units:
            sources = unit.variants.get(source_language, ())
            targets = unit.variants.get(target_language, ())
            if source_text in sources and targets:
                matches.append({
                    "unit": unit.to_dict(),
                    "source_language": source_language,
                    "target_language": target_language,
                    "source_text": source_text,
                    "target_candidates": list(targets),
                    "match_mode": "exact",
                    "resource_ref": self.source_ref,
                    "resource_sha256": self.sha256,
                })
        return matches


@dataclass(frozen=True)
class TerminologyConcept:
    concept_id: str | None
    terms: dict[str, tuple[str, ...]]
    definitions: dict[str, tuple[str, ...]]
    subjects: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "concept_id": self.concept_id,
            "terms": {k: list(v) for k, v in self.terms.items()},
            "definitions": {k: list(v) for k, v in self.definitions.items()},
            "subjects": list(self.subjects),
        }


class TbxTerminologyAdapter:
    """Read-only TBX/MARTIF concept and term adapter (Basic-compatible subset)."""

    def __init__(
        self,
        raw_bytes: bytes,
        *,
        source_ref: str,
        expected_sha256: str | None = None,
    ) -> None:
        self.sha256 = _sha256(raw_bytes)
        if expected_sha256 and self.sha256 != expected_sha256:
            raise ResourceFormatError("TBX SHA-256 mismatch")
        if not isinstance(source_ref, str) or not source_ref.strip():
            raise ValueError("TBX source_ref is required")
        root = _safe_xml(raw_bytes, "TBX")
        if _local(root.tag) not in {"martif", "tbx"}:
            raise ResourceFormatError("TBX root must be <martif> or <tbx>")
        self.source_ref = source_ref
        concepts = []
        for entry in (node for node in root.iter() if _local(node.tag) == "termentry"):
            terms: dict[str, list[str]] = {}
            definitions: dict[str, list[str]] = {}
            subjects: list[str] = []
            for node in entry.iter():
                kind = _local(node.tag)
                if kind == "langset":
                    language = _xml_lang(node)
                    if not language:
                        raise ResourceFormatError("TBX langSet without xml:lang")
                    for term_node in node.iter():
                        if _local(term_node.tag) == "term":
                            term = "".join(term_node.itertext()).strip()
                            if term:
                                terms.setdefault(language, []).append(term)
                        elif _local(term_node.tag) in {"descrip", "definition"}:
                            description = "".join(term_node.itertext()).strip()
                            dtype = term_node.attrib.get("type", "").lower()
                            if description and (dtype == "definition" or _local(term_node.tag) == "definition"):
                                definitions.setdefault(language, []).append(description)
                elif kind in {"descrip", "subjectfield"}:
                    dtype = node.attrib.get("type", "").lower()
                    if kind == "subjectfield" or dtype in {"subjectfield", "subject", "domain"}:
                        value = "".join(node.itertext()).strip()
                        if value:
                            subjects.append(value)
            concepts.append(TerminologyConcept(
                concept_id=entry.attrib.get("id"),
                terms={k: tuple(v) for k, v in terms.items()},
                definitions={k: tuple(v) for k, v in definitions.items()},
                subjects=tuple(subjects),
            ))
        self.concepts = tuple(concepts)

    def lookup_in_text(
        self,
        text: str,
        source_language: str,
        target_language: str,
    ) -> list[dict[str, Any]]:
        source_language = source_language.replace("_", "-").lower()
        target_language = target_language.replace("_", "-").lower()
        matches = []
        for concept in self.concepts:
            source_terms = concept.terms.get(source_language, ())
            target_terms = concept.terms.get(target_language, ())
            for term in source_terms:
                pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
                if re.search(pattern, text, flags=re.IGNORECASE | re.UNICODE):
                    matches.append({
                        "concept": concept.to_dict(),
                        "matched_source_term": term,
                        "target_candidates": list(target_terms),
                        "resource_ref": self.source_ref,
                        "resource_sha256": self.sha256,
                        "match_mode": "case-insensitive-token-boundary",
                    })
        return matches


@dataclass(frozen=True)
class IcuTextAnalysis:
    original_text: str
    normalized_text: str
    normalization_form: str
    normalization_changed: bool
    sentence_segments: tuple[str, ...]
    grapheme_clusters: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["sentence_segments"] = list(self.sentence_segments)
        value["grapheme_clusters"] = list(self.grapheme_clusters)
        return value


class IcuTextAdapter:
    """Optional PyICU normalization and text-boundary analysis.

    This produces derived analysis only. It never replaces the source byte
    sequence held by USE.
    """

    def __init__(self, icu_module: Any | None = None) -> None:
        self._icu = icu_module

    def _module(self):
        if self._icu is None:
            try:
                import icu
            except ImportError as exc:
                raise RuntimeError("ICU adapter is optional; install PyICU to use it") from exc
            self._icu = icu
        return self._icu

    def analyze(
        self,
        text: str,
        *,
        locale: str = "und",
        normalization_form: str = "NFC",
    ) -> IcuTextAnalysis:
        if not isinstance(text, str):
            raise TypeError("ICU input must be text")
        icu = self._module()
        normalizers = {
            "NFC": icu.Normalizer2.getNFCInstance,
            "NFD": icu.Normalizer2.getNFDInstance,
            "NFKC": icu.Normalizer2.getNFKCInstance,
            "NFKD": icu.Normalizer2.getNFKDInstance,
        }
        try:
            normalizer = normalizers[normalization_form]()
        except KeyError as exc:
            raise ValueError("normalization_form must be NFC, NFD, NFKC or NFKD") from exc
        normalized = str(normalizer.normalize(text))
        loc = icu.Locale(locale)
        sentence_iterator = icu.BreakIterator.createSentenceInstance(loc)
        sentence_iterator.setText(normalized)
        sentence_segments = []
        start = 0
        for end in sentence_iterator:
            sentence_segments.append(normalized[start:end])
            start = end
        if start < len(normalized):
            sentence_segments.append(normalized[start:])

        character_iterator = icu.BreakIterator.createCharacterInstance(loc)
        character_iterator.setText(normalized)
        graphemes = []
        start = 0
        for end in character_iterator:
            graphemes.append(normalized[start:end])
            start = end
        if start < len(normalized):
            graphemes.append(normalized[start:])
        return IcuTextAnalysis(
            original_text=text,
            normalized_text=normalized,
            normalization_form=normalization_form,
            normalization_changed=normalized != text,
            sentence_segments=tuple(segment for segment in sentence_segments if segment),
            grapheme_clusters=tuple(cluster for cluster in graphemes if cluster),
        )
