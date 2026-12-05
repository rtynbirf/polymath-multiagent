from __future__ import annotations
import hashlib
import json
import time
import uuid
from dataclasses import dataclass, asdict, field
from typing import Any


def canonical(x: Any) -> bytes:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(x: Any) -> str:
    return hashlib.sha256(canonical(x)).hexdigest()


@dataclass
class Claim:
    claim_id: str
    subject: str
    predicate: str
    object: Any
    polarity: bool = True
    modality: str = "asserted"  # asserted | possible | necessary | denied | uncertain
    confidence: float | None = None
    evidence_refs: list[str] | None = None
    context_refs: list[str] | None = None
    language: str | None = None
    temporal: str | None = None  # ISO interval or instant; optional
    assumptions: list[str] = field(default_factory=list)

    @classmethod
    def make(cls, subject: str, predicate: str, object: Any, **kw) -> "Claim":
        return cls(str(uuid.uuid4()), subject, predicate, object, **kw)


@dataclass
class Evidence:
    evidence_id: str
    media_type: str
    payload: Any
    source_ref: str | None = None
    observed_at: str | None = None
    content_hash: str | None = None

    @classmethod
    def make(
        cls,
        payload: Any,
        media_type: str = "application/json",
        source_ref: str | None = None,
    ) -> "Evidence":
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return cls(str(uuid.uuid4()), media_type, payload, source_ref, now, digest(payload))


class Ledger:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def append(self, kind: str, data: Any) -> dict:
        prev = self.events[-1]["hash"] if self.events else "0" * 64
        e = {
            "seq": len(self.events) + 1,
            "id": str(uuid.uuid4()),
            "kind": kind,
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "data": data,
            "previous_hash": prev,
        }
        e["hash"] = digest(e)
        self.events.append(e)
        return e

    def verify(self) -> tuple[bool, str]:
        prev = "0" * 64
        for i, e in enumerate(self.events, 1):
            body = {k: v for k, v in e.items() if k != "hash"}
            if e.get("seq") != i:
                return False, f"sequence mismatch at {i}"
            if e.get("previous_hash") != prev:
                return False, f"chain break at {i}"
            if digest(body) != e.get("hash"):
                return False, f"content hash mismatch at {i}"
            prev = e["hash"]
        return True, f"{len(self.events)} events verified"


