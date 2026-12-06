"""Thin, idempotent bridge from USE source evidence into the existing Discipline engine.

This adapter does not mirror claims or rebuild the Discipline ontology. It records
an immutable UTF-8 text view in the peer's EventStore and preserves the original
USE byte hash/encoding as provenance. Human/agent claim creation remains explicit.
"""
from __future__ import annotations

import hashlib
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
            f"USE\\0{run_id}\\0{use_evidence_id}".encode("utf-8")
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
