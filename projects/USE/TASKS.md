# USE shared task register

Task states: `OPEN`, `IN_PROGRESS`, `BLOCKED`, `DONE`, `VERIFIED`. Update this file in every task PR. One agent per task ID; parallel tasks must have complementary scopes.

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-001 | P0 | IN_PROGRESS | Integration/release steward | Committed 0.1.3 executable source under projects/USE/prototype; add CI entrypoint and preserve discoverability. No duplicated core. |
| USE-002 | P0 | DONE | Nemoy integration | Claimed 2026-12-05T11:49:00Z by zai-USE-steward (branch `use/p0-integrations-2026-12-05`). DONE 12:00Z — see completion log. VERIFIED pending PR merge + independent re-check. |
| USE-003 | P0 | DONE | Multiagent runtime | Claimed 2026-12-05T11:49:00Z by zai-USE-steward (branch `use/p0-integrations-2026-12-05`). DONE 12:00Z — see completion log. VERIFIED pending PR merge + independent re-check. |
| USE-004 | P0 | DONE | ST-CKG formal/data bridge | Claimed 2026-12-05T11:49:00Z by zai-USE-steward (branch `use/p0-integrations-2026-12-05`). DONE 12:00Z — see completion log. VERIFIED pending PR merge + independent re-check. |
| USE-005 | P1 | OPEN | Transport/runtime | Compare and connect transport adapters (e.g. NATS/JetStream, Kafka, HTTP/CloudEvents) behind protocol-neutral contract; measure replay, ordering, delivery semantics. |
| USE-006 | P1 | OPEN | Evidence/blob storage | Add content-addressed storage for large payloads; hash verification, range/temporal references, retention policy. |
| USE-007 | P1 | OPEN | Receiver adapters | Add at least two structurally different receivers; render from canonical semantic state without mutating it. |
| USE-008 | P0 | DONE | Adversarial QA | Claimed 2026-12-05T11:49:00Z by zai-USE-steward (branch `use/p0-integrations-2026-12-05`). DONE 12:00Z — suite committed, two core weaknesses documented. VERIFIED pending PR merge + independent re-check. |
| USE-009 | P1 | OPEN | Standards/research | Map existing standards and executable implementations to concrete USE interfaces; evidence per claim; identify missing glue, not hypothetical blockers. |
| USE-010 | P1 | OPEN | Performance/streaming | Measure chunk latency, backpressure, retraction/revision cost, memory, throughput; no quality/latency conflation. |

## Agent claim protocol
Before starting, add agent/branch and timestamp beside the task row. If two agents need the same task, split by explicit interface or coordinate via PR. Do not edit the same file concurrently.

## Required completion record
For each task, append below:
- task ID and agent;
- branch/commit/PR;
- files changed;
- commands and test output;
- acceptance criteria results;
- remaining gaps and next task.

## Completion log
USE-001: source package and continuity handoff are committed on branch use/continuity-contract-0.1.3; local archive verification passed 9/9 on 2026-12-05. CI remains pending. Do not mark the task VERIFIED until CI and acceptance are independently checked.


## Release update — 2026-12-05
- USE-001 source package and multi-agent continuity contract merged into `main`.
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/5
- Merge commit: `fe145da693c903f38d89f5a3a5896e3a0e56518f`
- CI workflow: `.github/workflows/use-tests.yml`; explicit least-privilege permission `contents: read`.
- Post-merge GitHub Actions run 47513238161 completed with conclusion `success`; job `test` and step `Run USE tests` both succeeded.

## Completion log — batch `use/p0-integrations-2026-12-05` (agent zai-USE-steward, 2026-12-05T12:00Z)

Branch: `use/p0-integrations-2026-12-05` (single steward session; four tasks claimed explicitly at commit `9c23e66`; no parallel writers, no concurrent file edits).

### USE-002 — Nemoy integration: DONE (repository-connected verified locally; VERIFIED pending PR merge + independent re-check)
- Agent: zai-USE-steward. Commits: `43dd91f`, `9977538` (lint).
- Files: `prototype/integrations/nemoy_svidetel.py` (rewrite), `prototype/integrations/witness_ledger.py` (new), `prototype/tests/test_nemoy_integration.py` (new).
- Upstream inspected at REAL head `nemoy-svidetel@b95f6c4`: `append_to_ledger`, `verify_ledger`, `branch_reconciliation.IndependentChecker.verify_statement`, `canonical_hash`.
- Evidence: `canonical_hash` (upstream) == `use.core.digest` byte-for-byte (same canonical JSON) → USE `statement_hash` independently verifiable by upstream checker; `IndependentChecker().verify_statement(bundle)` on USE record → `valid_structure=True, hash_ok=True, receipt_present=True` (test `test_independent_checker_verifies_use_statement`, run locally against real upstream).
- Tamper: substitution in observation field of row 1 of a 2-row ledger → upstream `verify_ledger()` → `(False, 2, 'row 2: prev_hash mismatch ...')`. One-row ledger passes verification (upstream mechanics check links, not bodies) — documented in test.
- Replay: `USE.replay(export_events()).semantic_state() == semantic_state()` including post-revision.
- Backend honesty: env `NEMOY_SVIDETEL_PATH`/sibling-clone → real upstream module; otherwise pinned mirror (`witness_ledger.WitnessLedger`, mechanics byte-pinned to upstream incl. empty-ledger verdict `(False,0,'ledger empty')`); injected `append_fn` = contract-only, never reported as connection. Mirror↔upstream byte-compatibility cross-checked (`test_mirror_is_byte_compatible_with_upstream`).
- CI-parity run (no upstream clone): 62 tests OK, 4 upstream-only skipped.
- Gaps: end-to-end inside GitHub-hosted nemoy-svidetel CI not run; `verify_statement` with `original_branches` recalc not exercised (needs Branch fixtures). Next: USE-005 transport.

