"""USE content-addressed store with streaming writes and verified byte ranges.

Addressing follows sha256:<hex> and a two-level fanout layout. Large payloads
remain outside the event ledger; callers persist only a compact describe() ref.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any, BinaryIO


_SHA256 = re.compile(r"^sha256:([0-9a-f]{64})$")
_DEFAULT_CHUNK_SIZE = 1024 * 1024


def content_hash(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _fanout_path(root: Path, digest: str) -> Path:
    match = _SHA256.fullmatch(digest) if isinstance(digest, str) else None
    if not match:
        raise ValueError("digest must be sha256:<64 lowercase hex characters>")
    hexpart = match.group(1)
    return root / "blobs" / hexpart[:2] / hexpart[2:4] / hexpart


def _fsync_directory(directory: Path) -> None:
    if os.name == "nt":
        return
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _hash_stream(stream: BinaryIO, chunk_size: int = _DEFAULT_CHUNK_SIZE) -> tuple[str, int]:
    hasher = hashlib.sha256()
    size = 0
    while True:
        chunk = stream.read(chunk_size)
        if not chunk:
            break
        if not isinstance(chunk, (bytes, bytearray, memoryview)):
            raise TypeError("binary stream must return bytes")
        raw = bytes(chunk)
        hasher.update(raw)
        size += len(raw)
    return "sha256:" + hasher.hexdigest(), size


class ContentAddressedStore:
    """Immutable CAS with streaming writes, verify-on-read and bounded range reads."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "blobs").mkdir(exist_ok=True)
        (self.root / "meta").mkdir(exist_ok=True)
        (self.root / ".staging").mkdir(exist_ok=True)

    def _write_meta(self, digest: str, media_type: str, size: int,
                    meta: dict | None = None) -> None:
        metadata = {**(meta or {}), "digest": digest, "media_type": media_type, "size": size}
        target = self.root / "meta" / (digest.split(":", 1)[1] + ".json")
        descriptor, temporary_name = tempfile.mkstemp(prefix=".meta-", dir=target.parent)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump(metadata, stream, ensure_ascii=False, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            _fsync_directory(target.parent)
        finally:
            temporary.unlink(missing_ok=True)

    def put(self, data: bytes, *, media_type: str = "application/octet-stream",
            meta: dict | None = None) -> str:
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("put accepts bytes-like payloads")
        return self.put_stream(BytesIO(bytes(data)), media_type=media_type, meta=meta)

    def put_stream(self, stream: BinaryIO, *, media_type: str = "application/octet-stream",
                   meta: dict | None = None, chunk_size: int = _DEFAULT_CHUNK_SIZE) -> str:
        """Hash and stage a large stream in bounded chunks, then atomically install it."""
        if not hasattr(stream, "read"):
            raise TypeError("stream must provide read(size)")
        if not isinstance(media_type, str) or not media_type:
            raise ValueError("media_type must be non-empty")
        if type(chunk_size) is not int or chunk_size <= 0:
            raise ValueError("chunk_size must be a positive integer")

        descriptor, temporary_name = tempfile.mkstemp(prefix=".part-", dir=self.root / ".staging")
        temporary = Path(temporary_name)
        hasher = hashlib.sha256()
        size = 0
        try:
            with os.fdopen(descriptor, "wb") as target:
                while True:
                    chunk = stream.read(chunk_size)
                    if not chunk:
                        break
                    if not isinstance(chunk, (bytes, bytearray, memoryview)):
                        raise TypeError("binary stream must return bytes")
                    raw = bytes(chunk)
                    target.write(raw)
                    hasher.update(raw)
                    size += len(raw)
                target.flush()
                os.fsync(target.fileno())

            digest = "sha256:" + hasher.hexdigest()
            destination = _fanout_path(self.root, digest)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                existing_digest, existing_size = self._hash_path(destination)
                if existing_digest != digest or existing_size != size:
                    raise ValueError(f"corrupt existing blob: {digest}")
                temporary.unlink(missing_ok=True)
            else:
                os.replace(temporary, destination)
                _fsync_directory(destination.parent)
            self._write_meta(digest, media_type, size, meta)
            return digest
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _hash_path(path: Path) -> tuple[str, int]:
        with open(path, "rb") as stream:
            return _hash_stream(stream)

    def get(self, digest: str) -> bytes:
        path = _fanout_path(self.root, digest)
        if not path.exists():
            raise KeyError(digest)
        data = path.read_bytes()
        if content_hash(data) != digest:
            raise ValueError(f"integrity failure: {digest}")
        return data

    def get_range(self, digest: str, offset: int, length: int) -> bytes:
        path = _fanout_path(self.root, digest)
        if type(offset) is not int or type(length) is not int:
            raise TypeError("offset and length must be integers")
        if offset < 0 or length < 0:
            raise ValueError("offset and length must be non-negative")
        if not path.exists():
            raise KeyError(digest)
        # Verify the full file in bounded memory, then read the range from the same descriptor.
        with open(path, "rb") as stream:
            actual_digest, size = _hash_stream(stream)
            if actual_digest != digest:
                raise ValueError(f"integrity failure: {digest}")
            if offset + length > size:
                raise ValueError("requested byte range is outside the blob")
            stream.seek(offset)
            result = stream.read(length)
        if len(result) != length:
            raise IOError("short read from verified CAS blob")
        return result

    def verify(self, digest: str) -> bool:
        try:
            path = _fanout_path(self.root, digest)
            if not path.exists():
                return False
            actual, _ = self._hash_path(path)
            return actual == digest
        except (KeyError, ValueError, OSError):
            return False

    def exists(self, digest: str) -> bool:
        return _fanout_path(self.root, digest).exists()

    def describe(self, digest: str, media_type: str | None = None) -> dict:
        """Return a USE.ingest_blob-compatible reference after verifying stored bytes."""
        path = _fanout_path(self.root, digest)
        if not path.exists():
            raise KeyError(digest)
        actual, size = self._hash_path(path)
        if actual != digest:
            raise ValueError(f"integrity failure: {digest}")
        metadata_path = self.root / "meta" / (digest.split(":", 1)[1] + ".json")
        metadata = {}
        if metadata_path.exists():
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid CAS metadata for {digest}") from exc
        selected_media_type = media_type or metadata.get("media_type") or "application/octet-stream"
        hexpart = digest.split(":", 1)[1]
        return {
            "uri": f"urn:sha256:{hexpart}",
            "sha256": hexpart,
            "size": size,
            "media_type": selected_media_type,
        }

    def put_json(self, obj: Any, **kwargs) -> str:
        raw = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")
        return self.put(raw, media_type="application/json", **kwargs)

    def get_json(self, digest: str) -> Any:
        return json.loads(self.get(digest).decode("utf-8"))

    def stats(self) -> dict:
        count = 0
        size = 0
        for path in (self.root / "blobs").rglob("*"):
            if path.is_file() and not path.name.startswith("."):
                count += 1
                size += path.stat().st_size
        return {"blobs": count, "bytes": size, "root": str(self.root)}
