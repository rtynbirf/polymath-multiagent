"""Evidence-bound comparison of separately supplied source/target annotations.

This module compares annotations; it does not infer meaning from text, certify
annotator independence, or promote an evaluator result to semantic truth.
Incomplete annotation coverage is represented as UNKNOWN, never as PASS.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any

SCHEMA = "use.semantic-audit/1"
ANNOTATION_SCHEMA = "use.semantic-annotation/1"
_COVERAGE = {"COMPLETE", "PARTIAL", "UNKNOWN"}
_DIMENSIONS = (
    "event",
    "relation",
    "participants",
    "polarity",
    "modality",
    "quantities",
    "temporal",
)


class SemanticAuditError(ValueError):
    """An annotation cannot be tied to the exact source/target artifact."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SemanticAuditError(f"{field} must be a non-empty string")
    return value


def _require_sha(value: Any, field: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise SemanticAuditError(f"{field} must be a lowercase SHA-256 digest")
    return value


def _canonical(value: Any) -> Any:
    """Convert immutable annotation values into JSON-stable structures."""
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, tuple):
        return [_canonical(item) for item in value]
    if isinstance(value, list):
        return [_canonical(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _canonical(item) for key, item in value.items()}
    return value


@dataclass(frozen=True)
class SpanRef:
    artifact_id: str
    artifact_sha256: str
    start: int
    end: int
    quote_sha256: str
    offset_unit: str = "unicode_codepoint"

    def __post_init__(self) -> None:
        _require_text(self.artifact_id, "span.artifact_id")
        _require_sha(self.artifact_sha256, "span.artifact_sha256")
        _require_sha(self.quote_sha256, "span.quote_sha256")
        if (
            type(self.start) is not int
            or type(self.end) is not int
            or self.start < 0
            or self.end <= self.start
        ):
            raise SemanticAuditError(
                "span offsets must be non-empty non-negative codepoint offsets"
            )
        if self.offset_unit != "unicode_codepoint":
            raise SemanticAuditError("only unicode_codepoint offsets are supported")

    @classmethod
    def from_text(cls, artifact_id: str, text: str, start: int, end: int) -> "SpanRef":
        if not isinstance(text, str):
            raise SemanticAuditError("annotated artifact text must be str")
        if (
            type(start) is not int
            or type(end) is not int
            or start < 0
            or end <= start
            or end > len(text)
        ):
            raise SemanticAuditError("span is outside the annotated artifact")
        raw = text.encode("utf-8")
        quote = text[start:end].encode("utf-8")
        return cls(artifact_id, _sha256(raw), start, end, _sha256(quote))

    def validate(self, artifact_id: str, text: str, artifact_sha256: str) -> None:
        if self.artifact_id != artifact_id:
            raise SemanticAuditError("span artifact_id does not match annotation set")
        actual_artifact_sha = _sha256(text.encode("utf-8"))
        if (
            actual_artifact_sha != artifact_sha256
            or self.artifact_sha256 != artifact_sha256
        ):
            raise SemanticAuditError("artifact SHA-256 mismatch")
        if self.end > len(text):
            raise SemanticAuditError("span exceeds artifact length")
        quote_sha = _sha256(text[self.start:self.end].encode("utf-8"))
        if quote_sha != self.quote_sha256:
            raise SemanticAuditError("span quote SHA-256 mismatch")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, order=True)
class Participant:
    entity_id: str
    role: str

    def __post_init__(self) -> None:
        _require_text(self.entity_id, "participant.entity_id")
        _require_text(self.role, "participant.role")


@dataclass(frozen=True, order=True)
class Quantity:
    kind: str
    value: str
    unit: str

    def __post_init__(self) -> None:
        _require_text(self.kind, "quantity.kind")
        _require_text(self.value, "quantity.value")
        _require_text(self.unit, "quantity.unit")


