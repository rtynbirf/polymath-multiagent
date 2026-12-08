"""Canonical SING-USE-001 §6.2 HumanChoice contract validation.

This module is deliberately strict and side-effect free. It validates the
human-authored event against the exact immutable ReviewPackage before any
adapter may persist or forward it. Actor identity is supplied by the
authenticated Singulyar session, never trusted from the request body.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

SCHEMA = "singulyar.review.choice/1"
EVENT_TYPE = "com.rtynbirf.singulyar.review.choice.v1"
ACTIONS = frozenset({
    "ACCEPT_CANDIDATE", "EDIT_CANDIDATE", "REJECT_CANDIDATE",
    "REQUEST_ALTERNATIVE", "MARK_AMBIGUOUS", "DEFER",
})
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REQUIRED = frozenset({
    "schema", "choice_id", "review_id", "review_revision", "run_id",
    "source_evidence_id", "source_sha256", "action", "candidate_id",
    "candidate_sha256", "edited_text_evidence_id", "actor_ref",
    "context_refs", "rationale", "idempotency_key", "occurred_at",
})


class HumanChoiceContractError(ValueError):
    pass


def _nonempty(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HumanChoiceContractError(f"{field} must be a non-empty string")
    return value


def _hash(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise HumanChoiceContractError(f"{field} must be a lowercase SHA-256")
    return value


def _timestamp(value: Any) -> str:
    _nonempty(value, "occurred_at")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HumanChoiceContractError("occurred_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise HumanChoiceContractError("occurred_at must include an explicit UTC offset")
    return value


def validate_human_choice(envelope: Any, package: dict, *, authenticated_actor_ref: str) -> dict:
    """Validate all §6.2 fields and exact source/candidate lineage."""
    if not isinstance(envelope, dict):
        raise HumanChoiceContractError("choice must be a JSON object")
    missing = _REQUIRED - set(envelope)
    unknown = set(envelope) - _REQUIRED
    if missing or unknown:
        raise HumanChoiceContractError(
            f"contract fields mismatch; missing={sorted(missing)}, unknown={sorted(unknown)}"
        )
    if envelope["schema"] != SCHEMA:
        raise HumanChoiceContractError("unsupported HumanChoice schema")
    for field in ("choice_id", "review_id", "run_id", "source_evidence_id",
                  "candidate_id", "idempotency_key"):
        _nonempty(envelope[field], field)
    if type(envelope["review_revision"]) is not int or envelope["review_revision"] < 1:
        raise HumanChoiceContractError("review_revision must be a positive integer")
    if envelope["action"] not in ACTIONS:
        raise HumanChoiceContractError("unsupported canonical HumanChoice action")
    source_hash = _hash(envelope["source_sha256"], "source_sha256")
    candidate_hash = _hash(envelope["candidate_sha256"], "candidate_sha256")
    if envelope["actor_ref"] != authenticated_actor_ref:
        raise HumanChoiceContractError("actor_ref does not match authenticated Singulyar identity")
    refs = envelope["context_refs"]
    if not isinstance(refs, list) or any(not isinstance(x, str) or not x.strip() for x in refs):
        raise HumanChoiceContractError("context_refs must be an array of non-empty references")
    if envelope["rationale"] is not None and not isinstance(envelope["rationale"], str):
        raise HumanChoiceContractError("rationale must be a string or null")
    if envelope["edited_text_evidence_id"] is not None:
        _nonempty(envelope["edited_text_evidence_id"], "edited_text_evidence_id")
    if envelope["action"] == "EDIT_CANDIDATE" and envelope["edited_text_evidence_id"] is None:
        raise HumanChoiceContractError("EDIT_CANDIDATE requires separately registered edited-text evidence")
    if envelope["action"] != "EDIT_CANDIDATE" and envelope["edited_text_evidence_id"] is not None:
        raise HumanChoiceContractError("edited_text_evidence_id is only valid for EDIT_CANDIDATE")
    _timestamp(envelope["occurred_at"])

    if envelope["review_id"] != package["review_id"]:
        raise HumanChoiceContractError("review_id does not match ReviewPackage")
    if envelope["review_revision"] != package["review_revision"]:
        raise HumanChoiceContractError("review_revision does not match ReviewPackage")
    if envelope["run_id"] != package["run_id"]:
        raise HumanChoiceContractError("run_id does not match ReviewPackage")
    source = package["source"]
    if (envelope["source_evidence_id"], source_hash) != (source["evidence_id"], source["sha256"]):
        raise HumanChoiceContractError("source evidence identity/hash does not match ReviewPackage")
    candidates = {item["candidate_id"]: item for item in package["candidates"]}
    candidate = candidates.get(envelope["candidate_id"])
    if candidate is None or candidate["sha256"] != candidate_hash:
        raise HumanChoiceContractError("candidate identity/hash is absent from or differs from ReviewPackage")
    if envelope["action"] not in package["allowed_actions"]:
        raise HumanChoiceContractError("action is not allowed by ReviewPackage")
    return dict(envelope)
