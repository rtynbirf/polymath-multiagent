# USE 0.8.0 — integration, storage, delivery, source, transformation and ASR evidence

**State: MERGED; PR #22 CI VERIFIED**

- PR #9: a8a626aad4dfc1b95de9adb8e21851c887cc49ee.
- PR #10: 25232c85e18b3ebcec32590b71224924819bc4cf.
- PR #13: a39658d43c4d49f206e77fd0caf78c977e6f5817.
- PR #14 (colleague transport/CAS/receivers): cd3e8019b667d6d20590cf3fb006d71dc9dbec11.
- PR #17 (shared CAS streaming integration): eda584b7fa0ff23139ce9a8b55d1577e5f1865fb.
- PR #18 (durable outbox): 53eb4a49e46eb97cb21742363df913405ff1ddae.
- PR #20 (supervised worker): 1219927f1d2b8149d6ce09177590d61782bff9f9.
- PR #21 (source adapters): 2d50db5657bda87fd74dd4325868e5267bae6bb0.

| Component | Executed contract | CI result | Boundary |
|---|---|---|---|
| Nemoy | append_to_ledger, read_ledger, verify_ledger, IndependentChecker.verify_statement | append, persisted replay, independent statement check and predecessor-tamper detection passed | ephemeral checkout; canonical publication remains open |
| Polymath | Agent, AgentReport, PolymathOrchestrator.solve, Synthesis | real orchestrator executed; observations ingested without claim promotion | AgentReport strings are not evidence artifacts |
| Runtime protocol | fold.fold_with(reducer, events, init) | replay and non-mutation checks passed | current reducer summarizes event kinds and last chain head |
| ST-CKG | ten-field Claim envelope; Claim.toStep non-injective projection | exact round-trip and eight-field loss report passed | JSON envelope, not native Lean serializer/FFI |
| Transport/outbox | InMemoryBus, HttpWebhookTransport, FileOutboxTransport, CloudEvents | idempotent enqueue, retry across restart, delivery, DLQ and HTTP failure propagation passed | at-least-once; exactly-once requires receiver-side dedup |
| Worker | OutboxWorker, CLI, stop event, bounded batch metrics, cross-worker dispatch lock | two concurrent workers did not double-claim; batch metrics passed | deployment manifests and external supervisor configuration remain open |
| Receivers | JsonReceiver, MarkdownReceiver, CloudEventsReceiver, deliver_all | canonical-state fanout and no-mutation tests passed | production external receiver connectors remain open |
| CAS | ContentAddressedStore, put_stream, verify, get_range, describe | streaming, dedupe, range, tamper, path validation and evidence reference tests passed | local CAS; GC, replication and partial Merkle proofs remain open |
| Sources | TextSourceAdapter, StructuredSourceAdapter, BinarySourceAdapter, ChunkedSourceAdapter | exact text bytes, canonical JSON, binary stream, out-of-order chunks, restart and byte reassembly passed | semantic extraction/translation codecs remain separate |
| USE event store | file-backed JSONL, OS lock, fsync, restart reconstruction, atomic revision | 31 tests passed in PR #13 | local durable log, not distributed consensus |

## PR #21 test evidence
- USE integration run 47519727005 — success.
- USE peer integration run 47519727068 — success.
- Test log: 64 tests run, OK.

## Preservation invariants
- Nemoy's writer and chain verifier remain authoritative.
- USE snapshots are observations, not DGF-NCG findings; all five gates remain UNKNOWN.
- Agent findings remain OBSERVATION_ONLY; evidence refs are attached only by a real resolver.
- ST-CKG Claim travels in a tagged envelope; non-injective Step projection cannot silently replace it.
- Revisions supersede rather than delete; durable USE revisions are a single append-only event containing the replacement.
- One shared ContentAddressedStore is used; source adapters do not duplicate blob storage.
- Source bytes, provenance, chunk sequence, byte offsets and optional timing are preserved; semantic interpretation is a separate processing stage.
- Outbox delivery is at-least-once; receiver-side dedup is required.