@dataclass(frozen=True)
class Proposition:
    proposition_id: str
    span: SpanRef
    event: str | None = None
    relation: str | None = None
    participants: tuple[Participant, ...] | None = None
    polarity: bool | None = None
    modality: str | None = None
    quantities: tuple[Quantity, ...] | None = None
    temporal: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.proposition_id, "proposition.proposition_id")
        if not isinstance(self.span, SpanRef):
            raise SemanticAuditError("proposition.span must be a SpanRef")
        for name in ("event", "relation", "modality", "temporal"):
            value = getattr(self, name)
            if value is not None:
                _require_text(value, "proposition." + name)
        if self.polarity is not None and type(self.polarity) is not bool:
            raise SemanticAuditError("proposition.polarity must be bool or None")
        if self.participants is not None:
            if not isinstance(self.participants, tuple) or not all(
                isinstance(x, Participant) for x in self.participants
            ):
                raise SemanticAuditError("participants must be a tuple of Participant or None")
            if len(set(self.participants)) != len(self.participants):
                raise SemanticAuditError("participants must not contain duplicates")
        if self.quantities is not None:
            if not isinstance(self.quantities, tuple) or not all(
                isinstance(x, Quantity) for x in self.quantities
            ):
                raise SemanticAuditError("quantities must be a tuple of Quantity or None")

    def dimension_value(self, name: str) -> Any:
        value = getattr(self, name)
        if value is None:
            return None
        if name in {"participants", "quantities"}:
            items = [_canonical(item) for item in value]
            return sorted(
                items,
                key=lambda item: json.dumps(
                    item, ensure_ascii=False, sort_keys=True
                ),
            )
        return value

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposition_id": self.proposition_id,
            "span": self.span.to_dict(),
            **{name: _canonical(getattr(self, name)) for name in _DIMENSIONS},
        }


@dataclass(frozen=True)
class AnnotationSet:
    annotation_id: str
    annotation_ref: str
    artifact_id: str
    artifact_sha256: str
    annotator_id: str
    method: str
    coverage: str
    propositions: tuple[Proposition, ...]
    schema: str = ANNOTATION_SCHEMA

    def __post_init__(self) -> None:
        for name in (
            "annotation_id",
            "annotation_ref",
            "artifact_id",
            "annotator_id",
            "method",
        ):
            _require_text(getattr(self, name), "annotation." + name)
        _require_sha(self.artifact_sha256, "annotation.artifact_sha256")
        if self.schema != ANNOTATION_SCHEMA:
            raise SemanticAuditError("unsupported annotation schema")
        if not isinstance(self.coverage, str) or self.coverage not in _COVERAGE:
            raise SemanticAuditError("coverage must be COMPLETE, PARTIAL or UNKNOWN")
        if not isinstance(self.propositions, tuple) or not all(
            isinstance(p, Proposition) for p in self.propositions
        ):
            raise SemanticAuditError("propositions must be a tuple of Proposition")
        ids = [p.proposition_id for p in self.propositions]
        if len(ids) != len(set(ids)):
            raise SemanticAuditError("proposition_id values must be unique within an annotation")

    def validate(self, text: str) -> None:
        if not isinstance(text, str):
            raise SemanticAuditError("annotated artifact text must be str")
        actual = _sha256(text.encode("utf-8"))
        if actual != self.artifact_sha256:
            raise SemanticAuditError("annotation artifact SHA-256 mismatch")
        for proposition in self.propositions:
            proposition.span.validate(self.artifact_id, text, self.artifact_sha256)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "annotation_id": self.annotation_id,
            "annotation_ref": self.annotation_ref,
            "artifact_id": self.artifact_id,
            "artifact_sha256": self.artifact_sha256,
            "annotator_id": self.annotator_id,
            "method": self.method,
            "coverage": self.coverage,
            "propositions": [p.to_dict() for p in self.propositions],
        }


