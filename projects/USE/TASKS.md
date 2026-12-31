# USE shared task register

Task states: OPEN, IN_PROGRESS, BLOCKED, DONE, VERIFIED. Update this file in every task PR. One agent per task ID; parallel tasks must have complementary scopes. **P0 MANDATE:** the core is meaning = Discipline of Thinking = culture = human; the existing Discipline of Thinking implementation is the foundation; USE is the execution/integration mechanism; text and languages are carriers; all technology branches are supporting components. Read [SEMANTIC_CORE_MISSION.md](SEMANTIC_CORE_MISSION.md) and the Discipline of Thinking source before claiming work.

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-000 | P0 | IN_PROGRESS | PRIMARY GOAL — assemble one executable SEMANTIC CORE DEVICE | The core is meaning/Discipline of Thinking/culture/human; the existing Discipline of Thinking engine is the foundation; USE is the execution, integration, transformation and exchange mechanism; written text in any language is the carrier. Connect and test the existing parts as one end-to-end device. Mission: `SEMANTIC_CORE_MISSION.md`; source: [disciplina-myshleniya](https://github.com/rtynbirf/disciplina-myshleniya); semantic corpus: [RUVSON](https://github.com/rtynbirf/ruvson/tree/main/glavy/ruvson-lyrics); coordination: [Issue #49](https://github.com/rtynbirf/polymath-multiagent/issues/49). |
| USE-047 | P0 | DONE | U text resources: read-only TMX/TBX/ICU adapters — agent zai-USE-pid0 (PR #57 rework), branch use/047-048-052-rework-2026-12-06, 2026-12-06 | `prototype/use/resources.py`: TmxMemoryAdapter (exact-match TMX 1.4, XXE-safe XML guard rejecting DTD/entity declarations, resource SHA-256 provenance), TbxTerminologyAdapter (TBX/MARTIF basic subset, case-insensitive token-boundary term lookup), IcuTextAdapter (optional PyICU NFC/NFD/NFKC/NFKD normalization plus sentence/grapheme boundaries behind an injected icu module), ResourceFormatError. Resources are suggestions/evidence, never automatic rewrites; original input bytes stay owned by USE. Tests: `tests/test_resources.py` (5, incl. TMX/TBX/ICU context flowing through the coordinator into a processor and the run manifest). DONE locally: 5 focused tests OK; USE suite 384 OK (31 skipped peer-gated); ruff clean on touched files. VERIFIED only after PR CI. |
| USE-048 | P0 | DONE | U independent translation evaluators (COMET/MetricX) — agent zai-USE-pid0 (PR #57 rework), branch use/047-048-052-rework-2026-12-06, 2026-12-06 | `prototype/use/evaluators.py`: CometEvaluator (lazy Unbabel COMET/XCOMET adapter with injected model/model_loader/model_digest; reference-based and reference-free modes; COMET model-native [0,1] scale, higher-is-better) and MetricXEvaluator (google-research metricx23/metricx24 predict-CLI adapter with injected runner/python executable/timeout; error score, lower-is-better; QE modes documented per family). Scores keep each metric's native scale and direction; never averaged across evaluators or promoted to semantic truth; heavy model packages are imported/launched lazily and are not required for the USE core. Tests: `tests/test_evaluators.py` (8, all on injected fakes — no model download or GPU). DONE locally: 8 focused tests OK; USE suite 384 OK (31 skipped peer-gated); ruff clean on touched files. VERIFIED only after PR CI. |
| USE-050 | P0 | VERIFIED | D ↔ U: DisciplineGateway and cross-system identity links | Implemented and merged via PR #68 (`950911626fef26f08e3e19fa03dc5c0209a9ae32`). Pinned-peer workflow `47670039902` SUCCESS (9 DisciplineGateway peer tests; full USE suite 351 tests); USE integration workflow `47670039895` SUCCESS. The merged bridge preserves both stores, binds `(run_id, use_evidence_id)`, rejects changed bytes/decoding conflicts, and reconciles append-only cross-links. Scope remains source capture + explicit link to existing claims; it does not claim full USE-052 lifecycle or global atomicity. |
| USE-051 | P0 | VERIFIED | R ↔ U/D: read-only RUVSONCorpusAdapter and coverage manifest | Implemented and merged via PR #67 (`848839ae6a833386ab4e6ca3bff9647ed911be49`). Pinned-peer workflow `47669874246` SUCCESS (adapter tests incl. five dossiers, seven OPE verifier checks, lineage reconciliation, canonical source ingestion/retry/restart and Singulyar bridge E2E); USE integration workflow `47669874262` SUCCESS. The adapter preserves song-level granularity and UNKNOWN/UNVERIFIED/UNDETERMINED; RUVSON remains read-only. It does not claim line-level alignment or semantic truth. |
| USE-052 | P0 | DONE | U composition root: SemanticCoreCoordinator and complete run lifecycle — agent zai-USE-pid0 (PR #57 rework), branch use/047-048-052-rework-2026-12-06, 2026-12-06 | Implement the thin composition root in `SEMANTIC_CORE_ARCHITECTURE.md`; no new semantic database/ontology. One run_id orchestrates exact source capture, D link, RUVSON references, pluggable Processor transformations, independent Evaluator records, human review/choice, receiver delivery, Nemoy witness and reconciliation. Use existing CAS/Ledgers/Outbox/receivers. Acceptance: reproducible end-to-end run manifest; multiple text languages; source/output hashes; evidence/context/alternatives/UNKNOWN; deliberate corruption counterexamples; replay/recovery and CI. IMPLEMENTED (rework of draft PR #57 onto current main): `use/coordinator.py` retargeted to the merged peer bridges — DisciplineGateway.capture_use_source/link_use_evidence_to_claim (PR #68; Discipline claims are never machine-created, they are linked only when the caller supplies explicit discipline_claim_ids) and read-only RuvsonCorpusAdapter.resolve_song/ingest_song_sources/record_unit_observation (PR #67); the PR's superseded use/discipline.py and use/ruvson.py slices were dropped. Tests: `tests/test_coordinator.py` (7) exercising the real merged gateway against a minimal ThinkingModel double and a synthetic RUVSON snapshot, plus no-decision/no-delivery, foreign-output rejection, encoding fail-closed and claim-binding fail-closed cases. DONE locally: 20 focused tests OK across USE-047/048/052; USE suite 384 OK (31 skipped peer-gated); ruff clean on touched files. VERIFIED only after PR CI. |
| USE-054 | P0 | OPEN | S → U: authenticated HumanChoice ingress | Implement versioned singulyar.review.choice/1 event on a dedicated review-decision route (do not overload translation-result ingress). Bind actor/session, review_id/revision, run_id, source/candidate IDs+hashes, scoped capability, expiry/revocation and idempotency. Persist receipt before response; exact replay returns same receipt; changed payload under same key is conflict; stale or concurrent terminal choices never silently overwrite. Map to D through USE-050; preserve PENDING_D_SYNC on failure. TZ: SINGULYAR_SEMANTIC_CORE_TZ.md §5.7–5.8, roadmap WP-3. IMPLEMENTED: branch use/054-human-choice-ingress-2026-12-06, 31 focused tests, suite 282 OK; merged PR #62, peer CI 7/7 success observed (M-11). |
| USE-055 | P0 | OPEN | U → S: ReviewPackage and live Singulyar review surface | Define singulyar.review.request/1 and evidence-backed ReviewPackage projection over existing USE outbox/CloudEvents. Deliver to an authenticated live Singulyar session using existing room/transport or an evidenced safe pull path. Render exact source/candidate spans, provenance, independent evaluator observations, counterexamples, UNKNOWN and permitted human actions using existing PWA/Meaning Router; Crystal only as a loss-audited projection. TZ §5.6–5.7, roadmap WP-4. IMPLEMENTED: branch use/055-review-package-2026-12-06, 16 tests (CAS equality, envelope, outbox roundtrip), suite 334 OK; merged PR #63, peer CI 7/7 success observed (M-11). |
| USE-056 | P0 | IN_PROGRESS | Live RUVSON pilot: complete bidirectional cycle | Execute one real track64 run (RUVSON #64, songId rWpYxmFjm9g): exact canonical source bytes/hash, RUVSON refs and timing reconciliation, real processor(s), actual COMET inference (MetricX if verified/available), independent semantic mutation audit, ReviewPackage in Singulyar, one authenticated HumanChoice roundtrip, Discipline link, Nemoy witness, outbox/readback/replay. Do not equate sync candidate with canonical line alignment or YouTube machine translations with gold. TZ §9–11, roadmap WP-5.; Claim: ChatGPT GPT-6 / Polymath coordinator; branch use/056-track64-source-contract-2026-12-06; claimed 2026-12-06T17:00+03:00. First slice: source-provenance contract test only; full pilot remains incomplete. |
| USE-057 | P0 | IN_PROGRESS | Evidence-bound semantic span audit | `prototype/use/semantic_audit.py`: deterministic comparison of separately supplied source/target proposition annotations bound to exact artifact and span SHA-256; dimensions: event, relation, participants/roles, polarity, modality, quantities/units, temporal facts. Additions/omissions require declared complete coverage; incomplete coverage and unspecified dimensions remain UNKNOWN. Explicitly does not establish annotation independence or semantic truth. New mainline CI required. Live USE-056 integration remains open. |

| USE-001 | P0 | VERIFIED | Core baseline/release | 0.1.3 source merged; prior unit CI run passed. |
| USE-002 | P0 | VERIFIED | Nemoy integration | Actual append_to_ledger + read_ledger replay + verify_ledger + IndependentChecker.verify_statement; predecessor tamper detected through next prev_hash link in peer CI. Steward union adds upstream/mirror/injected backend honesty with byte-compatible statement_hash. Canonical publication remains open. |
| USE-003 | P0 | VERIFIED | Multiagent runtime | Actual PolymathOrchestrator run; AgentReport findings retained as OBSERVATION_ONLY; evidence refs only via resolver; steward union adds evidence_gate/promote_observation (promotion only via ingest-then-assert; bypass denied). |
| USE-004 | P0 | VERIFIED | ST-CKG bridge contract | Strict ten-field versioned envelope with exact round-trip (peer CI); steward union adds full-fidelity bridge: IdRegistry (injective uuid↔ℕ), per-field accounting, sidecar preservation incl. 0.2.x temporal/assumptions, executable toStep_not_injective counterexample. Native Lean serializer/FFI remains a separate production task. |
| USE-005 | P1 | DONE | Transport/runtime — colleague PR #14 | InMemoryBus, HttpWebhookTransport, CloudEvents, idempotency, DLQ and E2E fanout. |
| USE-006 | P1 | DONE | Evidence/blob storage — colleague PR #14 | Shared ContentAddressedStore with SHA-256, verify-on-read, atomic write, fanout, dedup and E2E pipeline; PR #17 adds streaming/range/evidence integration. |
| USE-007 | P1 | DONE | Receiver adapters — colleague PR #14 | JSON, Markdown and CloudEvents receivers; canonical state fanout without mutation. |
| USE-008 | P0 | VERIFIED | Adversarial QA | Colleague session: 20 unit/contract + adversarial tests on 0.1.4. Steward union adds 21 adversarial tests (negation, modality, ambiguity, contradiction, temporal, omissions, revisions, streaming, CloudEvents); two documented core weaknesses kept visible. PR #19 merged; main CI green; independent re-run on merged main passed. |
| USE-009 | P1 | OPEN | Standards/research | Map existing standards and executable implementations to concrete USE interfaces; evidence per claim. |
| USE-010 | P1 | OPEN | Performance/streaming | Measure chunk latency, backpressure, retraction/revision cost, memory, throughput; separate quality from latency. |
| USE-011 | P0 | VERIFIED | Repository-connected integration CI | Actual Nemoy/runtime-protocol/Polymath peer repositories cloned and executed; 26/26 tests passed pre-merge and post-merge. |
| USE-012 | P0 | VERIFIED | Durable event store | File-backed JSONL ledger; OS file locks; append reloads head under lock; fsync; restart reconstruction; strict tamper detection; concurrent append and atomic revision tests. |
| USE-013 | P1 | VERIFIED | Streaming CAS + USE evidence integration | Extended shared ContentAddressedStore with bounded-chunk put_stream, fsync, verified get_range, describe and USE.ingest_blob; duplicate CAS removed; 50-test CI passed. |
| USE-014 | P0 | VERIFIED | Durable delivery outbox | Persist-before-send, idempotent enqueue, cross-process dispatch lock, append-only attempts/retries/delivery/DLQ, explicit at-least-once semantics; 56-test CI passed. |
| USE-015 | P1 | VERIFIED | Supervised outbox worker | CLI/process worker, bounded batch metrics, signal shutdown and concurrent-drain protection; no hidden background thread; 58-test CI passed. |
| USE-016 | P0 | VERIFIED | Evidence-preserving source adapters | Text/JSON/binary/chunked intake; preserve source bytes, provenance, offsets and timing; restart/reassemble from CAS manifest; 64-test CI passed. |
| USE-017 | P0 | VERIFIED | Pluggable transformation pipeline | Backend-neutral processor contract; immutable source/derived evidence; transformation genealogy, alignment, warnings, quality and failure records; 70-test CI passed. |
| USE-018 | P0 | VERIFIED | Adjacent/legacy ASR integration (outside semantic-core scope) | Existing Faster-Whisper adapter remains verified as a separate adjacent capability; audio, voice and phonemes are not the foundation or scope of the P0 written-TEXT semantic-core device. Do not expand this stream as a substitute for text-core work. |
| USE-019 | P0 | VERIFIED | Singulyar browser translation core + result adapter | Existing upstream browser bridge emits use.translation.result/1; pinned peer tests + Python adapter + Node→Python/TransformationPipeline path passed in merged PR #27 CI. |
| USE-020 | P0 | VERIFIED | Browser-to-runtime ingress + host capability prototype | Scoped one-use capability, SQLite WAL/FULL receipts, replay/crash recovery, Singulyar callback and JSON/Markdown/CloudEvents E2E passed in PR #27 CI; host/session WSGI prototype + 9 focused tests are present and included in main integration suite. Production identity-provider binding remains deferred. |

| USE-021 | P0 | VERIFIED | Semantic continuity + temporal/context diagnostics | Temporal + context scope in contradiction detection; separate INTERPRETATION_DIVERGENCE; diagnostics carried through semantic_state, text, JSON, Markdown and CloudEvents. PR #34 + PR #36; CI green (47534886144, 47534886100). Cross-modal source-to-derived preservation continues under USE-022. |
| USE-022 | P1 | IN_PROGRESS | Independent semantic-preservation audit — GPT-6, branch `use/022-independent-preservation-audit`, 2026-12-05 | PR #37 adds a test-owned field oracle over actual browser ingress → Singulyar adapter → TransformationPipeline → CAS/provenance → claims → JSON/JSON-LD/Markdown/CloudEvents; per-field hashes/paths and mutations for negation, quantity, time, roles, language, evidence refs, alignment loss/reordering. CI: 247 tests OK (2 skipped); peer integration SUCCESS. Remaining: real processor semantic-quality/meaning equivalence, richer relation/participant extraction and broader source/modality coverage. |
| USE-024 | P0 | VERIFIED | Opt-in evidence gate | `USE(strict_evidence=True)` rejects new claims without evidence refs; default legacy behaviour and replay are unchanged; 4 focused tests in PR #36, CI green. |
| USE-023 | P0 | VERIFIED | Host capability endpoint + deployment hardening — agent zai-USE-host-endpoint, branch use/host-capability-endpoint-0.12.0, 2026-12-05 | Durable capability revocation (token/token-hash/request/session) and expired purge inside ingress; production `use/host.py` endpoint `POST /v1/capabilities` (TLS policy, credentialed CORS allowlist, signed-session auth, per-session/per-IP rate limits, verify_source, monitoring); union glue wires `host/session_endpoint.py` revoke/cleanup to the durable ingress store; upstream browser sender `fetchUSECapability` (singulyar PR #118). |
| USE-030 | P1 | VERIFIED | STATUS↔TASKS drift test — agent zai-USE-pid0, branch use/030-drift-test-2026-12-05, 2026-12-05 | `prototype/tests/test_docs_drift.py`: register table parses; duplicate STATUS section titles fail; DONE/VERIFIED tasks may not have OPEN-bodied sections or "CI pending" phrases in STATUS. STATUS reconciliation r2 applied: USE-019 duplicate removed, stale markers corrected with recorded run IDs. PR #39 merged at e81c488; CI on PR head d1f0c0a: USE integration run 47539841431 SUCCESS, USE peer integration run 47539841502 SUCCESS (dom-avtomat, pentad SUCCESS). |
| USE-031 | P1 | VERIFIED | Server-side translation processor — agent zai-USE-pid0, branch `use/031-server-translation-2026-12-06`, 2026-12-06 | Production translation path outside the browser (browser Translator API is not Baseline; scalar in FORECAST_2026-12-05-r2.md). Backend-neutral `use/translation_server.py`: `ServerTranslationProcessor` + injected `TranslationBackend` behind the USE-017 Processor contract; derived evidence with provenance; explicit loss report when the backend provides no alignment; quality honesty (`semantic_quality` stays `not_independently_assessed` unless the backend reports real metrics); source payload is data, never instructions; deterministic golden control pair (EN→ES negated proposition). No MT engine or model weights bundled. Merged via PR #40 2026-12-06; peer CI success (test, peer-integrations, CodeQL) observed via authenticated API (M-11). |
| USE-032 | P1 | VERIFIED | PROV-O JSON-LD @context — agent zai-USE-pid0 (parallel track A), branch `use/032-prov-o-context-2026-12-06`, 2026-12-06 | Versioned enriched `@context` for the JSON-LD projections (graph + JsonLdReceiver): PROV-O term IRIs (`prov:Entity`, `prov:wasDerivedFrom`, `prov:generatedAtTime`), typed `use:` vocabulary slots, context version stamp. Additive: node shapes unchanged; minimal context remains a subset. Merged via PR #41 2026-12-06; peer CI success observed via authenticated API (M-11). |


- USE-032 (zai-USE-pid0 session, branch `use/032-prov-o-context-2026-12-06`, 2026-12-06): implemented `use/prov_context.py` (`CONTEXT_VERSION`, `MINIMAL_CONTEXT`, `PROV_O_CONTEXT` — 3 PROV-O term IRIs + 20 typed/untyped `use:` term definitions, xsd types verified against core.py); graph.py now imports the enriched context (receivers.py inherits untouched); exports wired in `use/__init__.py`; 8 invariant tests in `tests/test_prov_context.py`. Local: 259 tests OK (9 skipped peer-gated); ruff clean on touched files. Register row stays IN_PROGRESS until PR CI is green; published vocabulary document and JSON-LD processor dependency remain open.
| USE-033 | P0 | VERIFIED | Anti-injection processor contract — agent zai-USE-pid0 (parallel track B), branch `use/033-anti-injection-2026-12-06`, 2026-12-06 | Reusable data-not-instructions boundary for the Processor contract: `use/injection_guard.py` restricts processor-visible context to a declared control surface (allowlist), records enforcement, and proves by adversarial tests that instruction-like source content cannot alter control parameters (target_language, media type, routing). OWASP LLM Top-10 #1 scalar; boundary already documented in `use/translation_server.py` (USE-031). Merged via PR #42 2026-12-06; peer CI success observed via authenticated API (M-11). |


- USE-033 (zai-USE-pid0 session, branch `use/033-anti-injection-2026-12-06`, 2026-12-06): implemented `use/injection_guard.py` (`DEFAULT_CONTROL_SURFACE`, `make_control_surface`, `isolated_context`, `DataNotInstructionsProcessor` — context allowlist for processors, enforcement recorded in quality, provenance delegates to the inner engine); exports wired in `use/__init__.py`; 11 tests in `tests/test_injection_guard.py` incl. real-pipeline end-to-end and directive-like payload pass-through. Local: 262 tests OK (9 skipped peer-gated); ruff clean on touched files. Register row stays IN_PROGRESS until PR CI is green; payload-content classification detector and default adoption at call sites remain open decisions.
| USE-026 | P1 | VERIFIED | Second ASR processor (Qwen3-ASR) — agent zai-USE-pid0, branch use/026-qwen3-asr-processor-2026-12-06, 2026-12-06 | Qwen3AsrProcessor (processor_id use.qwen3-asr) in prototype/use/qwen_asr.py behind the shared use.transcript/1 contract: injected runtime-checkable AsrBackend protocol, frozen AsrTranscription + validate_transcription, word-level timing recorded-or-absent (never fabricated), backend_reported label preserved verbatim, per-call latency, wer()/wer_own_data() for caller-provenance own-data WER only (USE-010). 13 focused tests; suite 264 OK (9 skipped peer-gated), root house suite 76 OK; DONE locally, VERIFIED after PR CI. Merged via PR #61 2026-12-06; peer CI success observed via authenticated API (M-11). |

## Agent claim protocol
Before starting, add agent/branch and timestamp beside the task row. If two agents need the same task, split by explicit interface or coordinate through a shared PR. Do not edit the same file concurrently.

## Completion log
- USE-001: 0.1.3 source package and continuity contract merged in PR #5; merge commit fe145da693c903f38d89f5a3a5896e3a0e56518f. CI run 47513238161 passed.
- USE-008: colleague session recorded 20/20 tests green on 0.1.4; negation, modality, ambiguity, contradiction, context, omissions, revisions, partial evidence, observation non-promotion and ledger tamper covered.
- USE-002/003/004/011: PR #9 merged as a8a626aad4dfc1b95de9adb8e21851c887cc49ee; peer-connected integration tests passed (26 tests).
- USE-002 hardening: PR #10 merged as 25232c85e18b3ebcec32590b71224924819bc4cf; persisted replay, independent recheck and predecessor tamper detection passed (26 tests).
- USE-012: PR #13 merged as a39658d43c4d49f206e77fd0caf78c977e6f5817; 31 tests passed, including restart/replay, concurrent append, tamper rejection and invalid-revision rollback.
- USE-005/006/007: colleague PR #14 merged as cd3e8019b667d6d20590cf3fb006d71dc9dbec11; transport, CAS, receivers and E2E fanout.
- USE-006 initial parallel experiment: PR #16 introduced a duplicate BlobStore and temporarily replaced package exports. PR #17 removed duplicate files and restored the colleague's shared CAS exports; retained as revision trace, not current architecture.
- USE-013: PR #17 merged as eda584b7fa0ff23139ce9a8b55d1577e5f1865fb; runs 47518797198 and 47518797186 passed; 50 tests, OK.
- USE-014: PR #18 merged as 53eb4a49e46eb97cb21742363df913405ff1ddae; runs 47519156953 and 47519156957 passed; 56 tests, OK.
- USE-015: PR #20 merged as 1219927f1d2b8149d6ce09177590d61782bff9f9; runs 47519383019 and 47519383080 passed; 58 tests, OK.
- USE-016: PR #21 merged as 2d50db5657bda87fd74dd4325868e5267bae6bb0; runs 47519727005 and 47519727068 passed; 64 tests, OK.

- USE-017: GPT-6 session, branch use/processor-pipeline-0.7.0. Added ProcessingResult/Processor/TransformationPipeline with append-only transformation genealogy; awaiting CI.

- USE-017: PR #22 merged as db2c6e7842623305a5c7218d3a3d2c1e86db9287; runs 47520385825 and 47520385974 passed; 70 tests, OK.
- USE-018: next integration task; candidates identified in rtynbirf/singulyar and rtynbirf/voice-atlas-llm. No implementation is marked complete yet.

- USE-018: GPT-6 session, branch use/whisper-processor-0.8.0. Upstream voice-atlas PR #27 merged at ce6959de8b9c0e92d0d0489f303699959bf57ae3; USE wrapper and pinned peer CI added; awaiting CI.
- USE-019: OPEN — Singulyar browser translation core integration; browser-only Translator/LanguageDetector API must remain explicit about availability and user activation.

- USE-018: upstream voice-atlas PR #27 merged at ce6959de8b9c0e92d0d0489f303699959bf57ae3; USE PR #23 merged as da536e2ebccc6a38818bca2e576ca8dde9157ed6; runs 47520836679 and 47520836669 passed; 75 tests, OK.
- USE-019: OPEN — integrate Singulyar SINGULYAR-LINK browser translation core as a browser-side processor; keep browser API constraints explicit.

## Completion log — union merge of `use/p0-integrations-2026-12-05` (agent zai-USE-steward, 2026-12-05)

Branch `use/p0-integrations-2026-12-05` (steward batch USE-002/003/004/008, commits `43dd91f`, `3f4c21f`, `6950da8`, `372ff73`, `9977538`, `e7c1fb5`) merged with `main` six times as main advanced (PR #9/#10/#13 peer line → 0.3.0–0.5.1 wave #14/#17/#18/#20 → USE-016 source adapters + verification PR #21 → USE-017 transformation pipeline PR #22 → USE-018 Faster-Whisper ASR processor PR #23). Merge policy per AGENTS.md: reuse both working mechanisms; where they overlap keep the superset; preserve attribution.

Union decisions:
- `integrations/nemoy_svidetel.py`: steward witness machinery (resolve_backend upstream→mirror→injected, append_snapshot, byte-compatible statement_hash) + peer direct path (`append_to_nemoy`, `finding_record_dgf` renamed from `finding_record`, kept verbatim). Both contracts documented in the module docstring.
- `integrations/stckg.py`: steward full-fidelity bridge (IdRegistry, accounting, sidecar) + peer strict ten-field envelope (encode_claim/decode_claim/round_trip_claim verbatim). `project_to_step` is polymorphic: USE Claim path (registry-aware) and ST-CKG dict path ({"conclusion","premises"}, eight discarded fields), both blocked by default. Bridge updated to core 0.2.x Claim (12 fields): `temporal` → SIDECAR_ONLY, `assumptions` → TRANSFORMED with originals in sidecar; `from_stckg_claim` restores both.
- `integrations/polymath_multiagent.py`: peer API (run_polymath, sha256 observation ids, evidence_resolver, synthesis_observation_bundle, ingest_observations) + steward gate (evidence_gate/promote_observation). Gate refined during merge: empty pre-set `evidence_refs` is not a bypass (no refs claimed yet); only a pre-built claim or NON-EMPTY pre-set refs are denied. Promotions still go through ingest-then-assert.
- `tests/test_use.py`: peer superset taken wholesale. `tests/test_stckg_roundtrip.py`: both suites in one file.
- `tests/test_adversarial.py`: revision-order test updated to the 0.2.x one-event supersession contract (claim.superseded carries the replacement inline); assertion extended: replacement travels inside the event, replay yields "new", superseded set populated.
- `integrations/witness_ledger.py`: find_upstream additionally honors the peer-CI env `USE_NEMOY_PATH` (after `NEMOY_SVIDETEL_PATH`, before sibling discovery).
- Colleague additions (transport/CAS/receivers/outbox/worker/source adapters/transformation pipeline/Faster-Whisper ASR wrapper) merge cleanly and were not modified semantically.
- Automat state (dm/): the branch-side pentad tick was generated from a stale base (chain fork vs main lineage); resolution keeps the main lineage ledger (valid chain) and its recomputed state. The superseded tick remains in git history as revision trace.

Verification (2026-12-05, steward sandbox, sibling clones nemoy-svidetel / runtime-protocol present):
- Peer-connected parity (USE_NEMOY_PATH/USE_RUNTIME_PROTOCOL_PATH/USE_POLYMATH_PATH set): `python -m unittest discover -s tests` → **128 tests, OK (1 skipped)**.
- CI-parity (no peer env): pytest → 125 passed, 4 skipped (skipUnless-gated peer-harness tests).
- ruff: mechanical findings fixed across the union (import sorting, unused imports, quoted annotations); the few remaining findings are pre-existing and pinned by their tests' semantics (TRY004/BLE001/B017/F841); 0 new findings introduced.
- Merge state: **VERIFIED**. PR #19 merged as c2fc24cdaf3b06333253ed391de47e02a97bf6d1; main CI on the merge commit green (test: success, peer-integrations: success, avtomat/pentad/witness: success); independent re-run on merged main: 128 tests OK (1 skipped).


- USE-020: browser ingress implemented on `use/browser-ingress-0.10.0`; 22 unit tests authored. Browser capability API is host-session gated, token hashes only, request/source bound, expiry and one-success consumption; HMAC retained for trusted server relay. Awaiting CI and actual USE-019 callback wiring.

- USE-019/020 union: `use/browser-singulyar-union-0.11.0`; adapter, schema, pinned upstream peer test, browser sender proposal PR #117, scoped capability ingress, replay-safe pipeline callback and multi-receiver E2E authored. Await CI.

- Consolidation: PR #27 now carries the combined USE-019/020 implementation from #25 + #26. Upstream Singulyar PR #117 merged at `8ab37d2eeb762eb118961c9cfe41406569fdce12`. The latest code adds scoped capability replay hardening (22 ingress tests); current PR-head Actions still require approval after a Pentad-generated commit. Keep task IN_PROGRESS until latest-head checks pass and PR #27 merges.


- Post-merge: consolidated PR #27 is in main (5948def); old PRs #25/#26 are closed as superseded; upstream browser sender PR #117 is merged. Functional CI passed on PR head 91757cb. Remaining P0/P1 work: authenticated host-session capability issuance endpoint, deployment CORS/TLS/rate-limit configuration, and post-merge main CI confirmation.
- Post-merge main CI confirmed: USE integration run 47527669542 and USE peer-integration run 47527669642 both SUCCESS on 5948def.

Host capability endpoint: agent=grok 2026-12-05; HostCapabilityApp + session/CORS/rate/revoke/cleanup/metrics; 9/9 tests OK.

- USE-023: zai-USE-host-endpoint session, branch `use/host-capability-endpoint-0.12.0`, 2026-12-05. Implemented `use/host.py` (`HostCapabilityEndpoint` POST /v1/capabilities behind `SignedSessionAuthenticator` session cookie, `RateLimiter`, `make_host_app` WSGI composition, `monitoring()` snapshot) and hardened `use/ingress.py` (CORS allowlist + preflight, durable revocation via `revoke_capability`/`revoke_capability_by_hash`/`revoke_request`/`revoke_session`, `purge_expired_capabilities` auto-run on issuance, idempotent schema migration adding `revoked_at`/`issued_by_session`, `IngressMetrics` + `on_event` JSON-line hook without token leakage, configurable route). Union with the grok prototype (PR #31, 787b1d4): `host/session_endpoint.py` revoke/cleanup now delegate to the durable ingress store (host-registry-only revocation left capability rows valid); `/v1/session` dev bootstrap unchanged, both HTTP contracts documented. Local verification: full suite OK after union; ruff 0 new findings. Browser sender edge merged upstream: singulyar PR #118 squash-merged at `53024d7bb1c2053705bfeb41f9f6d2f85cb9d487`; `.github/workflows/use-integration-tests.yml` peer pin bumped 8ab37d2→53024d7, so the 13 upstream transport tests (incl. capability fetch contract) run inside USE CI.

## Status reconciliation — 2026-12-05 (supersedes stale rows and pending notes above)
- Main baseline inspected: `c8868780e9d1bf768275c2f88d4cfc7e498d2f85`; functional parent `787b1d406e0bb798cf496a5613895ee23d51bf1c` has successful `USE integration tests` run `47530215537` and `USE peer integration tests` run `47530215454`. The `c886878` commit itself changes only append-only Pentad ledger/state, not USE source.
- USE-019 and USE-020 are VERIFIED for the merged, tested implementation in PR #27 (`5948def6185fd1cb7ae49e71b0efbca8141384ca`). PR #25/#26 are superseded by #27. Singulyar sender PR #117 is merged at `8ab37d2eeb762eb118961c9cfe41406569fdce12`.
- Host capability prototype exists at `prototype/host/session_endpoint.py`; focused tests are `prototype/tests/test_host_capability.py` (9 tests). The test suite is included in `.github/workflows/use-integration-tests.yml`; successful main run `47530215537` covers the code at `787b1d4`.
- Boundary: `/v1/session` is a development/test bootstrap accepting `user_id`; it is not a production identity provider. Binding to the real host authentication/session system, deployment TLS/CORS policy, distributed rate limiting, operational monitoring and production revocation/retention remain `DEFERRED_BY_DECISION`.
- Duplicate USE-017 row removed from the active table; its historical entries remain below. Older `pending` statements are historical snapshots and are superseded by this checkpoint, not erased.
- Next executable work: USE-021 semantic continuity/context audit, then USE-022 independent semantic-preservation harness. Inspect existing `Claim`, `graph.py`, `use.translation.result/1`, ST-CKG bridge and provenance before adding any schema; additive and loss-aware only.


## USE-021 implementation checkpoint — 2026-12-05
- Branch: `use/021-scope-and-modality-diagnostics`.
- `prototype/use/core.py`: `USE.conflicts()` now scopes incompatible claims by both context_refs and temporal; same content with different epistemic framing is not misclassified as contradiction.
- Added `USE.interpretation_divergences()`: reports same-content claims whose modality, confidence or language differs, retaining both claim IDs and all compared values. It does not promote or normalize either interpretation.
- `prototype/tests/test_adversarial.py`: replaced the old test that codified the known modality blind spot; added explicit checks for separate divergence reporting and non-conflict across distinct temporal scopes.
- Existing Claim already carries temporal, context_refs, modality, confidence, language and evidence_refs. ST-CKG bridge preserves fields absent from Lean Claim in sidecar. Therefore no new canonical schema was introduced.
- Verification: PR #34 merged to main as `80f27aa8cd6c829776857a4f6a53499ab5e8e7b5`; `USE integration tests` run `47532531203` SUCCESS and `USE peer integration tests` run `47532531239` SUCCESS. The diagnostics are implemented and covered, but USE-021 remains IN_PROGRESS until the divergence set is included in receiver projections and the independent source-to-derived audit is complete.


## Follow-on agent assignment — USE-022 (2026-12-05)
- Opened issue #35: https://github.com/rtynbirf/polymath-multiagent/issues/35
- Mandate: build an independent source-to-derived semantic-preservation auditor, exercise the actual browser translation/TransformationPipeline path, and verify all receiver projections including the new conflict-versus-interpretation-divergence distinction from PR #34.
- Acceptance includes per-invariant PASS/FAIL/UNKNOWN, hashes and field paths, adversarial counterexamples, CI execution, and an append-only handoff. This task is complementary to the USE-021 implementation, not a duplicate.

(USE-023 host/deployment hardening runs in parallel on `use/host-capability-endpoint-0.12.0` — complementary scope, no schema overlap; see its completion log above.)

(USE-023 host/deployment hardening runs in parallel on `use/host-capability-endpoint-0.12.0` — complementary scope, no schema overlap; see its completion log above.)

- USE-023 VERIFIED: union PR #32 merged to main at `ebadf40c60f88168eff3843418a576cc29c65b78`; post-merge main CI `USE integration tests` run `47533090460` SUCCESS and `USE peer integration tests` run `47533090475` SUCCESS (suite 232 tests OK; peer line includes Singulyar at `53024d7`). Upstream browser sender: singulyar PR #118 squash-merged at `53024d7bb1c2053705bfeb41f9f6d2f85cb9d487` (13/13 transport tests incl. `fetchUSECapability` + `sendUSETranslationResult`); peer pin bumped 8ab37d2→53024d7. Remaining deployment decision (out of repo scope): production identity-provider binding for `/v1/session`, TLS termination infra, distributed rate limiting.

## Claim/handoff — Claude, branch `use/021-divergence-projection`, 2026-12-05
- USE-021: step "interpretation_divergences propagated to semantic_state, deliver(text) and JSON/Markdown/CloudEvents receivers" DONE locally (241 tests OK); task stays IN_PROGRESS pending USE-022 audit.
- USE-024 (P0, DONE locally, VERIFIED after CI): opt-in `strict_evidence` rejects claims without evidence_refs; default behaviour unchanged; 4 tests.
- Proposed OPEN (see FORECAST_2026-12-05.md): USE-025 receiver-side idempotency inbox; USE-026 second ASR processor (Qwen3-ASR/Canary) with own-data measurements; USE-027 signed tlog-checkpoints + external witness; USE-028 A2A facade + read-only MCP (contract-tested, not live); USE-029 indexed conflicts() with scope-overlap function; USE-030 STATUS/TASKS drift test.


- USE-021 VERIFIED: PR #34 merged `80f27aa`; PR #36 merged `9a3da2b`. Main PR-head CI: USE integration `47534886144` SUCCESS; peer integration `47534886100` SUCCESS.
- USE-024 VERIFIED: PR #36 adds opt-in strict evidence gate; 4 focused tests; no default/replay regression; covered by the same two successful CI runs.
- USE-022 checkpoint (PR #37, open): independent test-owned auditor runs through real browser result ingress and TransformationPipeline, then compares all 12 Claim fields across JSON/JSON-LD/CloudEvents and checks Markdown metadata; source/derived bytes, hashes, alignment, warnings, quality and language are checked. Mutation cases catch negation, quantity, temporal, participant-role, language, evidence-ref, alignment-drop and alignment-reorder corruption. PR CI on head `b81b493` — integration run `47537911389` SUCCESS (247 tests, 2 skipped); peer run `47537911407` SUCCESS. Keep IN_PROGRESS: the fixture verifies transport/preservation, not translation's actual semantic equivalence; no production-quality translation oracle is claimed.


- USE-022 semantic fixture correction (PR #38): English and Spanish golden texts now both express the same negated transfer; character alignment offsets are corrected. Independent source/target semantic frames check event, relation, participants/roles, quantity+unit and polarity separately; role-swap, negation-loss and quantity-drift mutations must fail. PR-head CI: USE integration run 47538299151 SUCCESS (248 tests, 2 skipped); USE peer integration run 47538299165 SUCCESS. This strengthens the deterministic audit fixture, not a production translator quality certificate.

- USE-030 VERIFIED (zai-USE-pid0): drift test `prototype/tests/test_docs_drift.py` (3 tests); STATUS reconciliation r2 — duplicate USE-019 section removed, stale pending markers in USE-017/018/019/020 replaced with recorded run IDs. Red run before the fix caught 1 duplicate title + 4 stale bodies, including the author's own quoting mistake (lesson M-15 in MISTAKES.md). Post-fix suite: 251 tests OK locally (9 skipped peer-gated); root house tests 76 OK. PR #39 merged at `e81c488`; CI on PR head `d1f0c0a`: USE integration run `47539841431` SUCCESS, USE peer integration run `47539841502` SUCCESS, dom-avtomat and pentad SUCCESS.

- USE-026 DONE locally (zai-USE-pid0, 2026-12-06): второй ASR-процессор за тем же `use.transcript/1` — доказательство нейтральности контракта. `use/qwen_asr.py`: runtime-checkable Protocol `AsrBackend`, frozen `AsrTranscription` + `validate_transcription` (word-level timing recorded/absent — пустой кортеж отклоняется, «не измерено» не маскируется под данные), `backend_reported` сохраняется дословно, латентность меряется вокруг вызова бэкенда, `wer()` — DP Левенштейн, `wer_own_data()` повторяет caller-provenance (USE-010: только собственные данные, лидерборд не цитируется). 13 тестов: гейт нейтральности на двух scripted-бэкендах, `transformation.failed` в TransformationPipeline, hand-computed WER 1/3. Счёт: 264 OK (9 skipped peer-gated); корневой дом 76 OK; ruff на изменённых файлах — 0 новых находок (1 прежняя I001 в `use/__init__.py`, подтверждена на pre-edit HEAD). Экспорты в `use/__init__.py`: AsrBackend, AsrTranscription, Qwen3AsrProcessor, wer; M-01 прогон импорта сразу после правки. State: DONE локально, VERIFIED после PR CI.

- Proposed OPEN (see FORECAST_2026-12-05-r2.md): USE-031 server-side translation processor; USE-032 PROV-O JSON-LD @context (JSON-LD receiver already in main from USE-022); USE-033 anti-injection processor contract (source content is data, never instructions); USE-034 streaming ASR with partial evidence; USE-035 durable-execution transport adapter behind the outbox contract; USE-036 ops contour (OTel opt-in adapter, CAS GC/replication, DLQ operator).


## USE-037 — XLIFF 2.x text exchange bridge (OPEN)
- External basis: OASIS XLIFF 2.1, an existing interchange standard for multilingual text-production workflows. This task integrates the existing format; it does not invent a replacement translation format or translation engine.
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/43
- Branch: `feat/xliff21-text-bridge`.
- Initial implementation: `prototype/use/xliff.py` imports XLIFF 2.0/2.1 `unit/segment` entries and retains IDs, source/target text, source/target language tags, target state and serialized inline XML. Focused tests are in `prototype/tests/test_xliff.py`; integration boundary is documented in `prototype/integrations/XLIFF.md`.
- Explicit limits: import-only; no export/round-trip, full schema validation, translation, or semantic-equivalence claim. The adapter does not treat placeholder metadata as ordinary text.
- Validation state: tests committed but not executed by this agent; PR is draft pending CI and review. Do not mark VERIFIED until CI is green and real CAT-tool-produced XLIFF fixtures are added.
- Next: run prototype suite in CI; add representative XLIFF 2.1 fixtures from at least two independent CAT tools; verify inline-code handling and segment-state mappings; then connect parsed segments to existing USE ingress/evidence flow without duplicating Claim or provenance models.
## P0 mission lock — applies to every agent and every workstream
- Historical wording note: the earlier phrase **TEXT SEMANTIC CORE DEVICE** confused the text carrier with the core and is superseded. The active P0 goal is **meaning = Discipline of Thinking = culture = human**. Canonical statement: [SEMANTIC_CORE_MISSION.md](SEMANTIC_CORE_MISSION.md); existing foundation: https://github.com/rtynbirf/disciplina-myshleniya; coordination: https://github.com/rtynbirf/polymath-multiagent/issues/49.
- The semantic core always operates on written text. Language, writing system, script, grapheme/character, encoding, document format, segmentation, terminology, translation memory, translation and semantic evaluation are text concerns. Audio, sound, voice, phonemes and speech-processing are outside the core's scope; USE-018 remains a separate verified adjacent/legacy capability only.
- PID0 is the external global environment: primary standards, maintained implementations, current research and reproducible practice. Never limit discovery to one account's repositories.
- Integration comes before invention: find a maintained solution, verify its real contract/license/coverage, inspect project code for an existing compatible part, then write only missing glue or a proven missing component.
- TMX/TBX/XLIFF/ICU/Unicode/translation engines/COMET/MetricX/other evaluators are complementary parallel branches that all connect to and strengthen the same device.
- Every agent/issue/branch/PR must state its concrete contribution to the semantic core and the end-to-end text path.


## Authoritative foundation correction — 2026-12-05
- Earlier phrasing "text semantic core" was too narrow and is superseded. The core is **meaning = Discipline of Thinking = culture = human**. Text is the written carrier/evidence and the USE exchange path, not the meaning itself and not a privileged language.
- Canonical foundation: https://github.com/rtynbirf/disciplina-myshleniya (PID0=БЫТИЕ, PID1=СОЗНАНИЕ, БЫТИЕ→СОЗНАНИЕ; PID1=ЧЕЛОВЕК=ОПЫТ=ХОЗЯИН). Canonical house rules: https://github.com/rtynbirf/edinyy-svod/blob/main/КОНСТИТУЦИЯ_ХОЗЯИНА_4.3.md
- Integrate the existing Discipline of Thinking apparatus: claims, sources, evidence, dependency groups, context, contradictions, forks, hypothesis/test/observation versioning, isolation-error audit, scalar practices and append-only history. Do not rebuild it as a new ontology.
- The USE carrier remains written text in any supported language/writing system. No language is the semantic foundation. Translation and text processors are supporting transformations, not the core.
- Audio/sound/voice/phonemes do not define the core. All language/terminology/translation/evaluation workstreams remain complementary.

## Execution priorities for USE-000 (authoritative)

**P0 — compose the actual device**
- USE-050: connect the existing Discipline of Thinking engine into USE.
- USE-051: connect verified semantic material from RUVSON after measuring exact annotation coverage and provenance.
- USE-052: compose and test the end-to-end path. This depends on the real interfaces established by USE-050/051 but preparatory work may proceed in parallel.
- Preserve human choice, culture, context, evidence, contradictions, alternatives and unknowns.

**P1 — complementary text resources/processors (parallel, one does not exclude another)**
- Existing issues #43–#48: XLIFF, TMX, TBX, ICU/Unicode, translation engines and COMET/MetricX evaluators. Each is a supporting component of USE-000, not a separate final objective.

**P2 — coverage and reliability**
- Expand language/writing-system coverage and semantic reference corpora.
- Evaluate document-level context, terminology consistency, omissions, additions and meaning drift.
- Exercise multiple receivers; publish reproducible benchmarks and counterexamples.

Hierarchy: semantic core (meaning/discipline/culture/human) → Discipline of Thinking (existing foundation) → USE (execution/integration mechanism) → text/languages (carriers) → adapters/evaluators (supporting components). Read SEMANTIC_CORE_MISSION.md.

## USE-000 priority-plan merge evidence — 2026-12-05
- Execution hierarchy and P0/P1/P2 plan merged through PR #52: `7d0765a25f9cc1481ffee2475cbbc7205586ae35`.
- Post-merge main CI: USE integration run `47554865059` SUCCESS; USE peer integration run `47554865010` SUCCESS; Pentad `47554865002` SUCCESS; DOM Automaton `47554865025` SUCCESS; Witness `47554865415` SUCCESS.
- Next P0 work remains open as USE-050 (Discipline of Thinking → USE), USE-051 (RUVSON semantic corpus inventory/bridge), USE-052 (compose end-to-end mechanism). These are not marked complete by a documentation/priority merge.


## Canonical architecture
- `SEMANTIC_CORE_ARCHITECTURE.md` is the authoritative system architecture for USE-000/050/051/052: real nodes, existing interfaces, data ownership, run sequence, cross-system DTOs, outbox/reconciliation, known gaps and acceptance scenario.
- No task may implement a competing schema or central database. Use the existing D and U stores and connect them by stable IDs/SHA/run_id.
- USE-031 (zai-USE-pid0 session, branch `use/031-server-translation-2026-12-06`, 2026-12-06): implemented `use/translation_server.py` (`ServerTranslationProcessor`, `TranslationBackend` protocol, `BackendTranslation`) behind the USE-017 Processor contract; exported from the package; 12 tests in `tests/test_server_translation.py` (pipeline/CAS provenance, loss report on missing alignment, QE-metrics passthrough, same-language/unchanged-text declaration, failure recording without derived evidence, non-UTF-8 rejection, instruction-like source travels as data, strict_evidence claim on translation output, deterministic EN→ES golden pair). Local: 263 tests OK (9 skipped peer-gated); ruff 0 new findings on touched files. No MT engine bundled; backend identity recorded in derived evidence. Register row stays IN_PROGRESS until PR CI is green; real QE on own control pairs remains the open quality gate.

- Proposed OPEN (see FORECAST_2026-12-05-r2.md): USE-031 server-side translation processor (claimed 2026-12-06, see above); USE-032 PROV-O JSON-LD @context (JSON-LD receiver already in main from USE-022); USE-033 anti-injection processor contract (source content is data, never instructions; boundary already documented in `use/translation_server.py`); USE-034 streaming ASR with partial evidence; USE-035 durable-execution transport adapter behind the outbox contract; USE-036 ops contour (OTel opt-in adapter, CAS GC/replication, DLQ operator).


## USE-056 continuation — deployment and live HumanChoice blockers (2026-12-08)

**State remains IN_PROGRESS.** PR #78, branch `feat/use056-track64-peer-harness`.

- Added deployable WSGI entrypoint `prototype/use/review_service.py` and Docker Compose packaging under `projects/USE/deploy/`. The service loads the actual Discipline `EventStore/ThinkingModel` and Nemoy peer from mounted read-only checkouts; durable ledgers are stored in the persistent service volume.
- Added authenticated `GET /v1/review-packages/<sha256>` with canonical package hash verification and atomic local `ReviewPackageRegistry.register_package()`. Added local-only `python -m use.review_package_cli <package.json>` for package registration; no unauthenticated admin route.
- Verified actual Singulyar bearer contract in `rtynbirf/singulyar/server/server.mjs`: `GET /api/me` returns the authenticated user identity after bearer validation. Tokens are held in process memory with a 12-hour TTL and are invalidated by server restart.
- CI on code commit `5f49b72a942db646b4accd70b37f8badc3e6f62e`: USE suite 412 tests OK (5 skipped); peer suite 414 tests OK (1 skipped). Current PR HEAD `7917ca48ed6311a6d3ccfb09f946dcfa772f710b` adds only automated Pentad ledger/state records after the tested code.
- **Deployment not executed:** no actual host, DNS/TLS reverse proxy, persistent volume target or deploy credentials are configured. Compose and host instructions are prepared, not represented as a live deployment.
- **Human UI blocked by a real schema mismatch:** current compact ingress `singulyar.review.choice/1` schema does not match canonical TZ §6.2. The TZ requires review/run/source/candidate lineage, actor_ref, context_refs, idempotency_key, occurred_at and the six canonical actions. The current schema uses package_sha256/revision and a different action vocabulary. Do not connect a real UI until this is reconciled without dropping lineage.
- Next: reconcile choice contract and receipt persistence; add the review panel to the existing Singulyar authenticated identity surface; deploy the container on a real host; execute one actual human decision and verify cross-service restart/readback/replay. 


## USE-056 — canonical HumanChoice validation slice (2026-12-08)

- [x] Add strict TZ §6.2 field/action validator with review/run/revision/source/candidate lineage, authenticated actor binding, idempotency key and offset-aware timestamp checks.
- [x] Add negative tests for source/candidate hash substitution, mismatched review/run/revision/actor, missing idempotency and invalid timestamps; EDIT requires a separate evidence reference.
- [x] USE integration suite green at `11997ff6f4f2c99788b33aa141570dfad8ed0549`: 417 tests passed.
- [ ] Wire this canonical envelope into the durable ingress/receipt and replay path. The old compact ingress remains active until this is done.
- [ ] Adapt the Discipline gateway and Nemoy witness to preserve the canonical fields and same choice_id without action remapping or lineage loss.
- [ ] Add review UI to Singulyar ·19 using its in-memory authenticated `СЕРВЕР.api()` session; no token in browser storage.
- [ ] Deploy on a configured HTTPS host with persistent volumes; execute a real human choice and verify readback after restarting USE, Discipline and Nemoy.
- [ ] Re-run CI on the final integrated HEAD and only then reassess `UNSYNCED`.



## USE-056 — canonical HumanChoice durable ingress (2026-12-08)

- [x] Wire TZ §6.2 validation into a distinct canonical ingress method; preserve the full event without mapping to the legacy action vocabulary.
- [x] Persist exact caller-supplied `choice_id`, idempotency key, canonical payload hash, authenticated actor, review/revision/run/source/candidate lineage and sync states in durable SQLite WAL before peer side effects.
- [x] Add authenticated WSGI POST `/v1/human-choices` and GET `/v1/human-choices/<choice_id>` readback.
- [x] Forward the same `choice_id` and canonical action/lineage to Discipline; append a Nemoy witness linked to the Discipline event identity; keep failed peer delivery retryable.
- [x] Add integration proof: actual ReviewPackageBuilder/CAS, WSGI route, Discipline EventStore, Nemoy witness callback, restart-style readback and idempotent retry.
- [x] CI on code HEAD `4c24ce5d98f36e76333c167ebafd98f81c98d437`: USE 418 passed; peer 420 passed; Pentad + DOM green.
- [ ] Deploy USE service behind HTTPS with persistent storage on an actual host.
- [ ] Add/verify the review panel inside the live Singulyar authenticated session and submit a decision made by a real person.
- [ ] Restart the running USE, Discipline and Nemoy services; verify same choice_id and hash-chain/witness readback from each live store.
- [ ] Re-run CI on final deployed/integrated HEAD; only then reassess `UNSYNCED`.


## USE-056 — Singulyar authenticated-session bridge (2026-12-08)

- [x] Inspect the existing Singulyar Door 19 auth flow and /api/me contract before creating any identity mechanism.
- [x] Add USE SingulyarSessionAuthenticator: authenticate each incoming Bearer token against live Singulyar /api/me; actor identity is derived only from that response; never persist the bearer token; HTTPS required off loopback.
- [x] Add positive and negative adapter tests (identity, missing/malformed bearer, expired/denied session, upstream outage, invalid identity, insecure non-loopback HTTP).
- [x] Establish actual integration point: Door 19 owns the existing authenticated session; Door 53 v1.0 is a standalone P2P UI with no auth/API integration and must not create a second identity flow.
- [ ] Embed HumanChoice review panel in Door 19's authenticated session and submit to USE with the same in-memory bearer token. No token in localStorage, URL, logs or review payload.
- [ ] Configure and deploy USE WSGI + Discipline/Nemoy peer adapters on a real HTTPS host with persistent volumes, process supervision, backups and health monitoring.
- [ ] Execute a real human decision; prove choice_id and event hash in the three live durable stores.
- [ ] Restart all three services, re-authenticate the Singulyar user if its in-memory token was invalidated, then verify readback/replay and witness integrity.
- [ ] Re-run CI on final integrated HEAD; only then reassess UNSYNCED.

## USE-056 — Door 19 HumanChoice UI/relay source integration (2026-12-08)

- [x] Created companion Singulyar PR #149: `rtynbirf/singulyar` — embedded HumanChoice panel in existing authenticated Door 19 UI.
- [x] Added authenticated same-origin `POST /api/human-choice` relay; Singulyar validates the existing bearer first and forwards the unchanged JSON body + bearer to configured `USE_REVIEW_DECISIONS_URL`.
- [x] Added HTTPS enforcement (except loopback), 256 KiB request bound, 64 KiB response bound, 10 s timeout, fail-closed missing endpoint, and documentation.
- [x] Added static conformance test for the UI/session/relay wiring.
- [ ] Run Singulyar Node test suite against PR #149. Existing PR conformance workflow only targets branch `rumu`, while PR #149 currently targets `main`; no workflow run was returned for its head. Local clone execution was unavailable in this environment, so test result remains NOT_CHECKED.
- [ ] Set `USE_REVIEW_DECISIONS_URL` to the real USE WSGI endpoint. `use.review_service:app` already composes the WSGI service; required peer paths, persistent DB paths and HTTPS Singulyar base URL still need deployment configuration.
- [ ] Execute a real human decision and verify the same `choice_id` in USE, Discipline and Nemoy durable stores; restart/replay all services.
- [ ] Keep `UNSYNCED` until the above runtime evidence exists.

## USE-056 — WSGI deployment preparation (2026-12-08)

- [x] Inspected the actual `use.review_service:app` composition root. It requires real Discipline and Nemoy checkout paths, three persistent store paths, and an HTTPS Singulyar origin; it fails fast when any are absent.
- [x] Confirmed the live route contract: `POST /v1/review-decisions`; the Singulyar relay target path matches it.
- [x] Added `projects/USE/deploy/USE-056-live-deployment.md` with checkout, persistent-volume, service, TLS, backup/restore and acceptance requirements.
- [ ] Provisioned host/DNS/TLS/service supervisor and persistent volume — no such deployment target or credentials are available in this execution.
- [ ] Install/pin real Discipline and Nemoy peer checkouts on the host; boot `use.review_service:app`; verify `/healthz`.
- [ ] Register a real ReviewPackage, perform a real Door 19 decision, and verify identical `choice_id` across USE/Discipline/Nemoy.
- [ ] Restart all three systems and verify durable readback/replay and ledger integrity.
- [ ] Keep `UNSYNCED`; do not infer production readiness from local/CI tests.


## Current-state reconciliation · 2026-12-31

The USE-050 and USE-051 rows above are the current authoritative task states (VERIFIED in their stated scopes), backed by the merged peer PRs and exact workflow run IDs. Older roadmap bullets in this file that still describe USE-050/051 as open are historical planning snapshots and are superseded by those rows. USE-052 remains DONE locally but is not promoted to VERIFIED without its own full-lifecycle acceptance evidence. USE-056 remains IN_PROGRESS pending the real authenticated Singulyar staging HumanChoice roundtrip; mocks and harness-only runs do not satisfy that criterion.