## Remaining production gates
Source-specific ASR/OCR/document/codec/protocol processors, cross-modal alignment and translation, receiver-side dedup, broker integration, DLQ operator workflow, deployment manifests, CAS GC/replication/backup, production source adapters, external receiver connectors, native Lean serialization, streaming/performance testing and distributed event-log replication.


## PR #22 — transformation pipeline
- Merge commit db2c6e7842623305a5c7218d3a3d2c1e86db9287.
- Runs 47520385825 and 47520385974 — success.
- Test log: 70 tests run, OK.
- Source evidence remains immutable; derived artifacts are linked by source evidence ID/hash.
- Processor identity/version, target language/media type, alignment, warnings, quality, and start/completed/failed events are preserved.
- This is a backend contract, not an installed ASR/OCR/translation model.

## Peer processor inventory (discovered, not yet connected)
- `rtynbirf/singulyar`: Adapter OS speech/OCR/Demucs contracts; SINGULYAR-LINK 0.7.0 browser Translator/LanguageDetector core (39 language codes; 11 tests).
- `rtynbirf/voice-atlas-llm`: faster-whisper transcription, Z.AI-backed translation script, Piper/Edge TTS and OpenVoice V2 voice conversion (20-language pipeline).
- Required next work: thin adapters, dependency/model manifests, pinned peer commits, and end-to-end processor tests. Preserve upstream implementations; do not copy them into USE.


## PR #23 — Faster-Whisper ASR
- USE merge commit da536e2ebccc6a38818bca2e576ca8dde9157ed6.
- Upstream voice-atlas PR #27 commit ce6959de8b9c0e92d0d0489f303699959bf57ae3.
- Runs 47520836679 and 47520836669 — success.
- Peer integration workflow checked out the pinned voice-atlas commit and ran its model-free contract tests.
- USE test suite: 75 tests, OK.
- ASR result schema: use.transcript/1; detected language/probability, segment and word timestamps.
- TransformationPipeline records the derived transcript and source provenance; original audio evidence remains unchanged.
- Runtime model weights are external; local model directory required for offline execution.


## USE-020 — browser result ingress (candidate; CI pending)
- `use/ingress.py`: scoped bearer capabilities for browser-originated results; HMAC-SHA256 remains available only for trusted server relays.
- Host-session code must authenticate the user before calling the in-process `issue_capability` method; no unauthenticated minting HTTP route exists.
- Capability tokens are random, stored as SHA-256 hashes, bound to request_id + source_evidence_id, expiring, and consumed only after successful downstream acceptance.
- Exact retry returns the durable receipt; changed payload/binding, expiry and unknown tokens are rejected. Failed downstream handling does not consume the capability.
- WSGI callable accepts the browser result envelope. Actual Singulyar processor + TransformationPipeline callback remains to be wired after PR #25 lands.
- 22 ingress unit tests are authored; execution/CI result is still pending. Do not mark VERIFIED.


## USE-019 + USE-020 — integrated browser translation path (union branch)
- Browser translation core: rtynbirf/singulyar SINGULYAR-LINK 0.7.0 at pinned upstream commit 17d2d8d9367f020243633188a53ce3c2b2ab0ce3.
- Result contract: use.translation.result/1; Python adapter validates request/source correlation, processor identity/version, target language and status.
- Browser transport merged in rtynbirf/singulyar PR #117 at 8ab37d2eeb762eb118961c9cfe41406569fdce12; sends the result envelope over HTTPS using an authenticated-host-issued short-lived bearer capability. No shared server HMAC secret is exposed to browser code.
- Runtime ingress: scoped one-use capability (token hash only, expiry, request/source binding, consume-on-success), SQLite WAL/FULL receipt store and exact replay.
- Actual callback: make_singulyar_acceptor → SingulyarTranslationResultProcessor → TransformationPipeline; derived text enters CAS and provenance ledger, source bytes remain immutable.
- Multi-receiver E2E test exercises JSON, Markdown and CloudEvents projections from the same semantic state, including replay and crash-window recovery.
- Test execution and CI result remain pending; do not mark VERIFIED until the Actions run completes successfully.


