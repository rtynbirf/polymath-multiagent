# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.5.0 durable delivery outbox candidate  
**Date:** 2026-12-05  
**State:** merged baseline through PR #17 preserved; durable outbox and explicit webhook failure semantics committed on branch use/durable-outbox-0.5.0; awaiting CI.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 colleague transport/CAS/multi-receiver pipeline (PR #14).
- 0.4.1 streaming and USE evidence integration into shared CAS (PR #17).

## USE-014 — durable delivery outbox (this branch)
Files:
- use/outbox.py
- use/transport.py
- use/__init__.py
- tests/test_durable_outbox.py
- tests/test_transport_cas_receivers.py

Implemented:
- FileOutboxTransport persists CloudEvents in the durable JSONL ledger before any send.
- Idempotent enqueue by event ID; reusing an ID with different content is rejected.
- Separate cross-process dispatch lock prevents two drain workers from claiming the same pending event concurrently.
- Every attempt, retry schedule, delivery and dead-letter transition is append-only and replayable.
- Exponential retry delay with cap and configurable max attempts.
- Dead-letter quarantine after max attempts; no silent drop.
- At-least-once delivery semantics are explicit. A crash after send but before the delivered marker can cause a retry; stable event ID/Idempotency-Key enables receiver deduplication.
- HttpWebhookTransport now propagates network/HTTP errors instead of swallowing them. dry_run=True is an explicit test/offline mode.
- HTTP requests carry Idempotency-Key from the CloudEvent extension or event ID.

Usage:
```python
from use import FileOutboxTransport, HttpWebhookTransport, make_ce

webhook = HttpWebhookTransport("https://receiver.example/events")
outbox = FileOutboxTransport(
    "data/use-outbox.jsonl",
    sender=webhook.publish,
    base_delay=1,
    max_delay=60,
    max_attempts=5,
)
event_id = outbox.publish(make_ce("com.use.semantic_state.updated", "urn:use", {"x": 1}))
outbox.drain()  # call from a supervised worker/scheduler
```

## Acceptance tests
- Persisted enqueue and idempotent duplicate across restart.
- Retry schedule survives restart; event is not sent before next_retry_at.
- Successful retry marks delivered.
- Max attempts moves event to DLQ.
- Reusing an event ID with changed content is rejected.
- HttpWebhookTransport explicit dry-run and network failure propagation.
- CI is configured on the outbox PR; result pending.

## Production gaps
- Supervised background worker/scheduler and operational metrics.
- Receiver-side idempotency persistence; sender header alone cannot guarantee exactly-once processing.
- Broker integration (NATS JetStream/Kafka or equivalent) for multi-node throughput and retention.
- Dead-letter replay tooling, operator workflow and alerting.
- CAS garbage collection/replication/backup and multimodal source/receiver adapters.
- Distributed event-log replication and canonical Nemoy publication.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from branch use/durable-outbox-0.5.0. Preserve the shared CAS/transport/receiver pipeline and do not claim exactly-once delivery.
