# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.1.3  
**Date:** 2026-12-05  
**State:** executable source package is committed in this repository; repository-level integrations and end-to-end operation remain unfinished.

## Objective
Arbitrary source → evidence-preserving intake → observations → semantic claims/relations/context → conflict-aware reconciliation → receiver-specific delivery. Languages and modalities are variable inputs/outputs, not the architecture's foundation.

## Durable source location
All executable 0.1.3 source is now committed under `projects/USE/prototype/`:
- `use/core.py`: evidence intake, content hashing, evidence-linked claims, conflict register, append-only hash-chained ledger, revision/supersession, replay, JSON/text delivery, CloudEvents adapter.
- `use/graph.py`: JSON-LD projection with evidence/provenance links.
- `integrations/polymath_multiagent.py`: maps Synthesis findings to observation-shaped records; does not promote them to truth.
- `integrations/nemoy_svidetel.py`: creates a finding-shaped snapshot and delegates append through injected function; actual Nemoy writer/verifier is not connected yet.
- `integrations/runtime_protocol.py`: reducer adapter contract; actual repository replay not connected yet.
- `integrations/stckg.py`: full-claim serialization and explicit lossy-projection guard; bidirectional mapping is not complete.
- `tests/test_use.py`: 9 unit/contract tests.
- `asyncapi.yaml` and `schemas/use-event.schema.json`: event interface contracts.
- `README.md`: run instructions and implementation boundaries.

## Reproducible verification
From repository root:
```bash
cd projects/USE/prototype
python -m unittest discover -s tests -v
```
**Local run from the 0.1.3 archive:** 9 tests passed, 0 failed (2026-12-05). GitHub Actions workflow is committed and triggered on repository push/PR; the first post-merge run is in progress. This is not yet a passing CI result.

## Existing repository surfaces inspected
- `rtynbirf/nemoy-svidetel`: `nemoy_witness.py` exposes `append_to_ledger(record)`; independent dossier verification exists. Actual integration remains pending.
- `rtynbirf/runtime-protocol`: `fold.py` exposes generic `fold_with(reducer, events, init)`. Runtime connection remains pending.
- `rtynbirf/polymath-multiagent`: AgentReport/Synthesis and parallel orchestrator exist. The adapter is present; real executor/evidence attachment remains pending.
- `rtynbirf/polymath-stckg-core`: `docs/BRIDGE_STATUS.md` records a non-injective Claim→Step mapping. USE blocks implicit lossy projection; bidirectional round-trip remains pending.

## Verified / not verified
- [x] 0.1.3 executable source files committed to this repository branch.
- [x] 9 local tests pass from the supplied 0.1.3 package.
- [x] CI workflow configured to run tests from this repository.
- [ ] Post-merge GitHub Actions run completes successfully.
- [ ] Real Nemoy append + independent verification + tamper/replay tests.
- [ ] Real polymath-multiagent orchestrator integration and evidence gate.
- [ ] Bidirectional ST-CKG round-trip with field-by-field accounting.
- [ ] External broker and content-addressed blob storage.
- [ ] Production multimodal source adapters and at least two structurally different receivers.
- [ ] End-to-end source→receiver acceptance run.
- [ ] PR #5 merged to main (currently proposed on branch only).

## Next executable actions
1. Add CI workflow and run the test suite from GitHub.
2. Connect Nemoy writer/verifier against actual repository code.
3. Connect the real multiagent orchestrator and evidence references.
4. Implement ST-CKG bidirectional mapping and round-trip tests.
5. Add adversarial semantic preservation tests and record counterexamples.
6. Connect transport/blob-store adapters and multiple receivers; measure behavior.

## Resume instruction
Read `AGENTS.md`, this file, and `TASKS.md`. Claim one unowned task, inspect current source and repository heads, implement and test the next concrete integration. Do not restart the architecture or duplicate existing organs.