## Merge result and remaining boundary
- USE-019/020 implementation merged in PR #27 at 5948def6185fd1cb7ae49e71b0efbca8141384ca.
- Superseded PR #25 and #26 are closed. Singulyar sender PR #117 is merged at 8ab37d2eeb762eb118961c9cfe41406569fdce12.
- Ingress, adapter, transformation pipeline callback and JSON/Markdown/CloudEvents E2E passed the GitHub Actions integration and peer-integration runs on the tested PR head.
- Not yet production-complete: the authenticated host-session endpoint that mints and returns browser capabilities is not yet implemented; deployment security and operations (CORS origin allowlist, TLS, rate limits, token cleanup/revocation, monitoring) remain to be connected and tested.


## Reconciliation checkpoint — 2026-12-05 (supersedes earlier pending notes)
- PR #27 merged at `5948def6185fd1cb7ae49e71b0efbca8141384ca`; browser bridge, result adapter, one-use scoped ingress capability, real TransformationPipeline callback, replay/crash recovery and three receiver projections are in the merged baseline.
- Main workflow runs on functional parent `787b1d406e0bb798cf496a5613895ee23d51bf1c`: USE integration `47530215537` SUCCESS; USE peer integration `47530215454` SUCCESS. The current main commit `c8868780e9d1bf768275c2f88d4cfc7e498d2f85` adds only Pentad ledger/state, with dynamic Push on main run `47530228909` SUCCESS.
- Host-side capability prototype is present at `prototype/host/session_endpoint.py`; `prototype/tests/test_host_capability.py` provides 9 focused tests and is part of the integration test discovery.
- Security boundary: `/v1/session` is a development/test bootstrap, not real authentication. Replace it with the host application's authenticated identity/session adapter before production exposure. Production deployment hardening (TLS termination, deployed CORS allowlist, distributed rate limits, monitoring, revocation/retention policy) is explicitly deferred.
- Earlier statements saying ingress callback wiring or CI remain pending are historical and superseded by this checkpoint; they are not current state.


## Semantic continuity and independent preservation audit — 2026-12-05

### PR #36 — USE-021/024
- PR #34 merged temporal/context scoping and interpretation-divergence detection.
- PR #36 merged the projection of interpretation divergences through semantic_state, text delivery, JSON, Markdown and CloudEvents; it also added opt-in strict evidence validation.
- CI: USE integration 47534886144 SUCCESS; USE peer integration 47534886100 SUCCESS.

### PR #37 — USE-022 candidate implementation
- Adds JsonLdReceiver to standard deliver_all fanout. JSON-LD now serializes every declared Claim field explicitly, including fields previously omitted by the graph projection: claim ID, context refs and language, while retaining polarity, modality, confidence, evidence refs, temporal scope and assumptions.
- Markdown includes the same metadata in a human-readable record. JSON, JSON-LD and CloudEvents are the structured projection paths.
- Independent test-owned comparator exercises the browser result ingress → Singulyar result adapter → TransformationPipeline → CAS/provenance → claim state → receiver path. It does not call production conflict/divergence code as its oracle.
- Invariants are emitted per field with PASS/FAIL, exact path and SHA-256 hashes. Source and derived byte hashes, source/target language, alignment, warnings, quality metadata and genealogy are checked.
- Mutation cases: negation inversion, quantity substitution, temporal shift, participant-role substitution, language removal, evidence-reference removal, alignment deletion and alignment reordering.
- The fixture also verifies that conflict and interpretation-divergence records remain separate and that the fanout does not mutate canonical state.

### CI evidence for PR #37 head b81b493bcb68d7c08382dbac5f598562012564d5
- USE integration run 47537911389 SUCCESS: 247 tests, 2 skipped.
- USE peer integration run 47537911407 SUCCESS; upstream Singulyar translation and voice-atlas Whisper processor contract tests passed.

### Audit boundary
This is preservation verification, not a semantic-quality certification of the translation model. The browser result fixture explicitly records semantic_quality=not_independently_assessed. Current evidence demonstrates that known fields and relationships survive the tested path and that the independent harness catches the listed corruptions. It does not yet establish meaning-equivalence for arbitrary inputs, all modalities, or production translation models. Continue USE-022 with independent semantic comparison fixtures and real processor-quality measurements; do not convert UNKNOWN into PASS.


