# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.1.4  
**Date:** 2026-12-05  
**State:** three P0 integrations executed from real upstream heads (Nemoy witness, polymath orchestrator + evidence gate, ST-CKG bidirectional bridge) and the adversarial QA suite are committed on branch `use/p0-integrations-2026-12-05`; transport, blob storage, receivers and end-to-end acceptance remain unfinished.

## Objective
Arbitrary source → evidence-preserving intake → observations → semantic claims/relations/context → conflict-aware reconciliation → receiver-specific delivery. Languages and modalities are variable inputs/outputs, not the architecture's foundation.

## Durable source location
Executable source under `projects/USE/prototype/` (0.1.4 on the branch above; 0.1.3 on `main`):
- `use/core.py`: evidence intake, content hashing, evidence-linked claims, conflict register, append-only hash-chained ledger, revision/supersession, replay, JSON/text delivery, CloudEvents adapter. (unchanged core; two documented weaknesses — see adversarial notes)
- `use/graph.py`: JSON-LD projection with evidence/provenance links.
- `integrations/witness_ledger.py` (NEW): canonical-compatible mirror of the Nemoy append-only sha256-chain (pinned to `nemoy-svidetel@b95f6c4` mechanics, incl. empty-ledger verdict); fallback only — real upstream module always takes precedence.
- `integrations/nemoy_svidetel.py` (rewritten): finding record with real gate states, `statement_hash` computed byte-identically to upstream `IndependentChecker` (verified: upstream `canonical_hash` == `use.core.digest`), receipt (`does_not_claim: truth`), backend resolution upstream → mirror → injected `append_fn`, each honestly labeled; `append_snapshot(runtime, ...)`.
- `integrations/polymath_multiagent.py` (extended): `evidence_gate()` pure verdict; `promote_observation()` = ingest content as Evidence (source_ref `agent:<agent>:<skill>`) → Claim with `confidence=None`; promotion bypass (pre-built claims/refs) denied; core remains the hard stop for unknown evidence refs.
- `integrations/runtime_protocol.py`: reducer adapter over real `fold_with` (`runtime-protocol@f345ffc` head inspected). Repository-level replay streaming still not connected.
- `integrations/stckg.py` (rewritten): bidirectional USE↔ST-CKG bridge mirroring `RequestProject/STCKG/Claim.lean` (`stckg-core@b09e50f`): `IdRegistry` (injective uuid↔ℕ; no hash-to-int), per-field accounting (EXACT/TRANSFORMED/DEFAULT_FILL/SIDECAR_ONLY/REGISTRY), sidecar-preserving exact round-trip, `from_stckg_claim` refuses silent defaults without sidecar, `project_to_step` blocked by default with exact discarded-field report, executable `step_collision` mirroring GATE 7R's `toStep_not_injective`.
- `tests/`: 62 tests — 9 original contract tests + 12 Nemoy integration (incl. upstream-connected tamper/independent-checker/byte-compat) + 6 orchestrator/gate + 14 ST-CKG bridge + 21 adversarial.
- `asyncapi.yaml` / `schemas/use-event.schema.json`: unchanged event contracts.

## Reproducible verification
From repository root:
```bash
cd projects/USE/prototype
python -m unittest discover -s tests -v
```
- **Local, upstream-connected** (sibling clone `nemoy-svidetel@b95f6c4` importable): 62 tests, 0 failures (2026-12-05T12:00Z, steward sandbox).
- **CI-parity** (no upstream clone visible): 62 tests OK, 4 skipped — the 4 are the repository-connected Nemoy tests, gated by `skipUnless` on real-module importability; mirror/contract path always runs.
- ruff: 0 findings on all files touched by this batch.
- GitHub Actions for 0.1.4 on this branch: not run (no push access from steward sandbox; branch delivered as patch series).

