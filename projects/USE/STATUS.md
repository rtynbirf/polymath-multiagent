# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.5.1 supervised outbox worker candidate  
**Date:** 2026-12-05  
**State:** merged durable outbox (PR #18) preserved; worker CLI and concurrent-drain hardening committed on branch use/outbox-worker-0.5.1; awaiting CI.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 colleague transport/CAS/multi-receiver pipeline (PR #14).
- 0.4.1 streaming and USE evidence integration into shared CAS (PR #17).
- 0.5.0 durable delivery outbox and explicit webhook failure semantics (PR #18).

## USE-015 — supervised outbox worker (this branch)
Files:
- use/outbox_worker.py
- use/__init__.py
- tests/test_durable_outbox.py

Implemented:
- OutboxWorker.run_once() emits bounded batch metrics: attempted, delivered, retry_scheduled, dead_lettered, pending and DLQ.
- run_forever() polls using a stop event; no hidden thread is started by the library.
- CLI: python -m use.outbox_worker --url ... --ledger ... with configurable retry, poll, batch and timeout settings.
- SIGINT/SIGTERM stop the worker cleanly; JSON-line lifecycle/tick records are emitted to stdout for supervisor collection.
- --once supports one-batch operation; --dry-run is explicit and never the default.
- Two concurrent worker instances share a dispatch lock; tests assert one event is not double-claimed.
- At-least-once delivery remains explicit; receiver-side deduplication is still required.

## Acceptance tests
- Existing outbox persistence, idempotency, retry across restart, retry deadline, max-attempt DLQ and HTTP failure propagation.
- Concurrent two-worker drain and batch metrics.
- CI is configured on the worker PR; result pending.

## Production gaps
- Supervisor deployment unit/manifests, liveness/readiness and operational dashboards.
- Receiver-side idempotency persistence.
- Broker integration for multi-node throughput/retention.
- Dead-letter replay tooling and operator workflow.
- CAS garbage collection/replication/backup and multimodal source/receiver adapters.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from branch use/outbox-worker-0.5.1. Preserve PR #18 semantics; do not claim exactly-once delivery.
