# USE shared task register

Task states: OPEN, IN_PROGRESS, BLOCKED, DONE, VERIFIED. Update this file in every task PR. One agent per task ID; parallel tasks must have complementary scopes.

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-001 | P0 | VERIFIED | Core baseline/release | 0.1.3 source merged; prior unit CI run passed. |
| USE-002 | P0 | VERIFIED | Nemoy integration | Actual append_to_ledger + read_ledger replay + verify_ledger + IndependentChecker.verify_statement; predecessor tamper detected through next prev_hash link in peer CI. Steward union adds upstream/mirror/injected backend honesty with byte-compatible statement_hash. Canonical publication remains open. |
| USE-003 | P0 | VERIFIED | Multiagent runtime | Actual PolymathOrchestrator run; findings retained as OBSERVATION_ONLY; evidence refs only via resolver; steward union adds evidence_gate/promote_observation (promotion only via ingest-then-assert; bypass denied). |
| USE-004 | P0 | VERIFIED | ST-CKG bridge contract | Strict ten-field versioned envelope with exact round-trip (peer CI); steward union adds full-fidelity bridge: IdRegistry (injective uuid↔ℕ), per-field accounting, sidecar preservation incl. 0.2.x temporal/assumptions, executable toStep_not_injective counterexample. Native Lean serializer/FFI remains a separate production task. |
| USE-005 | P1 | OPEN | Transport/runtime | Compare and connect transport adapters behind protocol-neutral contract; measure replay, ordering, delivery semantics. |
| USE-006 | P1 | OPEN | Evidence/blob storage | Content-addressed storage for large payloads; hash verification, range/temporal references, retention. |
| USE-007 | P1 | OPEN | Receiver adapters | At least two structurally different receivers; render from canonical state without mutation. |
| USE-008 | P0 | DONE | Adversarial QA | Colleague session: 20 unit/adversarial tests on 0.1.4. Steward union adds 21 adversarial tests (negation, modality, ambiguity, contradiction, temporal, omissions, revisions, streaming, CloudEvents); two documented core weaknesses kept visible. VERIFIED pending PR merge + CI re-run. |
| USE-009 | P1 | OPEN | Standards/research | Map existing standards and executable implementations to concrete USE interfaces; evidence per claim. |
| USE-010 | P1 | OPEN | Performance/streaming | Measure chunk latency, backpressure, retraction/revision cost, memory, throughput; separate quality from latency. |
| USE-011 | P0 | VERIFIED | Repository-connected integration CI | Actual Nemoy/runtime-protocol/Polymath peer repositories cloned and executed; 26/26 tests passed pre-merge and post-merge. |
| USE-012 | P0 | VERIFIED | Durable event store | File-backed JSONL ledger; OS file locks; append reloads head under lock; fsync; restart reconstruction; strict tamper detection; concurrent append and atomic revision tests. |

## Agent claim protocol
Before starting, add agent/branch and timestamp beside the task row. If two agents need the same task, split by explicit interface or coordinate through a shared PR. Do not edit the same file concurrently.

## Completion log
- USE-001: 0.1.3 source package and continuity contract merged in PR #5; merge commit fe145da693c903f38d89f5a3a5896e3a0e56518f. CI run 47513238161 passed.
- USE-008: colleague session recorded 20/20 tests green on 0.1.4; negation, modality, ambiguity, contradiction, context, omissions, revisions, partial evidence, observation non-promotion and ledger tamper covered.
- USE-002/003/004/011: PR #9 merged as a8a626aad4dfc1b95de9adb8e21851c887cc49ee; peer-connected integration tests passed (26 tests).
- USE-002 hardening: PR #10 merged as 25232c85e18b3ebcec32590b71224924819bc4cf; persisted replay, independent recheck and predecessor tamper detection passed (26 tests).
- USE-012: PR #13 merged as a39658d43c4d49f206e77fd0caf78c977e6f5817.
  - Files: use/core.py, tests/test_persistent_ledger.py, TASKS.md.
  - CI: runs 47517808315 and 47517808349 — success.
  - Result: 31 tests, OK; restart/replay, concurrent append, tamper rejection, multi-runtime refresh and invalid-revision rollback.

## Completion log — union merge of `use/p0-integrations-2026-12-05` (agent zai-USE-steward, 2026-12-05)

Branch `use/p0-integrations-2026-12-05` (steward batch USE-002/003/004/008, commits `43dd91f`, `3f4c21f`, `6950da8`, `372ff73`, `9977538`, `e7c1fb5`) merged with `main` (peer-CI line PRs #9/#10/#13). Merge policy per AGENTS.md: reuse both working mechanisms; where they overlap keep the superset; preserve attribution.

Union decisions:
- `integrations/nemoy_svidetel.py`: steward witness machinery (resolve_backend upstream→mirror→injected, append_snapshot, byte-compatible statement_hash) + peer direct path (`append_to_nemoy`, `finding_record_dgf` renamed from `finding_record`, kept verbatim). Both contracts documented in the module docstring.
- `integrations/stckg.py`: steward full-fidelity bridge (IdRegistry, accounting, sidecar) + peer strict ten-field envelope (encode_claim/decode_claim/round_trip_claim verbatim). `project_to_step` is polymorphic: USE Claim path (registry-aware) and ST-CKG dict path ({"conclusion","premises"}, eight discarded fields), both blocked by default. Bridge updated to core 0.2.x Claim (12 fields): `temporal` → SIDECAR_ONLY, `assumptions` → TRANSFORMED with originals in sidecar; `from_stckg_claim` restores both.
- `integrations/polymath_multiagent.py`: peer API (run_polymath, sha256 observation ids, evidence_resolver, synthesis_observation_bundle, ingest_observations) + steward gate (evidence_gate/promote_observation). Gate refined during merge: empty pre-set `evidence_refs` is not a bypass (no refs claimed yet); only a pre-built claim or NON-EMPTY pre-set refs are denied. Promotions still go through ingest-then-assert.
- `tests/test_use.py`: peer 250-line superset taken wholesale. `tests/test_stckg_roundtrip.py`: both suites in one file.
- `tests/test_adversarial.py`: revision-order test updated to the 0.2.x one-event supersession contract (claim.superseded carries the replacement inline); assertion extended: replacement travels inside the event, replay yields "new", superseded set populated.

Verification (2026-12-05, steward sandbox, sibling clones nemoy-svidetel / runtime-protocol present):
- Peer-connected parity (USE_NEMOY_PATH/USE_RUNTIME_PROTOCOL_PATH/USE_POLYMATH_PATH set): `python -m unittest discover -s tests` → **84 tests, OK**.
- CI-parity (no peer env): pytest → 82 passed, 3 skipped (the 3 are `skipUnless`-gated peer-harness tests).
- ruff: mechanical findings fixed (imports, quoted annotation); remaining 2 pre-existing from the peer line and pinned by its tests: TRY004 in stckg `_mapping` (ValueError asserted by peer test), F841 in test_use (peer session). 0 new findings introduced.
- Merge state: VERIFIED pending PR merge + CI re-run.

## Required completion record
For each task, append below:
- task ID and agent;
- branch/commit/PR;
- files changed;
- commands and test output;
- acceptance criteria results;
- remaining gaps and next task.
