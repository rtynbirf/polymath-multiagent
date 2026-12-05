"""USE content-addressed blob store (USE-006).

World practices applied:
- Address = SHA-256 hex of content (OCI / GitLab ADR-008 style: sha256:<hex>)
- Verify on every read (integrity is free with CAS)
- Atomic write: temp file + os.replace
- Fanout directory layout: blobs/ab/cd/<fullhash>
- Optional metadata sidecar; retention is caller's policy
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any


def content_hash(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _fanout_path(root: Path, digest: str) -> Path:
    hexpart = digest.split(":", 1)[-1]
    return root / "blobs" / hexpart[:2] / hexpart[2:4] / hexpart


class ContentAddressedStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "blobs").mkdir(exist_ok=True)
        (self.root / "meta").mkdir(exist_ok=True)

    def put(self, data: bytes, *, media_type: str = "application/octet-stream", meta: dict | None = None) -> str:
        digest = content_hash(data)
        path = _fanout_path(self.root, digest)
        if path.exists():
            # dedup: already stored; still verify
            if not self.verify(digest):
                raise ValueError(f"corrupt existing blob: {digest}")
            return digest
        path.parent.mkdir(parents=True, exist_ok=True)
        # atomic write
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".part-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        if meta is not None or media_type:
            mpath = self.root / "meta" / (digest.split(":")[-1] + ".json")
            mpath.write_text(
                json.dumps(
                    {"digest": digest, "media_type": media_type, "size": len(data), **(meta or {})},
                    ensure_ascii=False,
                    sort_keys=True,
                ),
                encoding="utf-8",
            )
        return digest

    def get(self, digest: str) -> bytes:
        path = _fanout_path(self.root, digest)
        if not path.exists():
            raise KeyError(digest)
        data = path.read_bytes()
        if content_hash(data) != digest:
            raise ValueError(f"integrity failure: {digest}")
        return data

    def verify(self, digest: str) -> bool:
        try:
            self.get(digest)
            return True
        except (KeyError, ValueError):
            return False

    def exists(self, digest: str) -> bool:
        return _fanout_path(self.root, digest).exists()

    def put_json(self, obj: Any, **kw) -> str:
        return self.put(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode(), media_type="application/json", **kw)

    def get_json(self, digest: str) -> Any:
        return json.loads(self.get(digest).decode())

    def stats(self) -> dict:
        count = 0
        size = 0
        for p in (self.root / "blobs").rglob("*"):
            if p.is_file() and not p.name.startswith("."):
                count += 1
                size += p.stat().st_size
        return {"blobs": count, "bytes": size, "root": str(self.root)}
