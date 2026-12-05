"""Adapter to runtime-protocol.fold.fold_with (canonical pure fold)."""
from __future__ import annotations

def use_event_reducer(state, event):
    """Pure reducer over USE ledger events; retains counts and latest chain head."""
    s = dict(state)
    counts = dict(s.get("counts", {}))
    kind = event.get("kind", "UNKNOWN")
    counts[kind] = counts.get(kind, 0) + 1
    s["counts"] = counts
    s["last_seq"] = event.get("seq", s.get("last_seq", 0))
    s["last_hash"] = event.get("hash", s.get("last_hash"))
    return s

def fold_use_history(events, fold_with=None):
    """Use actual runtime-protocol fold when no test double is supplied."""
    if fold_with is None:
        from fold import fold_with as runtime_fold_with
        fold_with = runtime_fold_with
    return fold_with(use_event_reducer, events, {"counts": {}, "last_seq": 0, "last_hash": None})
