"""Durable at-least-once CloudEvents outbox with retry and dead-letter state."""
from __future__ import annotations

import copy
import os
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

from .core import Ledger
from .transport import Handler, validate_cloudevent


class FileOutboxTransport:
    """Durable outbox. Enqueue is fsync'd; drain retries and records every outcome.

    Delivery is at-least-once: a process crash after a successful send but before
    the delivered marker can cause a retry. The event id and Idempotency-Key are
    stable so receivers can deduplicate safely.
    """

    def __init__(
        self,
        ledger_path: str | os.PathLike,
        sender: Callable[[dict], str | None],
        *,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        max_attempts: int = 5,
    ) -> None:
        if base_delay <= 0 or max_delay < base_delay:
            raise ValueError("retry delays must satisfy 0 < base_delay <= max_delay")
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer")
        if not callable(sender):
            raise TypeError("sender must be callable")
        self.ledger = Ledger(ledger_path)
        self.sender = sender
        self.base_delay = float(base_delay)
        self.max_delay = float(max_delay)
        self.max_attempts = max_attempts

    @contextmanager
    def _dispatch_lock(self):
        path = Path(str(self.ledger.path) + ".dispatch.lock")
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a+", encoding="utf-8") as lock_file:
            if os.name == "nt":
                import msvcrt
                lock_file.seek(0, os.SEEK_END)
                if lock_file.tell() == 0:
                    lock_file.write("0")
                    lock_file.flush()
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _rebuild(events: list[dict]) -> dict[str, dict]:
        records: dict[str, dict] = {}
        for entry in events:
            kind, data = entry["kind"], entry["data"]
            event_id = data.get("event_id")
            if kind == "outbox.enqueued":
                event = data["event"]
                event_id = event["id"]
                records[event_id] = {
                    "event": event,
                    "idempotency_key": data.get("idempotency_key", event_id),
                    "enqueued_at": data.get("enqueued_at"),
                    "attempts": 0,
                    "status": "pending",
                    "next_retry_at": 0.0,
                    "last_error": None,
                }
            elif event_id in records:
                record = records[event_id]
                if kind == "outbox.attempted":
                    record["attempts"] = max(record["attempts"], data["attempt"])
                elif kind == "outbox.retry_scheduled":
                    record["next_retry_at"] = data["next_retry_at"]
                    record["last_error"] = data.get("error")
                    record["status"] = "pending"
                elif kind == "outbox.delivered":
                    record["status"] = "delivered"
                    record["delivered_at"] = data.get("delivered_at")
                    record["last_error"] = None
                elif kind == "outbox.dead_lettered":
                    record["status"] = "dead_lettered"
                    record["last_error"] = data.get("error")
        return records

    def _records(self) -> dict[str, dict]:
        return self._rebuild(self.ledger.reload())

    def publish(self, event: dict) -> str:
        errors = validate_cloudevent(event)
        if errors:
            raise ValueError(f"invalid CloudEvent: {errors}")
        event_id = event["id"]
        records = self._records()
        existing = records.get(event_id)
        if existing is not None:
            if existing["event"] != event:
                raise ValueError(f"idempotency conflict for event id {event_id}")
            return event_id
        self.ledger.append(
            "outbox.enqueued",
            {
                "event": event,
                "event_id": event_id,
                "idempotency_key": event.get("idempotencykey") or event_id,
                "enqueued_at": time.time(),
            },
        )
        return event_id

    def drain(self, *, now: float | None = None, max_events: int | None = None) -> list[dict]:
        """Attempt due events in enqueue order; every attempt/outcome is durable."""
        current = time.time() if now is None else float(now)
        if max_events is not None and (type(max_events) is not int or max_events < 1):
            raise ValueError("max_events must be a positive integer")
        outcomes: list[dict] = []
        with self._dispatch_lock():
            records = self._records()
            ordered = sorted(
                records.items(),
                key=lambda pair: pair[1].get("enqueued_at") or 0,
            )
            for event_id, record in ordered:
                if record["status"] != "pending" or record["next_retry_at"] > current:
                    continue
                if max_events is not None and len(outcomes) >= max_events:
                    break
                attempt = record["attempts"] + 1
                self.ledger.append(
                    "outbox.attempted",
                    {"event_id": event_id, "attempt": attempt, "attempted_at": current},
                )
                try:
                    self.sender(copy.deepcopy(record["event"]))
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                    if attempt >= self.max_attempts:
                        self.ledger.append(
                            "outbox.dead_lettered",
                            {"event_id": event_id, "attempt": attempt,
                             "error": error, "dead_lettered_at": current},
                        )
                        outcomes.append({"event_id": event_id, "status": "dead_lettered",
                                         "attempt": attempt, "error": error})
                    else:
                        delay = min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)
                        next_retry = current + delay
                        self.ledger.append(
                            "outbox.retry_scheduled",
                            {"event_id": event_id, "attempt": attempt,
                             "error": error, "delay": delay,
                             "next_retry_at": next_retry},
                        )
                        outcomes.append({"event_id": event_id, "status": "retry_scheduled",
                                         "attempt": attempt, "next_retry_at": next_retry,
                                         "error": error})
                else:
                    self.ledger.append(
                        "outbox.delivered",
                        {"event_id": event_id, "attempt": attempt, "delivered_at": current},
                    )
                    outcomes.append({"event_id": event_id, "status": "delivered",
                                     "attempt": attempt})
        return outcomes

    @property
    def pending(self) -> list[dict]:
        return [
            {"event_id": event_id, **copy.deepcopy(record)}
            for event_id, record in self._records().items()
            if record["status"] == "pending"
        ]

    @property
    def dlq(self) -> list[dict]:
        return [
            {"event_id": event_id, **copy.deepcopy(record)}
            for event_id, record in self._records().items()
            if record["status"] == "dead_lettered"
        ]

    def subscribe(self, event_type: str, handler: Handler) -> None:
        raise NotImplementedError("FileOutboxTransport is publish/drain only")
