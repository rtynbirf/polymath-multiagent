# Дорожная карта: Singulyar ↔ Semantic Core — живой двунаправленный цикл

**Программа:** SING-USE-001  
**Приоритет:** P0 · **Срез:** 2026-12-06  
**ТЗ:** SINGULYAR_SEMANTIC_CORE_TZ.md  
**Baseline:** SINGULYAR_SEMANTIC_CORE_BASELINE.md  
**Главный критерий:** один реальный RUVSON текст проходит через USE, оценивается и предъявляется человеку в Singulyar; человеческий выбор возвращается в USE/Discipline/Nemoy и отображается в Singulyar.

## 0. Принцип исполнения

Не переписывать уже работающий browser translation path и не начинать с нового UI-продукта. Сначала использовать подтверждённые мосты, затем достроить отсутствующий обратный переход.

Параллельные работы допустимы только при явных контрактах и отсутствии гонок shared state. Каждый шаг заканчивается кодом, тестами, артефактом или точным UNKNOWN. Планы и документация не закрывают runtime task.

## 1. Текущий dependency graph

~~~text
USE-019 / USE-020 / USE-021 / USE-023 (VERIFIED in main)
                 │
                 ├───────────────┐
                 ▼               ▼
USE-050 D ↔ U          USE-051 RUVSON ↔ U/D
                 │               │
                 └───────┬───────┘
                         ▼
                    USE-052
             SemanticCoreCoordinator
                         │
              ┌──────────┴───────────┐
              ▼                      ▼
       USE-053 processors       USE-054/055
       + real COMET/MetricX     review request/choice
              │                      │
              └──────────┬───────────┘
                         ▼
                  USE-056 live pilot
                         │
                         ▼
            Singulyar ↔ USE ↔ D ↔ N
~~~

USE-053 — parallel engine/evaluator workstream; PR #58 is not merged and is stacked on PR #57. USE-050/051/052 have current Draft PRs #56/#57. This roadmap does not mark them complete.

## 2. Work packages

### WP-0 — Baseline and dependency reconciliation
**State:** IN PROGRESS (documentation baseline created in this package)

- Read current main implementation and peer contracts.
- Distinguish merged code from open PR branch work.
- Pin exact Singulyar peer SHA for CI.
- Record existing translation-result and human-review boundaries.
- Confirm RUVSON edition and sync provenance.

**Exit:** baseline file reviewed; no duplicate processor/ingress/outbox introduced; PR #56/#57/#58 dependency chain and PR #59 status correctly reflected.

### WP-1 — D ↔ U and R ↔ U foundation
**Existing task IDs:** USE-050, USE-051  
**Status in main:** OPEN  
**Dependencies:** discovery can run in parallel; D/R links are required before a fully accepted human decision can be linked.

- USE-050: map existing Discipline sources/claims/context/evidence/hypotheses/tests/observations and append-only event links; add idempotent external reference and reconciliation where necessary.
- USE-051: build read-only RUVSON adapter/coverage manifest; resolve track64 canonical source and real hash; distinguish song-level references from line-level evidence; record source/sync mismatch as UNKNOWN.
- Preserve both D and R stores.

**Exit:** peer integration uses actual repositories at pinned commits; source SHA matches where byte identity is asserted; retries do not duplicate references; coverage manifest enumerates exact source paths, refs and granularity; no fabricated line-level references.

**Parallel lane:** test corpus inventory/coverage while D gateway is implemented; do not edit the same files or schema concurrently.

### WP-2 — U composition root
**Existing task ID:** USE-052  
**Status in main:** OPEN  
**Dependency:** USE-050 and USE-051 contracts; preparatory work may be parallel.

- Implement the thin SemanticCoreCoordinator as a composition root, not a new domain store.
- One run_id connects source capture, corpus refs, D context/evidence, processors, evaluators, review request, HumanChoice, receiver delivery and Nemoy witness.
- Orchestrate retries, recovery, pending D sync and outbox reconciliation.
- Keep human choice as an explicit event.

**Exit:** complete real run manifest; restart/replay recovers incomplete operations; no duplicate source/output/review/choice/witness; integration tests fail closed on missing source/corpus/D mappings.

