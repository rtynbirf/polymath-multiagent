"""Evidence-preserving source adapters for text, structured data and binary streams."""
from __future__ import annotations

import json
from typing import Any, BinaryIO, Protocol

from .blobstore import ContentAddressedStore
from .core import USE, Evidence


class SourceAdapter(Protocol):
    def ingest(self, runtime: USE, cas: ContentAddressedStore, source: Any, **kwargs) -> Evidence: ...


class TextSourceAdapter:
    """Store text bytes unchanged; language is a hint, never a routing assumption."""
    def ingest(self, runtime: USE, cas: ContentAddressedStore, source: str | bytes, *,
               source_ref: str | None = None, language_hint: str | None = None,
               context: dict | None = None) -> Evidence:
        if isinstance(source, str):
            raw, encoding = source.encode("utf-8"), "utf-8"
        elif isinstance(source, bytes):
            raw, encoding = source, "unknown"
        else:
            raise TypeError("text source must be str or bytes")
        media_type = "text/plain"
        digest = cas.put(raw, media_type=media_type, meta={"modality": "text", "encoding": encoding})
        ref = cas.describe(digest, media_type=media_type)
        metadata = {**(context or {}), "modality": "text", "encoding": encoding,
                    "language_hint": language_hint, "original_byte_length": len(raw)}
        return runtime.ingest_blob(ref, source_ref=source_ref, context=metadata)


