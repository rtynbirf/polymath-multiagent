# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.1.4  
**Date:** 2026-12-05  
**State:** executable source package committed; adversarial QA suite (USE-008) integrated; repository-level external integrations remain unfinished.

## Objective
Arbitrary source → evidence-preserving intake → observations → semantic claims/relations/context → conflict-aware reconciliation → receiver-specific delivery. Languages and modalities are variable inputs/outputs, not the architecture's foundation.

## Durable source location
All executable 0.1.4 source is under `projects/USE/prototype/`:
- `use/core.py`: evidence intake, content hashing, evidence-linked claims, conflict register, append-only hash-chained ledger, revision/supersession, replay, JSON/text delivery, CloudEvents adapter, **observation path (`add_observation`)**, modality/temporal/assumptions on claims.
- `use/graph.py`: JSON-LD projection with evidence/provenance links.
- `integrations/polymath_multiagent.py`: maps Synthesis findings to observation-shaped records; `ingest_observations` helper; does not promote them to truth.
- `integrations/nemoy_svidetel.py`: creates a finding-shaped snapshot and delegates append through injected function; actual Nemoy writer/verifier is not connected yet.
- `integrations/runtime_protocol.py`: reducer adapter contract; actual repository replay not connected yet.
- `integrations/stckg.py`: full-claim serialization, explicit lossy-projection guard **both directions** (`project_to_step` + `from_step_to_claim_stub`); bidirectional field-preserving round-trip not complete.
- `tests/test_use.py`: **20** unit/contract + adversarial tests.
- `asyncapi.yaml` and `schemas/use-event.schema.json`: event interface contracts.
- `README.md`: run instructions and implementation boundaries.

## Reproducible verification
From repository root:
```bash
cd projects/USE/prototype
python -m unittest discover -s tests -v
```
**0.1.4 local run:** 20 tests passed, 0 failed (2026-12-05).

## Existing repository surfaces inspected
- `rtynbirf/nemoy-svidetel`: `nemoy_witness.py` exposes `append_to_ledger(record)`; independent dossier verification exists. Actual integration remains pending.
- `rtynbirf/runtime-protocol`: `fold.py` exposes generic `fold_with(reducer, events, init)`. Runtime connection remains pending.
- `rtynbirf/polymath-multiagent`: AgentReport/Synthesis and parallel orchestrator exist. The adapter + observation path are present; real executor/evidence attachment remains pending.
- `rtynbirf/polymath-stckg-core`: `docs/BRIDGE_STATUS.md` records a non-injective Claim→Step mapping. USE blocks implicit lossy projection both ways; full bidirectional round-trip remains pending.

## Verified / not verified
- [x] 0.1.3 executable source files committed (PR #5).
- [x] CI workflow configured; post-merge run 47513238161 succeeded.
- [x] **0.1.4 adversarial QA suite (USE-008)** — 11 counterexample tests green.
- [x] Observation path prevents silent claim promotion.
- [x] ST-CKG lossy guards both directions.
- [ ] Real Nemoy append + independent verification + tamper/replay tests against live repo.
- [ ] Real polymath-multiagent orchestrator integration and evidence gate.
- [ ] Bidirectional ST-CKG round-trip with field-by-field accounting.
- [ ] External broker and content-addressed blob storage.
- [ ] Production multimodal source adapters and at least two structurally different receivers.
- [ ] End-to-end source→receiver acceptance run.

## Next executable actions
1. Connect Nemoy writer/verifier against actual repository code (USE-002).
2. Connect the real multiagent orchestrator and evidence references (USE-003).
3. Implement ST-CKG bidirectional field-preserving mapping and round-trip tests (USE-004).
4. Connect transport/blob-store adapters and multiple receivers; measure behavior.
5. Extend adversarial suite with streaming/partial-chunk cases.

## Resume instruction
Read `AGENTS.md`, this file, and `TASKS.md`. Claim one unowned task, inspect current source and repository heads, implement and test the next concrete integration. Do not restart the architecture or duplicate existing organs.
