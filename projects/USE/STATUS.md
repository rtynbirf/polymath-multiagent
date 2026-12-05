# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.2.0 integration candidate on top of 0.1.4  
**Date:** 2026-12-05  
**Branch:** use/real-integrations-0.2.1  
**State:** real peer APIs wired in this branch; peer-integration CI configured. Awaiting test execution.

## Objective
Arbitrary source → evidence-preserving intake → observations → semantic claims/relations/context → conflict-aware reconciliation → receiver-specific delivery. Source language, receiver language, media and channel are parameters, not the architecture's foundation.

## Preserved mainline work
- 0.1.3 core package and continuity contract merged through PR #5.
- 0.1.4 added observation path, modality/temporal/assumptions support and adversarial QA (USE-008).
- Colleague's 20-test suite and reverse-direction ST-CKG lossy guard are preserved in this branch.
- The 0.1.4 test record is retained as historical evidence; current branch tests must be run independently.

## Peer connections implemented

### Nemoy Svidetel
Actual APIs inspected:
- nemoy_witness.append_to_ledger(record)
- nemoy_witness.verify_ledger()
- branch_reconciliation.IndependentChecker.verify_statement(statement)

Adapter: integrations/nemoy_svidetel.py
- append_to_nemoy() calls the real writer, verifies Nemoy's own 12-hex prev_hash ledger, then invokes IndependentChecker.verify_statement.
- A USE snapshot remains a snapshot: all five domain gates are UNKNOWN; receipt/registration does not claim truth.
- Existing append_to_existing_ledger() compatibility API is retained.
- CI test appends to a temporary peer checkout. Durable publication into Nemoy's canonical main ledger remains open.

### Polymath Multiagent
Actual APIs inspected:
- polymath.Agent, AgentReport
- polymath.PolymathOrchestrator.solve(task)
- polymath.Synthesis

Adapter: integrations/polymath_multiagent.py
- run_polymath() executes the actual orchestrator.
- observations_from_synthesis() retains each report/finding, task, agent, skill, elapsed time and stable observation ID.
- ingest_observations() uses the 0.1.4 observation path; findings do not become claims.
- Evidence refs are attached only through a real evidence_resolver. AgentReport's strings alone are not evidence.

### Runtime Protocol
Actual API inspected: fold.fold_with(reducer, events, init).

Adapter: integrations/runtime_protocol.py
- fold_use_history() defaults to the peer's real fold_with; injected test reducer remains available for unit tests.
- CI test verifies replay counts, final sequence/hash and input non-mutation.

### ST-CKG
Formal source inspected:
- RequestProject/STCKG/Claim.lean defines ten independent Claim fields.
- Claim.toStep preserves only id and assumptions; toStep_not_injective proves that projection non-injective.
- Evidence.lean keeps EvidenceProfile and RefutableProfile as separate structures.

Adapter: integrations/stckg.py
- encode_claim(), decode_claim(), round_trip_claim() carry all ten fields in a strict versioned JSON envelope.
- Missing/extra fields and unknown versions are rejected.
- Claim→Step remains blocked by default and reports all eight discarded fields when explicitly allowed.
- 0.1.4 USE-Claim compatibility and Step→Claim lossy stub are preserved.
- Boundary: this is a field-preserving JSON bridge contract, not yet native Lean serialization/FFI or typed decoding into Lean runtime values.

## CI integration harness
- New workflow: .github/workflows/use-integration-tests.yml
- Clones actual public peer repositories and executes:
  - Nemoy append + chain verification + IndependentChecker statement verification;
  - actual runtime-protocol fold;
  - actual Polymath orchestration and observation ingestion;
  - the existing 0.1.4 adversarial suite and ST-CKG round-trip tests.
- CI is configured; result for this branch is not yet recorded.

## Production gaps (not marked complete)
- Durable cross-repository publication into Nemoy's canonical ledger.
- Persistent USE event store with crash consistency, transactional revision, concurrency control and idempotent append.
- Content-addressed storage for large payloads and range/temporal retrieval.
- Broker-backed transport, delivery retries, ordering and backpressure.
- Production source adapters across text/audio/video/image/structured streams.
- At least two real receiver adapters and end-to-end source→receiver acceptance.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk adversarial suite and independent performance measurements.

## Next executable actions
1. Run peer-integration CI and repair failures against real peer source.
2. Add durable storage and transactional replay semantics without breaking 0.1.4 invariants.
3. Define idempotent cross-repository Nemoy publication while preserving Nemoy's writer/verifier.
4. Add transport/blob adapters and real receiver integrations.
5. Run end-to-end acceptance across structurally different sources and receivers.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from this branch and latest CI run. Preserve the 0.1.4 adversarial work. Do not restart the architecture or replace real peer APIs with mocks.