### USE-003 — Multiagent runtime + evidence gate: DONE (same verification caveat)
- Agent: zai-USE-steward. Commit: `3f4c21f`.
- Files: `prototype/integrations/polymath_multiagent.py` (gate + promotion added), `prototype/tests/test_orchestrator_gate.py` (new).
- Real orchestrator: `polymath.orchestrator.PolymathOrchestrator` (repo root, head `0191f62`) run with 2 agents (unique skills) → `Synthesis` → `observations_from_synthesis` (now carries task attribution).
- Evidence gate: `evidence_gate()` pure verdict; `promote_observation()` = ingest content as Evidence (source_ref `agent:<agent>:<skill>`, context epistemic_status OBSERVATION_ONLY) → Claim with `confidence=None`; bypass attempts (pre-built claim/evidence_refs on observation) DENIED; forged `evidence_refs=['does-not-exist']` rejected by core (`assert_claim` ValueError); `DuplicateSkillError` contract re-verified.
- JSON-LD: every promoted claim node has non-empty `prov:wasDerivedFrom`.
- Gaps: agents in the run are deterministic local probes (real orchestrator + real contract, not LLM agents); multi-agent run with external model executors remains open. Next: USE-008 was complementary, done in this batch.

### USE-004 — ST-CKG bidirectional bridge: DONE (same verification caveat)
- Agent: zai-USE-steward. Commits: `6950da8`, `9977538`.
- Files: `prototype/integrations/stckg.py` (rewrite), `prototype/tests/test_stckg_roundtrip.py` (new).
- Upstream inspected at REAL head `polymath-stckg-core@b09e50f`: `RequestProject/STCKG/Claim.lean` (10-field Claim, `toStep = ⟨id, assumptions⟩`, theorem `toStep_not_injective`, GATE 7R verdict in `docs/BRIDGE_STATUS.md`).
- Bridge: `IdRegistry` (injective uuid↔ℕ; unregistered ids raise — no hash-to-int fabrication); `to_stckg_claim`/`from_stckg_claim` with per-field accounting classes EXACT/TRANSFORMED/DEFAULT_FILL/SIDECAR_ONLY/REGISTRY; sidecar preserves all USE fields without a Lean slot (`object`, `polarity`, `confidence`, `language`, original `evidence_refs`, `context_refs`, `modality`); `from_stckg_claim` without sidecar returns explicit `missing_fields`, never silent defaults; full round-trip exact on every field (incl. unicode/nested).
- Loss guard: `project_to_step` blocked by default; with `allow_lossy=True` reports exact `discarded_fields` (9 of 10 USE fields) instead of vague 'all fields'; executable counterexample `step_collision` mirrors GATE 7R (`claims differing only in predicate → same Step`).
- Gaps: EvidenceProfile/Provenance mirrored with declared defaults (scope/formalStatus/conflictLevel), not a full 11-field EvidenceProfile round-trip; Lean-side execution of the bridge (Lean toolchain) not run here. Next: USE-009 standards mapping.

### USE-008 — Adversarial QA: DONE (suite committed; weaknesses documented)
- Agent: zai-USE-steward. Commits: `372ff73`, `9977538`.
- Files: `prototype/tests/test_adversarial.py` (new, 21 tests).
- Coverage: negation (conflict + delivery keeps both sides), modality preservation, ambiguity (context-sensitive claims coexist; same-context conflict), contradiction (distinct provenance per side in JSON-LD), temporal (observed_at recorded/replayed; append-only order under revision), omissions (ghost evidence ref rejected; evidence-less assertion documented as allowed-but-marked), revisions (chain replay; tampered data rejected; mid-chain join without genesis rejected), partial streaming (fold prefix monotonicity; valid prefix replays to prefix state), CloudEvents (unicode/nested roundtrip; bad specversion rejected).
- Documented weaknesses found by the suite (kept visible, not normalized): (1) `USE.conflicts()` ignores modality divergence — asserted vs speculative over same triple is not flagged; (2) core accepts claims with empty evidence_refs (delivered with empty `prov:wasDerivedFrom`, nothing fabricates support). Both marked WEAKNESS in tests; candidates for core 0.1.5.
- Suite totals: **62 tests, 0 failures, 0 errors** locally with upstream clone present; **62 OK, 4 skipped** in CI-parity; ruff 0 findings on all touched files.

### Handoff
- Merge order: apply patch series onto `main`, open PR, run `use-tests` CI (contract+mirror path) — upstream-path tests skip in CI by design.
- Do not mark VERIFIED until: PR merged, CI green, and an independent agent re-runs the suite against fresh clones (`NEMOY_SVIDETEL_PATH` set to a local nemoy-svidetel clone for the full 62).
