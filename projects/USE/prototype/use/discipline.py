"""Additive bridge from USE evidence to the existing Discipline of Thinking API.

The bridge never imports or mirrors the Discipline data model. USE remains the
owner of exact source bytes; Discipline receives a decoded UTF-8 text snapshot
with an explicit reference back to the USE run/evidence/hash.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class DisciplineGatewayError(RuntimeError):
    """A rejected or unverifiable cross-system operation."""


@dataclass(frozen=True)
class DisciplineLink:
    run_id: str
    use_evidence_id: str
    source_byte_sha256: str
    discipline_source_id: str
    discipline_source_blob_sha256: str
    decoding: str

    def to_dict(self) -> dict[str, str]:
        return {
            "run_id": self.run_id,
            "use_evidence_id": self.use_evidence_id,
            "source_byte_sha256": self.source_byte_sha256,
            "discipline_source_id": self.discipline_source_id,
            "discipline_source_blob_sha256": self.discipline_source_blob_sha256,
            "decoding": self.decoding,
        }


class DisciplineGateway:
    """Small HTTP adapter for the current loopback-only Discipline API.

    Idempotency is best-effort across the current API boundary: before a POST,
    the gateway scans the append-only /api/events journal for the stable
    integration_ref. This prevents ordinary retries, but is NOT atomic under
    concurrent requests. The peer API needs a server-side idempotency contract
    before exactly-once behavior can be claimed.
    """

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8765",
        *,
        timeout: float = 5.0,
        opener: Callable[..., Any] = urlopen,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = opener

    def _request(self, method: str, path: str, payload: dict | None = None) -> Any:
        body = None if payload is None else json.dumps(
            payload, ensure_ascii=False, sort_keys=True
        ).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={"Accept": "application/json", **(
                {"Content-Type": "application/json; charset=utf-8"} if body is not None else {}
            )},
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                raw = response.read()
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            detail = getattr(exc, "read", lambda: b"")()
            raise DisciplineGatewayError(
                f"Discipline API {method} {path} failed: {exc}; "
                f"body={detail.decode('utf-8', 'replace')}"
            ) from exc
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DisciplineGatewayError(
                f"Discipline API returned invalid JSON for {method} {path}"
            ) from exc

    def _events(self) -> list[dict]:
        result = self._request("GET", "/api/events")
        events = result.get("events")
        if not isinstance(events, list):
            raise DisciplineGatewayError("Discipline /api/events has no events array")
        return events

    @staticmethod
    def _integration_ref(run_id: str, use_evidence_id: str, operation: str) -> dict:
        if not all(isinstance(v, str) and v.strip() for v in
                   (run_id, use_evidence_id, operation)):
            raise ValueError("run_id, use_evidence_id and operation are required")
        return {
            "system": "USE",
            "run_id": run_id,
            "evidence_id": use_evidence_id,
            "operation": operation,
        }

    def _find_by_ref(self, kind: str, integration_ref: dict) -> dict | None:
        for event in self._events():
            if event.get("kind") != kind:
                continue
            payload = event.get("payload", {})
            context = payload.get("context", {})
            if context.get("integration_ref") == integration_ref:
                return event
        return None

    def capture_text(
        self,
        *,
        run_id: str,
        evidence_id: str,
        source_bytes: bytes,
        source_byte_sha256: str,
        encoding: str,
        name: str = "USE source",
        source_label: str = "USE CAS",
    ) -> DisciplineLink:
        """Capture a strict-decoded text snapshot; never rewrite USE source bytes."""
        if not isinstance(source_bytes, bytes):
            raise TypeError("source_bytes must be bytes")
        actual_source_hash = hashlib.sha256(source_bytes).hexdigest()
        if actual_source_hash != source_byte_sha256:
            raise DisciplineGatewayError("USE source bytes do not match supplied SHA-256")
        if not isinstance(encoding, str) or not encoding.strip():
            raise ValueError("a declared source encoding is required")
        try:
            text = source_bytes.decode(encoding, errors="strict")
        except (LookupError, UnicodeDecodeError) as exc:
            raise DisciplineGatewayError(
                f"source cannot be decoded strictly as {encoding!r}; "
                "USE retains the original bytes and D snapshot was not created"
            ) from exc

        utf8 = text.encode("utf-8")
        utf8_hash = hashlib.sha256(utf8).hexdigest()
        ref = self._integration_ref(run_id, evidence_id, "capture_source")
        existing = self._find_by_ref("SOURCE_CAPTURE", ref)
        if existing is None:
            event = self._request("POST", "/api/sources", {
                "name": name,
                "source_label": source_label,
                "content": text,
                "context": {
                    "integration_ref": ref,
                    "source_byte_sha256": actual_source_hash,
                    "source_encoding": encoding,
                    "decoder": "python-codecs",
                    "decoded_text_sha256": utf8_hash,
                    "use_source_uri": f"urn:use:evidence:{evidence_id}",
                },
            })
            # API returns the appended event, including blob_sha256.
            payload = event.get("payload", event)
        else:
            payload = existing.get("payload", {})
        discipline_source_id = payload.get("source_id")
        discipline_blob_hash = payload.get("blob_sha256")
        if not discipline_source_id or discipline_blob_hash != utf8_hash:
            raise DisciplineGatewayError(
                "Discipline source receipt does not match the canonical UTF-8 "
                "text representation; cross-system link remains unconfirmed"
            )
        return DisciplineLink(
            run_id=run_id,
            use_evidence_id=evidence_id,
            source_byte_sha256=actual_source_hash,
            discipline_source_id=discipline_source_id,
            discipline_source_blob_sha256=discipline_blob_hash,
            decoding=encoding,
        )

    def create_position(
        self,
        *,
        link: DisciplineLink,
        statement: str,
        kind: str,
        status: str = "UNKNOWN",
        branch_id: str = "PID1",
        context: dict | None = None,
    ) -> dict:
        """Create/reuse a D claim tied to the exact USE evidence link."""
        if not isinstance(statement, str) or not statement.strip():
            raise ValueError("statement is required")
        ref = {
            "system": "USE",
            "run_id": link.run_id,
            "evidence_id": link.use_evidence_id,
            "operation": "create_claim",
            "source_sha256": link.source_byte_sha256,
            "discipline_source_id": link.discipline_source_id,
            "statement_sha256": hashlib.sha256(statement.encode("utf-8")).hexdigest(),
            "kind": kind,
            "status": status,
            "branch_id": branch_id,
        }
        existing = self._find_by_ref("CLAIM_CREATED", ref)
        if existing is not None:
            return existing.get("payload", {})
        claim_context = {
            **(context or {}),
            "integration_ref": ref,
            "use": {
                "run_id": link.run_id,
                "evidence_id": link.use_evidence_id,
                "source_byte_sha256": link.source_byte_sha256,
            },
        }
        event = self._request("POST", "/api/claims", {
            "branch_id": branch_id,
            "statement": statement,
            "kind": kind,
            "status": status,
            "context": claim_context,
        })
        return event.get("payload", event)

    def link_evidence(
        self,
        *,
        link: DisciplineLink,
        claim_id: str,
        relation: str = "records",
        dependency_group: str,
        method: str,
        conditions: str = "",
    ) -> dict:
        """Create/reuse a D evidence link; duplicate matching is semantic and explicit."""
        if not dependency_group.strip() or not method.strip():
            raise ValueError("dependency_group and method are required")
        for event in self._events():
            if event.get("kind") != "EVIDENCE_LINKED":
                continue
            p = event.get("payload", {})
            if (
                p.get("claim_id") == claim_id
                and p.get("source_id") == link.discipline_source_id
                and p.get("relation") == relation
                and p.get("dependency_group") == dependency_group
                and p.get("method") == method
                and p.get("conditions") == conditions
            ):
                return p
        event = self._request("POST", "/api/evidence", {
            "claim_id": claim_id,
            "source_id": link.discipline_source_id,
            "relation": relation,
            "dependency_group": dependency_group,
            "method": method,
            "conditions": conditions,
        })
        return event.get("payload", event)

    def capture_use_source(
        self,
        payload: bytes,
        *,
        run_id: str,
        use_evidence_id: str,
        source_label: str,
        encoding: str = "utf-8",
        decoder_id: str = "python-codecs",
        decoder_version: str = "stdlib",
        context: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        """integrations/discipline_myshleniya-compatible adapter over capture_text.

        Identity is the stable pair (run_id, use_evidence_id): exact retries
        return the original Discipline source receipt (integration_ref scan).
        Original-byte and canonical UTF-8 hashes are both retained.
        """
        if decoder_id != "python-codecs" or decoder_version != "stdlib":
            raise DisciplineGatewayError(
                "unsupported decoder; this adapter decodes strictly via python-codecs"
            )
        if not isinstance(payload, bytes):
            raise TypeError("payload must be bytes")
        for name, value in (("run_id", run_id), ("use_evidence_id", use_evidence_id),
                            ("source_label", source_label), ("encoding", encoding)):
            if not isinstance(value, str) or not value.strip():
                raise DisciplineGatewayError(f"{name} must be a non-empty string")
        link = self.capture_text(
            run_id=run_id,
            evidence_id=use_evidence_id,
            source_bytes=payload,
            source_byte_sha256=hashlib.sha256(payload).hexdigest(),
            encoding=encoding,
            name=source_label,
            source_label=source_label,
        )
        return link.to_dict()

    def link_use_evidence_to_claim(
        self,
        *,
        run_id: str,
        use_evidence_id: str,
        discipline_source_id: str,
        discipline_claim_id: str,
        relation: str,
        dependency_group: str,
        method: str,
        conditions: str = "",
    ) -> dict:
        """integrations-compatible link adapter over link_evidence.

        Deliberately creates/promotes no claims: the edge is appended to the
        existing Discipline EventStore owned by D.
        """
        if relation not in {"supports", "opposes", "contextualizes", "records"}:
            raise DisciplineGatewayError(
                "relation must be one of supports/opposes/contextualizes/records; "
                "D owns the relation grammar"
            )
        ref = self._integration_ref(run_id, use_evidence_id, "capture_source")
        existing = self._find_by_ref("SOURCE_CAPTURE", ref)
        if existing is None:
            raise DisciplineGatewayError(
                "source was never captured for this (run_id, use_evidence_id); "
                "link to a claim is rejected instead of guessing lineage"
            )
        captured = existing.get("payload", {})
        if discipline_source_id != captured.get("source_id"):
            raise DisciplineGatewayError(
                "discipline_source_id does not match the captured source receipt"
            )
        ctx = captured.get("context", {})
        link = DisciplineLink(
            run_id=run_id,
            use_evidence_id=use_evidence_id,
            source_byte_sha256=ctx.get("source_byte_sha256", ""),
            discipline_source_id=discipline_source_id,
            discipline_source_blob_sha256=captured.get("blob_sha256") or "",
            decoding=ctx.get("source_encoding", "utf-8"),
        )
        return self.link_evidence(
            link=link,
            claim_id=discipline_claim_id,
            relation=relation,
            dependency_group=dependency_group,
            method=method,
            conditions=conditions,
        )
