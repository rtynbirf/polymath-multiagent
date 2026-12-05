# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.2.0 integration candidate  
**Date:** 2026-12-05  
**Branch:** use/real-integrations-0.2.0  
**State:** real peer APIs are wired into adapters; repository-connected CI is configured. Awaiting CI result before marking integrations verified.

## Objective
Arbitrary source → evidence-preserving intake → observations → semantic claims/relations/context → conflict-aware reconciliation → receiver-specific delivery. Source language, receiver language, media and channel are parameters, not the architecture's foundation.

## 0.1.3 baseline
- Core source package is merged to main in PR #5, merge commit fe145da693c903f38d89f5a3a5896e3a0e56518f.
- Existing USE unit suite had 9 tests passing in the 0.1.3 release workflow (run 47513238161).
- See the current integration branch for the 0.2.0 candidate.

## Real peer connections implemented in this branch

### Nemoy Svidetel
Actual peer APIs inspected:
- nemoy_witness.append_to_ledger(record)
- nemoy_witness.verify_ledger()
- branch_reconciliation.IndependentChecker.verify_statement(statement)

Adapter:
- integrations/nemoy_svidetel.py: append_to_nemoy()
- Uses Nemoy's writer and 12-hex prev_hash ledger protocol, then verifies the ledger and detached statement with the independent checker.
- USE snapshots set all five domain gates to UNKNOWN. A registration receipt is not a truth attestation.
- CI test appends to a temporary checkout of the peer repository; this does not yet publish durable USE events into the peer's canonical main branch.

### Polymath Multiagent
Actual peer APIs inspected:
- polymath.Agent
- polymath.AgentReport
- polymath.PolymathOrchestrator.solve(task)
- polymath.Synthesis

Adapter:
- integrations/polymath_multiagent.py: run_polymath(), observations_from_synthesis(), synthesis_observation_bundle()
- Each original report/finding remains an observation with agent, skill, task, elapsed time and stable observation ID.
- AgentReport findings are strings, not source evidence. evidence_refs remains empty unless a real evidence_resolver supplies references. Promotion to a semantic claim still requires evidence.

### Runtime Protocol
Actual peer API inspected:
- fold.fold_with(reducer, events, init)

Adapter:
- integrations/runtime_protocol.py: fold_use_history()
- Uses the peer's actual pure fold by default. Integration test checks replay counts, final sequence/hash and input non-mutation.

### ST-CKG
Formal source inspected:
- RequestProject/STCKG/Claim.lean defines ten independent Claim fields.
- Claim.toStep preserves only id and assumptions; the repository proves this projection is non-injective (toStep_not_injective).
- Evidence.lean separately defines EvidenceProfile and RefutableProfile.

Adapter:
- integrations/stckg.py: encode_claim(), decode_claim(), round_trip_claim(), project_to_step()
- All ten Claim fields are retained in a versioned tagged JSON envelope; strict field checks prevent silent omission.
- Claim→Step is blocked by default and emits an eight-field loss report when explicitly allowed.
- Boundary: this is a field-preserving JSON bridge contract, not yet a Lean runtime/FFI serializer. Native Lean serialization and bidirectional typed decoding remain a follow-up.

## CI integration harness
- .github/workflows/use-tests.yml clones the real public peer repositories and executes repository-connected tests.
- tests/test_repository_integrations.py runs Nemoy append + chain verification + IndependentChecker, runtime-protocol fold, and real Polymath orchestration.
- tests/test_use.py covers the core and ST-CKG round-trip/loss guard.
- CI is configured but its result for this branch is not yet recorded.

## Production gaps (not marked complete)
- Durable cross-repository publication of USE records into Nemoy's canonical ledger (current CI writes only to an ephemeral checkout).
- Durable local/event-store ledger, crash consistency, concurrency control, content-addressed large-payload storage.
- Broker-backed transport, delivery retries/idempotency and backpressure.
- Production source adapters across text/audio/video/image/structured streams.
- At least two real receiver adapters and an end-to-end source→receiver acceptance run.
- Adversarial semantic-preservation battery, independent audit and performance measurements.

## Next executable actions
1. Run the new repository-connected CI and repair every failing test against the actual peer source.
2. Add durable storage and transactional replay semantics to USE core.
3. Define authenticated/idempotent cross-repository ledger publication without bypassing Nemoy's writer.
4. Add transport/blob adapters and real receiver integrations.
5. Run golden/counterexample suites and end-to-end acceptance across structurally different sources and receivers.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from this branch and latest CI run. Do not restart the architecture or replace real peer APIs with mocks.