class USE:
    def __init__(self) -> None:
        self.ledger = Ledger()
        self.evidence: dict[str, Evidence] = {}
        self.claims: dict[str, Claim] = {}
        self.superseded: set[str] = set()
        self.context: dict[str, Any] = {}
        self.observations: list[dict] = []  # non-promoted agent findings

    def ingest(
        self,
        payload: Any,
        media_type: str = "application/json",
        source_ref: str | None = None,
        context: Any = None,
    ) -> Evidence:
        e = Evidence.make(payload, media_type, source_ref)
        self.evidence[e.evidence_id] = e
        self.ledger.append("evidence.ingested", asdict(e))
        if context is not None:
            self.context[e.evidence_id] = context
            self.ledger.append(
                "context.attached",
                {"evidence_ref": e.evidence_id, "context": context},
            )
        return e

    def assert_claim(self, c: Claim) -> Claim:
        missing = [r for r in (c.evidence_refs or []) if r not in self.evidence]
        if missing:
            raise ValueError(f"unknown evidence refs: {missing}")
        if c.confidence is not None and not 0 <= c.confidence <= 1:
            raise ValueError("confidence must be in [0,1]")
        self.claims[c.claim_id] = c
        self.ledger.append("claim.asserted", asdict(c))
        return c

    def revise_claim(self, claim_id: str, replacement: Claim, reason: str) -> Claim:
        if claim_id not in self.claims:
            raise KeyError(claim_id)
        self.ledger.append(
            "claim.superseded",
            {
                "claim_id": claim_id,
                "replacement_id": replacement.claim_id,
                "reason": reason,
            },
        )
        self.superseded.add(claim_id)
        return self.assert_claim(replacement)

    def add_observation(self, observation: dict) -> dict:
        """Record agent finding without promoting to claim/truth."""
        if "epistemic_status" not in observation:
            observation = dict(observation)
            observation["epistemic_status"] = "OBSERVATION_ONLY"
        observation.setdefault("promotion_requires_evidence", True)
        self.observations.append(observation)
        self.ledger.append("observation.recorded", observation)
        return observation

    def conflicts(self) -> list[dict]:
        active = [c for k, c in self.claims.items() if k not in self.superseded]
        out: list[dict] = []
        for i, a in enumerate(active):
            for b in active[i + 1 :]:
                same_context = a.context_refs == b.context_refs
                same_subject_pred = a.subject == b.subject and a.predicate == b.predicate
                if same_subject_pred and same_context and (
                    a.object != b.object or a.polarity != b.polarity
                ):
                    out.append(
                        {
                            "claim_a": a.claim_id,
                            "claim_b": b.claim_id,
                            "subject": a.subject,
                            "predicate": a.predicate,
                            "values": [a.object, b.object],
                            "polarities": [a.polarity, b.polarity],
                            "modalities": [a.modality, b.modality],
                            "status": "CONFLICT_UNRESOLVED",
                        }
                    )
        return out

    def semantic_state(self) -> dict:
        return {
            "claims": [
                asdict(c) for k, c in self.claims.items() if k not in self.superseded
            ],
            "superseded_claim_ids": sorted(self.superseded),
            "conflicts": self.conflicts(),
            "observations": list(self.observations),
            "evidence_count": len(self.evidence),
            "ledger_head": self.ledger.events[-1]["hash"] if self.ledger.events else None,
        }

    def deliver(self, receiver: dict) -> dict:
        state = self.semantic_state()
        mode = receiver.get("format", "json")
        if mode == "json":
            out = {"format": "application/json", "semantic_state": state}
        elif mode == "text":
            lines = []
            for c in state["claims"]:
                neg = "NOT " if not c["polarity"] else ""
                mod = f" [{c['modality']}]" if c.get("modality") != "asserted" else ""
                lines.append(f"{c['subject']} — {neg}{c['predicate']}{mod} — {c['object']}")
            out = {
                "format": "text/plain",
                "content": "\n".join(lines),
                "conflicts": state["conflicts"],
                "observation_count": len(state["observations"]),
            }
        else:
            raise ValueError(f"unsupported receiver format: {mode}")
        self.ledger.append(
            "delivery.created",
            {
                "receiver": receiver,
                "delivery_format": out["format"],
                "claim_count": len(state["claims"]),
            },
        )
        return out

    def export_events(self) -> list[dict]:
        return list(self.ledger.events)

    @classmethod
    def replay(cls, events: list[dict]) -> "USE":
        x = cls()
        for e in events:
            kind = e["kind"]
            data = e["data"]
            if kind == "evidence.ingested":
                x.evidence[data["evidence_id"]] = Evidence(**data)
            elif kind == "claim.asserted":
                # tolerate extra fields from newer versions
                allowed = {f.name for f in Claim.__dataclass_fields__.values()}
                filtered = {k: v for k, v in data.items() if k in allowed}
                x.claims[data["claim_id"]] = Claim(**filtered)
            elif kind == "claim.superseded":
                x.superseded.add(data["claim_id"])
            elif kind == "context.attached":
                x.context[data["evidence_ref"]] = data["context"]
            elif kind == "observation.recorded":
                x.observations.append(data)
            x.ledger.events.append(e)
        ok, why = x.ledger.verify()
        if not ok:
            raise ValueError(f"invalid ledger: {why}")
        return x


def to_cloudevent(
    event_type: str, source: str, data: Any, subject: str | None = None
) -> dict:
    e = {
        "specversion": "1.0",
        "id": str(uuid.uuid4()),
        "source": source,
        "type": event_type,
        "datacontenttype": "application/json",
        "data": data,
    }
    if subject is not None:
        e["subject"] = subject
    return e


def from_cloudevent(e: dict) -> dict:
    missing = [k for k in ("specversion", "id", "source", "type") if not e.get(k)]
    if missing:
        raise ValueError(f"invalid CloudEvent; missing {missing}")
    if e["specversion"] != "1.0":
        raise ValueError("unsupported CloudEvents specversion")
    return {
        "event_id": e["id"],
        "source": e["source"],
        "type": e["type"],
        "subject": e.get("subject"),
        "data": e.get("data"),
        "data_content_type": e.get("datacontenttype"),
    }
