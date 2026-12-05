"""Backend-agnostic transformation pipeline with immutable source provenance."""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from .blobstore import ContentAddressedStore
from .core import Evidence, USE


@dataclass(frozen=True)
class ProcessingResult:
    payload: bytes
    media_type: str
    language: str | None = None
    alignment: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    quality: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ProcessingReceipt:
    transformation_id: str
    source_evidence_id: str
    output_evidence_id: str
    processor_id: str
    processor_version: str
    source_content_hash: str
    output_content_hash: str

    def to_dict(self) -> dict:
        return asdict(self)


class Processor(Protocol):
    processor_id: str
    version: str

    def process(
        self,
        payload: bytes,
        *,
        target_language: str | None = None,
        target_media_type: str | None = None,
        context: dict | None = None,
    ) -> ProcessingResult: ...


class TransformationPipeline:
    """Runs pluggable processors while preserving original and derived evidence.

    A processor is responsible for a specific operation (ASR, OCR, translation,
    TTS, codec conversion, etc.). This class does not invent a processor or claim
    semantic equivalence; it records exactly which backend produced each output.
    """

    def __init__(self, runtime: USE, cas: ContentAddressedStore) -> None:
        self.runtime = runtime
        self.cas = cas

    def transform(
        self,
        source_evidence_id: str,
        processor: Processor,
        *,
        target_language: str | None = None,
        target_media_type: str | None = None,
        context: dict | None = None,
    ) -> ProcessingReceipt:
        if self.runtime.ledger.path is not None:
            self.runtime.refresh()
        source = self.runtime.evidence.get(source_evidence_id)
        if source is None:
            raise KeyError(f"unknown source evidence: {source_evidence_id}")
        if not source.content_hash:
            raise ValueError("source evidence has no content hash")
        processor_id = getattr(processor, "processor_id", None)
        processor_version = getattr(processor, "version", None)
        if not isinstance(processor_id, str) or not processor_id:
            raise ValueError("processor must expose non-empty processor_id")
        if not isinstance(processor_version, str) or not processor_version:
            raise ValueError("processor must expose non-empty version")
        if not isinstance(context or {}, dict):
            raise TypeError("transformation context must be a dict")
        request_context = dict(context or {})
        # Fail before recording a start event if the caller supplied non-serializable metadata.
        json.dumps(request_context, ensure_ascii=False, sort_keys=True)

        transformation_id = uuid.uuid4().hex
        source_digest = "sha256:" + source.content_hash
        source_payload = self.cas.get(source_digest)
        started_at = time.time()
        self.runtime.ledger.append(
            "transformation.started",
            {
                "transformation_id": transformation_id,
                "source_evidence_id": source_evidence_id,
                "source_content_hash": source.content_hash,
                "source_media_type": source.media_type,
                "processor_id": processor_id,
                "processor_version": processor_version,
                "target_language": target_language,
                "target_media_type": target_media_type,
                "context": request_context,
                "started_at": started_at,
            },
        )

        try:
            processor_context = {
                **request_context,
                "source_evidence_id": source_evidence_id,
                "source_content_hash": source.content_hash,
                "source_media_type": source.media_type,
            }
            result = processor.process(
                source_payload,
                target_language=target_language,
                target_media_type=target_media_type,
                context=processor_context,
            )
            if not isinstance(result, ProcessingResult):
                raise TypeError("processor.process must return ProcessingResult")
            if not isinstance(result.payload, bytes):
                raise TypeError("ProcessingResult.payload must be bytes")
            if not isinstance(result.media_type, str) or not result.media_type:
                raise ValueError("ProcessingResult.media_type must be non-empty")
            if not isinstance(result.alignment, list) or not isinstance(result.warnings, list):
                raise TypeError("alignment and warnings must be lists")
            if not isinstance(result.quality, dict):
                raise TypeError("quality must be a dict")
            # Validate every persisted result field before mutating USE state.
            json.dumps(
                {
                    "language": result.language,
                    "alignment": result.alignment,
                    "warnings": result.warnings,
                    "quality": result.quality,
                },
                ensure_ascii=False,
                sort_keys=True,
            )

            output_type = target_media_type or result.media_type
            if output_type != result.media_type:
                raise ValueError(
                    "processor returned media_type different from requested target_media_type"
                )
            digest = self.cas.put(
                result.payload,
                media_type=output_type,
                meta={
                    "modality": "derived",
                    "derived_from": source_evidence_id,
                    "transformation_id": transformation_id,
                    "processor_id": processor_id,
                    "processor_version": processor_version,
                },
            )
            ref = self.cas.describe(digest, media_type=output_type)
            output_context = {
                **request_context,
                "modality": "derived",
                "derived_from": source_evidence_id,
                "source_content_hash": source.content_hash,
                "transformation_id": transformation_id,
                "processor_id": processor_id,
                "processor_version": processor_version,
                "language": result.language or target_language,
                "target_language": target_language,
                "media_type": output_type,
                "alignment": result.alignment,
                "warnings": result.warnings,
                "quality": result.quality,
            }
            output_evidence = self.runtime.ingest_blob(
                ref,
                source_ref=f"urn:use:transformation:{transformation_id}",
                context=output_context,
            )
            receipt = ProcessingReceipt(
                transformation_id=transformation_id,
                source_evidence_id=source_evidence_id,
                output_evidence_id=output_evidence.evidence_id,
                processor_id=processor_id,
                processor_version=processor_version,
                source_content_hash=source.content_hash,
                output_content_hash=output_evidence.content_hash,
            )
            self.runtime.ledger.append(
                "transformation.completed",
                {**receipt.to_dict(), "completed_at": time.time()},
            )
            return receipt
        except Exception as exc:
            self.runtime.ledger.append(
                "transformation.failed",
                {
                    "transformation_id": transformation_id,
                    "source_evidence_id": source_evidence_id,
                    "processor_id": processor_id,
                    "processor_version": processor_version,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "failed_at": time.time(),
                },
            )
            raise

    @property
    def history(self) -> list[dict]:
        events = self.runtime.ledger.reload() if self.runtime.ledger.path is not None else self.runtime.ledger.events
        return [
            event for event in events
            if event["kind"] in {
                "transformation.started",
                "transformation.completed",
                "transformation.failed",
            }
        ]
