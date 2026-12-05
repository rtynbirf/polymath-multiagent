"""witness_ledger.py — canonical-compatible engine for the Nemoy witness chain.

USE-002 (projects/USE). This module mirrors the *append-only sha256-chain
mechanics* of `rtynbirf/nemoy-svidetel` `nemoy_witness.py` (verified against
upstream head ``b95f6c4``, engine v1.1.0). It exists ONLY as a fallback for
environments where the real repository is not importable (e.g. GitHub CI
checking out only polymath-multiagent). The real upstream module always takes
precedence: see ``load_upstream()``.

Pinned upstream contract (byte-level):
    ANCHOR      = "NEMOY-WITNESS"
    line_hash(s) = sha256(s.encode('utf-8')).hexdigest()[:12]
    append: record['seq'] = len(existing)+1
            prev_hash = line_hash(ANCHOR)            if ledger empty
                      = line_hash(canonical(prev))   otherwise
            canonical(x) = json.dumps(x, ensure_ascii=False, sort_keys=True,
                                      separators=(',', ':'))
            raw line written with sort_keys=False, separators=(',', ':'), '\\n'
    verify: empty ledger -> (False, 0, 'ledger empty')
            row i (0-based): prev_hash == line_hash(ANCHOR) if i == 0
                             else line_hash(canonical(records[i-1]))

Compatibility with upstream is cross-checked by
``tests/test_nemoy_integration.py`` when the real repo is importable.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

ANCHOR = "NEMOY-WITNESS"
UPSTREAM_REPO = "rtynbirf/nemoy-svidetel"
UPSTREAM_FILE = "nemoy_witness.py"
# Upstream head this mirror was verified against (append/verify mechanics).
UPSTREAM_PINNED_COMMIT = "b95f6c4"


def canonical_raw(value) -> bytes:
    """Byte-identical to upstream canonical form (and to use.core.canonical)."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def line_hash(s: str) -> str:
    """sha256 of a raw line, truncated to 12 hex chars — upstream mechanic."""
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


class WitnessLedger:
    """Fallback append-only JSONL ledger with the Nemoy sha256-chain."""

    def __init__(self, path):
        self.path = Path(path)

    # -- read -------------------------------------------------------------
    def records(self) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        return out

    # -- append (upstream mechanic) ---------------------------------------
    def append(self, record: dict) -> dict:
        existing = self.records()
        record = dict(record)
        record["seq"] = len(existing) + 1
        if not existing:
            prev_hash = line_hash(ANCHOR)
        else:
            prev_hash = line_hash(canonical_raw(existing[-1]).decode("utf-8"))
        record["prev_hash"] = prev_hash
        line = json.dumps(record, ensure_ascii=False, sort_keys=False, separators=(",", ":"))
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        return record

    # -- verify (upstream mechanic, including the empty-ledger verdict) ---
    def verify(self) -> tuple[bool, int, str]:
        records = self.records()
        if not records:
            return False, 0, "ledger empty"
        for i, r in enumerate(records):
            expected = line_hash(ANCHOR) if i == 0 else line_hash(
                canonical_raw(records[i - 1]).decode("utf-8")
            )
            if r.get("prev_hash") != expected:
                return False, i + 1, (
                    f"row {i + 1}: prev_hash mismatch (expected {expected}, got {r.get('prev_hash')})"
                )
        return True, len(records), f"chain intact ({len(records)} records)"


# ---- real upstream loader -------------------------------------------------

def find_upstream(explicit: str | None = None) -> Path | None:
    """Locate a local clone of rtynbirf/nemoy-svidetel containing nemoy_witness.py.

    Order: explicit argument -> env NEMOY_SVIDETEL_PATH -> env USE_NEMOY_PATH
    (peer CI harness variable) -> candidate sibling clones next to this
    repository (walks up from projects/USE/prototype).
    """
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("NEMOY_SVIDETEL_PATH")
    if env:
        candidates.append(Path(env))
    peer_ci_env = os.environ.get("USE_NEMOY_PATH")
    if peer_ci_env:
        candidates.append(Path(peer_ci_env))
    here = Path(__file__).resolve()
    for parent in list(here.parents)[:6]:
        candidates.append(parent / "nemoy-svidetel")
    for c in candidates:
        if (c / UPSTREAM_FILE).exists():
            return c
    return None


def load_upstream(explicit: str | None = None):
    """Import the REAL nemoy_witness module from a local clone.

    Returns the module object, or None when the repository is unavailable.
    The upstream module manages its own LEDGER_PATH; callers that must not
    touch the real ledger patch ``module.LEDGER_PATH`` (the pattern used by
    upstream's own tests/test_metamorphic.py).
    """
    repo = find_upstream(explicit)
    if repo is None:
        return None
    name = "use_upstream_nemoy_witness"
    if name in sys.modules:
        # Cache: re-executing the module body would reset its module-level
        # LEDGER_PATH and break caller patching (and duplicate sys.path work).
        return sys.modules[name]
    module = importlib.util.module_from_spec(spec := importlib.util.spec_from_file_location(name, repo / UPSTREAM_FILE))
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
