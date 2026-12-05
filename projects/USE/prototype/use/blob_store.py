"""Content-addressed binary payload storage for USE."""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from typing import Any, BinaryIO


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_DEFAULT_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class BlobRef:
    uri: str
    sha256: str
    size: int
    media_type: str

    def to_dict(self) -> dict:
        return asdict(self)


class BlobStore:
    """Immutable SHA-256-addressed file store with streaming verification."""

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
        if type(value.size) is not int or value.size < 0:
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

    @staticmethod
    def _hash_file(path: Path, chunk_size: int = _DEFAULT_CHUNK_SIZE) -> tuple[str, int]:
        hasher = hashlib.sha256()
        size = 0
        with open(path, "rb") as stream:
            while True:
                chunk = stream.read(chunk_size)
                if not chunk:
                    break
                hasher.update(chunk)
                size += len(chunk)
        return hasher.hexdigest(), size

    def put(self, payload: bytes | bytearray | memoryview, media_type: str) -> BlobRef:
        if not isinstance(payload, (bytes, bytearray, memoryview)):
            raise TypeError("BlobStore.put accepts bytes-like payloads")
        return self.put_stream(BytesIO(bytes(payload)), media_type)

    def put_stream(self, stream: BinaryIO, media_type: str,
                   chunk_size: int = _DEFAULT_CHUNK_SIZE) -> BlobRef:
        """Stream a large source into a staged file, hashing without buffering it all."""
        if not hasattr(stream, "read"):
            raise TypeError("stream must provide read(size)")
        if not isinstance(media_type, str) or not media_type:
            raise ValueError("media_type must be non-empty")
        if type(chunk_size) is not int or chunk_size <= 0:
            raise ValueError("chunk_size must be a positive integer")

        staging = self.root / ".staging"
        staging.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(prefix=".use-blob-", dir=staging)
        temporary = Path(temporary_name)
        hasher = hashlib.sha256()
        size = 0
        try:
            with os.fdopen(descriptor, "wb") as target_stream:
                while True:
                    chunk = stream.read(chunk_size)
                    if not chunk:
                        break
                    if not isinstance(chunk, (bytes, bytearray, memoryview)):
                        raise TypeError("binary blob stream must return bytes")
                    raw_chunk = bytes(chunk)
                    target_stream.write(raw_chunk)
                    hasher.update(raw_chunk)
                    size += len(raw_chunk)
                target_stream.flush()
                os.fsync(target_stream.fileno())

            sha = hasher.hexdigest()
            target = self.blob_path(sha)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                existing_hash, existing_size = self._hash_file(target)
                if existing_hash != sha or existing_size != size:
                    raise ValueError(f"existing blob is corrupt: {sha}")
                temporary.unlink(missing_ok=True)
            else:
                # Same-content concurrent writers converge to the same address.
                os.replace(temporary, target)
                self._fsync_directory(target.parent)
            return BlobRef(uri=f"urn:sha256:{sha}", sha256=sha,
                           size=size, media_type=media_type)
        finally:
            temporary.unlink(missing_ok=True)

    def get(self, ref: BlobRef | dict) -> bytes:
        value = self._normalize_ref(ref)
        path = self.blob_path(value.sha256)
        try:
            actual_hash, actual_size = self._hash_file(path)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"blob not found: {value.uri}") from exc
        if actual_hash != value.sha256:
            raise ValueError(f"blob integrity failure: expected {value.sha256}, got {actual_hash}")
        if actual_size != value.size:
            raise ValueError(f"blob size mismatch: expected {value.size}, got {actual_size}")
        return path.read_bytes()

    def read_range(self, ref: BlobRef | dict, offset: int, length: int) -> bytes:
        value = self._normalize_ref(ref)
        if type(offset) is not int or type(length) is not int:
            raise TypeError("offset and length must be integers")
        if offset < 0 or length < 0 or offset + length > value.size:
            raise ValueError("requested byte range is outside the blob")
        path = self.blob_path(value.sha256)
        try:
            actual_hash, actual_size = self._hash_file(path)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"blob not found: {value.uri}") from exc
        if actual_hash != value.sha256 or actual_size != value.size:
            raise ValueError("blob integrity or size verification failed")
        with open(path, "rb") as stream:
            stream.seek(offset)
            result = stream.read(length)
        if len(result) != length:
            raise IOError("short read while retrieving verified blob range")
        return result

    def verify(self, ref: BlobRef | dict) -> dict:
        value = self._normalize_ref(ref)
        path = self.blob_path(value.sha256)
        actual_hash, actual_size = self._hash_file(path)
        if actual_hash != value.sha256 or actual_size != value.size:
            raise ValueError("blob integrity or size verification failed")
        return {"valid": True, "sha256": value.sha256, "size": actual_size}
