"""USE-055: human review package projected from recorded transformation receipts.

The review package is the hand-off artifact between the USE transformation
pipeline and a human reviewer (Singulyar review UI). It is a pure projection
of recorded facts:

- every candidate is built verbatim from a ``ProcessingReceipt`` (the recorded
  transformation fact, which carries ``processor_version``) and from the
  evidence the pipeline recorded in the ledger and CAS;
- the builder cross-checks the durable ledger before any candidate is
  accepted: ledger refresh, recorded evidence, content-hash equality and
  ``derived_from`` provenance;
- the wire shape is the Singulyar TZ (SING-USE-001 §6.1) contract verbatim,
  schema ``singulyar.review.request/1``. Top-level keys are exactly
  ``schema``, ``review_id``, ``review_revision``, ``run_id``, ``source``,
  ``candidates``, ``allowed_actions`` plus the additive TZ §5.6 contents
  (``audit_ref``, ``corpus_refs``, ``sync_refs``, ``warnings``, ``unknowns``,
  ``counterexamples``, ``audit_rows``, ``evaluation_records``,
  ``expires_at``, ``authorization_scope``); ``None`` optionals are omitted
  from the wire, never serialized as ``null``;
- ``from_dict`` keeps the ``additionalProperties: false`` discipline of the
  JSON schema: unknown keys — top-level, source or candidate — are rejected;
- ``REOPEN`` is deliberately not part of the initial package: the reviewer is
  offered exactly the six canonical actions below. Re-opening a decided
  revision is a consumer-side flow (USE-054), never an offered initial action;
- delivery goes only through the durable outbox as a CloudEvents 1.0 event
  (``com.rtynbirf.singulyar.review.request.v1``).

USE-054 consumer mapping (trivial rename; canonical wire → consumer shape
``{"review_id", "review_revision", "source_evidence_id", "source_sha256",
"candidates": [{"candidate_id", "sha256"}]}``):

    review_id                  -> review_id
    review_revision            -> review_revision
    source.evidence_id         -> source_evidence_id
    source.sha256              -> source_sha256
    candidates[i].candidate_id -> candidates[i].candidate_id
    candidates[i].sha256       -> candidates[i].sha256

Warnings and unknowns are opaque data. An instruction-like string inside a
warning is carried verbatim and never parsed, obeyed or acted upon: the
package describes recorded transformations, it does not choose for the human.
Nothing in this module performs a review action; it only offers the recorded
alternatives and the actions the reviewer may take.
"""
from __future__ import annotations

import copy
import json
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .core import USE
from .processors import ProcessingReceipt
from .transport import validate_cloudevent

REVIEW_REQUEST_SCHEMA = "singulyar.review.request/1"
REVIEW_REQUEST_EVENT_TYPE = "com.rtynbirf.singulyar.review.request.v1"
_REVIEW_REQUEST_SOURCE = "urn:use:singulyar-review"

# TZ §6.1 canonical action vocabulary, verbatim. The initial package offers
# exactly these six actions; performing them is the reviewer's decision, never
# this module's. Extending the set is an explicit additive change of the
# review contract; REOPEN is not in it.
REVIEW_ALLOWED_ACTIONS = frozenset({
    "ACCEPT_CANDIDATE",
    "EDIT_CANDIDATE",
    "REJECT_CANDIDATE",
    "REQUEST_ALTERNATIVE",
    "MARK_AMBIGUOUS",
    "DEFER",
})

# TZ honesty rule: a missing fact stays absent or becomes explicit UNKNOWN.
_EXPLICIT_UNKNOWN = "UNKNOWN"

_TIME_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_SHA256_HEX_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas" / "singulyar-review-request.schema.json"
)

