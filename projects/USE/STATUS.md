# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.4.1 shared-CAS streaming integration  
**Date:** 2026-12-05  
**State:** merged; 50-test CI passed before merge.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 colleague transport/CAS/multi-receiver pipeline (PR #14).
- 0.4.1 streaming and USE evidence integration into the shared CAS (PR #17).

## Colleague pipeline preserved
PR #14 merge commit: cd3e8019b667d6d20590cf3fb006d71dc9dbec11.
- InMemoryBus, HttpWebhookTransport, CloudEvents 1.0, idempotent publish and dead-letter quarantine.
- Shared ContentAddressedStore with sha256:<hex> fanout and metadata sidecars.
- JsonReceiver, MarkdownReceiver and CloudEventsReceiver.
- deliver_all() fans out from canonical semantic_state without mutation.
- End-to-end source→USE→CAS→bus→multi-receiver test.
The task register credits the colleague's USE-005/006/007 work; this branch extends that shared implementation rather than replacing it.

## USE-013 — shared CAS streaming integration
PR #17: https://github.com/rtynbirf/polymath-multiagent/pull/17  
Merge commit: eda584b7fa0ff23139ce9a8b55d1577e5f1865fb.

- ContentAddressedStore.put_stream() hashes and writes large payloads in bounded chunks to a staging file.
- Payload and parent directory are fsync'd before the content address is returned.
- Existing sha256:<hex> fanout and metadata sidecar contract is preserved.
- get_range() verifies the full blob in bounded memory before returning the requested byte range.
- describe() verifies stored content and returns a USE.ingest_blob-compatible reference.
- Strict digest validation rejects path traversal and malformed addresses.
- USE.ingest_blob() stores only a compact reference in the event ledger and sets Evidence.content_hash to the original binary SHA-256; large bytes stay outside JSONL.
- Package-root exports for ContentAddressedStore, InMemoryBus, transport and all three receivers are preserved.
- The duplicate use/blob_store.py and tests/test_blob_store.py introduced by PR #16 were removed; one shared CAS remains.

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

## CI evidence
- PR #17 integration run 47518797198 — success.
- PR #17 peer integration run 47518797186 — success.
- Test log: 50 tests run, OK. Existing transport/CAS/receiver/E2E tests and real Nemoy/Polymath/runtime/ST-CKG tests remain in the suite.

## Other verified components
- Nemoy: actual writer, ledger reader/verifier, independent statement check, persisted replay and predecessor tamper detection.
- Polymath: actual orchestrator; AgentReport findings retained as OBSERVATION_ONLY; evidence refs only via resolver.
- Runtime protocol: actual fold_with replay.
- ST-CKG: strict ten-field JSON envelope; explicit eight-field loss report for non-injective Claim→Step projection.
- USE local event store: process-safe JSONL append, fsync, restart reconstruction, tamper detection and atomic single-event revisions.

## Production gaps (not marked complete)
- Broker-backed durable transport, retries, ordering and backpressure beyond the current in-memory/webhook adapters.
- CAS garbage collection, retention, replication, backup and metadata policy.
- Range reads verify the full blob; chunk/Merkle proofs for partial verification remain future work.
- Production source adapters across text/audio/video/image/structured streams.
- Durable publication into Nemoy's canonical main ledger.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk semantic adversarial suite and performance measurements.
- Distributed replication, backups, retention and torn-write recovery for the local JSONL store.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial QA and the colleague's transport/CAS/receiver pipeline. Do not introduce a parallel CAS implementation.