### WP-3 — S → U HumanChoice bridge
**New task:** USE-054 · **Priority:** P0  
**Dependency:** existing USE-020/023 ingress/host capability; USE-050 mapping required for fully completed D write.

- Add versioned singulyar.review.choice/1 event contract.
- Add a dedicated review-decision ingress; do not overload translation-results route.
- Require authenticated Singulyar user/session identity, scoped review/revision/source/candidate binding, idempotency key and expiry/revocation.
- Store durable receipt before successful response.
- Actions: accept candidate, edit, reject, request alternative, mark ambiguous, defer, reopen as new revision.
- Map decision to D through USE-050. Until D receipt exists, retain PENDING_D_SYNC.
- Edits create new derived CAS artifacts, never overwrite a prior output.
- Keep every decision context-bound and attributable.

**Exit:** valid human choice accepted and replayable; wrong actor/review/source/candidate/hash/revision rejected; duplicate exact event returns same receipt; same idempotency key with changed payload returns conflict; concurrent terminal decisions create explicit conflict, not last-write-wins; restart/crash tests preserve one logical decision; Discipline link and Nemoy witness verified or status remains pending.

**Deliverables:** schema + adapter + endpoint + tests + security notes + integration artifact.

### WP-4 — U → S ReviewPackage and live review surface
**New task:** USE-055 · **Priority:** P0  
**Dependency:** ReviewPackage contract and existing USE outbox/receiver; WP-3 contract must be jointly locked.

- Define singulyar.review.request/1 and ReviewPackage projection.
- Publish through existing USE outbox/CloudEvents contract.
- Add Singulyar host/session adapter for fetching or receiving reviews. Prefer existing room/transport; if no safe push path exists, implement authenticated pull/polling with explicit expiry and acknowledgement.
- Render in existing Singulyar interface; do not fork a separate review product.
- Use Meaning Router for presentation capability selection; an explicit human preferred presentation outranks automatic selection.
- Use Crystal as an adapter/projection only if existing event schema preserves the review payload; otherwise provide a versioned, loss-accounted bridge.
- Display source/alternatives/evidence/counterexamples/metric limits/UNKNOWN, fragment alignment and available line-level time context.
- Support human actions from WP-3.
- Do not display line-level timestamps as word timing; no unverified audio-to-lyric binding.

**Exit:** real authenticated Singulyar session receives a ReviewPackage; every displayed span links to exact source/output evidence and coordinate type; alternatives and uncertainty visible; human action posts back through WP-3; no false "best translation" label; Meaning Router preferences and honest no-adapter fallback are tested.

**Deliverables:** Singulyar adapter/UI change in peer repo, pinned peer commit, UI integration tests, screenshot/video artifact only as supplementary evidence.

### WP-5 — Live RUVSON song pilot
**New task:** USE-056 · **Priority:** P0  
**Dependencies:** WP-1/WP-2, WP-3/WP-4, real processor/evaluator run.

**Pilot candidate:** track #64 «Когда теряем (feat OutShadow)», songId rWpYxmFjm9g.  
**Canonical RUVSON text:** download/64_Когда_теряем_feat_OutShadow_ЧИСТОВИК.txt, SHA-256 f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591.  
**Timing evidence:** Singulyar KС1 pulse-sync/1, 59 line-level units; candidate only. RUVSON registry says track64 sync=unsynced, so reconcile text/time lineage before claiming alignment.

Run:
1. Human selects song and target language in Singulyar.
2. USE captures source bytes, hashes and corpus refs.
3. Real processor produces candidate; where possible run a second independent engine on the same immutable source.
4. Run actual COMET inference on exact source/output hashes; run MetricX if model/runtime/license are verified. No fake inference.
5. Audit semantic invariants and attach exact counterexamples.
6. ReviewPackage appears in Singulyar.
7. Human accepts/rejects/edits/requests an alternative or marks ambiguous.
8. Decision returns through authenticated ingress, is linked to D and witnessed by Nemoy.
9. Singulyar displays the durable result and prior alternatives.
10. Replay/recovery confirms that no record was duplicated and source bytes did not change.

