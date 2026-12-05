# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.2.0 integration layer merged on top of 0.1.4  
**Date:** 2026-12-05  
**State:** real peer integrations merged; pre-merge and post-merge integration CI passed.

## Preserved mainline work
- 0.1.3 core package and continuity contract merged through PR #5.
- 0.1.4 added observation path, modality/temporal/assumptions support and adversarial QA (USE-008).
- The colleague's 20-test adversarial suite and reverse-direction ST-CKG lossy guard are preserved.
- PR #9 adds real repository API integrations and peer-connected CI.

## Merged integration release
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/9
- Merge commit: a8a626aad4dfc1b95de9adb8e21851c887cc49ee
- Branch: use/real-integrations-0.2.2
- Post-merge CI:
  - USE integration tests: run 47517138793 — success.
  - USE peer integration tests: run 47517138782 — success.
- The test log reports 26 tests run, OK. Real peer checkouts were cloned in CI.

## Peer connections

### Nemoy Svidetel
Actual APIs used:
- nemoy_witness.append_to_ledger(record)
- nemoy_witness.verify_ledger()
- branch_reconciliation.IndependentChecker.verify_statement(statement)

Adapter: integrations/nemoy_svidetel.py
- append_to_nemoy() calls Nemoy's writer, verifies its 12-hex prev_hash ledger, then verifies the detached statement with the independent checker.
- The actual peer checker requires gate objects (name/status/detail), not tuple pairs. The first CI run caught this; the schema was corrected and the rerun passed.
- A USE snapshot remains a snapshot: all five domain gates are UNKNOWN; receipt/registration does not claim truth.
- Existing append_to_existing_ledger() compatibility API is retained.
- CI appends to a temporary peer checkout. Durable publication into Nemoy's canonical main ledger remains open.
- Remaining USE-002 work: explicit tamper/replay tests against Nemoy's ledger and production publication.

### Polymath Multiagent
Actual APIs used:
- polymath.Agent, AgentReport
- polymath.PolymathOrchestrator.solve(task)
- polymath.Synthesis

Adapter: integrations/polymath_multiagent.py
- run_polymath() executes the actual orchestrator.
- observations_from_synthesis() retains each report/finding, task, agent, skill, elapsed time and stable observation ID.
- ingest_observations() uses the 0.1.4 observation path; findings do not become claims.
- Evidence refs are attached only through a real evidence_resolver. AgentReport strings alone are not evidence.
- Real orchestrator + observation-ingestion integration passed in CI.

### Runtime Protocol
Actual API used: fold.fold_with(reducer, events, init).
- fold_use_history() defaults to the peer's real fold_with; injected reducer remains available for unit tests.
- CI verifies replay counts, final sequence/hash and input non-mutation.

### ST-CKG
Formal source inspected:
- RequestProject/STCKG/Claim.lean defines ten independent Claim fields.
- Claim.toStep preserves only id and assumptions; toStep_not_injective proves the projection non-injective.
- Evidence.lean keeps EvidenceProfile and RefutableProfile separate.

Adapter: integrations/stckg.py
- encode_claim(), decode_claim(), round_trip_claim() carry all ten fields in a strict versioned JSON envelope.
- Missing/extra fields and unknown versions are rejected.
- Claim→Step is blocked by default and reports all eight discarded fields when explicitly allowed.
- 0.1.4 USE-Claim compatibility and Step→Claim lossy stub are preserved.
- CI verified exact ten-field round-trip and lossy projection accounting.
- Boundary: this is a field-preserving JSON bridge contract, not native Lean serialization/FFI or typed decoding into Lean runtime values.

## CI integration harness
- .github/workflows/use-tests.yml and .github/workflows/use-integration-tests.yml
- Clones actual public peer repositories and executes Nemoy append/chain/independent-checker tests, runtime fold, real Polymath orchestration and observation ingestion, the 0.1.4 adversarial suite, and ST-CKG round-trip tests.
- Pre-merge runs 47517098168 and 47517098172 passed.
- Post-merge runs 47517138793 and 47517138782 passed.

## Production gaps (not marked complete)
- Durable cross-repository publication into Nemoy's canonical ledger.
- Nemoy tamper/replay adversarial suite.
- Persistent USE event store with crash consistency, transactional revision, concurrency control and idempotent append.
- Content-addressed storage for large payloads and range/temporal retrieval.
- Broker-backed transport, delivery retries, ordering and backpressure.
- Production source adapters across text/audio/video/image/structured streams.
- At least two real receiver adapters and end-to-end source→receiver acceptance.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk adversarial suite and independent performance measurements.

## Next executable actions
1. Add Nemoy tamper/replay tests and a durable publication path that preserves the peer's writer/verifier.
2. Add persistent USE event storage and transactional replay semantics without breaking 0.1.4 invariants.
3. Add content-addressed payload storage and transport adapters with idempotency/backpressure.
4. Add real source and receiver adapters and run source→receiver acceptance across structurally different modalities.
5. Extend adversarial suite with partial streaming, timing alignment and multilingual/multimodal counterexamples.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial work. Do not restart architecture or replace real peer APIs with mocks.
