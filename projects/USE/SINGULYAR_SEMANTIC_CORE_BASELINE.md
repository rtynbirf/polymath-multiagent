# Baseline: текущее состояние Singulyar ↔ Semantic Core

**Срез:** 2026-12-06 · **Цель:** отделить уже исполняемое от проектируемого перед началом двунаправленной интеграции.

## 1. USE main — подтверждено

| Элемент | Состояние в main | Граница |
|---|---|---|
| USE-016 source adapters/CAS | VERIFIED | Сохранение исходных байтов и provenance; семантическое толкование — отдельный этап |
| USE-017 TransformationPipeline | VERIFIED | Processor → derived evidence → receipt; сам не поставляет модель |
| USE-019 Singulyar browser translation + result adapter | VERIFIED | Browser bridge emits use.translation.result/1; Node→Python/USE pipeline tested |
| USE-020 browser ingress | VERIFIED | Scoped one-use capability, SQLite WAL/FULL, replay/crash recovery and receiver E2E |
| USE-021 semantic continuity/context | VERIFIED | Context/temporal diagnostics and divergence/conflict separation |
| USE-023 host capability endpoint | VERIFIED | TLS/CORS/rate-limit/revocation/monitoring hooks; production IdP binding remains deferred |
| USE-022 independent preservation audit | IN_PROGRESS | Fixture-owned field/frame oracle and mutations; not a real translation model's semantic-quality certification |
| USE-050 DisciplineGateway | OPEN in main | PR #56 is open Draft |
| USE-051 RUVSONCorpusAdapter | OPEN in main | PR #57 is open Draft and stacked on #56 |
| USE-052 SemanticCoreCoordinator | OPEN in main | PR #57 proposes integration; complete runtime acceptance is still required |
| USE-053 live engines + COMET | NOT MERGED in main | PR #58 is open Draft, stacked on #57; two real local engines and real COMET runs are recorded there, on a different pilot source |

Main baseline references:
- projects/USE/prototype/use/singulyar.py — SingulyarTranslationResultProcessor.
- projects/USE/prototype/use/ingress.py and use/host.py — browser result ingress and host capability/session mechanisms.
- projects/USE/prototype/tests/test_singulyar_translation.py — bridge-to-pipeline tests.
- projects/USE/prototype/tests/test_semantic_preservation_audit.py — controlled independent fixture audit.
- projects/USE/INTEGRATION_STATUS.md and TASKS.md — current task states.

## 2. Singulyar peer — confirmed capabilities

Peer repository: rtynbirf/singulyar, default branch rumu. PWA: https://rtynbirf.github.io/singulyar/.

| Component | Existing evidence | Limit |
|---|---|---|
| SINGULYAR-LINK 0.7.0 | public/translate.js, public/use-translation-bridge.js, public/use-result-transport.js, tests and docs/USE_TRANSLATION_BRIDGE.md | Browser-side Translator/LanguageDetector, not a Python/server translation model |
| Browser→USE sender | HTTPS result transport and upstream merged transport PR #117/#118 noted in peer docs | Needs authenticated host capability; no human-review decision contract identified in the current USE translation bridge |
| Meaning Router | ИНСТРУМЕНТЫ/test_meaning_router.mjs executes against live БИБЛИОТЕКИ/adapter-os modules | Chooses presentation/output adapters; not a semantic adjudicator and not a USE roundtrip |
| Crystal | БИБЛИОТЕКИ/кристалл/README.md, crystal-core.mjs, schema and tests | Protocol separates meaning/presentation/channel/transport/storage; it is not a USE canonical evidence store |
| Emergent Intent Runtime | БИБЛИОТЕКИ/рантайм-намерений/README.md, tests, 14 failure scenarios | Research prototype; documented no networking, multi-writer, identity, AI model or external audit |
| Singulyar Search | ДОКУМЕНТЫ/ТРЕКИ/SINGULYAR-SEARCH/docs/ and reference implementation | Evidence/provenance architecture exists; multimodality in v1/v2 is explicitly not implemented |
| PWA and RUVSON experience | Existing song/language UI and data | Human review screen plus durable decision-return path into USE/D not proven in baseline |

Browser translator contract:
- 39 registered language codes per SINGULYAR-LINK 0.7.0 documentation.
- Browser API/model availability is runtime-dependent; installation may require a real user gesture.
- Statuses include translated, same, no-api, no-source, downloadable, downloading, unavailable, need-action, error, plus invalid contract statuses.
- quality.semantic_quality = not_independently_assessed; model completion is not meaning preservation.
- Browser result is submitted through USE use.translation.result/1; exact source/request correlation is enforced.

## 3. Active implementation branches — not main