_CANDIDATE_REQUIRED = (
    "candidate_id",
    "evidence_id",
    "sha256",
    "target_language",
    "processor_id",
    "processor_version",
    "evaluation_refs",
)
_CANDIDATE_OPTIONAL = ("alignment_ref",)
_PACKAGE_REQUIRED = (
    "schema",
    "review_id",
    "review_revision",
    "run_id",
    "source",
    "candidates",
    "allowed_actions",
)
_PACKAGE_OPTIONAL = (
    "audit_ref",
    "corpus_refs",
    "sync_refs",
    "warnings",
    "unknowns",
    "counterexamples",
    "audit_rows",
    "evaluation_records",
    "expires_at",
    "authorization_scope",
    "authorization",
)
_SOURCE_REQUIRED = ("evidence_id", "sha256")
_SOURCE_OPTIONAL = ("language", "edition_ref")
_STRING_LIST_OPTIONALS = ("corpus_refs", "sync_refs", "warnings", "unknowns")
_OBJECT_LIST_OPTIONALS = ("counterexamples", "audit_rows", "evaluation_records")


class ReviewPackageError(ValueError):
    """Raised when a review package would misstate the recorded evidence."""


def _utcnow() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _require_object(value: Any, name: str) -> None:
    if not isinstance(value, dict):
        raise ReviewPackageError(f"{name} must be a JSON object")


def _require_non_empty_str(value: Any, name: str) -> None:
    if not isinstance(value, str) or not value:
        raise ReviewPackageError(f"{name} must be a non-empty string")


def _require_hash(value: Any, name: str) -> None:
    _require_non_empty_str(value, name)
    if not _SHA256_HEX_PATTERN.fullmatch(value):
        raise ReviewPackageError(f"{name} must be 64 lowercase hex characters")


def _require_timestamp(value: Any, name: str) -> None:
    _require_non_empty_str(value, name)
    if not _TIME_PATTERN.fullmatch(value):
        raise ReviewPackageError(f"{name} must be an RFC3339 UTC 'Z' timestamp")


def _require_string_list(value: Any, name: str) -> None:
    if not isinstance(value, (list, tuple)) or not all(isinstance(item, str) for item in value):
        raise ReviewPackageError(f"{name} must be a list of strings")


def _require_object_list(value: Any, name: str) -> None:
    if not isinstance(value, (list, tuple)) or not all(isinstance(item, dict) for item in value):
        raise ReviewPackageError(f"{name} must be a list of JSON objects")


