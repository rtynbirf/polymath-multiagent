"""USE ↔ runtime-protocol reducer adapter."""
from __future__ import annotations

from typing import Callable


def use_event_reducer(state: dict, event: dict) -> dict:
    s = dict(state)
    counts = dict(s.get("counts", {}))
    k = event.get("kind", "UNKNOWN")
    counts[k] = counts.get(k, 0) + 1
    s["counts"] = counts
    s["last_seq"] = event.get("seq", s.get("last_seq", 0))
    s["last_hash"] = event.get("hash", s.get("last_hash"))
    s["kinds_seen"] = sorted(counts.keys())
    return s


def fold_use_history(events, fold_with: Callable) -> dict:
    return fold_with(
        use_event_reducer,
        events,
        {"counts": {}, "last_seq": 0, "last_hash": None, "kinds_seen": []},
    )


def fold_stdlib(events) -> dict:
    from functools import reduce
    return fold_use_history(events, lambda f, es, init: reduce(f, es, init))
