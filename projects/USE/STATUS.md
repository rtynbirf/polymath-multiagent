# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.4.1 CAS streaming integration candidate  
**Date:** 2026-12-05  
**State:** colleague's transport/CAS/receiver pipeline preserved; streaming and USE evidence-reference enhancements committed on branch use/cas-streaming-0.4.1; awaiting CI.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 transport/CAS/multi-receiver pipeline from colleague PR #14: InMemoryBus, HttpWebhookTransport, ContentAddressedStore, Json/Markdown/CloudEvents receivers, deliver_all and source→USE→CAS→bus→multi-receiver E2E.
- PR #14 merge commit: cd3e8019b667d6d20590cf3fb006d71dc9dbec11.
- PR #13 merge commit: a39658d43c4d49f206e77fd0caf78c977e6f5817.

## USE-013 — streaming CAS and USE evidence integration (this branch)
The existing ContentAddressedStore is the single CAS implementation. This branch extends it rather than creating a parallel store.

Files:
- use/blobstore.py
- use/core.py (Evidence.make, USE.ingest_blob)
- use/__init__.py (restores and preserves transport/CAS/receiver exports)
- tests/test_cas_streaming.py
- removes duplicate use/blob_store.py and tests/test_blob_store.py introduced by the parallel branch.

Implemented:
- ContentAddressedStore.put_stream() hashes and writes large payloads in bounded chunks to a staging file.
- fsync of payload and parent directory before returning the content address.
- Existing sha256:<hex> fanout and metadata sidecar contract preserved.
- get_range() verifies the full blob in bounded memory before returning the requested byte range.
- describe() verifies stored content and returns a USE.ingest_blob-compatible reference.
- Strict digest validation rejects path traversal and malformed addresses.
- USE.ingest_blob() stores only the compact reference in the event ledger and sets Evidence.content_hash to the original binary SHA-256; large bytes stay outside JSONL.
- Existing ContentAddressedStore, transport and receiver APIs remain exported from the package root.

Usage:
```python
from use import ContentAddressedStore, USE

cas = ContentAddressedStore("data/cas")
digest = cas.put_stream(source_stream, media_type="video/mp4")
blob_ref = cas.describe(digest)
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest_blob(blob_ref, source_ref="capture://segment/42")
part = cas.get_range(digest, 0, 4096)
```

## Acceptance tests
- Existing colleague tests for CloudEvents, idempotency, DLQ, HTTP webhook adapter, CAS, all three receivers and E2E fanout remain in suite.
- New streaming put, dedupe, verified range, bounds, tamper, path traversal and USE evidence-reference tests.
- CI is configured on the integration PR; result pending.

## Production gaps
- Broker-backed durable transport (InMemoryBus is test/runtime adapter; HttpWebhookTransport is a thin webhook adapter).
- CAS garbage collection, retention, replication, backup and metadata policy.
- Range reads verify the full blob; chunk/Merkle proofs for partial verification remain future work.
- Production source adapters across text/audio/video/image/structured streams.
- Durable publication into Nemoy's canonical main ledger.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk semantic adversarial suite and performance measurements.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from branch use/cas-streaming-0.4.1 and latest CI. Preserve colleague's transport/CAS/receiver implementation; do not reintroduce a second CAS implementation.
