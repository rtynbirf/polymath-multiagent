# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.4.0 content-addressed payload increment on top of 0.3.0  
**Date:** 2026-12-05  
**State:** implementation and tests committed on branch use/blob-store-0.4.0; awaiting CI.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions.
- PR #13 merge commit: a39658d43c4d49f206e77fd0caf78c977e6f5817; 31 tests passed pre-merge.

## USE-006 — content-addressed payload store (this branch)
Files:
- use/blob_store.py
- use/core.py (Evidence.make, USE.ingest_blob)
- use/__init__.py
- tests/test_blob_store.py

Implemented:
- SHA-256-addressed immutable binary storage with deterministic paths.
- Streaming put_stream() hashes and writes in bounded chunks to a staging file.
- fsync of payload and parent directory before returning the reference.
- Deduplicated writes converge on the same content address.
- get(), verify() and read_range() verify the digest and declared size.
- read_range() verifies the full file in bounded memory before returning the requested bytes.
- Strict reference validation rejects path traversal, malformed digest, mismatched URI, invalid size and missing media type.
- USE.ingest_blob() stores a compact reference in the event ledger and sets Evidence.content_hash to the original binary SHA-256; large bytes do not enter JSONL.
- Public BlobRef and BlobStore exports.

Usage:
```python
from use import BlobStore, USE

blobs = BlobStore("data/blobs")
ref = blobs.put_stream(source_stream, "video/mp4")
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest_blob(ref, source_ref="capture://segment/42")
part = blobs.read_range(ref, offset=0, length=4096)
```

## Acceptance tests
- Same-content deduplication and exact readback.
- Streaming put with small chunk sizes.
- Bounded range reads and boundary rejection.
- Corruption detection.
- Path traversal rejection.
- Large binary payload stored out-of-line; persistent USE evidence contains only compact reference and original content hash.
- CI is configured on PR #15; result pending.

## Production gaps
- Blob retention, garbage collection, replication and backup.
- Range reads currently verify the entire blob before returning a range; chunk/Merkle proofs for partial verification remain future work.
- Broker-backed transport, delivery retries, ordering and backpressure.
- Production source adapters across text/audio/video/image/structured streams.
- At least two real receiver adapters and end-to-end source→receiver acceptance.
- Durable publication into Nemoy's canonical main ledger.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk semantic adversarial suite and performance measurements.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from branch use/blob-store-0.4.0 and latest CI. Preserve 0.1.4 adversarial tests and the merged durable ledger; do not move large payload bytes back into JSONL.
