"""Content-addressed binary payload storage for USE."""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class BlobRef:
    uri: str
    sha256: str
    size: int
    media_type: str

    def to_dict(self) -> dict:
        return asdict(self)


class BlobStore:
    """Immutable SHA-256-addressed file store with verification on every read."""

    def __init__(self, root: str | os.PathLike) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _sha256(payload: bytes) -> str:
        return hashlib.sha256(payload).hexdigest()

    @staticmethod
    def _validate_hash(value: Any) -> str:
        if not isinstance(value, str) or not _SHA256.fullmatch(value):
            raise ValueError("blob reference must contain a lowercase SHA-256 digest")
        return value

    def blob_path(self, sha256: str) -> Path:
        value = self._validate_hash(sha256)
        return self.root / "sha256" / value[:2] / value[2:]

    def _normalize_ref(self, ref: BlobRef | dict) -> BlobRef:
        if isinstance(ref, BlobRef):
            value = ref
        elif isinstance(ref, dict):
            try:
                value = BlobRef(
                    uri=ref["uri"], sha256=ref["sha256"],
                    size=ref["size"], media_type=ref["media_type"],
                )
            except KeyError as exc:
                raise ValueError(f"incomplete blob reference: missing {exc.args[0]}") from exc
        else:
            raise TypeError("blob reference must be BlobRef or dict")
        sha = self._validate_hash(value.sha256)
        if value.uri != f"urn:sha256:{sha}":
            raise ValueError("blob URI does not match SHA-256 digest")
        if not isinstance(value.size, int) or value.size < 0:
            raise ValueError("blob size must be a non-negative integer")
        if not isinstance(value.media_type, str) or not value.media_type:
            raise ValueError("blob media_type must be non-empty")
        return value

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        if os.name == "nt":
            return
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    def put(self, payload: bytes | bytearray | memoryview, media_type: str) -> BlobRef:
        if not isinstance(payload, (bytes, bytearray, memoryview)):
            raise TypeError("BlobStore.put accepts bytes-like payloads")
        if not isinstance(media_type, str) or not media_type:
            raise ValueError("media_type must be non-empty")
        raw = bytes(payload)
        sha = self._sha256(raw)
        target = self.blob_path(sha)
        target.parent.mkdir(parents=True, exist_ok=True)

        if target.exists():
            existing = target.read_bytes()
            if self._sha256(existing) != sha:
                raise ValueError(f"existing blob is corrupt: {sha}")
            if len(existing) != len(raw):
                raise ValueError(f"existing blob size mismatch: {sha}")
        else:
            descriptor, temporary_name = tempfile.mkstemp(prefix=".use-blob-", dir=target.parent)
            temporary = Path(temporary_name)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                # Concurrent writers of identical bytes converge on the same address.
                if target.exists():
                    existing = target.read_bytes()
                    if self._sha256(existing) != sha:
                        raise ValueError(f"concurrent blob target is corrupt: {sha}")
                    temporary.unlink(missing_ok=True)
                else:
                    os.replace(temporary, target)
                    self._fsync_directory(target.parent)
            finally:
                temporary.unlink(missing_ok=True)

        return BlobRef(uri=f"urn:sha256:{sha}", sha256=sha, size=len(raw), media_type=media_type)

    def get(self, ref: BlobRef | dict) -> bytes:
        value = self._normalize_ref(ref)
        path = self.blob_path(value.sha256)
        try:
            payload = path.read_bytes()
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"blob not found: {value.uri}") from exc
        actual = self._sha256(payload)
        if actual != value.sha256:
            raise ValueError(f"blob integrity failure: expected {value.sha256}, got {actual}")
        if len(payload) != value.size:
            raise ValueError(f"blob size mismatch: expected {value.size}, got {len(payload)}")
        return payload

    def read_range(self, ref: BlobRef | dict, offset: int, length: int) -> bytes:
        value = self._normalize_ref(ref)
        if not isinstance(offset, int) or not isinstance(length, int):
            raise TypeError("offset and length must be integers")
        if offset < 0 or length < 0 or offset + length > value.size:
            raise ValueError("requested byte range is outside the blob")
        payload = self.get(value)
        return payload[offset : offset + length]

    def verify(self, ref: BlobRef | dict) -> dict:
        value = self._normalize_ref(ref)
        payload = self.get(value)
        return {"valid": True, "sha256": value.sha256, "size": len(payload)}