def _require_revision(value: Any, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ReviewPackageError(f"{name} must be an integer >= 1")


@dataclass(frozen=True)
class ReviewCandidate:
    """One recorded transformation alternative offered to the reviewer.

    Frozen by design: a candidate is a fact about recorded evidence, not a
    mutable working object. ``sha256`` is validated as 64 lowercase hex
    characters at construction so a package can never carry a broken hash.
    ``derived_from`` and ``media_type`` are recorded facts kept off the wire
    (the canonical TZ §6.1 candidate has no such keys); they exist so
    ``ReviewPackageBuilder.build`` can cross-check the candidate against the
    durable ledger, and ``from_dict`` leaves them ``None``.
    """

    candidate_id: str
    evidence_id: str
    sha256: str
    target_language: str
    processor_id: str
    processor_version: str
    evaluation_refs: tuple[str, ...] = ()
    alignment_ref: str | None = None
    # Internal recorded facts, never serialized; used for ledger cross-checks.
    derived_from: str | None = None
    media_type: str | None = None

    def __post_init__(self) -> None:
        for name in (
            "candidate_id",
            "evidence_id",
            "target_language",
            "processor_id",
            "processor_version",
        ):
            _require_non_empty_str(getattr(self, name), f"candidate {name}")
        _require_hash(self.sha256, "candidate sha256")
        _require_string_list(self.evaluation_refs, "candidate evaluation_refs")
        if self.alignment_ref is not None:
            _require_non_empty_str(self.alignment_ref, "candidate alignment_ref")
        for name in ("derived_from", "media_type"):
            if getattr(self, name) is not None:
                _require_non_empty_str(getattr(self, name), f"candidate {name}")

    def to_dict(self) -> dict:
        """TZ §6.1 candidate shape; optional keys are omitted when unset."""
        out = {
            "candidate_id": self.candidate_id,
            "evidence_id": self.evidence_id,
            "sha256": self.sha256,
            "target_language": self.target_language,
            "processor_id": self.processor_id,
            "processor_version": self.processor_version,
            "evaluation_refs": list(self.evaluation_refs),
        }
        if self.alignment_ref is not None:
            out["alignment_ref"] = self.alignment_ref
        return out

    @classmethod
    def from_dict(cls, data: dict) -> ReviewCandidate:
        """Strict reconstruction: unknown or missing keys are rejected."""
        _require_object(data, "candidate")
        keys = set(data)
        missing = sorted(set(_CANDIDATE_REQUIRED) - keys)
        unknown = sorted(keys - set(_CANDIDATE_REQUIRED) - set(_CANDIDATE_OPTIONAL))
        if missing:
            raise ReviewPackageError(f"candidate is missing fields: {missing}")
        if unknown:
            raise ReviewPackageError(f"candidate has unknown fields: {unknown}")
        _require_string_list(data["evaluation_refs"], "candidate evaluation_refs")
        if data.get("alignment_ref") is not None:
            _require_non_empty_str(data["alignment_ref"], "candidate alignment_ref")
        return cls(
            candidate_id=data["candidate_id"],
            evidence_id=data["evidence_id"],
            sha256=data["sha256"],
            target_language=data["target_language"],
            processor_id=data["processor_id"],
            processor_version=data["processor_version"],
            evaluation_refs=tuple(data["evaluation_refs"]),
            alignment_ref=data.get("alignment_ref"),
        )


def _validate_source(source: dict) -> None:
    _require_object(source, "source")
    keys = set(source)
    missing = sorted(set(_SOURCE_REQUIRED) - keys)
    unknown = sorted(keys - set(_SOURCE_REQUIRED) - set(_SOURCE_OPTIONAL))
    if missing:
        raise ReviewPackageError(f"source is missing fields: {missing}")
    if unknown:
        raise ReviewPackageError(f"source has unknown fields: {unknown}")
    _require_non_empty_str(source["evidence_id"], "source evidence_id")
    _require_hash(source["sha256"], "source sha256")
    for name in _SOURCE_OPTIONAL:
        if source.get(name) is not None:
            _require_non_empty_str(source[name], f"source {name}")


@dataclass(frozen=True)
class ReviewAuthorization:
    """Immutable, versioned audience policy bound into the ReviewPackage hash."""

    reviewer_subjects: tuple[str, ...]
    schema: str = "singulyar.review.authorization/1"

    def __post_init__(self) -> None:
        if self.schema != "singulyar.review.authorization/1":
            raise ReviewPackageError("unsupported review authorization policy")
        if (
            not isinstance(self.reviewer_subjects, tuple)
            or not self.reviewer_subjects
            or len(self.reviewer_subjects) > 100
        ):
            raise ReviewPackageError(
                "authorization reviewer_subjects must contain 1 to 100 subjects"
            )
        if any(
            not isinstance(subject, str)
            or not subject
            or subject != subject.strip()
            or len(subject) > 256
            for subject in self.reviewer_subjects
        ):
            raise ReviewPackageError(
                "authorization reviewer_subjects must contain trimmed strings up to 256 chars"
            )
        if len(set(self.reviewer_subjects)) != len(self.reviewer_subjects):
            raise ReviewPackageError("authorization reviewer_subjects must be unique")
        object.__setattr__(self, "reviewer_subjects", tuple(sorted(self.reviewer_subjects)))

    def to_dict(self) -> dict:
        return {"schema": self.schema, "reviewer_subjects": list(self.reviewer_subjects)}

    @classmethod
    def from_dict(cls, data: Any) -> "ReviewAuthorization":
        _require_object(data, "authorization")
        if set(data) != {"schema", "reviewer_subjects"}:
            raise ReviewPackageError(
                "authorization fields must be exactly schema and reviewer_subjects"
            )
        if data.get("schema") != "singulyar.review.authorization/1":
            raise ReviewPackageError("unsupported review authorization policy")
        subjects = data.get("reviewer_subjects")
        if not isinstance(subjects, list) or not subjects:
            raise ReviewPackageError("authorization reviewer_subjects must be a non-empty list")
        return cls(reviewer_subjects=tuple(subjects), schema=data["schema"])


@dataclass(frozen=True)
class ReviewPackage:
    """Frozen TZ §6.1 review request; to_dict/from_dict are the wire contract.

    Canonical wire ordering is enforced at construction: ``allowed_actions``
    and reviewer subjects are sorted and candidates are sorted by
    ``candidate_id`` so the projection is byte-stable for identical facts.
    The immutable ``authorization`` audience is separate from the optional
    resource/content ``authorization_scope`; live registration requires an audience.
    """

    review_id: str
    review_revision: int
    run_id: str
    source: dict
    candidates: tuple[ReviewCandidate, ...]
    allowed_actions: tuple[str, ...]
    audit_ref: str | None = None
    corpus_refs: tuple[str, ...] | None = None
    sync_refs: tuple[str, ...] | None = None
    warnings: tuple[str, ...] | None = None
    unknowns: tuple[str, ...] | None = None
    counterexamples: tuple[dict, ...] | None = None
    audit_rows: tuple[dict, ...] | None = None
    evaluation_records: tuple[dict, ...] | None = None
    expires_at: str | None = None
    authorization_scope: str | None = None
    authorization: ReviewAuthorization | None = None

    def __post_init__(self) -> None:
        _require_non_empty_str(self.review_id, "review_id")
        _require_revision(self.review_revision, "review_revision")
        _require_non_empty_str(self.run_id, "run_id")
        _validate_source(self.source)
        if not isinstance(self.candidates, tuple) or not all(
            isinstance(candidate, ReviewCandidate) for candidate in self.candidates
        ):
            raise ReviewPackageError("candidates must be a tuple of ReviewCandidate")
        candidate_ids = [candidate.candidate_id for candidate in self.candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ReviewPackageError("review package has duplicate candidate_id values")
        if not isinstance(self.allowed_actions, tuple) or not self.allowed_actions:
            raise ReviewPackageError("allowed_actions must be a non-empty tuple")
        _require_string_list(self.allowed_actions, "allowed_actions")
        outside = sorted(set(self.allowed_actions) - REVIEW_ALLOWED_ACTIONS)
        if outside:
            raise ReviewPackageError(f"allowed_actions outside the review contract: {outside}")
        if len(self.allowed_actions) != len(set(self.allowed_actions)):
            raise ReviewPackageError("allowed_actions contains duplicates")
        if self.audit_ref is not None:
            _require_non_empty_str(self.audit_ref, "audit_ref")
        for name in _STRING_LIST_OPTIONALS:
            if getattr(self, name) is not None:
                _require_string_list(getattr(self, name), name)
        for name in _OBJECT_LIST_OPTIONALS:
            if getattr(self, name) is not None:
                _require_object_list(getattr(self, name), name)
        if self.expires_at is not None:
            _require_timestamp(self.expires_at, "expires_at")
        if self.authorization_scope is not None:
            _require_non_empty_str(self.authorization_scope, "authorization_scope")
        if self.authorization is not None and not isinstance(
            self.authorization, ReviewAuthorization
        ):
            raise ReviewPackageError("authorization must be a ReviewAuthorization")
        # Canonical ordering (frozen dataclass: explicit in-place freeze).
        object.__setattr__(self, "allowed_actions", tuple(sorted(self.allowed_actions)))
        object.__setattr__(
            self,
            "candidates",
            tuple(sorted(self.candidates, key=lambda candidate: candidate.candidate_id)),
        )

    def to_dict(self) -> dict:
        """TZ §6.1 wire shape: nested source, sorted actions, no None optionals."""
        out = {
            "schema": REVIEW_REQUEST_SCHEMA,
            "review_id": self.review_id,
            "review_revision": self.review_revision,
            "run_id": self.run_id,
            "source": copy.deepcopy(self.source),
            "candidates": [candidate.to_dict() for candidate in self.candidates],
            "allowed_actions": list(self.allowed_actions),
        }
        if self.audit_ref is not None:
            out["audit_ref"] = self.audit_ref
        for name in _STRING_LIST_OPTIONALS:
            value = getattr(self, name)
            if value is not None:
                out[name] = list(value)
        for name in _OBJECT_LIST_OPTIONALS:
            value = getattr(self, name)
            if value is not None:
                out[name] = [copy.deepcopy(item) for item in value]
        if self.expires_at is not None:
            out["expires_at"] = self.expires_at
        if self.authorization_scope is not None:
            out["authorization_scope"] = self.authorization_scope
        if self.authorization is not None:
            out["authorization"] = self.authorization.to_dict()
        return out

    @classmethod
    def from_dict(cls, data: dict) -> ReviewPackage:
        """Strict reconstruction: unknown/missing keys and bad values rejected.

        ``additionalProperties: false`` discipline: any top-level, source or
        candidate key outside the TZ §6.1 vocabulary is rejected. An empty
        candidate list is honest (nothing pending review) and is kept empty;
        no placeholder candidate is invented.
        """
        _require_object(data, "review package")
        if data.get("schema") != REVIEW_REQUEST_SCHEMA:
            raise ReviewPackageError(
                f"unsupported review request schema: {data.get('schema')!r}"
            )
        keys = set(data)
        missing = sorted(set(_PACKAGE_REQUIRED) - keys)
        unknown = sorted(keys - set(_PACKAGE_REQUIRED) - set(_PACKAGE_OPTIONAL))
        if missing:
            raise ReviewPackageError(f"review package is missing fields: {missing}")
        if unknown:
            raise ReviewPackageError(f"review package has unknown fields: {unknown}")
        _require_revision(data["review_revision"], "review_revision")
        if not isinstance(data["candidates"], list):
            raise ReviewPackageError("candidates must be a list")
        _require_string_list(data["allowed_actions"], "allowed_actions")
        if not data["allowed_actions"]:
            raise ReviewPackageError("allowed_actions must not be empty")
        for name in _STRING_LIST_OPTIONALS:
            if data.get(name) is not None:
                _require_string_list(data[name], name)
        for name in _OBJECT_LIST_OPTIONALS:
            if data.get(name) is not None:
                _require_object_list(data[name], name)
        if data.get("audit_ref") is not None:
            _require_non_empty_str(data["audit_ref"], "audit_ref")
        if data.get("expires_at") is not None:
            _require_timestamp(data["expires_at"], "expires_at")
        if data.get("authorization_scope") is not None:
            _require_non_empty_str(data["authorization_scope"], "authorization_scope")
        authorization = (
            ReviewAuthorization.from_dict(data["authorization"])
            if data.get("authorization") is not None else None
        )
        candidates = tuple(ReviewCandidate.from_dict(item) for item in data["candidates"])
        return cls(
            review_id=data["review_id"],
            review_revision=data["review_revision"],
            run_id=data["run_id"],
            source=copy.deepcopy(data["source"]),
            candidates=candidates,
            allowed_actions=tuple(data["allowed_actions"]),
            audit_ref=data.get("audit_ref"),
            **{
                name: (tuple(data[name]) if data.get(name) is not None else None)
                for name in _STRING_LIST_OPTIONALS + _OBJECT_LIST_OPTIONALS
            },
            expires_at=data.get("expires_at"),
            authorization_scope=data.get("authorization_scope"),
            authorization=authorization,
        )


class ReviewPackageBuilder:
    """Project ProcessingReceipts into a review package; never invent facts.

    Each candidate is filled verbatim from the receipt (the recorded
    transformation fact, including ``processor_version``) plus the recorded
    evidence facts (target language, media type, warnings). The ledger is
    refreshed and the candidate is cross-checked on insert and again on
    ``build()``: unrecorded evidence, hash mismatch and missing/foreign
    ``derived_from`` provenance are rejected instead of silently packaged.

    Recorded warnings/unknowns are aggregated at package level (TZ §5.6
    contents) in first-seen order. A candidate target language that was never
    recorded stays explicit ``UNKNOWN`` — never an invented language tag.
    """

    def __init__(self, runtime: USE) -> None:
        if not isinstance(runtime, USE):
            raise ReviewPackageError("builder needs the USE runtime for ledger cross-checks")
        self.runtime = runtime
        self._candidates: list[ReviewCandidate] = []
        self._warnings: list[str] = []
        self._unknowns: list[str] = []
        self._source_evidence_id: str | None = None
        self._source_content_hash: str | None = None

    def _refresh(self) -> None:
        if self.runtime.ledger.path is not None:
            self.runtime.refresh()

    def _crosscheck(self, candidate: ReviewCandidate) -> None:
        self._refresh()
        output = self.runtime.evidence.get(candidate.evidence_id)
        if output is None:
            raise ReviewPackageError(
                f"output evidence is not recorded: {candidate.evidence_id}"
            )
        if output.content_hash != candidate.sha256:
            raise ReviewPackageError(
                f"output content hash mismatch for {candidate.evidence_id}"
            )
        if candidate.media_type is not None and output.media_type != candidate.media_type:
            raise ReviewPackageError(
                f"candidate media_type does not match recorded evidence for {candidate.evidence_id}"
            )
        context = self.runtime.context.get(candidate.evidence_id) or {}
        derived_from = context.get("derived_from")
        if not isinstance(derived_from, str) or not derived_from:
            raise ReviewPackageError(
                f"output evidence has no derived_from provenance: {candidate.evidence_id}"
            )
        if candidate.derived_from is not None and derived_from != candidate.derived_from:
            raise ReviewPackageError(
                f"derived_from does not match the recorded provenance for {candidate.evidence_id}"
            )

    def _record_source(self, receipt: ProcessingReceipt) -> None:
        if self._source_evidence_id is None:
            self._source_evidence_id = receipt.source_evidence_id
            self._source_content_hash = receipt.source_content_hash
        elif (
            receipt.source_evidence_id,
            receipt.source_content_hash,
        ) != (self._source_evidence_id, self._source_content_hash):
            raise ReviewPackageError(
                "one review package must cover a single source artifact"
            )

    def _remember_advisories(self, warnings: Any, unknowns: Any) -> None:
        # Package-level TZ §5.6 contents: distinct recorded facts, first-seen
        # order, strings carried verbatim (opaque data, never parsed).
        for item in warnings:
            if item not in self._warnings:
                self._warnings.append(item)
        for item in unknowns:
            if item not in self._unknowns:
                self._unknowns.append(item)

    def candidate_from_receipt(
        self,
        receipt: ProcessingReceipt,
        *,
        warnings: list[str] | tuple[str, ...] | None = None,
        unknowns: list[str] | tuple[str, ...] | None = None,
    ) -> ReviewCandidate:
        """Fill a candidate verbatim from a receipt and its recorded evidence.

        ``warnings``/``unknowns`` default to the recorded context values;
        explicit values are carried verbatim (they are opaque data).
        """
        if not isinstance(receipt, ProcessingReceipt):
            raise ReviewPackageError("candidate_from_receipt expects a ProcessingReceipt")
        self._refresh()
        output = self.runtime.evidence.get(receipt.output_evidence_id)
        if output is None:
            raise ReviewPackageError(
                f"output evidence is not recorded: {receipt.output_evidence_id}"
            )
        if output.content_hash != receipt.output_content_hash:
            raise ReviewPackageError(
                f"output content hash mismatch for {receipt.output_evidence_id}"
            )
        context = self.runtime.context.get(receipt.output_evidence_id) or {}
        derived_from = context.get("derived_from")
        if not isinstance(derived_from, str) or not derived_from:
            raise ReviewPackageError(
                f"output evidence has no derived_from provenance: {receipt.output_evidence_id}"
            )
        if derived_from != receipt.source_evidence_id:
            raise ReviewPackageError(
                f"derived_from does not match the receipt source for {receipt.output_evidence_id}"
            )
        if warnings is None:
            warnings = tuple(context.get("warnings") or ())
        if unknowns is None:
            unknowns = tuple(context.get("unknowns") or ())
        _require_string_list(warnings, "warnings")
        _require_string_list(unknowns, "unknowns")
        target_language = context.get("target_language") or context.get("language")
        if not isinstance(target_language, str) or not target_language:
            target_language = _EXPLICIT_UNKNOWN
        candidate = ReviewCandidate(
            candidate_id=f"candidate-{receipt.output_evidence_id}",
            evidence_id=receipt.output_evidence_id,
            sha256=receipt.output_content_hash,
            target_language=target_language,
            processor_id=receipt.processor_id,
            processor_version=receipt.processor_version,
            evaluation_refs=(),
            alignment_ref=None,
            derived_from=receipt.source_evidence_id,
            media_type=output.media_type,
        )
        self._record_source(receipt)
        self._remember_advisories(warnings, unknowns)
        self._candidates.append(candidate)
        return candidate

    def add_candidate(self, candidate: ReviewCandidate) -> ReviewCandidate:
        """Append an explicitly constructed candidate (cross-checked at build)."""
        if not isinstance(candidate, ReviewCandidate):
            raise ReviewPackageError("add_candidate expects a ReviewCandidate")
        self._candidates.append(candidate)
        return candidate

    def build(
        self,
        *,
        run_id: str,
        review_id: str | None = None,
        review_revision: int = 1,
        audit_ref: str | None = None,
        corpus_refs: Any = None,
        sync_refs: Any = None,
        counterexamples: Any = None,
        audit_rows: Any = None,
        evaluation_records: Any = None,
        allowed_actions: Any = None,
        expires_at: str | None = None,
        authorization_scope: str | None = None,
        authorized_reviewer_subjects: Any = None,
    ) -> ReviewPackage:
        """Freeze the accumulated candidates into the TZ §6.1 wire contract.

        ``run_id`` must come from the caller's orchestration run: correlation
        identifiers are never invented here. ``review_revision`` is the initial
        package revision (1); a re-issued package bumps it explicitly.
        Live review packages must pass explicit ``authorized_reviewer_subjects``
        from the trusted Singulyar assignment; the builder never guesses a reviewer.
        """
        _require_non_empty_str(run_id, "run_id")
        if review_id is not None:
            _require_non_empty_str(review_id, "review_id")
        _require_revision(review_revision, "review_revision")
        if audit_ref is not None:
            _require_non_empty_str(audit_ref, "audit_ref")
        for name, value in (
            ("corpus_refs", corpus_refs),
            ("sync_refs", sync_refs),
        ):
            if value is not None:
                _require_string_list(value, name)
        for name, value in (
            ("counterexamples", counterexamples),
            ("audit_rows", audit_rows),
            ("evaluation_records", evaluation_records),
        ):
            if value is not None:
                _require_object_list(value, name)
        if expires_at is not None:
            _require_timestamp(expires_at, "expires_at")
        if authorization_scope is not None:
            _require_non_empty_str(authorization_scope, "authorization_scope")
        if authorized_reviewer_subjects is not None:
            _require_string_list(authorized_reviewer_subjects, "authorized_reviewer_subjects")
            if not authorized_reviewer_subjects:
                raise ReviewPackageError("authorized_reviewer_subjects must not be empty")
        if not self._candidates:
            raise ReviewPackageError(
                "review package has no candidates; refusing to invent one"
            )
        # Deterministic candidate identity: candidate-<evidence_id>.
        for candidate in self._candidates:
            expected = f"candidate-{candidate.evidence_id}"
            if candidate.candidate_id != expected:
                raise ReviewPackageError(
                    f"candidate_id must be {expected!r}, got {candidate.candidate_id!r}"
                )
        for candidate in self._candidates:
            self._crosscheck(candidate)
        source_evidence = self.runtime.evidence.get(self._source_evidence_id)
        if source_evidence is None:
            raise ReviewPackageError(
                f"source evidence is not recorded: {self._source_evidence_id}"
            )
        if source_evidence.content_hash != self._source_content_hash:
            raise ReviewPackageError(
                f"source content hash mismatch for {self._source_evidence_id}"
            )
        source_context = self.runtime.context.get(self._source_evidence_id) or {}
        source = {
            "evidence_id": self._source_evidence_id,
            "sha256": self._source_content_hash,
        }
        source_language = source_context.get("language_hint") or source_context.get("language")
        if isinstance(source_language, str) and source_language:
            source["language"] = source_language
        if isinstance(source_evidence.source_ref, str) and source_evidence.source_ref:
            # The exact recorded reference of the source artifact (TZ §5.6).
            source["edition_ref"] = source_evidence.source_ref
        if allowed_actions is None:
            actions: tuple[str, ...] = tuple(sorted(REVIEW_ALLOWED_ACTIONS))
        else:
            _require_string_list(allowed_actions, "allowed_actions")
            if not allowed_actions:
                raise ReviewPackageError("allowed_actions must not be empty")
            actions = tuple(allowed_actions)
        return ReviewPackage(
            review_id=review_id or uuid.uuid4().hex,
            review_revision=review_revision,
            run_id=run_id,
            source=source,
            candidates=tuple(self._candidates),
            allowed_actions=actions,
            audit_ref=audit_ref,
            corpus_refs=tuple(corpus_refs) if corpus_refs is not None else None,
            sync_refs=tuple(sync_refs) if sync_refs is not None else None,
            warnings=tuple(self._warnings) if self._warnings else None,
            unknowns=tuple(self._unknowns) if self._unknowns else None,
            counterexamples=(
                tuple(counterexamples) if counterexamples is not None else None
            ),
            audit_rows=tuple(audit_rows) if audit_rows is not None else None,
            evaluation_records=(
                tuple(evaluation_records) if evaluation_records is not None else None
            ),
            expires_at=expires_at,
            authorization_scope=authorization_scope,
            authorization=(
                ReviewAuthorization(tuple(authorized_reviewer_subjects))
                if authorized_reviewer_subjects is not None else None
            ),
        )


def build_review_envelope(
    package: ReviewPackage,
    *,
    source: str = _REVIEW_REQUEST_SOURCE,
    event_id: str | None = None,
) -> dict:
    """Wrap a review package in a CloudEvents 1.0 structured-mode envelope.

    ``dataschema`` names the review request schema and ``time`` is the
    emission timestamp; both are validated together with the core CloudEvents
    attributes via ``transport.validate_cloudevent``.
    """
    if not isinstance(package, ReviewPackage):
        raise ReviewPackageError("build_review_envelope expects a ReviewPackage")
    _require_non_empty_str(source, "envelope source")
    if event_id is not None:
        _require_non_empty_str(event_id, "event_id")
    event = {
        "specversion": "1.0",
        "id": event_id or str(uuid.uuid4()),
        "source": source,
        "type": REVIEW_REQUEST_EVENT_TYPE,
        "subject": package.review_id,
        "time": _utcnow(),
        "datacontenttype": "application/json",
        "dataschema": REVIEW_REQUEST_SCHEMA,
        "data": package.to_dict(),
    }
    errors = validate_cloudevent(event)
    if errors:
        raise ReviewPackageError(f"invalid review CloudEvent: {errors}")
    _require_timestamp(event["time"], "envelope time")
    if event["dataschema"] != REVIEW_REQUEST_SCHEMA:
        raise ReviewPackageError("envelope dataschema must name the review request schema")
    if event["data"].get("schema") != REVIEW_REQUEST_SCHEMA:
        raise ReviewPackageError("envelope data must carry the review request schema")
    return copy.deepcopy(event)


def deliver_review_package(
    outbox: Any,
    package: ReviewPackage,
    *,
    source: str = _REVIEW_REQUEST_SOURCE,
) -> str:
    """Enqueue the review request on the durable outbox (at-least-once).

    Delivery itself is delegated to ``FileOutboxTransport.publish``; this
    module never sends anything directly.
    """
    publish = getattr(outbox, "publish", None)
    if not callable(publish):
        raise ReviewPackageError("outbox must expose publish(event) -> str")
    return publish(build_review_envelope(package, source=source))


def load_review_package_schema() -> dict:
    """Load the JSON Schema describing the TZ §6.1 wire shape."""
    return json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