**Exit:** full TZ §10.4 acceptance; source/output hashes independently rechecked; at least two real translation candidates where available (otherwise reduced pilot label); actual COMET; MetricX explicitly PASS or UNKNOWN; mutation tests catch negation/role/relation/quantity/time/modality/omission/addition/alignment/reference errors; one actual human decision roundtrip; D and Nemoy confirmations; no source overwrite; evidence bundle published.

### WP-6 — Hardening and scale
**Priority:** P1/P2 after the first real cycle is verified.
- Production IdP binding and authorization review.
- TLS/CORS/rate-limit/revocation/dead-letter operations and monitoring.
- External processor license/model card/supply-chain checks.
- More song editions, languages and writing systems.
- Better semantic-frame extraction and curated human gold set.
- Throughput, backpressure, offline session recovery and multi-device conflict tests.
- Broader MetricX/evaluator portfolio; evaluator disagreement analysis.
- Search integration over provenance-backed claims only.

## 3. Parallel execution lanes

| Lane | Work | Parallel with | Converges at |
|---|---|---|---|
| A — Discipline | USE-050 D gateway and human-choice mapping | B, C, UI design | WP-2 coordinator |
| B — RUVSON | USE-051 exact source/corpus/sync coverage | A, processor tests | WP-2 coordinator |
| C — Processor/Evaluator | USE-053 engines + real COMET/MetricX | A, B, review contract drafting | ReviewPackage |
| D — Singulyar UI | Review surface, Meaning Router and Crystal adapter study | A/B/C contracts can be drafted | WP-4 |
| E — Auditor | mutation suite, independent oracle and real source/target frames | all implementation lanes | WP-5 |
| F — Security/Ops | auth threat model, capability scope, replay, privacy | UI and ingress work | WP-3/WP-5 gates |

No lane has a separate terminal goal. All outputs use the same run/review/evidence IDs and converge on the live acceptance run.

## 4. Agent packages and hand-off contract

Every agent package includes task ID and exact branch/commit; existing source files/contracts read; interface changed and why it was missing; code and tests; real peer checkout commit pins; CI run IDs and artifacts; counterexamples and UNKNOWN; exact next dependency/consumer.

Roles are complementary: Research verifies external standards and model licenses; Architecture verifies contracts/data ownership; Engineering implements bridges; Integration runs real RUVSON E2E; Testing attempts to falsify; Audit/Witness verifies provenance; Singulyar agent implements PWA interaction; Coordinator resolves dependencies. All converge on the same P0.

## 5. Release gates

| Gate | Required evidence | Failure state |
|---|---|---|
| G0 Baseline | merged-vs-branch reconciliation, pinned source refs | BLOCKED |
| G1 Source | exact source bytes + RUVSON provenance + coverage manifest | UNKNOWN / BLOCKED |
| G2 Processor | actual model execution + output hash + model/runtime provenance | FAILED / UNAVAILABLE |
| G3 Semantic audit | independent invariant records + mutation tests | UNKNOWN / FAIL |
| G4 Review delivery | authenticated ReviewPackage in Singulyar | DELIVERY_PENDING |
| G5 Human return | durable HumanChoice receipt + idempotency replay | PENDING / CONFLICT |
| G6 Discipline | D append/receipt + stable cross-link | PENDING_D_SYNC |
| G7 Nemoy | witness chain and independent integrity result | WITNESS_FAILED / UNKNOWN |
| G8 End-to-end | all above + Singulyar final state + replay proof | NOT_ACCEPTED |

Gate statuses are not averaged. A P0 run is not complete if any required gate is missing.

## 6. Immediate queue

1. Reconcile existing dependency stack #56 → #57 → #58 only after each current head and checks are verified; do not treat stacked branch work as main.
2. Freeze ReviewPackage and HumanChoice contracts in WP-3/WP-4 with contract tests.
3. In parallel, prepare exact track64 source/sync provenance manifest under USE-051.
4. Implement reverse human-decision ingress using existing auth/capability/outbox primitives.
5. Implement Singulyar review surface using existing PWA/Meaning Router, with explicit Crystal mapping or loss report.
6. Complete USE-052 coordinator path.
7. Run track64 pilot with real engines/evaluators and one explicit human decision.
8. Publish evidence bundle and separate technical, semantic and production verdicts.

Sequence may be recomputed when new facts change dependencies. The common objective remains fixed: a working Semantic Core in a living Singulyar experience.
