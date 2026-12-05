# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.6.0 evidence-preserving source adapters candidate  
**Date:** 2026-12-05  
**State:** merged; 58-test CI passed before merge.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 colleague transport/CAS/multi-receiver pipeline (PR #14).
- 0.4.1 streaming and USE evidence integration into shared CAS (PR #17).
- 0.5.0 durable delivery outbox and explicit webhook failure semantics (PR #18).
- 0.5.1 supervised outbox worker and concurrent drain protection (PR #20).

## PR #18 — durable delivery outbox
- Merge commit: 53eb4a49e46eb97cb21742363df913405ff1ddae.
- FileOutboxTransport persists CloudEvents before send in the durable JSONL ledger.
- Idempotent enqueue by event ID; same ID with different content is rejected.
- Separate cross-process dispatch lock; append-only attempts, retry schedules, delivery and DLQ transitions.
- Exponential retry delay with cap and configurable max attempts.
- HttpWebhookTransport propagates network/HTTP errors; dry_run=True is explicit test/offline mode.
- HTTP requests carry Idempotency-Key from the CloudEvent extension or event ID.
- Delivery is at-least-once, not exactly-once. A crash after send but before the delivered marker may cause a retry; receiver-side idempotency is required.

## PR #20 — supervised outbox worker
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/20
- Merge commit: 1219927f1d2b8149d6ce09177590d61782bff9f9.
- OutboxWorker.run_once() reports attempted, delivered, retry_scheduled, dead_lettered, pending and DLQ counts.
- run_forever() polls using a stop event; no hidden thread is started by the library.
- CLI: python -m use.outbox_worker --url ... --ledger ... with configurable retry, poll, batch and timeout settings.
- SIGINT/SIGTERM stop the worker cleanly; JSON-line lifecycle/tick records are emitted for supervisor collection.
- --once supports one-batch operation; --dry-run is explicit and never the default.
- Two concurrent worker instances share a dispatch lock; test confirms one pending event is not double-claimed.
- This worker is intended to run under systemd/Kubernetes/another supervisor.

Example:
```bash
python -m use.outbox_worker --url https://receiver.example/events --ledger data/use-outbox.jsonl
```

## CI evidence
- PR #18 runs 47519156953 and 47519156957 passed (56 tests).
- PR #20 runs 47519383019 and 47519383080 passed (58 tests).
- Real peer repositories are cloned in CI; the Nemoy/Polymath/runtime/ST-CKG integration suite remains active.

## Verified components
- Nemoy: actual writer, ledger reader/verifier, independent statement check, persisted replay and predecessor tamper detection.
- Polymath: actual orchestrator; AgentReport findings retained as OBSERVATION_ONLY; evidence refs only via resolver.
- Runtime protocol: actual fold_with replay.
- ST-CKG: strict ten-field JSON envelope; explicit eight-field loss report for non-injective Claim→Step projection.
- Local event store: process-safe JSONL append, fsync, restart reconstruction, tamper detection and atomic single-event revisions.
- Shared CAS: streaming writes, verified ranges and compact evidence references.
- Transport/receivers: CloudEvents, in-memory bus, webhook adapter, durable outbox, JSON/Markdown/CloudEvents receivers and source→USE→CAS→bus→multi-receiver E2E.

## Production gaps (not marked complete)
- Receiver-side idempotency persistence; sender header alone cannot guarantee exactly-once processing.
- Broker integration (NATS JetStream/Kafka or equivalent) for multi-node throughput and retention.
- Dead-letter replay tooling, operator workflow, alerting and supervisor deployment manifests.
- CAS garbage collection, retention, replication, backup and metadata policy.
- Production source adapters across text/audio/video/image/structured streams.
- Durable publication into Nemoy's canonical main ledger.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk semantic adversarial suite and performance measurements.
- Distributed event-log replication and torn-write recovery.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial QA and colleague's transport/CAS/receiver pipeline. Do not claim exactly-once delivery without receiver-side deduplication and crash tests.


## USE-016 — evidence-preserving source adapters (branch use/source-adapters-0.6.0)
- TextSourceAdapter stores exact UTF-8 bytes for str input; raw bytes are preserved without forced decoding. Optional language_hint is metadata, not a routing assumption.
- StructuredSourceAdapter stores canonical JSON.
- BinarySourceAdapter streams arbitrary audio/video/image/binary media into the shared CAS.
- ChunkedSourceAdapter persists independently addressable chunks and a final manifest; chunks may arrive out of order.
- Finalization requires contiguous zero-based sequence and exactly one final marker on the last chunk.
- Optional byte offsets and millisecond timing metadata are preserved.
- Identical chunks are idempotent only when content and metadata match; conflicting duplicates are rejected.
- Finalization re-verifies every chunk in CAS; reassemble() reconstructs original bytes and checks total size.
- Chunk state and manifests are reconstructed from the durable USE event ledger after restart.
- CI pending on the source-adapter PR.
- Boundary: these adapters preserve source bytes/provenance/timing; they do not themselves perform ASR, OCR, translation, codec decoding or semantic interpretation.
