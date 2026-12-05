def use_event_reducer(state, event):
    s = dict(state)
    counts = dict(s.get("counts", {}))
    k = event.get("kind", "UNKNOWN")
    counts[k] = counts.get(k, 0) + 1
    s["counts"] = counts
    s["last_seq"] = event.get("seq", s.get("last_seq", 0))
    s["last_hash"] = event.get("hash", s.get("last_hash"))
    return s


def fold_use_history(events, fold_with):
    return fold_with(
        use_event_reducer,
        events,
        {"counts": {}, "last_seq": 0, "last_hash": None},
    )
