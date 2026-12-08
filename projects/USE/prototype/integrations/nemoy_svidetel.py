"""USE -> rtynbirf/nemoy-svidetel integration (USE-002).

The witness receives a USE semantic *snapshot* as a DGF-NCG-shaped finding
record and appends it to an append-only sha256-chained JSONL ledger. It is a
witness, not a truth engine: receipt != truth, snapshot != attestation.

Backend resolution (honesty levels, per AGENTS.md):
  1. upstream  — the REAL ``nemoy_witness.append_to_ledger`` from a local
     clone of rtynbirf/nemoy-svidetel (env ``NEMOY_SVIDETEL_PATH`` or sibling
     clone auto-discovery). This is the repository-connected path.
  2. mirror    — ``integrations.witness_ledger.WitnessLedger``, a fallback
     implementing the pinned upstream chain mechanics byte-for-byte, for
     environments where the real repo is not importable.
  3. injected  — caller-supplied ``append_fn`` (contract testing only; this is
     NOT a repository connection and must not be reported as one).

Independent verification contract: the statement hash is computed exactly as
``branch_reconciliation.IndependentChecker`` does (canonical_hash over
{finding_id, result_type, participants, gates:[(name,status)]}), so produced
records are verifiable by the upstream checker without USE-specific code.
``use.core.digest`` and upstream ``canonical_hash`` were verified to produce
identical bytes for the same value (both sha256 over
json.dumps(ensure_ascii=False, sort_keys=True, separators=(',',':'))).
"""

from __future__ import annotations

import hashlib
import importlib
import json
import time
from typing import Any

from . import witness_ledger

ENGINE_VERSION = "USE-0.1.3"
LIMITATIONS = [
    "Snapshot is not truth attestation",
    "Receipt is not truth",
    "Completeness not implied",
]


def statement_hash(finding_id, result_type, participants, gates) -> str:
    """Hash of a detached statement, byte-compatible with upstream IndependentChecker."""
    from use.core import digest  # local import avoids cycles at module load

    return digest({
        "finding_id": finding_id,
        "result_type": result_type,
        "participants": list(participants),
        "gates": [[g["name"], g["status"]] for g in gates],
    })


def finding_record(semantic_state, run_id, timestamp, engine_version=ENGINE_VERSION, ledger_ok=None):
    """Build a witness finding from a USE semantic state.

    ledger_ok: None  -> ledger integrity UNKNOWN (no verification performed);
               True  -> USE hash-chain verified PASS before emission;
               False -> FAIL (record is still appended: append-only history
                        preserves failures, they are never erased).
    """
    gate_status = {None: "UNKNOWN", True: "PASS", False: "FAIL"}[ledger_ok]
    gates = [{"name": "ledger_integrity", "status": gate_status,
              "detail": "sha256-chain of USE event ledger; verify via nemoy-svidetel mechanics"}]
    mandatory = None if ledger_ok is None else bool(ledger_ok)
    s_hash = statement_hash(run_id, "USE_SEMANTIC_SNAPSHOT", ["USE"], gates)
    receipt = {
        "receipt_type": "USE-WITNESS-RECEIPT",
        "does_not_claim": "truth",
        "issued_at": timestamp,
        "ledger_head": semantic_state.get("ledger_head"),
    }
    return {
        "seq": 0,  # real seq is assigned by the ledger backend on append
        "timestamp": timestamp,
        "engine_version": engine_version,
        "finding_id": run_id,
        "result_type": "USE_SEMANTIC_SNAPSHOT",
        "participants": ["USE"],
        "basis": "evidence-linked semantic state",
        "all_mandatory_passed": mandatory,
        "gates": gates,
        "observation": semantic_state,
        "detached_statement": {
            "statement_type": "semantic_snapshot",
            "claim_count": len(semantic_state.get("claims", [])),
            "evidence_count": semantic_state.get("evidence_count", 0),
            "conflicts": semantic_state.get("conflicts", []),
            "statement_hash": s_hash,
            "receipt": receipt,
        },
        "limitations": list(LIMITATIONS),
    }


def append_to_existing_ledger(semantic_state, run_id, timestamp, append_fn, ledger_ok=None):
    """Append through a caller-injected append function (contract path only)."""
    return append_fn(finding_record(semantic_state, run_id, timestamp, ledger_ok=ledger_ok))


def resolve_backend(ledger_path=None):
    """Resolve the append backend: ('upstream', module) | ('mirror', WitnessLedger).

    Raises ValueError when no repository connection exists and no mirror path
    is given — silently falling back would misreport the connection level.
    """
    module = witness_ledger.load_upstream()
    if module is not None:
        return "upstream", module
    if ledger_path is not None:
        return "mirror", witness_ledger.WitnessLedger(ledger_path)
    raise ValueError(
        "No Nemoy backend: rtynbirf/nemoy-svidetel not importable "
        "(set NEMOY_SVIDETEL_PATH) and no mirror ledger_path provided. "
        "Contract-only append must go through append_fn explicitly."
    )