## PR #38 — bilingual semantic-frame audit fixture correction
- Source and target fixture texts now both express negation; the English and Spanish sentence pair is aligned consistently.
- Character alignment is recalculated from exact source/target strings (seven segments).
- Test-owned golden semantic frames compare event, relation, participants and roles, quantity+unit and polarity field by field.
- Mutations for participant-role swap, negation loss and quantity drift produce per-invariant FAIL records.
- USE integration run 47538299151 SUCCESS (248 tests, 2 skipped); USE peer integration run 47538299165 SUCCESS.
- This is controlled semantic-frame audit evidence, not a model-quality certification.


## Historical checkpoint — earlier text-carrier wording (superseded by the semantic-core foundation correction)
- Project owner reaffirmed the number-one goal: build one executable **semantic-core mechanism/device for written TEXT**. This mission governs every agent, task, branch, issue, integration and release.
- Canonical contract: [SEMANTIC_CORE_MISSION.md](SEMANTIC_CORE_MISSION.md). Mandatory agent rules: [AGENTS.md](AGENTS.md) and repository-root [AGENTS.md](../../AGENTS.md). Coordination issue: https://github.com/rtynbirf/polymath-multiagent/issues/49.
- The semantic core always processes written text: content across languages, scripts, writing systems, character systems, encodings and text formats. Audio, sound, voice, phonemes and speech processing are not its subject or architectural foundation. Existing ASR/audio work stays adjacent/legacy and must not redirect core development.
- The objective is assembly: identify the best working global solutions (PID0), inspect project implementations, connect compatible parts and write only the missing glue or a proven missing component. Do not invent duplicate formats, ontologies, engines or monoliths.
- TMX, TBX, XLIFF, ICU/Unicode, translation engines, COMET/MetricX, terminology, translation memory, segmentation, alignment and semantic evaluation are complementary parallel branches serving one device. One does not exclude another.
- Every agent contribution must name its connection to the text semantic core and show how it advances the end-to-end written-text path.
- This checkpoint supersedes prior broad "arbitrary modalities" formulations for the semantic-core objective; historical entries remain intact for traceability.


## AUTHORITATIVE P0 FOUNDATION CORRECTION — 2026-12-05

The project owner corrected the earlier "TEXT SEMANTIC CORE" wording: it confused the carrier with the core. This section supersedes that narrow formulation.

**SEMANTIC CORE = MEANING = DISCIPLINE OF THINKING = CULTURE = HUMAN.**