class StructuredSourceAdapter:
    """Canonical JSON intake for JSON-compatible structured sources."""
    def ingest(self, runtime: USE, cas: ContentAddressedStore, source: Any, *,
               source_ref: str | None = None, context: dict | None = None) -> Evidence:
        raw = json.dumps(source, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        media_type = "application/json"
        digest = cas.put(raw, media_type=media_type, meta={"modality": "structured"})
        ref = cas.describe(digest, media_type=media_type)
        metadata = {**(context or {}), "modality": "structured",
                    "serialization": "canonical-json", "original_byte_length": len(raw)}
        return runtime.ingest_blob(ref, source_ref=source_ref, context=metadata)


class BinarySourceAdapter:
    """Stream arbitrary binary media into CAS without decoding or copying to JSON."""
    def ingest(self, runtime: USE, cas: ContentAddressedStore, source: BinaryIO, *,
               media_type: str, source_ref: str | None = None,
               context: dict | None = None, chunk_size: int = 1024 * 1024) -> Evidence:
        digest = cas.put_stream(source, media_type=media_type,
                                meta={"modality": "binary"}, chunk_size=chunk_size)
        ref = cas.describe(digest, media_type=media_type)
        major_type = media_type.split("/", 1)[0].lower()
        modality = major_type if major_type in {"audio", "video", "image"} else "binary"
        metadata = {**(context or {}), "modality": modality,
                    "media_type": media_type, "byte_length": ref["size"]}
        return runtime.ingest_blob(ref, source_ref=source_ref, context=metadata)


class ChunkedSourceAdapter:
    """Persist chunks independently; finalize only a contiguous, ordered manifest."""
    def __init__(self, runtime: USE, cas: ContentAddressedStore) -> None:
        self.runtime, self.cas = runtime, cas

    def _chunks(self, stream_id: str) -> dict[int, dict]:
        if self.runtime.ledger.path is not None:
            self.runtime.refresh()
        result = {}
        for evidence_id, context in self.runtime.context.items():
            if context.get("modality") != "stream-chunk" or context.get("stream_id") != stream_id:
                continue
            evidence = self.runtime.evidence.get(evidence_id)
            if evidence is not None:
                result[context["sequence"]] = {
                    "evidence_id": evidence_id, "ref": evidence.payload,
                    "offset": context.get("offset"),
                    "is_final": context.get("is_final", False),
                    "timestamp_start_ms": context.get("timestamp_start_ms"),
                    "timestamp_end_ms": context.get("timestamp_end_ms"),
                    "media_type": evidence.media_type,
                }
        return result

    def ingest_chunk(self, stream_id: str, sequence: int, payload: bytes, *,
                     media_type: str, source_ref: str | None = None,
                     offset: int | None = None, is_final: bool = False,
                     timestamp_start_ms: int | None = None,
                     timestamp_end_ms: int | None = None) -> Evidence:
        if not isinstance(stream_id, str) or not stream_id:
            raise ValueError("stream_id must be non-empty")
        if type(sequence) is not int or sequence < 0:
            raise ValueError("sequence must be a non-negative integer")
        if not isinstance(payload, bytes):
            raise TypeError("chunk payload must be bytes")
        if not isinstance(media_type, str) or not media_type:
            raise ValueError("media_type must be non-empty")
        if offset is not None and (type(offset) is not int or offset < 0):
            raise ValueError("offset must be a non-negative integer")
        if type(is_final) is not bool:
            raise TypeError("is_final must be bool")
        for timestamp in (timestamp_start_ms, timestamp_end_ms):
            if timestamp is not None and (type(timestamp) is not int or timestamp < 0):
                raise ValueError("timestamps must be non-negative integer milliseconds")
        if (timestamp_start_ms is not None and timestamp_end_ms is not None
                and timestamp_end_ms < timestamp_start_ms):
            raise ValueError("timestamp_end_ms must not precede timestamp_start_ms")

        existing = self._chunks(stream_id)
        digest = self.cas.put(payload, media_type=media_type,
                              meta={"modality": "stream-chunk", "stream_id": stream_id, "sequence": sequence})
        ref = self.cas.describe(digest, media_type=media_type)
        if sequence in existing:
            previous = existing[sequence]
            if (previous["ref"]["sha256"] == ref["sha256"]
                    and previous["offset"] == offset
                    and previous["is_final"] == is_final
                    and previous["media_type"] == media_type
                    and previous["timestamp_start_ms"] == timestamp_start_ms
                    and previous["timestamp_end_ms"] == timestamp_end_ms):
                return self.runtime.evidence[previous["evidence_id"]]
            raise ValueError(f"conflicting duplicate chunk: {stream_id}/{sequence}")
        if any(item["media_type"] != media_type for item in existing.values()):
            raise ValueError("all chunks in one stream must share media_type")
        if any(item["is_final"] and seq < sequence for seq, item in existing.items()):
            raise ValueError("cannot append after a final chunk")
        if is_final and any(seq > sequence for seq in existing):
            raise ValueError("final chunk sequence is earlier than an existing chunk")

        return self.runtime.ingest_blob(
            ref, source_ref=f"{source_ref or stream_id}#chunk={sequence}",
            context={"modality": "stream-chunk", "stream_id": stream_id,
                     "sequence": sequence, "offset": offset, "is_final": is_final,
                     "timestamp_start_ms": timestamp_start_ms,
                     "timestamp_end_ms": timestamp_end_ms},
        )

    def finalize(self, stream_id: str, *, source_ref: str | None = None) -> Evidence:
        if self.runtime.ledger.path is not None:
            self.runtime.refresh()
        for evidence_id, context in self.runtime.context.items():
            if context.get("modality") == "stream-manifest" and context.get("stream_id") == stream_id:
                existing_manifest = self.runtime.evidence.get(evidence_id)
                if existing_manifest is not None:
                    return existing_manifest
        chunks = self._chunks(stream_id)
        if not chunks:
            raise ValueError(f"stream has no chunks: {stream_id}")
        sequences = sorted(chunks)
        if sequences != list(range(len(sequences))):
            raise ValueError(f"stream has missing chunk sequences: {sequences}")
        final_sequences = [seq for seq, item in chunks.items() if item["is_final"]]
        if final_sequences != [sequences[-1]]:
            raise ValueError("exactly the last chunk must carry is_final=True")
        media_types = {item["media_type"] for item in chunks.values()}
        if len(media_types) != 1:
            raise ValueError("all chunks in one stream must share media_type")
        media_type = next(iter(media_types))

        manifest_chunks, cursor = [], 0
        for sequence in sequences:
            item = chunks[sequence]
            if item["offset"] is not None and item["offset"] != cursor:
                raise ValueError(f"non-contiguous offset at sequence {sequence}: expected {cursor}")
            ref = item["ref"]
            verified_ref = self.cas.describe("sha256:" + ref["sha256"], media_type=item["media_type"])
            if verified_ref["size"] != ref["size"]:
                raise ValueError(f"chunk size changed after ingestion: {stream_id}/{sequence}")
            manifest_chunks.append({
                "sequence": sequence, "offset": cursor, "size": ref["size"],
                "sha256": ref["sha256"], "uri": ref["uri"],
                "evidence_id": item["evidence_id"], "is_final": item["is_final"],
                "timestamp_start_ms": item["timestamp_start_ms"],
                "timestamp_end_ms": item["timestamp_end_ms"],
            })
            cursor += ref["size"]

        manifest = {"schema": "use.chunk-manifest/1", "stream_id": stream_id,
                    "media_type": media_type, "total_size": cursor, "chunks": manifest_chunks}
        raw = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        manifest_type = "application/vnd.use.chunk-manifest+json"
        digest = self.cas.put(raw, media_type=manifest_type,
                              meta={"modality": "stream-manifest", "stream_id": stream_id})
        ref = self.cas.describe(digest, media_type=manifest_type)
        return self.runtime.ingest_blob(
            ref, source_ref=source_ref or stream_id,
            context={"modality": "stream-manifest", "stream_id": stream_id,
                     "chunk_count": len(manifest_chunks), "total_size": cursor},
        )

    def reassemble(self, stream_id: str) -> bytes:
        """Rebuild the original byte stream from its verified manifest and chunks."""
        if self.runtime.ledger.path is not None:
            self.runtime.refresh()
        manifest_evidence = None
        for evidence_id, context in self.runtime.context.items():
            if context.get("modality") == "stream-manifest" and context.get("stream_id") == stream_id:
                manifest_evidence = self.runtime.evidence.get(evidence_id)
                break
        if manifest_evidence is None:
            raise KeyError(f"no finalized manifest for stream: {stream_id}")
        manifest = json.loads(self.cas.get("sha256:" + manifest_evidence.content_hash).decode("utf-8"))
        payload = b"".join(
            self.cas.get("sha256:" + item["sha256"])
            for item in sorted(manifest["chunks"], key=lambda item: item["sequence"])
        )
        if len(payload) != manifest["total_size"]:
            raise ValueError("reassembled stream size does not match manifest")
        return payload