def append_snapshot(runtime, run_id=None, append_fn=None, ledger_path=None,
                    force_mirror=False, engine_version=ENGINE_VERSION):
    """Verify the runtime ledger, then emit and append one witness finding.

    force_mirror: explicitly choose the pinned mirror engine instead of the
    real upstream module (used by tests that must exercise the mirror even
    when the real repository is importable). The returned backend kind always
    records which engine actually received the record.
    Returns (backend_kind, appended_record, (ledger_ok, ledger_why)).
    """
    ok, why = runtime.ledger.verify()
    state = runtime.semantic_state()
    rid = run_id or f"use-{(state.get('ledger_head') or 'no-events')[:12]}"
    record = finding_record(state, rid, _utc_now(), engine_version=engine_version, ledger_ok=ok)
    if append_fn is not None:
        appended = append_fn(record)
        return "injected", appended, (ok, why)
    if force_mirror:
        if ledger_path is None:
            raise ValueError("force_mirror requires ledger_path")
        return "mirror", witness_ledger.WitnessLedger(ledger_path).append(record), (ok, why)
    kind, backend = resolve_backend(ledger_path)
    if kind == "upstream":
        appended = backend.append_to_ledger(record)
    else:
        appended = backend.append(record)
    return kind, appended, (ok, why)


def _utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --- direct peer path (PR #9/#10 line, preserved verbatim; renamed finding_record -> finding_record_dgf) ---

MANDATORY_GATES = ("integrity", "possibility_coverage", "causality_local",
                   "complexity_consistency", "stability_lyapunov")

def _canonical_hash(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def finding_record_dgf(semantic_state, run_id, timestamp, engine_version="USE-0.2.0"):
    """Build a Nemoy-compatible snapshot. USE does not claim Nemoy domain gates passed."""
    gates = [{"name": name, "status": "UNKNOWN",
              "detail": "Not evaluated for a USE semantic snapshot"}
             for name in MANDATORY_GATES]
    hash_body = {
        "finding_id": run_id, "result_type": "USE_SEMANTIC_SNAPSHOT",
        "participants": ["USE"],
        "gates": [(g["name"], g["status"]) for g in gates],
    }
    statement = {
        "statement_type": "USE-Semantic-Snapshot",
        "finding_id": run_id, "result_type": "USE_SEMANTIC_SNAPSHOT",
        "participants": ["USE"], "gates": gates,
        "contexts": [], "basis": "evidence-preserving semantic snapshot",
        "evidence": [],
        "limitations": ["Snapshot is an observation, not a truth attestation",
                        "UNKNOWN gates are not PASS", "Receipt proves registration only"],
        "all_mandatory_passed": False,
        "statement_hash": _canonical_hash(hash_body),
        "semantic_state": semantic_state,
    }
    receipt_body = {"statement_hash": statement["statement_hash"],
                    "engine_version": engine_version, "issued_at": timestamp}
    receipt = {"receipt_type": "USE-Registration-Receipt", **receipt_body,
               "does_not_claim": ["truth", "completeness", "authorization"],
               "receipt_hash": _canonical_hash(receipt_body)}
    return {
        "seq": 0, "timestamp": timestamp, "engine_version": engine_version,
        "finding_id": run_id, "result_type": "USE_SEMANTIC_SNAPSHOT",
        "participants": ["USE"], "basis": "evidence-preserving semantic snapshot",
        "all_mandatory_passed": False, "gates": gates, "observation": semantic_state,
        "detached_statement": {"statement": statement, "receipt": receipt},
        "limitations": statement["limitations"],
    }

def append_to_nemoy(semantic_state, run_id, timestamp, nemoy_module=None, checker=None):
    """Call Nemoy's writer, its chain verifier and the independent statement checker."""
    if nemoy_module is None:
        nemoy_module = importlib.import_module("nemoy_witness")
    if checker is None:
        checker_type = importlib.import_module("branch_reconciliation").IndependentChecker
        checker = checker_type()
    candidate = finding_record_dgf(semantic_state, run_id, timestamp)
    # The upstream writer is append-only but not idempotent. Reconcile by
    # stable finding_id and canonical statement hash before appending.
    reader = getattr(nemoy_module, "read_ledger", None)
    existing = reader() if callable(reader) else []
    matches = [item for item in existing if item.get("finding_id") == run_id]
    if matches:
        prior = matches[-1]
        prior_hash = ((prior.get("detached_statement") or {}).get("statement") or {}).get("statement_hash")
        candidate_hash = candidate["detached_statement"]["statement"]["statement_hash"]
        prior_observation = _canonical_hash(prior.get("observation", {}))
        candidate_observation = _canonical_hash(candidate.get("observation", {}))
        if prior_hash != candidate_hash or prior_observation != candidate_observation:
            raise RuntimeError("Nemoy finding_id already exists with different decision content")
        appended = prior
    else:
        appended = nemoy_module.append_to_ledger(candidate)
    chain_ok, count, message = nemoy_module.verify_ledger()
    if not chain_ok:
        raise RuntimeError(f"Nemoy ledger verification failed: {message}")
    independent = checker.verify_statement(appended["detached_statement"])
    if not independent.get("valid_structure") or not independent.get("hash_ok"):
        raise RuntimeError(f"Independent statement verification failed: {independent}")
    return {"record": appended, "ledger": {"valid": chain_ok, "count": count, "message": message},
            "independent_statement_check": independent, "truth_attested": False}
