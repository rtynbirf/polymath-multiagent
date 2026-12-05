"""Nemoy Svidetel adapter: use the peer's real append and verification APIs."""
from __future__ import annotations
import hashlib
import importlib
import json
from typing import Any

MANDATORY_GATES = ("integrity", "possibility_coverage", "causality_local",
                   "complexity_consistency", "stability_lyapunov")

def _canonical_hash(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def finding_record(semantic_state, run_id, timestamp, engine_version="USE-0.2.0"):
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
    appended = nemoy_module.append_to_ledger(finding_record(semantic_state, run_id, timestamp))
    chain_ok, count, message = nemoy_module.verify_ledger()
    if not chain_ok:
        raise RuntimeError(f"Nemoy ledger verification failed: {message}")
    independent = checker.verify_statement(appended["detached_statement"])
    if not independent.get("valid_structure") or not independent.get("hash_ok"):
        raise RuntimeError(f"Independent statement verification failed: {independent}")
    return {"record": appended, "ledger": {"valid": chain_ok, "count": count, "message": message},
            "independent_statement_check": independent, "truth_attested": False}

def append_to_existing_ledger(semantic_state, run_id, timestamp, append_fn):
    """Compatibility entrypoint retained for existing 0.1.x callers."""
    return append_fn(finding_record(semantic_state, run_id, timestamp))