| PR | Branch | Base | Purpose | Status |
|---|---|---|---|---|
| #56 | feat/use-050-discipline-gateway | main | DisciplineGateway | OPEN / DRAFT |
| #57 | feat/use-051-ruvson-corpus-adapter | PR #56 branch | RUVSON adapter, text resources, evaluator/coordinator integration | OPEN / DRAFT |
| #58 | feat/use-live-argos-comet-e2e | PR #57 branch | Argos + OPUS-MT live translation and actual COMET inference genealogy | OPEN / DRAFT |
| #59 | feat/singulyar-live-semantic-environment-2026-12-06 | main | Singulyar mission/architecture integration | OPEN / READY FOR REVIEW (status must be refreshed before merge) |

These are separate branches with dependencies. A green check on a child branch does not mean the code is already in main. Re-check the current head and CI before consuming or merging.

## 4. Real RUVSON/Singulyar pilot candidate

### Canonical RUVSON track 64

- Track: #64, «Когда теряем (feat OutShadow)».
- Song/video ID: rWpYxmFjm9g.
- Canonical text: rtynbirf/ruvson-lyrics:download/64_Когда_теряем_feat_OutShadow_ЧИСТОВИК.txt.
- Registry path: rtynbirf/ruvson-lyrics:data/lyrics/registry.json.
- Registry SHA-256 of canonical text: f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591.
- LRC path: data/lyrics/64_Когда_теряем_feat_OutShadow.lrc; registry says sync=unsynced.
- Source ownership is in RUVSON; USE/Singulyar must consume read-only.

### Separate timing/subtitle evidence

- Singulyar candidate: ДАННЫЕ/синхрон_кс1/RUVSON_Kogda_teryae_rWpYxmFjm9g.json.
- Schema pulse-sync/1, 59 units, level=line; blob OID 515b39485ec85e9c26bd86d991e865476d4705cc.
- SRT source lineage: ДАННЫЕ/RUVSON_Kogda_teryae_rWpYxmFjm9g.srt.
- The RUVSON track registry says unsynced; the separate Singulyar JSON is a timing candidate. Exact text/edition alignment is NOT established. No word-level timestamps are declared by this dataset.
- The Singulyar 157-language index says Russian Original + 156 YouTube auto-translations. These are platform-produced variants, not validated human gold references.

This mismatch is intentional pilot evidence: the first source/corpus adapter must report it as TIMING_CANDIDATE/UNKNOWN and request reconciliation rather than silently attaching the timing units to canonical lines.

## 5. Critical distinction of evidence maturity

1. Transport preservation: tested fields/bytes/alignment survive browser → USE → CAS/receivers. This can PASS while semantic equivalence remains UNKNOWN.
2. Controlled semantic-frame fixtures: independent tests catch deliberate mutations of roles, negation and quantity in fixture annotations. This is not a real model's semantic quality.
3. Real inference: an actual translation model has run and a pinned evaluator has scored its exact output. This proves execution/provenance, not semantic correctness.
4. Human adjudication: a real authenticated person's decision is returned and durably linked to the exact candidate/revision/context.
5. Full cycle: all previous gates, D linkage, Nemoy genealogy and PWA readback/replay succeed.

Do not collapse these into one PASS.

## 6. First-pilot language coverage rules

- Start from RU source because track 64's canonical author text is Russian.
- RU→EN is the first intended pair because current live server-engine evidence in PR #58 uses RU→EN. Re-run on track 64; do not reuse scores from its earlier different source.
- Browser Translator API is a separate on-device candidate and must honor user activation, availability and no-fake statuses.
- Target language support is per actual engine/runtime. The 157-subtitle catalog does not establish processor coverage.
- Use YouTube auto-translations only as competing/weak reference candidates with provenance, never as gold.
- If a provider's license/model identity is UNKNOWN, technical test may be labelled restricted/experimental; production distribution remains blocked/UNKNOWN.

## 7. What remains missing for the requested bidirectional cycle

- A durable ReviewPackage from USE to a logged-in Singulyar session.
- A human-facing review surface using existing Singulyar interaction/presentation components.
- A versioned HumanChoice event returning from Singulyar to USE.
- Authenticated, review-scoped, idempotent decision ingress distinct from translation-result ingress.
- Stable mapping of the HumanChoice into Discipline through USE-050.
- Reconciliation/replay across USE outbox, D event store, Singulyar delivery and Nemoy witness.
- Full SemanticCoreCoordinator run that includes source/corpus/processor/evaluator/review/decision/delivery/witness.
- Real track64 semantic audit + actual inference and a human decision.
- Production IdP binding and separate production readiness checks.
