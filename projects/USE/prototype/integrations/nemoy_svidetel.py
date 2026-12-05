"""Live adapter for nemoy-svidetel's append-only witness ledger."""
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

def finding_record(semantic_state: dict, run_id: str, timestamp: str,
                   engine_version: str = "USE-0.2.0") -> dict:
    """Build a Nemoy-compatible record. Every gate remains UNKNOWN."""
    gates = [{"name": name, "status": "UNKNOWN",
              "detail": "Not evaluated for a USE semantic snapshot"}
             for name in MANDATORY_GATES]
    statement_body = {
        "finding_id": run_id, "result_type": "USE_SEMANTIC_SNAPSHOT",
        "participants": ["USE"],
        "gates": [(g["name"], g["status"]) for g in gates],
    }
    statement = {
        "statement_type": "USE-Semantic-Snapshot", **statement_body,
        "contexts": [], "basis": "evidence-preserving semantic snapshot",
        "evidence": [],
        "limitations": ["Snapshot is an observation, not a truth attestation",
                        "UNKNOWN gates are not PASS", "Receipt proves registration only"],
        "all_mandatory_passed": False,
        "statement_hash": _canonical_hash(statement_body),
        "semantic_state": semantic_state,
    }
    receipt_body = {"statement_hash": statement["statement_hash"],
                    "engine_version": engine_version, "issued_at": timestamp}
    receipt = {
        "receipt_type": "USE-Registration-Receipt", **receipt_body,
        "does_not_claim": ["truth", "completeness", "authorization"],
        "receipt_hash": _canonical_hash(receipt_body),
    }
    return {
        "seq": 0, "timestamp": timestamp, "engine_version": engine_version,
        "finding_id": run_id, "result_type": "USE_SEMANTIC_SNAPSHOT",
        "participants": ["USE"], "basis": "evidence-preserving semantic snapshot",
        "all_mandatory_passed": False, "gates": gates, "observation": semantic_state,
        "detached_statement": {"statement": statement, "receipt": receipt},
        "limitations": statement["limitations"],
    }

def append_to_nemoy(semantic_state: dict, run_id: str, timestamp: str,
                    nemoy_module=None, checker=None) -> dict:
    """Append through Nemoy's real writer, verify its chain and check the statement."""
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
    return {
        "record": appended,
        "ledger": {"valid": chain_ok, "count": count, "message": message},
        "independent_statement_check": independent,
        "truth_attested": False,
    }

def append_to_existing_ledger(semantic_state, run_id, timestamp, append_fn):
    """Backward-compatible injectable writer entrypoint."""
    return append_fn(finding_record(semantic_state, run_id, timestamp))