## Existing repository surfaces inspected (real heads, this session)
- `rtynbirf/nemoy-svidetel@b95f6c4`: `nemoy_witness.append_to_ledger/verify_ledger`, `branch_reconciliation.IndependentChecker.verify_statement`, `canonical_hash`. Cross-verified against USE digest. Upstream working tree left clean.
- `rtynbirf/runtime-protocol@f345ffc`: `fold.fold_with(reducer, events, init)` confirmed; adapter contract matches.
- `rtynbirf/polymath-stckg-core@b09e50f`: `Claim.toStep = ⟨id, assumptions⟩`, theorem `toStep_not_injective` (GATE 7R GREEN, docs/BRIDGE_STATUS.md). Bridge reproduces the counterexample executably in Python.
- `rtynbirf/polymath-multiagent@0191f62` (this repo): real `PolymathOrchestrator`/`Agent`/`Synthesis` used in USE-003 tests via `sys.path` to repo root.

## Verified / not verified
- [x] 0.1.3 executable source committed to `main` (previous checkpoint, CI run 47513238161 success).
- [x] 62-test suite green locally with upstream clone present (2026-12-05T12:00Z).
- [x] 62-test suite green in CI-parity mode without upstream clone (4 upstream-only skips).
- [x] Real Nemoy append + chain verify + tamper detection + USE replay equivalence, run against the real `nemoy_witness` code (local, repository-connected).
- [x] USE statement independently verified by upstream `IndependentChecker.verify_statement` (structure, hash, receipt).
- [x] Real `PolymathOrchestrator` run; observation→claim promotion gated on freshly ingested evidence; bypass and forged-ref paths rejected.
- [x] ST-CKG bidirectional mapping with field-by-field accounting; exact sidecar round-trip; lossy Step projection blocked by default with exact loss report; GATE 7R counterexample reproduced.
- [x] Adversarial suite covering negation/modality/ambiguity/contradiction/temporal/omissions/revisions/partial streaming; two core weaknesses documented, not normalized.
- [ ] Branch `use/p0-integrations-2026-12-05` merged to `main` + GitHub CI run for 0.1.4 (patch series prepared; no push access in sandbox).
- [ ] Independent re-check by another agent (prerequisite for VERIFIED state).
- [ ] Real `runtime-protocol` repository replay streaming (adapter only).
- [ ] External broker and content-addressed blob storage (USE-005/006).
- [ ] Production multimodal source adapters and ≥2 structurally different receivers (USE-007).
- [ ] End-to-end source→receiver acceptance run.
- [ ] Nemoy-side end-to-end inside nemoy-svidetel CI; `verify_statement` recalc with real Branch fixtures.

## Known weaknesses found by USE-008 (candidates for core 0.1.5)
1. `USE.conflicts()` does not compare `modality`: 'asserted' vs 'speculative' over the same triple is not flagged as divergence (test `test_modality_divergence_not_flagged_by_conflicts`).
2. `USE.assert_claim` accepts claims with empty/`None` `evidence_refs`; they are delivered with empty `prov:wasDerivedFrom` (visible, not fabricated) — policy decision needed on whether evidence-less assertion is a distinct claim kind.

## Next executable actions
1. Apply the patch series onto `main`, open PR, run `use-tests` CI.
2. Independent agent re-run (fresh clones + `NEMOY_SVIDETEL_PATH`) to flip USE-002/003/004/008 to VERIFIED.
3. USE-005 transport adapters behind the AsyncAPI contract; USE-006 content-addressed blob store.
4. USE-007: two structurally different receivers rendering from canonical semantic state without mutation.
5. Core 0.1.5: decide policy on modality-aware conflicts and evidence-less assertions.
6. USE-010 performance/streaming measurements.

## Resume instruction
Read `AGENTS.md`, this file, and `TASKS.md`. Claim one unowned task, inspect current source and repository heads (do not trust this summary where source can be checked), implement and test the next concrete integration. Do not restart the architecture or duplicate existing organs.
