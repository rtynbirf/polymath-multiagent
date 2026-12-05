# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.5.1 supervised outbox worker candidate + p0-integrations union  
**Date:** 2026-12-05  
**State:** merged durable outbox (PR #18) preserved; worker CLI and concurrent-drain hardening committed on branch use/outbox-worker-0.5.1; awaiting CI. Union of the steward p0-integrations batch with the peer-CI line resolved locally on `use/p0-integrations-2026-12-05` (PR #19): 111 tests OK peer-connected, 109 passed / 3 skipped CI-parity.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 colleague transport/CAS/multi-receiver pipeline (PR #14).
- 0.4.1 streaming and USE evidence integration into shared CAS (PR #17).
- 0.5.0 durable delivery outbox and explicit webhook failure semantics (PR #18).

## USE-015 — supervised outbox worker (this branch)
Files:
- use/outbox_worker.py
- use/__init__.py
- tests/test_durable_outbox.py

Implemented:
- OutboxWorker.run_once() emits bounded batch metrics: attempted, delivered, retry_scheduled, dead_lettered, pending and DLQ.
- run_forever() polls using a stop event; no hidden thread is started by the library.
- CLI: python -m use.outbox_worker --url ... --ledger ... with configurable retry, poll, batch and timeout settings.
- SIGINT/SIGTERM stop the worker cleanly; JSON-line lifecycle/tick records are emitted to stdout for supervisor collection.
- --once supports one-batch operation; --dry-run is explicit and never the default.
- Two concurrent worker instances share a dispatch lock; tests assert one event is not double-claimed.
- At-least-once delivery remains explicit; receiver-side deduplication is still required.

## P0-integrations steward batch (union merge, agent zai-USE-steward)
Source branch: `use/p0-integrations-2026-12-05` (commits `43dd91f`, `3f4c21f`, `6950da8`, `372ff73`, `9977538`, `e7c1fb5`), inspected against real upstream heads `nemoy-svidetel@b95f6c4`, `runtime-protocol@f345ffc`, `polymath-stckg-core@b09e50f`. Merged with `main` per AGENTS.md policy: both working mechanisms kept, superset wins on overlap, attribution preserved.

- `integrations/witness_ledger.py`: canonical-compatible mirror of the Nemoy sha256-chain (pinned mechanics incl. empty-ledger verdict); fallback only — the real upstream module always takes precedence (`NEMOY_SVIDETEL_PATH`, peer-CI `USE_NEMOY_PATH`, or sibling-clone discovery).
- `integrations/nemoy_svidetel.py`: two declared contracts in one module — steward witness path (`resolve_backend` upstream→mirror→injected, `append_snapshot`, `statement_hash` byte-compatible with upstream `IndependentChecker`; upstream `canonical_hash` == `use.core.digest`, verified) and peer direct path (`append_to_nemoy`, DGF-shaped `finding_record_dgf`, kept verbatim from the PR #9/#10 line).
- `integrations/polymath_multiagent.py`: peer API (`run_polymath`, sha256 observation ids, `evidence_resolver`, `synthesis_observation_bundle`, `ingest_observations`) + steward evidence gate (`evidence_gate`, `promote_observation`): promotion only via ingest-then-assert; pre-built claims or NON-EMPTY pre-set evidence refs denied; empty refs are not a bypass. Core `assert_claim` remains the hard stop.
- `integrations/stckg.py`: peer strict ten-field envelope (verbatim) + steward full-fidelity bridge: injective `IdRegistry` (uuid↔ℕ, no hash-to-int fabrication), per-field accounting, sidecar preservation, `from_stckg_claim` refuses silent defaults; `project_to_step` polymorphic over both input shapes, blocked by default, exact loss reports; executable `step_collision` counterexample. Bridge updated to core 0.2.x Claim (12 fields): `temporal` SIDECAR_ONLY, `assumptions` TRANSFORMED with originals in sidecar and exact reconstruction.
- `tests/`: adversarial suite extended with 21 tests; revision-order test updated to the 0.2.x one-event supersession contract; two core weaknesses kept visible: (1) `conflicts()` ignores modality divergence over the same triple; (2) core accepts claims with empty `evidence_refs` (delivered with empty `prov:wasDerivedFrom`).
- Verification (2026-12-05, steward sandbox, sibling peer clones): `python -m unittest discover -s tests` with `USE_NEMOY_PATH`/`USE_RUNTIME_PROTOCOL_PATH`/`USE_POLYMATH_PATH` → **111 tests, OK**; CI-parity without peer env → 109 passed, 3 skipped (skipUnless-gated peer-harness tests). ruff: mechanical findings fixed across the union; 3 pre-existing findings remain (TRY004 pinned by peer test semantics, B017/F841 in colleague/peer tests), 0 new.
- Merge state: VERIFIED pending PR #19 merge + CI re-run.

## Acceptance tests
- Existing outbox persistence, idempotency, retry across restart, retry deadline, max-attempt DLQ and HTTP failure propagation.
- Concurrent two-worker drain and batch metrics.
- CI is configured on the worker PR; result pending.

## Production gaps
- Supervisor deployment unit/manifests, liveness/readiness and operational dashboards.
- Receiver-side idempotency persistence.
- Broker integration for multi-node throughput/retention.
- Dead-letter replay tooling and operator workflow.
- CAS garbage collection/replication/backup and multimodal source/receiver adapters.
- End-to-end run with external model executors behind the orchestrator contract.
- Durable cross-repository publication into Nemoy's canonical ledger.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial work and the colleague's transport/CAS/receiver pipeline. Do not restart architecture or replace real peer APIs with mocks.
