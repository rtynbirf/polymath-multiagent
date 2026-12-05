# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.5.0 durable delivery outbox  
**Date:** 2026-12-05  
**State:** merged; 56-test CI passed before merge.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 colleague transport/CAS/multi-receiver pipeline (PR #14).
- 0.4.1 streaming and USE evidence integration into shared CAS (PR #17).
- 0.5.0 durable delivery outbox and explicit webhook failure semantics (PR #18).

## PR #18 — durable delivery outbox
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/18
- Merge commit: 53eb4a49e46eb97cb21742363df913405ff1ddae
- Files: use/outbox.py, use/transport.py, use/__init__.py, tests/test_durable_outbox.py, tests/test_transport_cas_receivers.py.
- FileOutboxTransport persists CloudEvents before send in the durable JSONL ledger.
- Idempotent enqueue by event ID; same ID with different content is rejected.
- Separate cross-process dispatch lock prevents two drain workers from claiming the same pending event concurrently.
- Every attempt, retry schedule, delivery and dead-letter transition is append-only and replayable.
- Exponential retry delay with cap and configurable max attempts.
- HttpWebhookTransport now propagates network/HTTP errors instead of swallowing them; dry_run=True is explicit test/offline mode.
- HTTP requests carry Idempotency-Key from the CloudEvent extension or event ID.
- Delivery is explicitly at-least-once, not exactly-once. A crash after send but before the delivered marker may cause a retry; receiver-side idempotency is required.

Usage:
```python
from use import FileOutboxTransport, HttpWebhookTransport, make_ce

webhook = HttpWebhookTransport("https://receiver.example/events")
outbox = FileOutboxTransport(
    "data/use-outbox.jsonl", sender=webhook.publish,
    base_delay=1, max_delay=60, max_attempts=5,
)
outbox.publish(make_ce("com.use.semantic_state.updated", "urn:use", {"x": 1}))
outbox.drain()  # run from a supervised worker/scheduler
```

## CI evidence
- PR #18 peer integration run 47519156953 — success.
- PR #18 USE integration run 47519156957 — success.
- Test log: 56 tests run, OK. Real peer checkouts, prior Nemoy/Polymath/runtime/ST-CKG integrations, durable ledger, CAS streaming, transport/receivers and outbox tests all passed.

## Verified components
- Nemoy: actual writer, ledger reader/verifier, independent statement check, persisted replay and predecessor tamper detection.
- Polymath: actual orchestrator; AgentReport findings retained as OBSERVATION_ONLY; evidence refs only via resolver.
- Runtime protocol: actual fold_with replay.
- ST-CKG: strict ten-field JSON envelope; explicit eight-field loss report for non-injective Claim→Step projection.
- Local event store: process-safe JSONL append, fsync, restart reconstruction, tamper detection and atomic single-event revisions.
- Shared CAS: streaming writes, verified ranges and compact evidence references.
- Transport/receivers: CloudEvents, in-memory bus, webhook adapter, durable outbox, JSON/Markdown/CloudEvents receivers and source→USE→CAS→bus→receiver E2E test.

## Production gaps (not marked complete)
- Supervised background worker/scheduler and operational metrics for outbox.
- Receiver-side idempotency persistence; sender header alone cannot guarantee exactly-once processing.
- Broker integration (NATS JetStream/Kafka or equivalent) for multi-node throughput and retention.
- Dead-letter replay tooling, operator workflow and alerting.
- CAS garbage collection, retention, replication, backup and metadata policy.
- Production source adapters across text/audio/video/image/structured streams.
- Durable publication into Nemoy's canonical main ledger.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk semantic adversarial suite and performance measurements.
- Distributed event-log replication and torn-write recovery.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial QA and the colleague's transport/CAS/receiver pipeline. Do not claim exactly-once delivery without receiver-side deduplication and crash tests.
