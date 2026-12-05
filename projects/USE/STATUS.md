# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.3.0 durable-ledger increment on top of 0.2.1  
**Date:** 2026-12-05  
**State:** peer integrations, Nemoy tamper/replay checks and durable local JSONL ledger merged; 31-test CI passed before merge.

## Preserved mainline work
- 0.1.3 core package and continuity contract merged through PR #5.
- 0.1.4 added observation path, modality/temporal/assumptions support and adversarial QA (USE-008).
- PR #9 connected real repository APIs.
- PR #10 added Nemoy persisted replay and tamper checks.
- PR #13 added durable file-backed USE event storage.

## Merged integration and storage releases
- PR #9 merge: a8a626aad4dfc1b95de9adb8e21851c887cc49ee
- PR #10 merge: 25232c85e18b3ebcec32590b71224924819bc4cf
- PR #13: https://github.com/rtynbirf/polymath-multiagent/pull/13
- PR #13 merge: a39658d43c4d49f206e77fd0caf78c977e6f5817
- PR #13 pre-merge CI:
  - USE peer integration tests: run 47517808315 — success.
  - USE integration tests: run 47517808349 — success.
- Test log: 31 tests run, OK.

## Durable event ledger (USE-012)
Implemented in projects/USE/prototype/use/core.py:
- Optional JSONL file-backed Ledger; in-memory mode remains the default.
- Cross-process append serialization with OS file locks.
- Append reads and validates the latest chain head while holding the lock; sequence and previous_hash are not taken from stale in-memory state.
- Flush + fsync before append returns.
- Strict JSONL parsing; corrupted records or hash chains fail closed.
- Reopening USE(ledger_path=...) reconstructs evidence, claims, observations, context and supersession state.
- Persistent runtimes refresh state from other writers.
- Revision is one append-only claim.superseded event carrying the replacement, avoiding a half-written two-event revision.
- Inputs are snapshotted at ledger boundaries to prevent later caller mutation from changing stored state.
- Invalid replacement evidence is checked before any supersession event is appended.
- Tests cover restart/replay, concurrent threaded appends, tamper rejection, multi-runtime refresh and invalid-revision rollback.

Usage:
```python
from use import USE
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest({"text": "source payload"}, "application/json")
runtime.refresh()  # explicitly reload after other processes have appended
```

Boundary: this is a durable local JSONL event store with process-safe append, not a distributed consensus log. Shared-network filesystem semantics, crash recovery from a torn final write, replication, backup/retention and blob payload storage require separate acceptance.

## Peer connections

### Nemoy Svidetel
Actual APIs used:
- nemoy_witness.append_to_ledger(record)
- nemoy_witness.read_ledger()
- nemoy_witness.verify_ledger()
- branch_reconciliation.IndependentChecker.verify_statement(statement)

Adapter: integrations/nemoy_svidetel.py
- append_to_nemoy() calls Nemoy's writer, verifies its 12-hex prev_hash ledger, then verifies the detached statement with the independent checker.
- A USE snapshot remains a snapshot: all five domain gates are UNKNOWN; receipt/registration does not claim truth.
- USE-002 test reloads the record from persisted JSONL, independently rechecks its statement, corrupts a predecessor record in the temporary peer checkout, and confirms the following prev_hash link fails verification. Original ledger bytes are restored in finally.
- Remaining production gap: durable publication into Nemoy's canonical main ledger, with deployment/idempotency controls.

### Polymath Multiagent
- Actual PolymathOrchestrator execution and Synthesis/AgentReport conversion are connected.
- Every finding remains a separate OBSERVATION_ONLY record with agent/skill provenance.
- Evidence refs are attached only through a real evidence_resolver; AgentReport text alone is not evidence.

### Runtime Protocol
- Actual fold.fold_with(reducer, events, init) is used by fold_use_history().
- CI verifies replay counts, final sequence/hash and input non-mutation.

### ST-CKG
- Ten Claim fields travel in a strict versioned JSON envelope.
- Missing/extra fields and unknown versions are rejected.
- Claim→Step is blocked by default and reports all eight discarded fields when explicitly allowed.
- Boundary: JSON bridge contract, not native Lean serialization/FFI.

## CI integration harness
- .github/workflows/use-tests.yml
- .github/workflows/use-integration-tests.yml
- Clones actual public peer repositories and executes Nemoy append/chain/independent-checker/replay/tamper tests, runtime fold, real Polymath orchestration and observation ingestion, the 0.1.4 adversarial suite, ST-CKG round-trip tests and durable-ledger tests.
- PR #9 post-merge runs 47517138793 and 47517138782 passed.
- PR #10 pre-merge runs 47517355800 and 47517355834 passed.
- PR #13 pre-merge runs 47517808315 and 47517808349 passed (31 tests).

## Production gaps (not marked complete)
- Durable cross-repository publication into Nemoy's canonical ledger.
- Content-addressed storage for large payloads and range/temporal retrieval.
- Broker-backed transport, delivery retries, ordering and backpressure.
- Production source adapters across text/audio/video/image/structured streams.
- At least two real receiver adapters and end-to-end source→receiver acceptance.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk adversarial suite and independent performance measurements.
- Distributed replication, backups, retention and torn-write recovery for the local JSONL store.

## Next executable actions
1. Add content-addressed payload storage and range/temporal retrieval.
2. Add transport adapters with idempotency, ordering, retries and backpressure.
3. Define production Nemoy publication while preserving Nemoy's writer/verifier.
4. Add real source and receiver adapters and run source→receiver acceptance across structurally different modalities.
5. Extend adversarial suite with partial streaming, timing alignment and multilingual/multimodal counterexamples.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial work. Do not restart architecture or replace real peer APIs with mocks.

## 0.3.0 transport / CAS / receivers (2026-12-05)
- USE-005: protocol-neutral Transport + InMemoryBus (CloudEvents 1.0, idempotency, DLQ) + HttpWebhookTransport
- USE-006: ContentAddressedStore (sha256, verify-on-read, atomic write, fanout, dedup)
- USE-007: JsonReceiver + MarkdownReceiver + CloudEventsReceiver; deliver_all without mutation
- E2E: source → USE → CAS → bus → multi-receiver
- Practices: CNCF CloudEvents, OCI/GitLab CAS layout, events≠commands, quarantine on handler failure
