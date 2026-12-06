"""Minimal XLIFF 2.x text bridge for USE.

This adapter imports existing XLIFF exchange files; it does not translate text.
It preserves unit/segment identity, language metadata, segment state, plain text,
and serialized inline markup so downstream processors need not flatten formatting.
"""
from __future__ import annotations

from dataclasses import dataclass
from xml.etree import ElementTree as ET


XLIFF_NS = "urn:oasis:names:tc:xliff:document:2.0"
NS = {"x": XLIFF_NS}

# Serialize XLIFF-namespaced elements with a default xmlns declaration instead
# of generated prefixes (ns0:). Registered once at import time so serializing
# detached elements via ET.tostring (see _inner_xml) is deterministic and does
# not depend on call order.
ET.register_namespace("", XLIFF_NS)


class XLIFFError(ValueError):
    """Raised when an XLIFF document is invalid or unsupported."""


@dataclass(frozen=True)
class XLIFFSegment:
    unit_id: str
    segment_id: str
    source_text: str
    target_text: str | None
    source_xml: str
    target_xml: str | None
    source_language: str | None
    target_language: str | None
    state: str | None


def _inner_xml(element: ET.Element) -> str:
    """Serialize element content, retaining inline elements and their attributes."""
    parts = [element.text or ""]
    for child in element:
        parts.append(ET.tostring(child, encoding="unicode"))
    return "".join(parts)


def _text(element: ET.Element) -> str:
    return "".join(element.itertext())


def parse_xliff(document: str | bytes) -> list[XLIFFSegment]:
    """Read translatable XLIFF 2.0/2.1 segments without performing translation."""
    try:
        root = ET.fromstring(document)
    except ET.ParseError as exc:
        raise XLIFFError(f"Malformed XLIFF XML: {exc}") from exc

    if root.tag != f"{{{XLIFF_NS}}}xliff":
        raise XLIFFError("Expected an OASIS XLIFF 2.x document")
    version = root.attrib.get("version")
    if version not in {"2.0", "2.1"}:
        raise XLIFFError(f"Unsupported XLIFF version: {version!r}")

    source_language = root.attrib.get("srcLang")
    target_language = root.attrib.get("trgLang")
    result: list[XLIFFSegment] = []

    for unit in root.findall(".//x:unit", NS):
        unit_id = unit.attrib.get("id")
        if not unit_id:
            raise XLIFFError("Every XLIFF unit must have an id")
        for segment in unit.findall("x:segment", NS):
            segment_id = segment.attrib.get("id")
            source = segment.find("x:source", NS)
            target = segment.find("x:target", NS)
            if not segment_id or source is None:
                raise XLIFFError(f"Unit {unit_id!r} has a segment without id/source")
            result.append(
                XLIFFSegment(
                    unit_id=unit_id,
                    segment_id=segment_id,
                    source_text=_text(source),
                    target_text=_text(target) if target is not None else None,
                    source_xml=_inner_xml(source),
                    target_xml=_inner_xml(target) if target is not None else None,
                    source_language=source_language,
                    target_language=target_language,
                    state=target.attrib.get("state") if target is not None else None,
                )
            )
    return result
