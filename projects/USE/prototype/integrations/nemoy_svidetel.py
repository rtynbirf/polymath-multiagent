"""USE ↔ nemoy-svidetel integration.

Production path:
  USE semantic_state → finding_record → append_to_ledger (real or injected)
  → verify_ledger (chain integrity) → optional dossier export.

The adapter never claims that a receipt is truth. Snapshot ≠ attestation.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable


ENGINE_VERSION = "USE-0.1.5"
ANCHOR = "NEMOY-WITNESS-USE"


def _line_hash(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def finding_record(
    semantic_state: dict,
    run_id: str,
    timestamp: str,
    engine_version: str = ENGINE_VERSION,
) -> dict:
    return {
        "seq": 0,
        "timestamp": timestamp,
        "engine_version": engine_version,
        "finding_id": run_id,
        "result_type": "USE_SEMANTIC_SNAPSHOT",
        "participants": ["USE"],
        "basis": "evidence-linked semantic state",
        "all_mandatory_passed": None,
        "gates": [
            {
                "name": "ledger_integrity",
                "status": "UNKNOWN",
                "detail": "verify via verify_ledger after append",
            },
            {
                "name": "evidence_linked_claims",
                "status": "PASS" if semantic_state.get("claims") is not None else "FAIL",
                "detail": f"claims={len(semantic_state.get('claims', []))}",
            },
            {
                "name": "conflicts_explicit",
                "status": "PASS",
                "detail": f"conflicts={len(semantic_state.get('conflicts', []))}",
            },
        ],
        "observation": semantic_state,
        "detached_statement": {
            "statement_type": "semantic_snapshot",
            "claim_count": len(semantic_state.get("claims", [])),
            "evidence_count": semantic_state.get("evidence_count", 0),
            "conflicts": semantic_state.get("conflicts", []),
            "observation_count": len(semantic_state.get("observations", [])),
            "ledger_head": semantic_state.get("ledger_head"),
        },
        "limitations": [
            "Snapshot is not truth attestation",
            "Receipt is not truth",
            "Completeness not implied",
            "Conflicts remain unresolved unless explicitly reconciled",
        ],
    }


def append_to_existing_ledger(
    semantic_state: dict,
    run_id: str,
    timestamp: str,
    append_fn: Callable[[dict], Any],
) -> Any:
    return append_fn(finding_record(semantic_state, run_id, timestamp))


class LocalWitnessLedger:
    """Append-only JSONL ledger with sha256-chain, nemoy-compatible shape."""

    def __init__(self, path: str | Path, anchor: str = ANCHOR):
        self.path = Path(path)
        self.anchor = anchor

    def read(self) -> list[dict]:
        if not self.path.exists():
            return []
        records = []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        return records

    def append(self, record: dict) -> dict:
        existing = self.read()
        record = dict(record)
        record["seq"] = len(existing) + 1
        if not existing:
            prev_hash = _line_hash(self.anchor)
        else:
            prev_raw = json.dumps(
                existing[-1], ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            prev_hash = _line_hash(prev_raw)
        record["prev_hash"] = prev_hash
        line = json.dumps(record, ensure_ascii=False, sort_keys=False, separators=(",", ":"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        return record

    def verify(self) -> tuple[bool, int, str]:
        records = self.read()
        if not records:
            return False, 0, "ledger empty"
        for i, r in enumerate(records):
            expected = (
                _line_hash(self.anchor)
                if i == 0
                else _line_hash(
                    json.dumps(
                        records[i - 1],
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                )
            )
            if r.get("prev_hash") != expected:
                return (
                    False,
                    i + 1,
                    f"row {i+1}: prev_hash mismatch (expected {expected}, got {r.get('prev_hash')})",
                )
        return True, len(records), f"chain intact ({len(records)} records)"

    def append_use_snapshot(
        self, semantic_state: dict, run_id: str, timestamp: str
    ) -> dict:
        return self.append(finding_record(semantic_state, run_id, timestamp))


def try_import_real_nemoy():
    candidates = [
        os.environ.get("NEMOY_SVIDETEL_PATH"),
        str(Path(__file__).resolve().parents[4] / "nemoy-svidetel") if False else None,
        "/home/workdir/artifacts/nemoy-svidetel",
    ]
    import sys

    for c in candidates:
        if not c:
            continue
        p = Path(c)
        if (p / "nemoy_witness.py").exists():
            if str(p) not in sys.path:
                sys.path.insert(0, str(p))
            try:
                import nemoy_witness as nw  # type: ignore
                return nw.append_to_ledger, nw.verify_ledger
            except Exception:
                continue
    return None


def connect_use_to_nemoy(
    semantic_state: dict,
    run_id: str,
    timestamp: str,
    *,
    ledger_path=None,
    prefer_real: bool = True,
) -> dict:
    record = finding_record(semantic_state, run_id, timestamp)

    if prefer_real:
        real = try_import_real_nemoy()
        if real is not None:
            append_fn, verify_fn = real
            appended = append_fn(record)
            ok, n, msg = verify_fn()
            return {
                "appended": appended,
                "chain_ok": ok,
                "chain_n": n,
                "chain_msg": msg,
                "backend": "nemoy_witness",
            }

    path = ledger_path or Path("USE_WITNESS_LEDGER.jsonl")
    local = LocalWitnessLedger(path)
    appended = local.append(record)
    ok, n, msg = local.verify()
    return {
        "appended": appended,
        "chain_ok": ok,
        "chain_n": n,
        "chain_msg": msg,
        "backend": f"LocalWitnessLedger:{path}",
    }
