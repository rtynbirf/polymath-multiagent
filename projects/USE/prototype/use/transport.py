"""USE transport — protocol-neutral event bus (USE-005).

World practices applied (2025–2026):
- CloudEvents 1.0 envelope (CNCF) as the wire format
- Events record facts; they are not commands
- Idempotency key on every publish
- Additive schema evolution within a major version
- In-memory bus for tests; HTTP webhook + NATS-shaped interfaces as thin adapters
- Dead-letter on handler failure (quarantine, not silent drop)
"""
from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

Handler = Callable[[dict], None]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def make_cloudevent(
    type_: str,
    source: str,
    data: Any,
    *,
    subject: str | None = None,
    idempotency_key: str | None = None,
    correlation_id: str | None = None,
    specversion: str = "1.0",
) -> dict:
    """CloudEvents 1.0 structured-mode event. Additive extensions only."""
    e = {
        "specversion": specversion,
        "id": str(uuid.uuid4()),
        "source": source,
        "type": type_,
        "time": _now(),
        "datacontenttype": "application/json",
        "data": data,
    }
    if subject is not None:
        e["subject"] = subject
    if idempotency_key is not None:
        e["idempotencykey"] = idempotency_key  # extension attribute
    if correlation_id is not None:
        e["correlationid"] = correlation_id
    return e


def validate_cloudevent(e: dict) -> list[str]:
    missing = [k for k in ("specversion", "id", "source", "type") if not e.get(k)]
    if e.get("specversion") and e["specversion"] != "1.0":
        missing.append("specversion!=1.0")
    return missing


class Transport(Protocol):
    def publish(self, event: dict) -> str: ...
    def subscribe(self, event_type: str, handler: Handler) -> None: ...


@dataclass
class InMemoryBus:
    """Deterministic in-process bus: ordered delivery, idempotent publish, DLQ."""

    _handlers: dict[str, list[Handler]] = field(default_factory=dict)
    _seen_ids: set[str] = field(default_factory=set)
    _log: list[dict] = field(default_factory=list)
    _dlq: list[dict] = field(default_factory=list)

    def publish(self, event: dict) -> str:
        errors = validate_cloudevent(event)
        if errors:
            raise ValueError(f"invalid CloudEvent: {errors}")
        eid = event["id"]
        # idempotency: same id → no re-delivery
        if eid in self._seen_ids:
            return eid
        self._seen_ids.add(eid)
        self._log.append(event)
        typ = event["type"]
        for h in self._handlers.get(typ, []) + self._handlers.get("*", []):
            try:
                h(event)
            except Exception as exc:  # quarantine, never silent
                self._dlq.append({"event": event, "error": str(exc), "time": _now()})
        return eid

    def subscribe(self, event_type: str, handler: Handler) -> None:
        self._handlers.setdefault(event_type, []).append(handler)

    def replay(self, event_type: str | None = None) -> list[dict]:
        if event_type is None:
            return list(self._log)
        return [e for e in self._log if e["type"] == event_type]

    @property
    def dlq(self) -> list[dict]:
        return list(self._dlq)


@dataclass
class HttpWebhookTransport:
    """POST CloudEvents JSON; network failures propagate to the durable outbox.

    Set dry_run=True only for tests or explicit offline previews. Production
    callers must treat a returned ID as successful delivery, not enqueueing.
    """

    url: str
    timeout: float = 5.0
    dry_run: bool = False
    _sent: list[dict] = field(default_factory=list)

    def publish(self, event: dict) -> str:
        errors = validate_cloudevent(event)
        if errors:
            raise ValueError(f"invalid CloudEvent: {errors}")
        if self.timeout <= 0:
            raise ValueError("timeout must be positive")
        if self.dry_run:
            self._sent.append(json.loads(json.dumps(event)))
            return event["id"]

        body = json.dumps(event, ensure_ascii=False).encode("utf-8")
        import urllib.request

        idempotency_key = event.get("idempotencykey") or event["id"]
        req = urllib.request.Request(
            self.url,
            data=body,
            headers={
                "Content-Type": "application/cloudevents+json",
                "ce-id": event["id"],
                "ce-type": event["type"],
                "ce-source": event["source"],
                "ce-specversion": event["specversion"],
                "Idempotency-Key": idempotency_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            status = getattr(resp, "status", 200)
            resp.read()
        if not 200 <= status < 300:
            raise RuntimeError(f"webhook returned non-success HTTP status {status}")
        self._sent.append(json.loads(json.dumps(event)))
        return event["id"]

    def subscribe(self, event_type: str, handler: Handler) -> None:
        raise NotImplementedError("HttpWebhookTransport is publish-only; use InMemoryBus or a broker for subscribe")

def publish_use_state(bus: Transport, use_runtime, source: str = "urn:use:runtime") -> str:
    """Publish current semantic_state as a CloudEvent fact (not a command)."""
    state = use_runtime.semantic_state()
    event = make_cloudevent(
        type_="com.use.semantic_state.updated",
        source=source,
        data=state,
        subject=state.get("ledger_head"),
        idempotency_key=state.get("ledger_head") or str(uuid.uuid4()),
    )
    return bus.publish(event)