Canonical existing source: [rtynbirf/disciplina-myshleniya](https://github.com/rtynbirf/disciplina-myshleniya). Its README and foundation documents define:
- PID0 = БЫТИЕ
- PID1 = СОЗНАНИЕ
- БЫТИЕ → СОЗНАНИЕ
- PID1 = ЧЕЛОВЕК = ОПЫТ = ХОЗЯИН

The repository is not merely philosophical reference material: it contains an executable prototype with claims, source snapshots, evidence links and dependency groups, context dimensions, contradiction preservation, versioned hypotheses/tests/observations, isolation-error audit, scalar-practice registry, append-only event history and the finite-state Discipline of Thinking automaton.

**Text's place:** USE takes and emits written text, in any supported language and writing system. Text is the carrier/expression/evidence; it is not the semantic core itself. No natural language is privileged. Translation, normalization, segmentation, XLIFF/TMX/TBX, Unicode and evaluators are supporting mechanisms. The semantic core is grounded in human meaning, culture and the Discipline of Thinking. Audio/sound/voice/phonemes do not define its foundation.

**Required next integration:** connect the existing `disciplina-myshleniya` apparatus to USE's text transformation/evidence/provenance path. Map existing structures before adding anything; do not rebuild its rules, PID0/PID1 foundation, context model, contradiction handling or evidence discipline as a new ontology.
Canonical house law: [edinyy-svod / Constitution 4.3](https://github.com/rtynbirf/edinyy-svod/blob/main/КОНСТИТУЦИЯ_ХОЗЯИНА_4.3.md).

## Integration target — semantic core, foundation, runtime and carriers

This is the governing integration hierarchy:
1. Semantic core = meaning / Discipline of Thinking / culture / human.
2. Existing `disciplina-myshleniya` implementation = operational human-oriented foundation.
3. USE = execution, integration, transformation and exchange mechanism.
4. Written text in any supported language = expression/carrier/evidence; no preferred language.
5. TMX/TBX/XLIFF/ICU/Unicode/translation engines/COMET/MetricX = complementary adapters/resources/evaluators.

### P0 integration work
- USE-050: map and connect the existing Discipline of Thinking claims, evidence, context, contradictions, forks, hypothesis/test/observation versioning, scalar registry and automaton into USE runtime.
- USE-051: inspect RUVSON texts and semantic catalogue/analyses; measure actual annotation granularity and provenance; connect only verified records through a thin corpus adapter.
- USE-052: compose the real end-to-end path and test context, meaning, alternatives, uncertainty and human-controlled output.

### P1 parallel workstreams
TMX (#44), TBX (#45), ICU (#46), translation engines (#47), COMET/MetricX (#48) and XLIFF (#43) are mutually complementary. They must use shared interfaces and converge on USE-000.

### P2 expansion
Language/script coverage, independent references, document-level context/terminology evaluation, multiple receivers and reproducible public benchmarks.

Do not confuse preservation of fields with preservation of meaning. Do not equate USE with the semantic core. Do not invent new foundation models while suitable working mechanisms already exist.

## Semantic-core assembly plan — PR #52
- Merge: `7d0765a25f9cc1481ffee2475cbbc7205586ae35`.
- Hierarchy: meaning/Discipline of Thinking/culture/human = semantic core; Discipline of Thinking repository = existing operational foundation; USE = execution/integration/transformation/exchange; text/language = carrier; standards and processors = supporting components.
- P0: USE-050 Discipline of Thinking runtime bridge; USE-051 verified RUVSON corpus bridge; USE-052 end-to-end composition and verification.
- P1 components (XLIFF/TMX/TBX/ICU/translation engines/COMET-MetricX) proceed in parallel and converge on the same runtime.
- Post-merge checks: USE integration `47554865059` SUCCESS; peer integration `47554865010` SUCCESS; Pentad `47554865002` SUCCESS; DOM Automaton `47554865025` SUCCESS; Witness `47554865415` SUCCESS.


## Unified semantic-core device architecture — canonical design
- `SEMANTIC_CORE_ARCHITECTURE.md` is now the shared architecture contract for all integrations.
- D = existing Discipline of Thinking; U = USE execution/runtime/CAS/ledger/pipeline/receivers/outbox; R = read-only RUVSON semantic corpus; P = pluggable processors; A = independent evaluators; N = Nemoy witness; H = human owner/decision. One logical device, not one monolithic database.
- The document defines exact existing APIs, shared run_id/correlation links, artifact/receipt/corpus/evaluation contracts, source-hash equality, claim model mapping, durable outbox and reconciliation, and a 12-step end-to-end acceptance run.
- Missing bridges are explicitly marked: DisciplineGateway (USE-050), RUVSONCorpusAdapter (USE-051), SemanticCoreCoordinator (USE-052), cross-system idempotency/mapping and RUVSON coverage reconciliation.
- Architecture is defined; the runtime composition is NOT yet implemented. P0 task state remains OPEN until code/tests/CI demonstrate the connections.

## USE-051 — RUVSON read-only corpus adapter (PR #65)
- Pinned source snapshot: `rtynbirf/ruvson@d848e304890b01998585da0a293c9041bb4d0ea7`.
- Adapter: `prototype/integrations/ruvson_corpus.py`; it reads existing files and never writes to the RUVSON repository.
- Current snapshot inventory: catalog v2.2 has 70 semantic units / 10 classes / 33 groups; canonical LRC registry has 68 tracks; the catalog references 70 distinct song numbers; OPE-1 has 7 relation-candidate packages with UNKNOWN verifier verdicts.
- Song references 69/70 resolve to ASR transcripts and karaoke LRCs explicitly labelled NOT CLEAN. They are surfaced as ASR_TRANSCRIPT_NOT_CANONICAL, not silently added to the 68-track canonical registry.
- Catalog units are exposed at song-reference granularity, not line-annotation granularity; semantic quality remains not independently assessed.
- OPE-1 candidates retain UNKNOWN and direction UNDETERMINED.
- Peer tests verify registry-pinned bytes, 69/70 ASR boundary, unit granularity and relation-candidate status. User-triggered peer workflow run `47667414942` SUCCESS on code/workflow commit `e066364c98de07ab81f31006fb75898afed31d67`; all 5 RUVSON tests passed and the full USE suite ran 300 tests, OK.
- Boundary: the adapter resolves corpus records only; composition with DisciplineGateway, processor results and a shared SemanticRun remains open.

## USE-051 — RUVSON catalog → USE observation bridge (PR #65)
- Pinned source: `rtynbirf/ruvson@d848e304890b01998585da0a293c9041bb4d0ea7`.
- `integrations/ruvson_corpus.py` resolves the existing catalog/registry/OPE-1 records and can append a catalog-unit lookup to the existing USE ledger through `USE.add_observation()`.
- The appended record is explicitly `OBSERVATION_ONLY`, carries catalog and registry SHA-256 provenance, and states `mapping_to_source=NOT_ESTABLISHED`. It does not create a claim or assert that a song-level catalog reference applies to a particular line or recording.
- Deterministic identity + specification hash make exact retries replay without a duplicate ledger event; conflicting reuse is rejected by the adapter contract.
- Added tests for observation persistence, no claim promotion and retry idempotency.
- CI must execute the pinned RUVSON checkout tests; the earlier 300-test run occurred before the peer-path environment variable was active and skipped all five corpus-specific tests. That run is not evidence for the RUVSON adapter.

### USE-052 — canonical RUVSON track intake into USE/CAS
- Extends the adapter from catalog discovery to real source intake for canonical registry tracks.
- `ingest_song_sources(runtime, cas, song_number)` accepts only a registry track whose source transcript and LRC both exist and match the registry SHA-256 pins.
- Both original byte streams enter the existing ContentAddressedStore through the existing TextSourceAdapter; USE evidence records preserve source refs, hashes and RUVSON registry provenance.
- Catalog unit references to that song are attached as one `OBSERVATION_ONLY` record with `mapping_basis=catalog song-number reference`. Granularity is explicitly track-level; no line/timestamp alignment, audio verification or semantic truth is claimed.
- Exact retry reuses both evidence records and the observation; ASR-only 69/70 cannot pass the canonical-track gate.
- Added real-peer tests against song 1, exact retry, and rejection of song 69. Pinned-peer CI run 47668699703 SUCCESS: 305 USE tests, OK; all 8 RUVSON adapter tests passed. The earlier 300-test run with 5 skipped corpus cases is superseded.

### USE-053 — RUVSON → Singulyar → USE transformation path (contract E2E)
- Added a peer integration test that ingests song 1's registry-hash-verified source transcript, passes the actual text through the pinned upstream Singulyar SINGULYAR-LINK 0.7.0 bridge API, validates its `use.translation.result/1` envelope, and sends that result through the existing USE `TransformationPipeline`.
- The test bridge injects a deterministic translator test double (`translated:<source>`); this verifies the upstream bridge contract and USE provenance path, not translation quality or a live translation model.
- The resulting derived evidence carries the RUVSON song number and catalog-observation ID, while the original source bytes/hash remain unchanged. The catalog observation remains OBSERVATION_ONLY; no claims are auto-created.
- Pinned-peer CI run 47668828653 SUCCESS: real RUVSON track 1 traversed the upstream Singulyar bridge contract and USE TransformationPipeline; 306 USE tests, OK. The bridge used a deterministic translator test double, not a live translation model. Main USE integration run 47668828650 also SUCCESS.

- Follow-up hardening: added a durable-ledger restart/replay test for RUVSON track ingestion. It verifies source evidence IDs and catalog observation survive USE reconstruction and an exact retry appends no new events. Pinned-peer run 47668927635 SUCCESS: 307 USE tests, OK; restart/replay test passed.
