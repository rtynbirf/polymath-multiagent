# USE-050 — DisciplineGateway

This change adds the first executable D ↔ U bridge without moving either
system's state into the other.

## Runtime contract

- USE owns the original byte sequence, byte SHA-256, encoding declaration,
  and source Evidence/CAS object.
- Discipline receives a strict-decoded text value through its existing
  `POST /api/sources` endpoint. Its EventStore stores UTF-8 bytes.
- The adapter records `run_id`, USE evidence ID, original byte hash,
  declared encoding, decoder identity, and decoded UTF-8 hash in the
  Discipline source context.
- The bridge accepts a source receipt only when the returned Discipline
  blob hash equals SHA-256 of the exact UTF-8 representation sent.
- An unknown or invalid encoding fails closed. USE's original bytes remain
  untouched; no D snapshot is fabricated.
- Claims and evidence links remain native Discipline objects. USE stores
  only the returned IDs and hashes in its own cross-system mapping layer.

## Retry boundary

The current Discipline HTTP API has no server-side idempotency key. The
adapter scans the append-only event journal for stable integration references
before retrying source and claim creation; evidence links are reused by their
full semantic tuple. This prevents ordinary sequential duplicate delivery,
but is not atomic under concurrent requests. It must not be described as
exactly-once. A later additive peer API change is required for race-safe
idempotency.

## Tests

`tests/test_discipline_gateway.py` exercises byte-hash mismatch rejection,
strict decode failure, distinct source-byte and UTF-8 hashes, and retry reuse
for source, claim, and evidence link operations. The repository integration
suite starts the actual Discipline HTTP server from the peer checkout and
creates a source, claim, and evidence link against its real EventStore.

The 2026-12-05 GitHub Actions run completed successfully: the USE unit and
repository integration workflow passed (257 tests), and the broader peer
integration workflow also passed, including the actual Discipline API test.
