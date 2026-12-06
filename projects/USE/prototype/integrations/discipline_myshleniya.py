"""Thin, idempotent bridge from USE source evidence into the existing Discipline engine.

This adapter does not mirror claims or rebuild the Discipline ontology. It records
an immutable UTF-8 text view in the peer's EventStore and preserves the original
USE byte hash/encoding as provenance. Human/agent claim creation remains explicit.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


class DisciplineGatewayError(ValueError):
    """The source cannot be represented safely in the Discipline peer."""


class DisciplineIdempotencyConflict(DisciplineGatewayError):
    """A previously used cross-system identity now refers to different bytes."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class DisciplineGateway:
    """Connect USE source evidence to an injected existing ThinkingModel instance."""

    def __init__(self, thinking_model: Any):
        if not callable(getattr(thinking_model, "capture_source", None)):
            raise TypeError("thinking_model must expose capture_source()")
        if not callable(getattr(getattr(thinking_model, "store", None), "events", None)):
            raise TypeError("thinking_model.store must expose events()")
        self.model = thinking_model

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
    ) -> dict[str, Any]:
        """Capture a decoded text view once; retain original-byte and decoded hashes.

        Identity is the stable pair (run_id, use_evidence_id). Exact retries return
        the original Discipline source receipt. Reuse with changed bytes/decoding
        is rejected instead of silently creating another source.
        """
        if not isinstance(payload, bytes):
            raise TypeError("payload must be bytes")
        for name, value in (("run_id", run_id), ("use_evidence_id", use_evidence_id),
                            ("source_label", source_label), ("encoding", encoding),
                            ("decoder_id", decoder_id), ("decoder_version", decoder_version)):
            if not isinstance(value, str) or not value.strip():
                raise DisciplineGatewayError(f"{name} must be a non-empty string")

        source_byte_sha256 = _sha256(payload)
        try:
            decoded_text = payload.decode(encoding, errors="strict")
        except (LookupError, UnicodeDecodeError) as exc:
            raise DisciplineGatewayError(f"source decoding failed for declared encoding {encoding!r}") from exc
        decoded_bytes = decoded_text.encode("utf-8")
        decoded_text_sha256 = _sha256(decoded_bytes)

        integration_ref = {
            "system": "USE",
            "run_id": run_id,
            "evidence_id": use_evidence_id,
            "source_byte_sha256": source_byte_sha256,
            "encoding": encoding,
            "decoder_id": decoder_id,
            "decoder_version": decoder_version,
            "decoded_text_sha256": decoded_text_sha256,
        }
        idempotency_key = _sha256(
            f"USE\0{run_id}\0{use_evidence_id}".encode("utf-8")
        )
        supplied_context = dict(context or {})
        supplied_context["integration_ref"] = {
            **integration_ref,
            "idempotency_key": idempotency_key,
        }

        for event in self.model.store.events():
            if event.get("kind") != "SOURCE_CAPTURE":
                continue
            existing = event.get("payload", {})
            ref = (existing.get("context") or {}).get("integration_ref") or {}
            if ref.get("idempotency_key") != idempotency_key:
                continue
            if (ref.get("source_byte_sha256") != source_byte_sha256
                    or ref.get("decoded_text_sha256") != decoded_text_sha256
                    or ref.get("encoding") != encoding
                    or ref.get("decoder_id") != decoder_id
                    or ref.get("decoder_version") != decoder_version):
                raise DisciplineIdempotencyConflict(
                    "USE source identity was already captured with different bytes or decoding"
                )
            if existing.get("blob_sha256") != decoded_text_sha256:
                raise DisciplineGatewayError("existing Discipline blob hash does not match its provenance")
            return {
                "status": "REPLAYED",
                "discipline_event_id": event["event_id"],
                "discipline_event_hash": event["hash"],
                "discipline_source_id": existing["source_id"],
                "source_byte_sha256": source_byte_sha256,
                "decoded_text_sha256": decoded_text_sha256,
                "idempotency_key": idempotency_key,
            }

        event = self.model.capture_source(
            name=f"USE source {use_evidence_id}",
            source_label=source_label,
            content=decoded_text,
            context=supplied_context,
        )
        if event.get("payload", {}).get("blob_sha256") != decoded_text_sha256:
            raise DisciplineGatewayError("captured Discipline blob hash differs from decoded UTF-8 text")
        return {
            "status": "CAPTURED",
            "discipline_event_id": event["event_id"],
            "discipline_event_hash": event["hash"],
            "discipline_source_id": event["payload"]["source_id"],
            "source_byte_sha256": source_byte_sha256,
            "decoded_text_sha256": decoded_text_sha256,
            "idempotency_key": idempotency_key,
        }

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
    ) -> dict[str, Any]:
        """Link a captured USE source to an already-existing Discipline claim.

        This deliberately does not create/promote claims. The integration edge is
        recorded as an additional append-only event in the existing Discipline
        EventStore; the canonical EVIDENCE_LINKED event remains owned by D.
        """
        values = {
            "run_id": run_id,
            "use_evidence_id": use_evidence_id,
            "discipline_source_id": discipline_source_id,
            "discipline_claim_id": discipline_claim_id,
            "relation": relation,
            "dependency_group": dependency_group,
            "method": method,
            "conditions": conditions,
        }
        for name, value in values.items():
            if not isinstance(value, str) or (name != "conditions" and not value.strip()):
                raise DisciplineGatewayError(f"{name} must be a non-empty string")
        if relation not in {"supports", "opposes", "contextualizes", "records"}:
            raise DisciplineGatewayError("unsupported evidence relation")
        if not dependency_group.strip() or not method.strip():
            raise DisciplineGatewayError("dependency_group and method are required")

        state = self.model.state()
        source = next((item for item in state["sources"]
                       if item.get("source_id") == discipline_source_id), None)
        if source is None:
            raise DisciplineGatewayError("Discipline source does not exist")
        ref = (source.get("context") or {}).get("integration_ref") or {}
        if (ref.get("system") != "USE" or ref.get("run_id") != run_id
                or ref.get("evidence_id") != use_evidence_id):
            raise DisciplineGatewayError("Discipline source is not bound to this USE run/evidence")

        identity = f"USE-LINK\\0{run_id}\\0{use_evidence_id}\\0{discipline_claim_id}"
        idempotency_key = _sha256(identity.encode("utf-8"))
        spec = {**values, "idempotency_key": idempotency_key}
        spec_hash = _sha256(json.dumps(spec, ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":")).encode("utf-8"))
        events = self.model.store.events()
        for event in events:
            if event.get("kind") != "USE_EVIDENCE_LINKED":
                continue
            prior = event.get("payload", {})
            if prior.get("idempotency_key") != idempotency_key:
                continue
            if prior.get("spec_sha256") != spec_hash:
                raise DisciplineIdempotencyConflict(
                    "USE evidence link identity was already used with a different link specification"
                )
            return {
                "status": "REPLAYED",
                "discipline_evidence_id": prior["discipline_evidence_id"],
                "discipline_event_id": prior["discipline_event_id"],
                "discipline_link_event_id": event["event_id"],
                "discipline_link_event_hash": event["hash"],
                "idempotency_key": idempotency_key,
            }

        existing_evidence = None
        for event in events:
            if event.get("kind") != "EVIDENCE_LINKED":
                continue
            prior = event.get("payload", {})
            if prior.get("claim_id") == discipline_claim_id and prior.get("source_id") == discipline_source_id:
                same = all(prior.get(key) == values[key] for key in
                           ("relation", "dependency_group", "method", "conditions"))
                if not same:
                    raise DisciplineIdempotencyConflict(
                        "an existing Discipline evidence edge for this claim/source has different semantics"
                    )
                existing_evidence = event
                break

        if existing_evidence is None:
            evidence_event = self.model.link_evidence(
                discipline_claim_id, discipline_source_id, relation,
                dependency_group, method, conditions,
            )
        else:
            evidence_event = existing_evidence

        link_event = self.model.store.append("USE_EVIDENCE_LINKED", {
            **spec,
            "spec_sha256": spec_hash,
            "discipline_evidence_id": evidence_event["payload"]["evidence_id"],
            "discipline_event_id": evidence_event["event_id"],
            "discipline_event_hash": evidence_event["hash"],
        })
        return {
            "status": "LINKED",
            "discipline_evidence_id": evidence_event["payload"]["evidence_id"],
            "discipline_event_id": evidence_event["event_id"],
            "discipline_link_event_id": link_event["event_id"],
            "discipline_link_event_hash": link_event["hash"],
            "idempotency_key": idempotency_key,
        }
