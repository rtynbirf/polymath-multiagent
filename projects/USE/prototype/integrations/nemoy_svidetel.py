def finding_record(
    semantic_state,
    run_id,
    timestamp,
    engine_version="USE-0.1.4",
):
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
                "detail": "verify using nemoy-svidetel verifier",
            }
        ],
        "observation": semantic_state,
        "detached_statement": {
            "statement_type": "semantic_snapshot",
            "claim_count": len(semantic_state.get("claims", [])),
            "evidence_count": semantic_state.get("evidence_count", 0),
            "conflicts": semantic_state.get("conflicts", []),
        },
        "limitations": [
            "Snapshot is not truth attestation",
            "Receipt is not truth",
            "Completeness not implied",
        ],
    }


def append_to_existing_ledger(semantic_state, run_id, timestamp, append_fn):
    return append_fn(finding_record(semantic_state, run_id, timestamp))
