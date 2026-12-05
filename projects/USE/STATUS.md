# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.3.1 — p0-integrations union on top of 0.3.0 durable-ledger  
**Date:** 2026-12-05  
**State:** union merge of the steward batch (`use/p0-integrations-2026-12-05`: USE-002/003/004/008) with the peer-CI line (PRs #9/#10/#13) resolved locally; 84 tests OK peer-connected, 82 passed / 3 skipped CI-parity; PR + CI re-run pending.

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

## P0-integrations steward batch (union merge, agent zai-USE-steward)
Source branch: `use/p0-integrations-2026-12-05` (commits `43dd91f`, `3f4c21f`, `6950da8`, `372ff73`, `9977538`, `e7c1fb5`), inspected against real upstream heads `nemoy-svidetel@b95f6c4`, `runtime-protocol@f345ffc`, `polymath-stckg-core@b09e50f`. Merged with `main` per AGENTS.md policy: both working mechanisms kept, superset wins on overlap, attribution preserved.

- `integrations/witness_ledger.py` (NEW): canonical-compatible mirror of the Nemoy sha256-chain (pinned mechanics incl. empty-ledger verdict); fallback only — the real upstream module always takes precedence (`NEMOY_SVIDETEL_PATH` or sibling-clone discovery).
- `integrations/nemoy_svidetel.py`: two declared contracts in one module — steward witness path (`resolve_backend` upstream→mirror→injected, `append_snapshot`, `statement_hash` byte-compatible with upstream `IndependentChecker`, verified: upstream `canonical_hash` == `use.core.digest`) and peer direct path (`append_to_nemoy`, DGF-shaped `finding_record_dgf`, kept verbatim from PR #9/#10 line).
- `integrations/polymath_multiagent.py`: peer API (`run_polymath`, sha256 observation ids, `evidence_resolver`, `synthesis_observation_bundle`, `ingest_observations`) + steward evidence gate (`evidence_gate`, `promote_observation`): promotion only via ingest-then-assert; pre-built claims or NON-EMPTY pre-set evidence refs denied; empty refs are not a bypass. Core `assert_claim` remains the hard stop.
- `integrations/stckg.py`: peer strict ten-field envelope (verbatim) + steward full-fidelity bridge: injective `IdRegistry` (uuid↔ℕ, no hash-to-int fabrication), per-field accounting, sidecar preservation, `from_stckg_claim` refuses silent defaults; `project_to_step` polymorphic over both input shapes, blocked by default, exact loss reports; executable `step_collision` counterexample. Bridge updated to core 0.2.x Claim (12 fields): `temporal` SIDECAR_ONLY, `assumptions` TRANSFORMED with originals in sidecar and exact reconstruction.
- `tests/`: adversarial suite extended with 21 tests; revision-order test updated to the 0.2.x one-event supersession contract; two core weaknesses kept visible: (1) `conflicts()` ignores modality divergence over the same triple; (2) core accepts claims with empty `evidence_refs` (delivered with empty `prov:wasDerivedFrom`).
- Verification (2026-12-05, steward sandbox, sibling peer clones): `python -m unittest discover -s tests` with `USE_NEMOY_PATH`/`USE_RUNTIME_PROTOCOL_PATH`/`USE_POLYMATH_PATH` → **84 tests, OK**; CI-parity without peer env → 82 passed, 3 skipped (skipUnless-gated peer-harness tests). ruff: mechanical findings fixed; 2 pre-existing peer-line findings remain (TRY004 pinned by peer test semantics, F841 in peer test).
- Merge state: VERIFIED pending PR merge + CI re-run.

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
- branch_reconciliation.canonical_hash (cross-verified byte-identical with use.core.digest)

Adapter: integrations/nemoy_svidetel.py
- append_to_nemoy() calls Nemoy's writer, verifies its 12-hex prev_hash ledger, then verifies the detached statement with the independent checker.
- append_snapshot() (steward path) resolves the backend honestly — upstream module, pinned mirror, or injected append_fn — and labels which one received the record; the mirror never reports itself as a repository connection.
- A USE snapshot remains a snapshot: gates stay UNKNOWN unless USE ledger integrity was actually verified; receipt/registration does not claim truth.
- Peer-harness test reloads the record from persisted JSONL, independently rechecks its statement, corrupts a predecessor record in the temporary peer checkout, and confirms the following prev_hash link fails verification. Original ledger bytes are restored in finally.
- Remaining production gap: durable publication into Nemoy's canonical main ledger, with deployment/idempotency controls.

### Polymath Multiagent
- Actual PolymathOrchestrator execution and Synthesis/AgentReport conversion are connected.
- Every finding remains a separate OBSERVATION_ONLY record with agent/skill provenance.
- Evidence refs are attached only through a real evidence_resolver; AgentReport text alone is not evidence.
- Claim promotion exists but is gated: evidence_gate()/promote_observation() ingest the finding content as Evidence first, then assert a Claim with confidence=None; bypass attempts are denied by the gate and by the core evidence-ref check.

### Runtime Protocol
- Actual fold.fold_with(reducer, events, init) is used by fold_use_history().
- CI verifies replay counts, final sequence/hash and input non-mutation.

### ST-CKG
- Ten Claim fields travel in a strict versioned JSON envelope (missing/extra fields and unknown versions rejected) — peer CI path.
- Full-fidelity mirrored bridge with IdRegistry, per-field accounting and sidecar preservation — steward path; both directions refuse silent defaults.
- Claim→Step is blocked by default for both input shapes and reports exact discarded fields when explicitly allowed; the upstream toStep_not_injective counterexample is executable in Python.
- Boundary: JSON bridge contracts, not native Lean serialization/FFI.

## CI integration harness
- .github/workflows/use-tests.yml
- .github/workflows/use-integration-tests.yml
- Clones actual public peer repositories and executes Nemoy append/chain/independent-checker/replay/tamper tests, runtime fold, real Polymath orchestration and observation ingestion, the adversarial suite, ST-CKG round-trip tests (envelope + full-fidelity bridge) and durable-ledger tests.
- PR #9 post-merge runs 47517138793 and 47517138782 passed.
- PR #10 pre-merge runs 47517355800 and 47517355834 passed.
- PR #13 pre-merge runs 47517808315 and 47517808349 passed (31 tests).
- Union-merge PR: pending (see TASKS.md completion log for the run IDs after merge).

## Production gaps (not marked complete)
- Durable cross-repository publication into Nemoy's canonical ledger.
- Content-addressed storage for large payloads and range/temporal retrieval.
- Broker-backed transport, delivery retries, ordering and backpressure.
- Production source adapters across text/audio/video/image/structured streams.
- At least two real receiver adapters and end-to-end source→receiver acceptance.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk adversarial suite and independent performance measurements.
- Distributed replication, backups, retention and torn-write recovery for the local JSONL store.
- End-to-end run with external model executors behind the orchestrator contract.

## Next executable actions
1. Merge the union PR, confirm CI, and have an independent agent re-run the suite against fresh clones.
2. Add content-addressed payload storage and range/temporal retrieval.
3. Add transport adapters with idempotency, ordering, retries and backpressure.
4. Define production Nemoy publication while preserving Nemoy's writer/verifier.
5. Add real source and receiver adapters and run source→receiver acceptance across structurally different modalities.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial work. Do not restart architecture or replace real peer APIs with mocks.