@dataclass(frozen=True)
class Finding:
    proposition_id: str | None
    dimension: str
    status: str
    source_span: dict[str, Any] | None
    target_span: dict[str, Any] | None
    source_value: Any
    target_value: Any
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def audit_annotations(
    source_text: str,
    source: AnnotationSet,
    target_text: str,
    target: AnnotationSet,
) -> dict[str, Any]:
    """Compare separately supplied annotations, retaining incomplete coverage.

    A missing proposition is a confirmed omission/addition only when the
    annotation on the side where it is missing declares COMPLETE coverage.
    A field comparison is UNKNOWN if either annotation leaves that field unset.
    """
    if (
        source.annotation_ref == target.annotation_ref
        or source.annotation_id == target.annotation_id
    ):
        raise SemanticAuditError("source and target must reference distinct annotation records")
    source.validate(source_text)
    target.validate(target_text)
    source_by_id = {p.proposition_id: p for p in source.propositions}
    target_by_id = {p.proposition_id: p for p in target.propositions}
    findings: list[Finding] = []

    for side, annotation in (("source", source), ("target", target)):
        if annotation.coverage != "COMPLETE":
            findings.append(Finding(
                None, "coverage", "UNKNOWN", None, None,
                annotation.coverage, "COMPLETE",
                side + " annotation coverage is not declared complete",
            ))

    for proposition_id in sorted(source_by_id.keys() - target_by_id.keys()):
        proposition = source_by_id[proposition_id]
        confirmed = target.coverage == "COMPLETE"
        findings.append(Finding(
            proposition_id, "omission", "FAIL" if confirmed else "UNKNOWN",
            proposition.span.to_dict(), None, proposition.to_dict(), None,
            "target proposition absent from complete annotation" if confirmed
            else "target annotation coverage is not complete",
        ))

    for proposition_id in sorted(target_by_id.keys() - source_by_id.keys()):
        proposition = target_by_id[proposition_id]
        confirmed = source.coverage == "COMPLETE"
        findings.append(Finding(
            proposition_id, "addition", "FAIL" if confirmed else "UNKNOWN",
            None, proposition.span.to_dict(), None, proposition.to_dict(),
            "target-only proposition against complete source annotation" if confirmed
            else "source annotation coverage is not complete",
        ))

    for proposition_id in sorted(source_by_id.keys() & target_by_id.keys()):
        left, right = source_by_id[proposition_id], target_by_id[proposition_id]
        if (
            source.artifact_id == target.artifact_id
            and source.artifact_sha256 == target.artifact_sha256
            and (
                left.span.start != right.span.start
                or left.span.end != right.span.end
                or left.span.quote_sha256 != right.span.quote_sha256
            )
        ):
            findings.append(Finding(
                proposition_id, "span_alignment", "UNKNOWN",
                left.span.to_dict(), right.span.to_dict(),
                {"start": left.span.start, "end": left.span.end,
                 "quote_sha256": left.span.quote_sha256},
                {"start": right.span.start, "end": right.span.end,
                 "quote_sha256": right.span.quote_sha256},
                "same artifact has differing proposition spans; alignment needs review",
            ))
        for dimension in _DIMENSIONS:
            expected = left.dimension_value(dimension)
            actual = right.dimension_value(dimension)
            if expected is None or actual is None:
                status = "UNKNOWN"
                reason = "one or both annotations do not specify this dimension"
            elif expected == actual:
                status = "PASS"
                reason = "annotated values match"
            else:
                status = "FAIL"
                reason = "annotated values differ"
            findings.append(Finding(
                proposition_id, dimension, status,
                left.span.to_dict(), right.span.to_dict(), expected, actual, reason,
            ))

    if not findings:
        findings.append(Finding(
            None, "coverage", "UNKNOWN", None, None, None, None,
            "no propositions were available for comparison",
        ))

    statuses = {finding.status for finding in findings}
    overall = "FAIL" if "FAIL" in statuses else "UNKNOWN" if "UNKNOWN" in statuses else "PASS"
    report = {
        "schema": SCHEMA,
        "status": overall,
        "source": {
            "annotation_id": source.annotation_id,
            "annotation_ref": source.annotation_ref,
            "artifact_id": source.artifact_id,
            "artifact_sha256": source.artifact_sha256,
            "annotator_id": source.annotator_id,
            "method": source.method,
            "coverage": source.coverage,
        },
        "target": {
            "annotation_id": target.annotation_id,
            "annotation_ref": target.annotation_ref,
            "artifact_id": target.artifact_id,
            "artifact_sha256": target.artifact_sha256,
            "annotator_id": target.annotator_id,
            "method": target.method,
            "coverage": target.coverage,
        },
        "independence": "NOT_ESTABLISHED_BY_THIS_COMPARATOR",
        "coverage_assurance": "DECLARED_BY_ANNOTATOR_NOT_INDEPENDENTLY_VERIFIED",
        "findings": [finding.to_dict() for finding in findings],
    }
    # Fail closed if the report cannot be represented as canonical JSON.
    json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return report
