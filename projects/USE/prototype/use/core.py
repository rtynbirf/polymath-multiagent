from __future__ import annotations

import copy
import hashlib
import json
import os
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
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
    modality: str = "asserted"
    confidence: float | None = None
    evidence_refs: list[str] | None = None
    context_refs: list[str] | None = None
    language: str | None = None
    temporal: str | None = None
    assumptions: list[str] = field(default_factory=list)

    @classmethod
    def make(cls, subject: str, predicate: str, object: Any, **kw) -> Claim:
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
        content_hash: str | None = None,
    ) -> Evidence:
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return cls(str(uuid.uuid4()), media_type, payload, source_ref, now, content_hash or digest(payload))


class Ledger:
    """Append-only hash-chained ledger; optional durable JSONL backend.

    File-backed appends are serialized with an OS file lock and fsync'd before
    success is returned. Each append reloads the latest head while holding the
    lock, so independent processes cannot reuse a sequence or previous hash.
    """

    def __init__(self, path: str | os.PathLike | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self.events: list[dict] = []
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.reload()

    @contextmanager
    def _file_lock(self):
        if self.path is None:
            yield
            return
        lock_path = Path(str(self.path) + ".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(lock_path, "a+", encoding="utf-8") as lock_file:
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

    def _read_file_unlocked(self) -> list[dict]:
        if self.path is None or not self.path.exists():
            return []
        events = []
        with open(self.path, "r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                if not line.strip():
                    raise ValueError(f"invalid JSONL ledger: blank line {line_number}")
                try:
                    event = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"invalid JSONL ledger at line {line_number}: {exc}") from exc
                if not isinstance(event, dict):
                    raise ValueError(f"invalid JSONL ledger at line {line_number}: event is not an object")
                events.append(event)
        return events

    @staticmethod
    def verify_events(events: list[dict]) -> tuple[bool, str]:
        previous = "0" * 64
        for index, event in enumerate(events, 1):
            if event.get("seq") != index:
                return False, f"sequence mismatch at {index}"
            if event.get("previous_hash") != previous:
                return False, f"chain break at {index}"
            body = {key: value for key, value in event.items() if key != "hash"}
            try:
                actual = digest(body)
            except (TypeError, ValueError) as exc:
                return False, f"non-canonical event at {index}: {exc}"
            if actual != event.get("hash"):
                return False, f"content hash mismatch at {index}"
            previous = event["hash"]
        return True, f"{len(events)} events verified"

    def reload(self) -> list[dict]:
        """Reload and validate the persisted log under its cross-process lock."""
        if self.path is None:
            return copy.deepcopy(self.events)
        with self._file_lock():
            events = self._read_file_unlocked()
            ok, reason = self.verify_events(events)
            if not ok:
                raise ValueError(f"invalid ledger: {reason}")
            self.events = events
            return copy.deepcopy(events)

    @staticmethod
    def _make_event(events: list[dict], kind: str, data: Any) -> dict:
        previous = events[-1]["hash"] if events else "0" * 64
        event = {
            "seq": len(events) + 1,
            "id": str(uuid.uuid4()),
            "kind": kind,
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "data": data,
            "previous_hash": previous,
        }
        event["hash"] = digest(event)
        return event

    def append(self, kind: str, data: Any) -> dict:
        # Freeze caller-owned objects at the ledger boundary.
        snapshot = json.loads(canonical(data).decode("utf-8"))
        if self.path is None:
            event = self._make_event(self.events, kind, snapshot)
            self.events.append(event)
            return copy.deepcopy(event)

        with self._file_lock():
            latest = self._read_file_unlocked()
            ok, reason = self.verify_events(latest)
            if not ok:
                raise ValueError(f"refusing append to invalid ledger: {reason}")
            event = self._make_event(latest, kind, snapshot)
            line = canonical(event) + b"\n"
            with open(self.path, "ab") as stream:
                stream.write(line)
                stream.flush()
                os.fsync(stream.fileno())
            latest.append(event)
            self.events = latest
            return copy.deepcopy(event)

    def verify(self) -> tuple[bool, str]:
        if self.path is not None:
            try:
                self.reload()
            except (OSError, ValueError) as exc:
                return False, str(exc)
        return self.verify_events(self.events)


class USE:
    def __init__(
        self, ledger_path: str | os.PathLike | None = None, *, strict_evidence: bool = False
    ) -> None:
        # strict_evidence=True rejects NEW claims without evidence_refs (USE-024);
        # default False keeps historical behaviour; replay never re-validates.
        self.strict_evidence = strict_evidence
        self.ledger = Ledger(ledger_path)
        self.evidence: dict[str, Evidence] = {}
        self.claims: dict[str, Claim] = {}
        self.superseded: set[str] = set()
        self.context: dict[str, Any] = {}
        self.observations: list[dict] = []
        if self.ledger.events:
            self._apply_events(self.ledger.events)

    def _apply_events(self, events: list[dict]) -> None:
        for event in events:
            kind = event["kind"]
            data = event["data"]
            if kind == "evidence.ingested":
                self.evidence[data["evidence_id"]] = Evidence(**data)
            elif kind == "claim.asserted":
                allowed = {item.name for item in Claim.__dataclass_fields__.values()}
                filtered = {key: value for key, value in data.items() if key in allowed}
                self.claims[data["claim_id"]] = Claim(**filtered)
            elif kind == "claim.superseded":
                self.superseded.add(data["claim_id"])
                # New atomic revision events carry the replacement in the same record.
                replacement_data = data.get("replacement")
                if replacement_data:
                    self.claims[replacement_data["claim_id"]] = Claim(**replacement_data)
            elif kind == "context.attached":
                self.context[data["evidence_ref"]] = data["context"]
            elif kind == "observation.recorded":
                self.observations.append(data)

    def refresh(self) -> dict:
        """Refresh semantic state from the durable log after other writers append."""
        if self.ledger.path is not None:
            events = self.ledger.reload()
            self.evidence.clear()
            self.claims.clear()
            self.superseded.clear()
            self.context.clear()
            self.observations.clear()
            self._apply_events(events)
        return self.semantic_state(refresh=False)

    def ingest(
        self,
        payload: Any,
        media_type: str = "application/json",
        source_ref: str | None = None,
        context: Any = None,
        content_hash: str | None = None,
    ) -> Evidence:
        if self.ledger.path is not None:
            self.refresh()
        evidence = Evidence.make(payload, media_type, source_ref, content_hash)
        evidence_event = self.ledger.append("evidence.ingested", asdict(evidence))
        self.evidence[evidence.evidence_id] = Evidence(**evidence_event["data"])
        if context is not None:
            context_event = self.ledger.append(
                "context.attached",
                {"evidence_ref": evidence.evidence_id, "context": context},
            )
            self.context[evidence.evidence_id] = context_event["data"]["context"]
        return evidence

    def ingest_blob(self, blob_ref: Any, source_ref: str | None = None,
                    context: Any = None) -> Evidence:
        """Register a content-addressed blob without copying its bytes into the ledger."""
        ref = blob_ref.to_dict() if hasattr(blob_ref, "to_dict") else dict(blob_ref)
        sha = ref.get("sha256")
        uri = ref.get("uri")
        size = ref.get("size")
        media_type = ref.get("media_type")
        if not isinstance(sha, str) or len(sha) != 64 or any(ch not in "0123456789abcdef" for ch in sha):
            raise ValueError("invalid blob sha256")
        if uri != f"urn:sha256:{sha}":
            raise ValueError("blob URI does not match sha256")
        if not isinstance(size, int) or size < 0:
            raise ValueError("invalid blob size")
        if not isinstance(media_type, str) or not media_type:
            raise ValueError("invalid blob media_type")
        payload_ref = {"uri": uri, "sha256": sha, "size": size, "media_type": media_type}
        return self.ingest(payload_ref, media_type, source_ref, context, content_hash=sha)

    def _validate_claim(self, claim: Claim) -> None:
        missing = [ref for ref in (claim.evidence_refs or []) if ref not in self.evidence]
        if missing:
            raise ValueError(f"unknown evidence refs: {missing}")
        if self.strict_evidence and not claim.evidence_refs:
            raise ValueError("strict_evidence: claim has no evidence_refs")
        if claim.confidence is not None and not 0 <= claim.confidence <= 1:
            raise ValueError("confidence must be in [0,1]")

    def assert_claim(self, claim: Claim) -> Claim:
        if self.ledger.path is not None:
            self.refresh()
        self._validate_claim(claim)
        event = self.ledger.append("claim.asserted", asdict(claim))
        self.claims[claim.claim_id] = Claim(**event["data"])
        return claim

    def revise_claim(self, claim_id: str, replacement: Claim, reason: str) -> Claim:
        if self.ledger.path is not None:
            self.refresh()
        if claim_id not in self.claims:
            raise KeyError(claim_id)
        # Validate before writing any supersession event.
        self._validate_claim(replacement)
        event = self.ledger.append(
            "claim.superseded",
            {
                "claim_id": claim_id,
                "replacement_id": replacement.claim_id,
                "reason": reason,
                "replacement": asdict(replacement),
            },
        )
        self.superseded.add(claim_id)
        self.claims[replacement.claim_id] = Claim(**event["data"]["replacement"])
        return replacement

    def add_observation(self, observation: dict) -> dict:
        if self.ledger.path is not None:
            self.refresh()
        normalized = copy.deepcopy(observation)
        normalized.setdefault("epistemic_status", "OBSERVATION_ONLY")
        normalized.setdefault("promotion_requires_evidence", True)
        self.ledger.append("observation.recorded", normalized)
        self.observations.append(normalized)
        return copy.deepcopy(normalized)

    def conflicts(self, refresh: bool = True) -> list[dict]:
        """Return incompatible claim contents within the same context and time.

        Modality differences alone are not contradictions; use
        interpretation_divergences() to inspect those without collapsing them.
        """
        if refresh and self.ledger.path is not None:
            self.refresh()
        active = [claim for key, claim in self.claims.items() if key not in self.superseded]
        out: list[dict] = []
        for index, left in enumerate(active):
            for right in active[index + 1 :]:
                same_scope = (
                    left.context_refs == right.context_refs
                    and left.temporal == right.temporal
                )
                same_subject_predicate = (
                    left.subject == right.subject and left.predicate == right.predicate
                )
                if same_subject_predicate and same_scope and (
                    left.object != right.object or left.polarity != right.polarity
                ):
                    out.append({
                        "claim_a": left.claim_id, "claim_b": right.claim_id,
                        "subject": left.subject, "predicate": left.predicate,
                        "values": [left.object, right.object],
                        "polarities": [left.polarity, right.polarity],
                        "modalities": [left.modality, right.modality],
                        "temporal": left.temporal,
                        "context_refs": left.context_refs,
                        "status": "CONFLICT_UNRESOLVED",
                    })
        return out

    def interpretation_divergences(self, refresh: bool = True) -> list[dict]:
        """Expose same-content claims with differing epistemic framing.

        This is deliberately separate from contradiction detection: asserted,
        speculative, reported, and other modalities can coexist without one
        being silently promoted to or treated as a negation of another.
        """
        if refresh and self.ledger.path is not None:
            self.refresh()
        active = [claim for key, claim in self.claims.items() if key not in self.superseded]
        out: list[dict] = []
        for index, left in enumerate(active):
            for right in active[index + 1 :]:
                same_content = (
                    left.subject == right.subject
                    and left.predicate == right.predicate
                    and left.object == right.object
                    and left.polarity == right.polarity
                    and left.context_refs == right.context_refs
                    and left.temporal == right.temporal
                )
                if same_content and (
                    left.modality != right.modality
                    or left.confidence != right.confidence
                    or left.language != right.language
                ):
                    out.append({
                        "claim_a": left.claim_id,
                        "claim_b": right.claim_id,
                        "subject": left.subject,
                        "predicate": left.predicate,
                        "object": left.object,
                        "polarities": [left.polarity, right.polarity],
                        "modalities": [left.modality, right.modality],
                        "confidences": [left.confidence, right.confidence],
                        "languages": [left.language, right.language],
                        "temporal": left.temporal,
                        "context_refs": left.context_refs,
                        "status": "INTERPRETATION_DIVERGENCE",
                    })
        return out

    def semantic_state(self, refresh: bool = True) -> dict:
        if refresh and self.ledger.path is not None:
            events = self.ledger.reload()
            self.evidence.clear()
            self.claims.clear()
            self.superseded.clear()
            self.context.clear()
            self.observations.clear()
            self._apply_events(events)
        active_claims = [
            asdict(claim) for key, claim in self.claims.items() if key not in self.superseded
        ]
        return {
            "claims": active_claims,
            "superseded_claim_ids": sorted(self.superseded),
            "conflicts": self.conflicts(refresh=False),
            "interpretation_divergences": self.interpretation_divergences(refresh=False),
            "observations": copy.deepcopy(self.observations),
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
            for claim in state["claims"]:
                negation = "NOT " if not claim["polarity"] else ""
                modality = (
                    f" [{claim['modality']}]"
                    if claim.get("modality") != "asserted" else ""
                )
                lines.append(
                    f"{claim['subject']} — {negation}{claim['predicate']}{modality} — {claim['object']}"
                )
            out = {
                "format": "text/plain", "content": "\n".join(lines),
                "conflicts": state["conflicts"],
                "interpretation_divergences": state["interpretation_divergences"],
                "observation_count": len(state["observations"]),
            }
        else:
            raise ValueError(f"unsupported receiver format: {mode}")
        self.ledger.append(
            "delivery.created",
            {
                "receiver": receiver, "delivery_format": out["format"],
                "claim_count": len(state["claims"]),
            },
        )
        return out

    def export_events(self) -> list[dict]:
        if self.ledger.path is not None:
            self.ledger.reload()
        return copy.deepcopy(self.ledger.events)

    @classmethod
    def replay(cls, events: list[dict]) -> USE:
        ok, reason = Ledger.verify_events(events)
        if not ok:
            raise ValueError(f"invalid ledger: {reason}")
        runtime = cls()
        runtime._apply_events(events)
        runtime.ledger.events = copy.deepcopy(events)
        return runtime


def to_cloudevent(
    event_type: str, source: str, data: Any, subject: str | None = None
) -> dict:
    event = {
        "specversion": "1.0", "id": str(uuid.uuid4()), "source": source,
        "type": event_type, "datacontenttype": "application/json", "data": data,
    }
    if subject is not None:
        event["subject"] = subject
    return event


def from_cloudevent(event: dict) -> dict:
    missing = [key for key in ("specversion", "id", "source", "type") if not event.get(key)]
    if missing:
        raise ValueError(f"invalid CloudEvent; missing {missing}")
    if event["specversion"] != "1.0":
        raise ValueError("unsupported CloudEvents specversion")
    return {
        "event_id": event["id"], "source": event["source"], "type": event["type"],
        "subject": event.get("subject"), "data": event.get("data"),
        "data_content_type": event.get("datacontenttype"),
    }
