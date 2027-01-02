# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.8.0 voice-atlas ASR integration  
**Date:** 2026-12-05  
**State:** merged; 64-test CI passed before merge. Union of the steward p0-integrations batch (USE-002/003/004/008) with the peer/colleague line resolved locally on `use/p0-integrations-2026-12-05` (PR #19, merged as c2fc24cdaf3b); the steward batch is VERIFIED — see the steward section below.

## Merged baseline
- 0.1.3 core package and continuity contract.
- 0.1.4 observation path, modality/temporal/assumptions support and adversarial QA.
- 0.2.0 real peer integrations: Nemoy, Polymath, runtime-protocol and ST-CKG.
- 0.2.1 Nemoy persisted replay and predecessor tamper detection.
- 0.3.0 durable local JSONL event ledger with OS locks, fsync, restart reconstruction and single-event revisions (PR #13).
- 0.3.0 colleague transport/CAS/multi-receiver pipeline (PR #14).
- 0.4.1 streaming and USE evidence integration into shared CAS (PR #17).
- 0.5.0 durable delivery outbox (PR #18).
- 0.5.1 supervised outbox worker (PR #20).
- 0.6.0 evidence-preserving text/structured/binary/chunked source adapters (PR #21).

## PR #21 — source adapters
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/21
- Merge commit: 2d50db5657bda87fd74dd4325868e5267bae6bb0.
- CI: runs 47519727005 and 47519727068 passed; 64 tests, OK.
- TextSourceAdapter stores exact UTF-8 bytes for str input; raw bytes are preserved without forced decoding. Optional language_hint is metadata, not a routing assumption.
- StructuredSourceAdapter stores canonical JSON.
- BinarySourceAdapter streams arbitrary audio/video/image/binary media into the shared CAS.
- ChunkedSourceAdapter persists independently addressable chunks and a final manifest; chunks may arrive out of order.
- Finalization requires contiguous zero-based sequence and exactly one final marker on the last chunk.
- Optional byte offsets and millisecond timing metadata are preserved.
- Duplicate identical chunks are idempotent only when content and metadata match; conflicting duplicates are rejected.
- Finalization re-verifies every chunk in CAS; reassemble() reconstructs original bytes and checks total size.
- Chunk state and manifests are reconstructed from the durable USE event ledger after restart.

Usage:
```python
from use import USE, ContentAddressedStore, TextSourceAdapter, BinarySourceAdapter

runtime = USE(ledger_path="data/use-events.jsonl")
cas = ContentAddressedStore("data/cas")
text_evidence = TextSourceAdapter().ingest(
    runtime, cas, incoming_text, language_hint=None, source_ref="capture://text/1"
)
binary_evidence = BinarySourceAdapter().ingest(
    runtime, cas, media_stream, media_type="audio/example", source_ref="capture://audio/1"
)
```

## Verified delivery/transport
- FileOutboxTransport persists CloudEvents before send; idempotent enqueue, cross-process dispatch lock, append-only attempts/retries/delivery/DLQ.
- HttpWebhookTransport propagates failures and sends Idempotency-Key.
- OutboxWorker CLI supports bounded batches, JSON-line metrics, stop-event polling, SIGINT/SIGTERM, --once and explicit --dry-run.
- Delivery is at-least-once, not exactly-once; receiver-side idempotency is required.
- Colleague pipeline includes InMemoryBus, HttpWebhookTransport, shared CAS and JSON/Markdown/CloudEvents receivers.

## Verified peer integrations
- Nemoy: actual writer, ledger reader/verifier, independent statement check, persisted replay and predecessor tamper detection.
- Polymath: actual orchestrator; AgentReport findings retained as OBSERVATION_ONLY; evidence refs only via resolver; claim promotion gated behind ingest-then-assert (evidence_gate/promote_observation).
- Runtime protocol: actual fold_with replay.
- ST-CKG: strict ten-field JSON envelope; explicit eight-field loss report for non-injective Claim→Step projection; full-fidelity mirrored bridge with IdRegistry and sidecar preservation.

## P0-integrations steward batch (union merge, agent zai-USE-steward)
Source branch: `use/p0-integrations-2026-12-05` (commits `43dd91f`, `3f4c21f`, `6950da8`, `372ff73`, `9977538`, `e7c1fb5`), inspected against real upstream heads `nemoy-svidetel@b95f6c4`, `runtime-protocol@f345ffc`, `polymath-stckg-core@b09e50f`. Merged with `main` four times as main advanced (PR #9/#10/#13 peer line, 0.3.0–0.5.1 wave #14/#17/#18/#20, worker verification + USE-016 source adapters, USE-016 verification PR #21). Merge policy per AGENTS.md: both working mechanisms kept, superset wins on overlap, attribution preserved.

- `integrations/witness_ledger.py`: canonical-compatible mirror of the Nemoy sha256-chain (pinned mechanics incl. empty-ledger verdict); fallback only — the real upstream module always takes precedence (`NEMOY_SVIDETEL_PATH`, peer-CI `USE_NEMOY_PATH`, or sibling-clone discovery).
- `integrations/nemoy_svidetel.py`: two declared contracts in one module — steward witness path (`resolve_backend` upstream→mirror→injected, `append_snapshot`, `statement_hash` byte-compatible with upstream `IndependentChecker`; upstream `canonical_hash` == `use.core.digest`, verified) and peer direct path (`append_to_nemoy`, DGF-shaped `finding_record_dgf`, kept verbatim from the PR #9/#10 line).
- `integrations/polymath_multiagent.py`: peer API (`run_polymath`, sha256 observation ids, `evidence_resolver`, `synthesis_observation_bundle`, `ingest_observations`) + steward evidence gate (`evidence_gate`, `promote_observation`): promotion only via ingest-then-assert; pre-built claims or NON-EMPTY pre-set evidence refs denied; empty refs are not a bypass. Core `assert_claim` remains the hard stop.
- `integrations/stckg.py`: peer strict ten-field envelope (verbatim) + steward full-fidelity bridge: injective `IdRegistry` (uuid↔ℕ, no hash-to-int fabrication), per-field accounting, sidecar preservation, `from_stckg_claim` refuses silent defaults; `project_to_step` polymorphic over both input shapes, blocked by default, exact loss reports; executable `step_collision` counterexample. Bridge updated to core 0.2.x Claim (12 fields): `temporal` SIDECAR_ONLY, `assumptions` TRANSFORMED with originals in sidecar and exact reconstruction.
- `tests/`: adversarial suite extended with 21 tests; revision-order test updated to the 0.2.x one-event supersession contract; two core weaknesses kept visible: (1) `conflicts()` ignores modality divergence over the same triple; (2) core accepts claims with empty `evidence_refs` (delivered with empty `prov:wasDerivedFrom`).
- Colleague additions (transport/CAS/receivers/outbox/worker/source adapters) merge cleanly and were not modified semantically.
- Automat state (dm/): the branch-side pentad tick was generated from a stale base (chain fork vs main lineage); resolution keeps the main lineage ledger (valid chain) and its recomputed state. The superseded tick remains in git history as revision trace.
- Final verification (2026-12-05, steward sandbox, sibling peer clones): `python -m unittest discover -s tests` with `USE_NEMOY_PATH`/`USE_RUNTIME_PROTOCOL_PATH`/`USE_POLYMATH_PATH` → **117 tests, OK**; CI-parity without peer env → 115 passed, 3 skipped (skipUnless-gated peer-harness tests). ruff: mechanical findings fixed across the union; 7 pre-existing findings remain, pinned by their tests' semantics (TRY004/BLE001/B017/F841); 0 new.
- Merge state: **VERIFIED**. PR #19 merged as c2fc24cdaf3b06333253ed391de47e02a97bf6d1; main CI on the merge commit green (test: success, peer-integrations: success, avtomat/pentad/witness: success); independent re-run on merged main: 128 tests OK (1 skipped).

## Production gaps (not marked complete)
- Source-specific semantic extraction: ASR, OCR, document parsing, demux/codec adapters and structured protocol decoders.
- Translation/transformation models and alignment across modalities; current source adapters preserve original source rather than interpreting it.
- Receiver-side idempotency persistence; sender header alone cannot guarantee exactly-once processing.
- Broker integration for multi-node throughput and retention.
- Dead-letter replay tooling, operator workflow, alerting and supervisor deployment manifests.
- CAS garbage collection, retention, replication, backup and metadata policy.
- Durable publication into Nemoy's canonical main ledger.
- Native Lean serialization/FFI for ST-CKG.
- Streaming/partial-chunk semantic adversarial suite and performance measurements.
- Distributed event-log replication and torn-write recovery.

## Resume instruction
Read AGENTS.md, STATUS.md, TASKS.md and INTEGRATION_STATUS.md. Continue from main at the latest merge. Preserve 0.1.4 adversarial QA, the steward p0-integrations union, the colleague's transport/CAS/receiver pipeline and the source-byte/provenance invariants.


## USE-017 — pluggable transformation pipeline (branch use/processor-pipeline-0.7.0)
- Processor Protocol and ProcessingResult define a backend-neutral processing contract.
- TransformationPipeline reads the immutable source bytes from CAS, records transformation.started, calls a processor, stores derived bytes in the same CAS, and ingests new evidence.
- Original evidence is never mutated; derived evidence records source evidence ID/hash, processor ID/version, target language/media type, alignment, warnings and quality metadata.
- transformation.completed and transformation.failed events are append-only and replayable.
- ProcessingReceipt links source and output evidence.
- No default translation/ASR/OCR model is claimed; this layer is the executable provenance boundary for connecting real processors.
- CI: runs 47520385825 and 47520385974 passed on PR #22 (merge db2c6e78); the earlier pending-state note is superseded.

## Existing processor candidates discovered in rtynbirf repositories
- singulyar / Adapter OS: speech, OCR and Demucs adapter contracts; local runners are injected, tests use mocks/frozen results. Model execution still requires an installed runner.
- singulyar / SINGULYAR-LINK 0.7.0: browser Translator + LanguageDetector API core; 39 language codes, sequential processing, device-local cache and 11 tests. Browser API availability/activation is explicit.
- voice-atlas-llm: faster-whisper local transcription script; translation script uses an external Z.AI SDK; multilingual TTS/voice-conversion pipeline uses Piper, Edge TTS and OpenVoice V2 across 20 languages. Existing scripts include project-specific paths and must be generalized before production reuse.
- These are candidate integrations, not yet connected to TransformationPipeline. Preserve their existing implementations; write thin adapters and test against the upstream peer repositories.


## PR #22 — provenance-preserving transformation pipeline
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/22
- Merge commit: db2c6e7842623305a5c7218d3a3d2c1e86db9287.
- CI runs 47520385825 and 47520385974 passed; 70 tests, OK.
- Processor Protocol and ProcessingResult define a backend-neutral processor contract.
- TransformationPipeline reads verified source bytes from CAS, records transformation.started, calls an injected processor, stores derived bytes in CAS and ingests new evidence.
- Original evidence is immutable; derived evidence records source evidence ID/hash, processor ID/version, target language/media type, alignment, warnings and quality metadata.
- transformation.completed and transformation.failed events are append-only and replayable.
- ProcessingReceipt links source and output evidence.
- No default translation/ASR/OCR model is implied by the interface.

## Existing processor candidates discovered
- singulyar / Adapter OS: speech, OCR and Demucs adapter contracts; local runners are injected and tests use mocks/frozen results. Model execution still requires an installed runner.
- singulyar / SINGULYAR-LINK 0.7.0: browser Translator + LanguageDetector API core; 39 language codes, sequential processing, device-local cache and 11 tests. Browser API availability/activation is explicit.
- voice-atlas-llm: faster-whisper local transcription script; translation script uses an external Z.AI SDK; multilingual TTS/voice-conversion pipeline uses Piper, Edge TTS and OpenVoice V2 across 20 languages. Existing scripts include project-specific paths and must be generalized before production reuse.
- These are candidate integrations, not yet connected to TransformationPipeline. Next task is thin adapters and peer tests against upstream repositories.


## USE-018 — voice-atlas Faster-Whisper ASR adapter (branch use/whisper-processor-0.8.0)
Upstream peer:
- Repository: https://github.com/rtynbirf/voice-atlas-llm
- Upstream PR #27 merged at ce6959de8b9c0e92d0d0489f303699959bf57ae3.
- New reusable upstream entrypoint: scripts/use_whisper_processor.py; stable JSON schema use.transcript/1, detected language/probability, segment timestamps/text and word-level timestamps.
- Existing project-specific scripts/sing_transcribe.py was not modified.

USE adapter:
- FasterWhisperProcessor wraps the upstream CLI; model path, device, compute type, language, beam size, VAD, word timestamps and timeout are configurable.
- Requires audio/* source media; target_language is deliberately rejected because ASR detects source language rather than translating.
- The adapter returns a transcript artifact with timestamped alignment and language probability; TransformationPipeline records derived evidence and processor provenance.
- CI checks out voice-atlas-llm at the pinned upstream commit, runs its model-free contract tests, then tests the USE adapter against a fake CLI.
- Model weights are not bundled; offline production must use a local Faster-Whisper model path and installed dependencies.
- CI: runs 47520836679 and 47520836669 passed on USE PR #23 (merge da536e2); the earlier pending-state note is superseded.

## USE-019 — Singulyar browser translation core
- State: MERGED in PR #27 (5948def) and VERIFIED in TASKS.md; supersedes the earlier "OPEN" snapshot kept in git history. Candidate upstream: singulyar/SINGULYAR-LINK-0.7.0/public/translate.js — browser Translator/LanguageDetector APIs, 39 language codes, explicit user-activation statuses; the browser-only path must stay explicit about availability (see the USE-019/020 union section below).


## PR #23 — voice-atlas Faster-Whisper ASR integration
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/23
- Merge commit: da536e2ebccc6a38818bca2e576ca8dde9157ed6.
- Upstream voice-atlas PR #27 merged at ce6959de8b9c0e92d0d0489f303699959bf57ae3.
- Upstream peer is pinned in CI; the workflow runs its model-free transcript-contract tests before USE tests.
- FasterWhisperProcessor wraps scripts/use_whisper_processor.py and returns use.transcript/1 with detected language/probability, segment timestamps/text and word timestamps.
- TransformationPipeline passes source media type and source evidence metadata; derived transcript is stored in CAS and linked to immutable source evidence.
- ASR accepts audio/* and rejects target_language; it detects source language and does not translate.
- Model weights are not bundled; offline deployments must use a local Faster-Whisper model directory and installed dependencies.
- CI runs 47520836679 and 47520836669 passed; 75 tests in peer integration run, 75 in USE integration run (one peer-only check skipped where peer path is intentionally absent).

## USE-020 — browser-to-runtime ingress (in progress)
- Agent/branch: GPT-6 session, `use/browser-ingress-0.10.0`, 2026-12-05.
- Scope: inbound browser-result relay boundary, separate from the Singulyar browser-only translation engine and its result processor (USE-019).
- Implemented `use/ingress.py`: request-scoped bearer capabilities for browser clients plus HMAC-SHA256 for trusted relays; timestamp freshness; request-size/schema/correlation validation; SQLite WAL + FULL synchronous idempotency receipts; framework-neutral WSGI callable.
- `issue_capability` is an in-process host API (not a public route): call only after authenticating the user/session. It stores only SHA-256 token hashes, binds each opaque token to request_id + source_evidence_id, enforces expiry, and consumes only after downstream success.
- Exact retry of a consumed capability + identical payload replays the durable receipt; changed payload, mismatched binding, expired/unknown capability are rejected. Callback failure rolls back capability consumption for retry.
- HMAC signing uses timestamp + actual newline + raw body; the shared key remains server-side and is never embedded in browser code.
- Added 22 tests covering the original 14 ingress cases plus capability acceptance, binding, expiry, replay, changed-payload rejection, callback retry, hash-only persistence and consumption of a second capability on receipt replay.
- PR/CI: PR #27 merged at 5948def; main CI runs 47527669542 and 47527669642 SUCCESS; supersedes the earlier "pending" note.


**Security boundary:** the host must authenticate the user/session before issuing a capability. TLS, rate limiting, server deployment and monitoring remain deployment responsibilities.

## USE-019/020 union — browser result path
- Singulyar browser result adapter and schema imported from PR #25 branch; bridge remains the existing upstream SINGULYAR-LINK core.
- USE-020 now supports short-lived one-use browser bearer capabilities and trusted-relay HMAC. Browser capability issuance is an in-process API that must be called only after host-session authentication.
- Added make_singulyar_acceptor: ingress result → SingulyarTranslationResultProcessor → TransformationPipeline → immutable source + derived CAS evidence.
- Callback recovery correlates request ID + canonical envelope hash against transformation.started/completed events, avoiding duplicate derived evidence if ingress receipt commit is interrupted after pipeline completion.
- Added browser→runtime→three-receiver E2E test (JSON, Markdown, CloudEvents) and retry/recovery assertions.
- Upstream Singulyar browser sender is proposed in PR #117; it uses HTTPS, bearer capability, Idempotency-Key, credentials omitted and no shared HMAC key in browser code.
- GitHub Actions run 47527178129 (USE peer integration) was queued at the last observation; results are not yet VERIFIED.

- Upstream Singulyar PR #117 merged as 8ab37d2eeb762eb118961c9cfe41406569fdce12. Browser sender helper is now in the upstream peer; USE peer CI pins this merge and runs its five transport tests alongside the bridge tests.

- Consolidation PR #27: https://github.com/rtynbirf/polymath-multiagent/pull/27. It is the clean, single-commit union of the PR #25 adapter and PR #26 ingress changes against current main; PR #25 remains divergent, PR #26 remains a separate overlapping proposal.
- Upstream Singulyar PR #117 is merged at 8ab37d2eeb762eb118961c9cfe41406569fdce12; the peer workflow now pins that commit and runs the browser sender tests.
- CI evidence: both USE integration and peer-integration workflows passed on the first consolidated implementation commit 62ca7aa. After additional capability replay hardening (22nd ingress test) and the upstream sender pin, the next workflow runs are pending/queued; the latest Pentad-generated branch commit has action_required. Do not mark the latest head VERIFIED until its checks are approved and pass.
- Auto-merge for PR #27 was not enabled because GitHub reports the pull request as unstable while the latest checks are action_required.


## Post-merge checkpoint — 2026-12-05
- PR #27 merged into main: 5948def6185fd1cb7ae49e71b0efbca8141384ca. PR #25 and #26 were closed as superseded; their changes are included in the union.
- Upstream Singulyar PR #117 merged: 8ab37d2eeb762eb118961c9cfe41406569fdce12. Peer CI pins this commit and executes the browser sender tests.
- The 22-case ingress suite, browser→runtime→three-receiver E2E, Singulyar adapter contract and peer workflow passed on PR head 91757cb73ec486c84e2985e65cc5b5c0cd1eaf9a. The same code tree is present in the merge commit; the only later head delta before merge was Pentad's append-only dm ledger/state tick.
- Main-branch post-merge workflows are running; final main CI result is not yet recorded here.
- Production gap remains explicit: the host application still needs an authenticated session endpoint that calls the in-process issue_capability API and returns the short-lived capability to the browser. TLS deployment, CORS allowlist, rate limits, revocation/cleanup policy and runtime operations must be configured. Do not label production deployment complete until these are implemented and tested.


- Post-merge CI confirmation: the main-branch USE integration workflow run 47527669542 and USE peer-integration workflow run 47527669642 both completed with conclusion SUCCESS on merge commit 5948def6185fd1cb7ae49e71b0efbca8141384ca. This supersedes the earlier snapshot above saying main CI was still running.

## Host-session capability endpoint (2026-12-05)
- `host/session_endpoint.py`: HostCapabilityApp WSGI surface
- Flow: authenticate session → in-process `issue_capability` → short-lived Bearer to browser
- CORS allowlist (credentialed; never `*`), HTTPS enforcement flag, per-IP + per-session rate limits
- Revoke by token hash / user, TTL cleanup, `/v1/metrics` counters
- 9 unit tests green (`tests/test_host_capability.py`)
- TLS termination remains deployment responsibility; module refuses capability routes when `require_https=True` and scheme is http
- Union (USE-023, agent zai-USE-host-endpoint): revoke/cleanup additionally delegate to the durable ingress revocation store (`revoke_capability_by_hash`/`purge_expired_capabilities`) — before the union a "revoked" token stayed valid inside `ingress_capabilities`; `/v1/session` dev bootstrap and the HTTP surface are unchanged. Production contract lives in `use/host.py` (below).


## USE-023 — host capability endpoint + deployment hardening (branch use/host-capability-endpoint-0.12.0)
Agent/branch: zai-USE-host-endpoint, `use/host-capability-endpoint-0.12.0`, 2026-12-05 (renumbered from a colliding USE-021 claim after main redefined USE-021/022 for semantic work). Scope: the remaining production gap from the post-merge checkpoint — durable revocation/cleanup plus a deployment-hardened issuance endpoint, all tested; complementary to USE-021/022 (no schema overlap).

- New `use/host.py`: `HostCapabilityEndpoint` (framework-neutral `handle()` + WSGI callable) implements `POST /v1/capabilities`: route check → TLS policy (HTTPS required outside loopback; `trusted_proxy_headers=True` honors `X-Forwarded-Proto`) → CORS allowlist → session authentication → per-session rate limit → body validation → optional `verify_source` → in-process `ingress.issue_capability(..., issued_by_session=...)`. Response returns the opaque token once with `Cache-Control: no-store`; TTL bounds inherited from the ingress.
- `SignedSessionAuthenticator`: reference HMAC-SHA256 signed session cookie (`use_session=<base64url(payload)>.<hex sig>`, payload `{sid,uid,exp}`), `HttpOnly; SameSite=Strict` (+`Secure` default), constant-time compare, explicit `SESSION_MISSING`/`SESSION_INVALID`/`SESSION_EXPIRED`. Any real auth stack can replace it — the endpoint only needs `.authenticate(headers)`; unlike the `/v1/session` dev bootstrap it binds no identity by itself.
- `RateLimiter`: thread-safe fixed-window limiter with injectable clock; per host session on issuance, per client IP on `/v1/translation-results` inside `HostApplication` (429 + `Retry-After`, keys isolated, window reset).
- `make_host_app`/`HostApplication`: one WSGI deployment unit routing `/v1/capabilities` → endpoint, everything else → ingress; `monitoring()` returns a JSON-safe snapshot (ingress/host/app counters + capability lifecycle summary total/active/consumed/revoked).
- `use/ingress.py` hardening: CORS allowlist on the ingress route (403 `ORIGIN_NOT_ALLOWED` for unknown origins, exact-origin `Access-Control-Allow-Origin` + `Vary: Origin` for allowlisted, 204 preflight, wildcard `*` rejected at construction); durable capability revocation — `revoke_capability`/`revoke_capability_by_hash`/`revoke_request`/`revoke_session` (401 `CAPABILITY_REVOKED`; consumed capabilities keep replaying only their exact-payload receipt); `purge_expired_capabilities()` (auto-run on issuance, receipts never deleted); idempotent schema migration adding `revoked_at` + `issued_by_session` columns and an `expires_at` index without touching existing rows; configurable `route`; `IngressMetrics` counters + optional `on_event` JSON-line hook (tokens/payloads/secrets never appear in events; hook failure → `monitoring_hook_failed` counter, transport unaffected).
- Union glue: `host/session_endpoint.py` revoke/cleanup now call the ingress durable store when present; both HTTP contracts (`/v1/capability/issue` dev surface and `/v1/capabilities` hardened surface) coexist, attribution preserved (grok prototype = PR #31/787b1d4; durable revocation + hardened contract = this branch).
- Upstream edge: Singulyar `use-result-transport.js` gains `fetchUSECapability` + `sendUSETranslationResult` (session-cookie fetch of the capability from this endpoint before `postUSETranslationResult`). Upstream PR singulyar#118 squash-merged at `53024d7bb1c2053705bfeb41f9f6d2f85cb9d487`; the USE peer workflow pin is bumped to that commit and now runs 13 upstream transport tests including the capability-fetch contract.


## Authoritative reconciliation checkpoint — 2026-12-05

**Current main:** `c8868780e9d1bf768275c2f88d4cfc7e498d2f85` (the commit is a Pentad ledger/state append; USE source is unchanged from parent `787b1d406e0bb798cf496a5613895ee23d51bf1c`).

### Verified implementation
- USE-019/020 browser translation → ingress → TransformationPipeline → immutable source/derived CAS evidence → JSON/Markdown/CloudEvents receivers is merged in PR #27 at `5948def6185fd1cb7ae49e71b0efbca8141384ca`.
- PR #27's integration and peer-integration checks passed; the later main code checkpoint `787b1d4` also passed USE integration run `47530215537` and USE peer integration run `47530215454`.
- Singulyar browser sender is merged upstream in PR #117 at `8ab37d2eeb762eb118961c9cfe41406569fdce12`.
- Host capability/session prototype exists in `prototype/host/session_endpoint.py`; focused suite `prototype/tests/test_host_capability.py` contains 9 tests and is executed by the main USE integration workflow.

### Important boundary — not production identity integration
`HostCapabilityApp` is an executable host-side prototype. Its `/v1/session` route is a development/test bootstrap that accepts a supplied `user_id`; it does not authenticate a real user. Production integration must replace that bootstrap with the host application's existing authenticated session/identity provider. TLS termination, deployed CORS allowlist, distributed rate limiting, operational monitoring and production revocation/retention remain deferred by the project decision; they are not blockers for semantic-core work. (USE-023 closes the durable revocation/cleanup and endpoint-hardening part of this boundary; the identity-provider binding itself stays a deployment decision.)

### Documentation reconciliation
Older paragraphs below record earlier snapshots (`candidate`, `OPEN`, `CI pending`). They are retained as history; this checkpoint supersedes them. Active task state is in `TASKS.md`.

### Resume point
Start with USE-021: inspect current Claim/graph/ST-CKG/translation/provenance contracts; map temporal, speaker/participant, entity-reference, context, alternative-interpretation and uncertainty fields already present; add only missing loss-aware links. Then USE-022 builds independent semantic-preservation tests. Do not introduce a monolithic canonical ontology or flatten source evidence into text. (USE-023 host/deployment hardening runs in parallel — complementary scope.)

## USE-023 merge evidence — 2026-12-05
- Union PR #32 merged to main at `ebadf40c60f88168eff3843418a576cc29c65b78` (with USE-021 diagnostics PR #34 integrated first, no overlap).
- Post-merge main CI: `USE integration tests` run `47533090460` SUCCESS; `USE peer integration tests` run `47533090475` SUCCESS — 232 tests OK, peer line executes Singulyar `53024d7` transport suite (34/34 incl. capability-fetch contract).
- Upstream: singulyar PR #118 squash-merged at `53024d7bb1c2053705bfeb41f9f6d2f85cb9d487`; USE peer workflow pin bumped 8ab37d2→53024d7.
- Durable state after USE-023: capability revocation is real (SQLite `revoked_at`, hash/token/request/session modes), expired rows auto-purge, CORS allowlist + TLS policy + per-session/per-IP rate limits + monitoring counters/JSON-line events are configured and tested in-repo.
- Still a deployment decision (unchanged): production identity provider behind the session authenticators, TLS termination infrastructure, distributed rate-limit store.


## USE-021/024 handoff — 2026-12-05 (agent: Claude, branch `use/021-divergence-projection`)
- `use/core.py`: `semantic_state()` now carries `interpretation_divergences` (kept separate from `conflicts`; both claims stay active); text delivery reports them. New opt-in `USE(strict_evidence=True)` rejects NEW claims without `evidence_refs` (USE-024); default and replay unchanged.
- `use/receivers.py`: JSON adds `divergence_count`; Markdown adds a section "Interpretation divergences (not contradictions)"; CloudEvents carries them inside the state.
- Tests: `tests/test_divergence_projection.py` (5), `tests/test_strict_evidence.py` (4). Local: `python -m unittest discover -s tests` → 241 OK, 9 skipped (peer-gated). Base HEAD 5be7de3 had 232 OK.
- State: DONE locally; VERIFIED only after PR CI is green. USE-021 stays IN_PROGRESS until the independent audit (USE-022).
- Forecast and next ladder: `FORECAST_2026-12-05.md`. Known gaps: conflicts()/divergences are O(n²) with strict-equality scopes; receiver-side idempotency absent; STATUS.md duplicate historical sections left intact (history, not erased).
- Next executable action: USE-022 mutation-based semantic-preservation auditor.


## USE-021/024 verification and USE-022 implementation checkpoint — 2026-12-05

### Merged and verified
- PR #34 (80f27aa): temporal scope participates in contradiction scoping; same-content epistemic differences are emitted as INTERPRETATION_DIVERGENCE, not CONFLICT_UNRESOLVED.
- PR #36 (9a3da2b): divergence diagnostics now reach semantic_state, deliver(text), JSON, Markdown and CloudEvents. USE(strict_evidence=True) rejects new claims without evidence references; default mode and legacy replay remain unchanged.
- PR #36 CI: USE integration run 47534886144 SUCCESS; USE peer integration run 47534886100 SUCCESS.
- USE-021 and USE-024 are VERIFIED in TASKS.md.

### USE-022 — independent preservation audit (PR #37, open)
Branch: use/022-independent-preservation-audit.

Implemented in the PR branch:
- JSON-LD is now a standard receiver in deliver_all; its claim node carries all 12 Claim fields explicitly, including claim ID, polarity, modality, confidence, evidence refs, context refs, language, temporal scope and assumptions.
- Markdown now displays the same claim metadata for human inspection; structured machine fidelity remains available through JSON, JSON-LD and CloudEvents.
- New tests/test_semantic_preservation_audit.py drives a real browser-result ingress and Singulyar result adapter into TransformationPipeline and CAS. A test-owned oracle (not production conflict/divergence functions) compares each Claim field and emits PASS/FAIL, exact paths and SHA-256 hashes.
- The audit checks immutable source bytes, derived bytes, source→derived reference, source/target language, alignment, warnings and quality metadata. Mutation cases demonstrate detection of altered negation, quantity, time, participant role, language, evidence reference, dropped alignment and reordered alignment.
- The fixture keeps contradiction, interpretation divergence and alternative framing distinct. Claims are explicitly asserted after derived evidence is created; translation does not silently promote observations.

### CI evidence
- PR #37 head b81b493bcb68d7c08382dbac5f598562012564d5.
- USE integration run 47537911389: SUCCESS; 247 tests, 2 skipped.
- USE peer integration run 47537911407: SUCCESS; upstream Singulyar and voice-atlas contract checks passed.

### Remaining boundary — do not overclaim
This audit currently proves that the tested pipeline and projections preserve the fixture's bytes, metadata and explicit claims, and that the independent comparator catches the listed corruptions. It does NOT prove that the browser translator preserved the real-world meaning of arbitrary source content: the fixture labels semantic quality as not independently assessed. It also does not yet cover the full range of source modalities, extraction models, relation/participant inference, or production translation-quality evaluation. USE-022 remains IN_PROGRESS until those semantic-quality and coverage gates are addressed.


## USE-022 golden semantic-frame fixture correction — PR #38
- Corrected the bilingual fixture so the English source and Spanish target both express the same negated proposition: “Alice did not send three items to Bob.” → “Alicia no envió tres artículos a Bob.”
- Recomputed the seven character-alignment segments against the exact source and target byte strings.
- Added separate human-curated source and target semantic frames for event, relation, participants/roles, quantity+unit and polarity.
- Added per-invariant checks and corruption cases for role swap, negation loss and quantity drift.
- PR-head CI: USE integration run 47538299151 SUCCESS (248 tests, 2 skipped); USE peer integration run 47538299165 SUCCESS.
- The golden annotations are a deterministic audit fixture, not a claim that the browser translator or arbitrary language pairs have been certified.

## Status reconciliation r2 — 2026-12-05 (agent zai-USE-pid0)
- Register wins over prose: active task state is the USE-XXX rows in TASKS.md; sections above are snapshots, superseded text stays in git history.
- Duplicate section "USE-019 — Singulyar browser translation core" removed (verbatim near-copy); the remaining section states the merged/verified state.
- Stale markers corrected with recorded run IDs: USE-017 "CI pending" → PR #22 runs 47520385825/47520385974; USE-018 "CI pending" → PR #23 runs 47520836679/47520836669; USE-019 "OPEN" body → merged PR #27 (5948def); USE-020 "PR/CI pending" → main runs 47527669542/47527669642.
- USE-022 commits 26bbfa2 and ac531f0 are present on main (independent preservation audit + bilingual fixture); the register row stays IN_PROGRESS pending the semantic-quality/coverage gates recorded in its boundary.
- Drift enforcement: prototype/tests/test_docs_drift.py (USE-030) fails CI on duplicate section titles, OPEN-bodied sections of DONE/VERIFIED tasks, and "CI pending" phrases in their sections.
- Red-run evidence before this reconciliation: duplicate title "USE-019 — Singulyar browser translation core"; stale markers in USE-017, USE-018 and USE-019 (×2).


## USE-037 — XLIFF 2.x text exchange bridge (OPEN, PR #43)
- Integrated an existing external text interchange standard as a thin adapter rather than creating a parallel format: `prototype/use/xliff.py`.
- The importer reads XLIFF 2.0/2.1 segment text and retains unit/segment IDs, language tags, target state and serialized inline XML.
- Added focused tests and adapter documentation. This is not a translator and does not establish semantic equivalence.
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/43
- Branch: `feat/xliff21-text-bridge`; latest PR head at handoff: `95fcbda179a546b39cd3219b06c8badecca130a1`.
- Tests have not yet been executed in this environment. PR CI/review pending. Next: verify CI, add real CAT-tool fixtures, then wire parsed segments into existing USE ingress/evidence flow.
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

## USE-000 execution hierarchy and priorities — 2026-12-05 (authoritative)

### Correct hierarchy
- **Semantic core:** meaning = Discipline of Thinking = culture = human.
- **Existing foundation:** executable `disciplina-myshleniya` mechanism (PID0=БЫТИЕ, PID1=СОЗНАНИЕ, БЫТИЕ→СОЗНАНИЕ; PID1=ЧЕЛОВЕК=ОПЫТ=ХОЗЯИН).
- **USE:** execution, integration, transformation and exchange mechanism; USE is not itself the semantic core.
- **Carriers:** written text in any supported language/writing system; no language is privileged.
- **Supporting components:** TMX/TBX/XLIFF/ICU/Unicode, translation engines, terminology/memory and COMET/MetricX/other evaluators.

### P0 — build the actual device
1. Connect the existing Discipline of Thinking engine to USE without duplicating models (USE-050).
2. Connect verified RUVSON semantic material after measuring actual line/song annotation coverage and provenance (USE-051).
3. Compose and test one end-to-end execution path across the foundation, text processors, independent evaluation and written receiver (USE-052).
4. Preserve human choice, culture, evidence, context, relations, contradictions, alternatives and unknowns.

### P1 — parallel complementary integrations
TMX, TBX, XLIFF, ICU/Unicode/CLDR/BCP 47, multiple translation engines and COMET/MetricX/other evaluators proceed in parallel. They serve USE-000; none is a separate final objective.

### P2 — coverage and reliability
Broaden languages/writing systems and semantic references; evaluate document context, terminology consistency, omissions, additions and meaning drift; exercise multiple receivers and reproducible benchmarks.

Task register: `TASKS.md`. Canonical mission: `SEMANTIC_CORE_MISSION.md`. Existing foundation: https://github.com/rtynbirf/disciplina-myshleniya. Existing semantic corpus: https://github.com/rtynbirf/ruvson/tree/main/glavy/ruvson-lyrics.

## Semantic-core execution plan — merged and CI-verified
- PR #52 merged into main: `7d0765a25f9cc1481ffee2475cbbc7205586ae35`.
- Canonical hierarchy now recorded: semantic core = meaning/Discipline of Thinking/culture/human; existing Discipline of Thinking is the foundation; USE is the execution/integration mechanism; written text in any supported language is the carrier; TMX/TBX/XLIFF/ICU/Unicode/translation engines/evaluators are complementary components.
- P0 implementation queue: USE-050 connect Discipline of Thinking to USE; USE-051 inventory and connect verified RUVSON semantic records; USE-052 compose and test the end-to-end mechanism.
- Post-merge main CI: USE integration `47554865059` SUCCESS; USE peer integration `47554865010` SUCCESS; Pentad `47554865002` SUCCESS; DOM Automaton `47554865025` SUCCESS; Witness `47554865415` SUCCESS.
- The merge establishes the mission and task plan; it does not mark USE-050/051/052 as implemented.


## Unified device architecture recorded — 2026-12-05
- Canonical architecture: `SEMANTIC_CORE_ARCHITECTURE.md` (v0.1). It maps actual D/U/R/N/P/A/H nodes, verified existing interfaces, component data ownership, run_id flow, DTO contracts, dual-ledger/outbox recovery, semantic states, P0/P1/P2 priorities and known missing seams.
- Architectural decision: one logical device, thin USE composition root, existing specialized stores remain with their current owners. No central ontology/store or reimplementation of Discipline of Thinking.
- Crucial current gaps remain OPEN: no DisciplineGateway in USE; no RUVSONCorpusAdapter; no SemanticCoreCoordinator; no durable cross-system mapping journal; D external idempotency support is incomplete.
- Implementation order is now concrete: USE-050 D↔U, USE-051 R↔U, USE-052 composition root/end-to-end. Architecture documentation is not counted as implementation completion.
## USE-031 server-side translation processor — 2026-12-06 (agent zai-USE-pid0, branch `use/031-server-translation-2026-12-06`)

### What changed and why
Scalar from `FORECAST_2026-12-05-r2.md`: the browser Translator API is not Baseline and Mozilla declined the Web Translation API, so the USE-019 browser path is progressive enhancement, not the production foundation. USE-031 adds the production translation path outside the browser, behind the same backend-neutral Processor contract introduced in USE-017 (additive only; no existing module was modified except the package export list).

### Exact files and symbols
- `prototype/use/translation_server.py` (new): `BackendTranslation` (frozen dataclass: text, detected_source_language, alignment, quality, warnings), `TranslationBackend` (protocol: `backend_id` + `translate(text, *, source_language, target_language)`), `ServerTranslationProcessor` (processor_id `use.server-translation`, version `use.server-translation/1`).
- `prototype/use/__init__.py`: exports `BackendTranslation`, `ServerTranslationProcessor`, `TranslationBackend`.
- `prototype/tests/test_server_translation.py` (new): 12 tests.

### Contract and honesty rules enforced
- No MT engine or model weights bundled: the backend is injected and its `backend_id` is recorded in every derived-evidence context (thin-adapter rule).
- Derived evidence flows through the real `TransformationPipeline` → CAS → `ingest_blob` path with full provenance (`derived_from`, `processor_id`, ledger `transformation.started/completed/failed`).
- Loss is declared: when the backend provides no alignment, warnings carry an explicit loss report and `quality.alignment` is `absent`; with alignment it is `recorded`.
- Quality honesty: backend metrics pass through verbatim; `semantic_quality` is `not_independently_assessed` unless the backend reported real metrics (`backend_reported`). The adapter never fabricates or rescales scores.
- Source payload is data, never instructions: the adapter hands text verbatim to the backend and never parses or acts on content (documented boundary towards the USE-033 anti-injection contract; the instruction-like-input test proves pass-through behaviour).
- Same-language and byte-identical outputs are declared (`translation_status` `same`/`translated` plus warnings), never silently normalized.
- Failures are recorded, not silent: backend exceptions and invalid backend results leave no derived evidence and produce `transformation.failed` linked by `transformation_id`.

### Verification (this session, local sandbox)
- Baseline before the change: `python -m unittest discover -s tests` → 251 tests OK, 9 skipped (peer-gated).
- After the change: **263 tests OK, 9 skipped** (12 new tests in `tests/test_server_translation.py`).
- Deterministic golden control pair EN→ES ("Alice did not send three items to Bob." → "Alicia no envió tres artículos a Bob.") passes through the real pipeline; negation, quantity and participants survive in the target bytes. This is a deterministic fixture, NOT a translation-quality certificate for arbitrary pairs or engines.
- ruff: `python -m ruff check` on the three touched files → All checks passed; 0 new findings introduced (pre-existing findings in other modules are left pinned, not expanded).
- CI is not verified in this session (sandbox has no credential/run access); the register row stays IN_PROGRESS until PR CI is green — per M-11, no green is claimed without evidence.

### Known gaps, risks, next executable action
- Real QE measurement on own control pairs (COMET-QE or equivalent) remains open; the golden pair is deterministic, not a quality gate.
- The processor accepts any injected backend; wiring an actual engine (LLM translation via a generalized voice-atlas script, or local MADLAD-400/NLLB) is the follow-up integration decision, with the backend chosen by measured QE on own pairs.
- HTTP-side backend adapter (outbox/transport-backed) is complementary and unclaimed; does not block this contract.
## USE-032 PROV-O JSON-LD @context — 2026-12-06 (agent zai-USE-pid0, branch `use/032-prov-o-context-2026-12-06`)

Forecast r2 step USE-032: the JSON-LD projections (graph projection + JsonLdReceiver) emitted a minimal three-prefix @context, so `prov:*` and `use:*` terms relied on consumer-side knowledge. This step ships a versioned, enriched @context with explicit term IRIs — additive only: the previous minimal context is a strict subset, and node shapes are unchanged.

- `prototype/use/prov_context.py` (new): `CONTEXT_VERSION = "use.jsonld-context/1"`, `MINIMAL_CONTEXT` (byte-identical historical reference), `PROV_O_CONTEXT` (3 prefix bindings + explicit `{"@id": ...}` definitions for `prov:Entity`, `prov:wasDerivedFrom`, `prov:generatedAtTime` and all 20 `use:` terms used by the projections).
- `prototype/use/graph.py`: the inline CONTEXT dict replaced by an import of PROV_O_CONTEXT; module-level name `CONTEXT` preserved, so `use/receivers.py` (imports `CONTEXT` from graph) inherits the enriched context without any edit. No other line touched.
- `prototype/use/__init__.py`: exports `CONTEXT_VERSION`, `MINIMAL_CONTEXT`, `PROV_O_CONTEXT`; the import/__all__ block was canonicalized with ruff (the file carried one pre-existing I001 finding at the base commit; the file was already being edited for the export, so the mechanical fix stayed inside the touched file).
- `prototype/tests/test_prov_context.py` (new): 8 invariant tests.

### Honesty gates
- Types are verified against core.py, not assumed: `Claim.polarity: bool` (core.py:29) → `xsd:boolean`; `Claim.confidence: float|None` (core.py:31) → `xsd:double`; `Evidence.observed_at: str` is populated by `Evidence.make()` with `time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())` (core.py:60) — an ISO 8601 UTC string, so `prov:generatedAtTime` → `xsd:dateTime` is correct and is pinned by a test that fails loudly if the runtime type ever changes.
- Every `@id` is either a canonical PROV-O IRI (`http://www.w3.org/ns/prov#...`) or a prefix expansion of the three declared prefixes; no new namespaces invented.
- JSON-LD expansion-library support (full RDF expansion/validation with a real JSON-LD processor) is NOT bundled: the context is plain data validated structurally. Adding a JSON-LD processor dependency remains a separate decision.

- Baseline at branch point `be8a2b4`: 251 tests OK, 9 skipped. After the step: **259 tests OK, 9 skipped** (`python -m unittest discover -s tests`).
## USE-033 anti-injection processor contract — 2026-12-06 (agent zai-USE-pid0, branch `use/033-anti-injection-2026-12-06`)

Forecast r2 step USE-033, scalar: prompt injection is OWASP LLM Top-10 risk #1. USE-031 documented the data-not-instructions boundary for the translation processor; this step generalizes it into a reusable, testable contract that any Processor can run behind — source content travels only as payload bytes and evidence refs, and processor-visible metadata is restricted to a declared control surface.

- `prototype/use/injection_guard.py` (new): `DEFAULT_CONTROL_SURFACE` (pipeline-supplied source identity keys), `make_control_surface(*extra)`, `isolated_context(context, surface) -> (restricted, stripped_sorted)` (pure allowlist filter, no input mutation), `DataNotInstructionsProcessor` (wraps any Processor: passes payload and target_language/target_media_type through exactly as received, restricts the processor-visible context to the surface, validates the inner result, records `content_isolation`, `content_isolation_surface`, `stripped_context_keys` in quality; inner exceptions propagate unchanged; processor_id/version delegate to the inner engine so provenance records the real engine).
- `prototype/use/__init__.py`: exports the four symbols; the import/__all__ block was canonicalized with ruff (the file carried one pre-existing I001 finding at the base commit; the fix stayed inside the already-touched file).
- `prototype/tests/test_injection_guard.py` (new): 11 tests, including an end-to-end run through the real TransformationPipeline/CAS path.

- Stripping applies ONLY to the context the inner processor sees. Pipeline-level provenance is recorded after the processor returns and stays complete — the end-to-end test proves the derived-evidence context still carries the full request context, while the engine itself never saw the rogue keys.
- The wrapper is opt-in composition, not a global interceptor: each integration decides which processors run behind the surface. Ingress-side HTTP hardening is a separate, already-landed concern (USE-023); making isolation default for all processors is an explicit follow-up decision, not silently assumed here.
- No behavior of existing processors was modified; the contract is additive.

- Baseline at branch point `be8a2b4`: 251 tests OK, 9 skipped. After the step: **262 tests OK, 9 skipped** (`python -m unittest discover -s tests`).
- ruff on touched files: all checks passed (0 findings; the pre-existing I001 in `use/__init__.py` was fixed within the same touched file).
- Drift test: 3 OK. CI is not verified in this session (sandbox has no credential/run access); the register row stays IN_PROGRESS until PR CI is green.

### Known gaps, next executable action
- The `use:` vocabulary IRIs (`https://w3id.org/use/vocab#...`) are declarations, not a published ontology document; hosting a real vocabulary document is a separate, unclaimed step.
- Optional follow-up: emit `use:contextVersion` into projection bodies (kept out of this step to avoid receiver shape changes).
- Static/dynamic detection of instruction-like content INSIDE payloads is out of scope here (the contract isolates content mechanically; it does not classify text). A detector would be a separate adversarial task.
- Wiring `DataNotInstructionsProcessor` around the Singulyar result adapter and the server translation processor in production call sites is an integration decision to record in the register when made.

## USE-026 handoff — 2026-12-06 (agent zai-USE-pid0, branch `use/026-qwen3-asr-processor-2026-12-06`)
- `prototype/use/qwen_asr.py`: second ASR processor behind the shared transcript contract. `AsrTranscription` (frozen) + `validate_transcription`: word-level timing follows the recorded/absent rule (non-empty tuple of `WordTiming` entries or None; an empty sequence is rejected so "not measured" never masquerades as data), the `backend_reported` engine label is preserved verbatim in provenance. `AsrBackend` is a runtime-checkable Protocol; `Qwen3AsrProcessor` (`processor_id use.qwen3-asr`, `version use.transcript/1`) measures latency around the injected backend call and republishes `use.transcript/1` — the same media type the Faster-Whisper adapter already serves, so receivers stay backend-neutral.
- `wer()` is DP Levenshtein over whitespace word tokens; `wer_own_data()` repeats the caller-provided `dataset_ref` and provenance wording so a WER number travels only with the exact own data it was measured on (USE-010; leaderboard scores are never quoted).
- Exports: `use/__init__.py` adds `AsrBackend`, `AsrTranscription`, `Qwen3AsrProcessor`, `wer` (house `__all__` order); M-01 immediate import check run after the edit.
- Tests: `prototype/tests/test_qwen_asr.py` (13): backend-neutrality gate over two scripted backends (transcripts identical except per-call `latency_ms` and each backend's own `backend_reported`), timing recorded/absent, empty-timing rejection, latency reporting, target_language/media_type rejection, frozen value object + validation errors, `transformation.failed` recording through TransformationPipeline, good-path pipeline publication, hand-computed WER 1/3 + own-data provenance.
- Local verification: `python -m unittest discover -s tests` → 264 OK, 9 skipped (peer-gated); baseline before the change 251 OK. Root house suite 76 OK. ruff on touched files: 0 new findings; 1 pre-existing I001 in `use/__init__.py` confirmed on pre-edit HEAD and left untouched.
- State: DONE locally; VERIFIED only after PR CI is green. Branch is not pushed in this session.
- Boundary (do not overclaim): this proves contract neutrality and honest provenance, not Qwen3-ASR transcription quality; no model weights are bundled, downloaded or invoked; word-level timing is only as accurate as the backend reports it. Streaming ASR with partial evidence and ForcedAligner word-level integration remain USE-034 scope.
- Next executable action: PR review/merge, then USE-031 (server-side translation processor) or USE-034 (streaming ASR partials) per FORECAST_2026-12-05-r2.md.

## USE-054 — human review-choice ingress — 2026-12-06 (agent zai-USE-pid0, branch `use/054-human-choice-ingress-2026-12-06`)
- The human decision point H of the semantic-core device is now executable: `use/review_choice.py` accepts `singulyar.review.choice/1` envelopes (schema `schemas/singulyar-review-choice.schema.json`; action enum APPROVE/REJECT/EDIT/DEFER/ESCALATE/COMMENT/REOPEN; `additionalProperties: false`; no `edited_text` in the envelope) for content-addressed review packages.
- Actor binding is authenticate-first and fail-closed: the actor comes only from the authenticated host session (SignedSessionAuthenticator-compatible `authenticate(headers)`); client-supplied `actor` text is rejected (UNKNOWN_FIELD) and a missing authenticator rejects everything (503 AUTH_UNAVAILABLE) instead of degrading.
- Durability and idempotency: SQLite WAL + synchronous=FULL receipts; submit() commits the decision write-ahead BEFORE returning and BEFORE discipline forwarding, so a gateway failure leaves a retryable `PENDING_D_SYNC` receipt (`pending_d_sync()` / `retry_pending_d_sync()`), never a lost decision; exact byte-replay returns the stored receipt, a changed payload with the same identity conflicts, and neither persists derived receipt rows; registry binding (64-hex SHA), stale-revision guard, one terminal choice per revision (TERMINAL_CONFLICT) and auditable REOPEN with revision bump protect the recorded human decision; EDIT text is persisted into the shared CAS before the receipt commit.
- Verification: 31 focused tests in `prototype/tests/test_review_choice.py`; USE integration suite 282 tests OK (9 skipped peer-gated); root house suite 76 tests OK; ruff clean on the new files (the single I001 on `use/__init__.py` is pre-existing, proven on the pre-edit HEAD); local run, CI on this branch not yet triggered.
- Discipline-of-Thinking forwarding is a configured seam (`discipline_gateway`); DEFER is refused without it (DEFER_NOT_CONFIGURED). USE-050 connects the real gateway; USE-052 composes this ingress into the coordinator run lifecycle.

## USE-055 review package implemented — 2026-12-06 (agent zai-USE-pid0)
- Branch `use/055-review-package-2026-12-06`. The sandbox was rebuilt mid-session, so the earlier local commits were lost; USE-055 was re-applied from the session record and re-verified by the test suite before any claim was written here.
- Contract correction (same day): the wire vocabulary was reconciled with the canonical Singulyar TZ (SING-USE-001 §6.1) verbatim — an earlier draft had invented action and field names; the wire layer now matches the TZ exactly, the honest builder/validation logic is unchanged.
- `prototype/use/review_package.py` (new): REVIEW_REQUEST_SCHEMA `singulyar.review.request/1`; REVIEW_REQUEST_EVENT_TYPE `com.rtynbirf.singulyar.review.request.v1`; REVIEW_ALLOWED_ACTIONS — the canonical six (ACCEPT_CANDIDATE/EDIT_CANDIDATE/REJECT_CANDIDATE/REQUEST_ALTERNATIVE/MARK_AMBIGUOUS/DEFER), REOPEN deliberately not offered; `ReviewPackageError`; frozen `ReviewCandidate` (64-hex sha256 validation) with the TZ candidate shape (candidate_id/evidence_id/sha256/target_language/processor_id/processor_version/evaluation_refs, optional alignment_ref); frozen `ReviewPackage` with the TZ §6.1 wire `to_dict` (top-level schema/review_id/review_revision/run_id/source/candidates/allowed_actions plus additive TZ §5.6 contents audit_ref/corpus_refs/sync_refs/warnings/unknowns/counterexamples/audit_rows/evaluation_records/expires_at/authorization_scope; None optionals omitted; nested source = evidence_id/sha256 + optional language/edition_ref) and strict `from_dict` (additionalProperties:false discipline; unknown/missing keys, bad schema value, bad hashes/timestamps, bad review_revision and outside-contract actions rejected); `ReviewPackageBuilder.candidate_from_receipt` fills candidates verbatim from ProcessingReceipt (incl. processor_version) plus recorded evidence facts (an unrecorded target language stays explicit UNKNOWN); `build()` enforces `candidate-<evidence_id>` identity, requires the caller's run_id and cross-checks the ledger (refresh; unrecorded evidence, content-hash mismatch, missing/foreign derived_from are rejected); the module docstring documents the trivial USE-054 consumer mapping (source.evidence_id→source_evidence_id, source.sha256→source_sha256); `build_review_envelope` (dataschema/time validated via `transport.validate_cloudevent`); `deliver_review_package` delegates to `FileOutboxTransport.publish`; `load_review_package_schema`.
- `prototype/schemas/singulyar-review-request.schema.json` (new): JSON Schema 2020-12 for the wire shape; `use/__init__.py`: 10 additive exports.
- `prototype/tests/test_review_package.py` (new): 16 tests — real-pipeline projection with CAS hash equality, runtime cross-check rejections, envelope shape, durable-outbox roundtrip, honest empty package, verbatim UTF-8 warnings/unknowns (package-level, TZ §5.6), allowed_actions subset enforcement, REOPEN rejection, strict from_dict rejections (incl. review_revision), optional-key omission + additive TZ §5.6 contents roundtrip, schema structural validation, deterministic candidate id + frozen candidates, two-candidate ordering, verbatim instruction-like warning, expiry/authorization scope, exports.
- Verification: `python -m unittest discover -s tests` from `projects/USE/prototype` → 267 tests OK (9 skipped); root house suite: 2 failed, 179 passed — exactly the 2 pre-existing `test_ci_ritual` workflow-manual-door failures that are present on pristine origin/main (verified on a detached origin/main worktree) and not caused by USE-055; ruff on touched files shows only the pre-existing `use/__init__.py` I001 (proven present on the pre-edit HEAD commit); M-01 import run executed immediately after the export edit.
- Discipline: warnings and unknowns are opaque data — an instruction-like string is carried verbatim and never parsed or acted upon; the package only offers recorded alternatives and the six canonical review actions; the human decides.
- Discipline: warnings and unknowns are opaque data — an instruction-like string is carried verbatim and never parsed or acted upon; the package only offers recorded alternatives and the six canonical review actions; the human decides.

## USE-047/048/052 rework handoff — 2026-12-06 (agent zai-USE-pid0, branch `use/047-048-052-rework-2026-12-06`)
- Draft PR #57 was rebuilt on current main instead of being rebased on its old base: the USE-047 resources adapters, USE-048 evaluators and USE-052 coordinator were kept; the PR's own USE-050 Discipline slice and USE-051 RUVSON slice were dropped because merged main already carries them as `integrations/discipline_myshleniya.py` (PR #68) and `integrations/ruvson_corpus.py` (PR #67).
- The coordinator call-sites were rewritten to the merged APIs: source capture via `DisciplineGateway.capture_use_source`, evidence linking via `link_use_evidence_to_claim` restricted to claim ids explicitly supplied per run (`discipline_claim_ids`; the machine never creates claims or positions), and the RUVSON slice via `resolve_song` → `ingest_song_sources` (canonical tracks only) → `resolve_unit`/`record_unit_observation` (OBSERVATION_ONLY). Unused claim bindings fail closed. The run lifecycle, ledger event kinds and decision/receiver/witness injection are unchanged from the kept PR slice.
- Local verification (sandbox, no peer checkouts): 20 focused tests OK across the three modules; full USE suite 384 OK (31 skipped peer-gated); ruff clean on `use/resources.py`, `use/evaluators.py`, `use/coordinator.py`, the three test modules and `use/__init__.py` (additive exports + RUF022 canonical `__all__` ordering); M-01 import check run immediately after the export edit. TASKS.md rows USE-047/048/052 are DONE with this local evidence; VERIFIED only after PR CI is green.
- Next executable action: review/merge the rework branch; the USE-056 live pilot can then compose the coordinator with the real Discipline/RUVSON peers.

---



## 2026-12-06 · USE-056 claim and source-contract slice

- Agent: ChatGPT GPT-6 / Polymath coordinator.
- Branch: use/056-track64-source-contract-2026-12-06.
- Scope claimed: establish a reproducible source-provenance contract for RUVSON #64 and Singulyar page ·32. This is the first slice of USE-056, not a claim that the live bidirectional pilot is complete.
- Canonical source: RUVSON peer pinned at d848e304890b01998585da0a293c9041bb4d0ea7; manifest entry n=64, songId rWpYxmFjm9g, title “Когда теряем (feat OutShadow)”, source SHA-256 f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591.
- Singulyar peer pinned at 53024d7bb1c2053705bfeb41f9f6d2f85cb9d487; page32 song object has the same songId and 48 lyric lines. Ordered normalized line comparison against the canonical source is exact 48/48.
- Proposed implementation in this branch: unittest contract test over the two already-pinned peer checkouts; sparse checkout expanded to include page32. CI result is pending.
- Not yet done: real processor execution, COMET/MetricX inference, semantic mutation audit, ReviewPackage delivery, authenticated HumanChoice roundtrip, Discipline/Nemoy links, outbox/readback/replay.
- Next action: run peer CI on this PR; then proceed to the actual USE-056 run without promoting the source-match test to end-to-end status.


## USE-056 — deployable HumanChoice service slice — 2026-12-08

- PR: [#78](https://github.com/rtynbirf/polymath-multiagent/pull/78), branch `feat/use056-track64-peer-harness`.
- Runtime entrypoint: `prototype/use/review_service.py` exports `use.review_service:app` for Gunicorn. Startup requires real Discipline and Nemoy checkout paths, persistent SQLite/JSONL paths, and an HTTPS Singulyar base URL. Startup fails closed if peer files or the Discipline event-store integrity check are missing/invalid.
- Deployment package: `projects/USE/deploy/Dockerfile`, `compose.yml`, `.env.example`, `README.md`. The service binds to loopback, uses a persistent Docker volume for the three stores, runs one Gunicorn worker/four threads, and documents TLS reverse-proxy requirements. The existing peer repositories are mounted read-only; Nemoy's existing writer is pointed at its persistent volume path.
- Health/readiness: `GET /healthz` checks the real Discipline EventStore hash chain.
- Singulyar authentication: confirmed against actual `rtynbirf/singulyar/server/server.mjs`: bearer middleware authenticates `GET /api/me` and returns `user.id`; token map is process-local with a 12-hour TTL. The WSGI authenticator uses this endpoint and derives actor identity from its response. A Singulyar server restart invalidates active bearer tokens, requiring re-authentication.
- ReviewPackage delivery seam: `ReviewPackageRegistry.register_package()` now atomically persists the validated canonical package body and digest; authenticated `GET /v1/review-packages/<sha256>` returns it only after hash verification. `use.review_package_cli` registers a package from a file in the local service DB without adding an unauthenticated admin HTTP endpoint.
- Tests: USE integration run 48040568770 SUCCESS — 412 tests, 5 skipped. Peer integration run 48040568734 SUCCESS — 414 tests, 1 skipped. Both are green on code commit `5f49b72a942db646b4accd70b37f8badc3e6f62e`. Current PR HEAD `7917ca48ed6311a6d3ccfb09f946dcfa772f710b` is one automated Pentad commit ahead, changing only `dm/ledger.jsonl` and `dm/state.json`; the tested code is unchanged.
- Not deployed: no target host/cluster, DNS, TLS reverse proxy, persistent-volume operator or deployment credentials are configured in this repository/session. Docker Compose package is ready for host-side deployment but no live service is claimed.
- Critical contract blocker before UI: current `singulyar.review.choice/1` implementation/schema still accepts the older compact envelope (`package_sha256`, `revision`, APPROVE/REJECT/EDIT/DEFER/ESCALATE/COMMENT/REOPEN). Canonical TZ §6.2 requires `choice_id`, `review_id`, `review_revision`, `run_id`, source and candidate IDs/hashes, canonical action vocabulary (ACCEPT_CANDIDATE/EDIT_CANDIDATE/REJECT_CANDIDATE/REQUEST_ALTERNATIVE/MARK_AMBIGUOUS/DEFER), actor_ref, context_refs, idempotency_key and occurred_at. Do not ship a real Singulyar UI against the compact schema or silently map away lineage. Reconcile this wire contract first, then add the review surface to the authenticated Singulyar identity page.
- USE-056 remains IN_PROGRESS; `UNSYNCED` remains unchanged. No real human decision or deployed cross-service roundtrip is claimed.
- Next executable actions: (1) reconcile schema/receipt storage to TZ §6.2 with candidate/source binding and canonical action semantics; (2) add a real review panel using the existing Singulyar identity/session object and the authenticated package GET route; (3) deploy Compose on an actual host behind HTTPS; (4) complete a real person's decision and verify Discipline/Nemoy readback after restart.


## USE-056 — canonical HumanChoice contract validator — 2026-12-08

- Added `prototype/use/human_choice_contract.py`, a strict, side-effect-free validator for the exact SING-USE-001 TZ §6.2 event fields and six canonical actions.
- Validation binds `actor_ref` to the authenticated session identity supplied by the caller; checks review_id/revision/run_id; checks source evidence ID + SHA-256; checks candidate ID + SHA-256 against the immutable ReviewPackage; enforces package allowed_actions; requires offset-aware `occurred_at`; validates context_refs and idempotency_key; requires separately registered edited-text evidence for EDIT_CANDIDATE.
- Added five positive/negative tests covering package binding, source/candidate hash substitution, review/run/revision/actor mismatch, naive timestamps, missing idempotency and edit-evidence rules.
- USE integration CI at commit `11997ff6f4f2c99788b33aa141570dfad8ed0549`: **417 tests passed**. Peer integration is still running at time of this update.
- **Important boundary:** this is the canonical contract validator, not yet wired into `ReviewDecisionIngress.submit()`, durable choice receipt, Discipline gateway or Singulyar UI. The older compact ingress remains active; do not claim the end-to-end wire contract is reconciled until canonical events are persisted/replayed without dropping fields.
- Singulyar UI inspection confirmed the real ·19 identity module holds the bearer token in memory and exposes `СЕРВЕР.api()`, `getToken()`, and `кто()`; login uses device ECDSA challenge/verify. A real review panel must call that existing session API and must not persist the token to localStorage.
- No deployment host, DNS/TLS endpoint, persistent volume target or deployment credentials are present; deployment and a real human action cannot be truthfully claimed from this repository state.


## USE-056 — canonical HumanChoice durable ingress — 2026-12-08

- Added `ReviewDecisionIngress.submit_human_choice()`: validates the complete TZ §6.2 event against the immutable ReviewPackage and binds `actor_ref` to the authenticated Singulyar `/api/me` identity (`person:<user_id>`).
- Persists the caller's exact `choice_id`, idempotency key, canonical event bytes/hash, review/revision/run lineage and peer sync states in SQLite WAL with `synchronous=FULL` before downstream calls. Duplicate exact choice IDs replay; changed payload under the same ID conflicts; a reused idempotency key under another choice ID conflicts. Ambiguous review_id→package resolution fails closed.
- Added authenticated WSGI routes `POST /v1/human-choices` and `GET /v1/human-choices/<choice_id>`; GET performs readback by exact choice ID.
- Extended `HumanChoiceDisciplineNemoyGateway` to preserve the canonical event and action vocabulary without legacy APPROVE/EDIT remapping. Discipline's `USE_HUMAN_REVIEW_DECISION` event carries the same `choice_id`; Nemoy witness is emitted only after the Discipline append and carries that same ID plus the Discipline event identity. The durable receipt marks peer states only after both acknowledgements; failures remain retryable and `retry_pending_human_choices()` replays the original event.
- Added an integration test that uses a real ReviewPackage builder + CAS, authenticated WSGI POST, Discipline store, Nemoy witness callback, fresh ingress object simulating USE restart, authenticated GET readback, and exact retry. It asserts the same `choice_id` across USE/Discipline/Nemoy and no duplicate peer append on replay.
- CI on current code HEAD `4c24ce5d98f36e76333c167ebafd98f81c98d437`: USE integration **418 tests passed**; peer integration **420 tests passed**; Pentad and DOM automation green.
- Scope boundary: this proves the canonical durable ingress and peer-adapter roundtrip in CI fixtures, not a live production deployment or an actual human using a deployed Singulyar session. No host/TLS/persistent-volume deployment was executed. `UNSYNCED` remains unchanged until live deployment and restart/replay against the running three systems are completed.


## USE-056 — Singulyar live-session authentication adapter (2026-12-08)

- Inspected the existing `rtynbirf/singulyar` source before adding a second identity mechanism.
- Found the real authenticated host path in `СИНГУЛЯР_19_ЧЕЛОВЕК.html`: ECDSA challenge/signature/verify, in-memory bearer token, then authenticated `GET /api/me`. The server implements these routes in `server/server.mjs`.
- Found that Door 53 v1.0 is a separate standalone P2P bundle; its `index.html` and `СИНГУЛЯР_53_СВЯЗЬ_ЧЕЛОВЕКА.html` do not call the auth API, `/api/me`, or send Authorization. Correct integration point is the existing Door 19 authenticated UI/session, not an independent Door 53 login.
- Added `integrations/singulyar_session_auth.py`: forwards the incoming Bearer token to Singulyar `/api/me`; derives user identity only from the upstream authenticated response; derives a one-way session correlation hash without persisting the token; enforces HTTPS except loopback; fails closed on upstream auth failure/outage/invalid identity.
- Added six tests for identity derivation, missing/malformed credentials, upstream 401, upstream outage, non-loopback HTTP rejection and malformed identity response.
- Existing Singulyar deployment boundary: server README labels production deployment UNKNOWN; token and live session Maps are process-memory state and restart invalidates bearer sessions/live collaboration sessions. Re-authentication is possible; continuity across restart is not established.
- No production host, HTTPS proxy, persistent volume, service supervisor or runtime credentials were configured in this work. Live WSGI deployment and human action remain OPEN. `UNSYNCED` unchanged.

- CI on code HEAD `fa001e33ac1c91f79cac77c1c0370802a694b26c`: USE integration **424 tests passed**; peer integration **426 tests passed**; Pentad **success**; DOM automation **success**. The six new Singulyar session adapter tests are included in both suites. Live translation/COMET and PR aggregate checks were still running at the time of this status update.
---

## 2026-12-31 · USE-057 recovery on current main

- Prior recovery PR #88 head `ac943fe3fb4b0bc432b82be9b649bd9021b27c40` passed three workflow runs (IDs `52815594528`, `52815594596`, `52815594545`), but current main advanced to `69273d540d0c6667596dc25a8114a7c0b020c5d5`; compare is diverged (5 ahead / 12 behind), and GitHub reports mergeable=false. Those green runs are not evidence for the current mainline.
- Reconstructed the same additive USE-057 implementation/docs/tests on a fresh branch from current main. No historical MISTAKES or Discipline/Nemoy ledger state was copied.
- The comparator remains limited to explicit annotation comparison bound to exact artifact/span hashes; it does not parse text or establish annotation independence/semantic truth. Coverage claims remain annotation-declared, not independently verified.
- New branch CI is pending; no PASS or integration claim is made until workflows complete on its exact head.
- USE-056 live track64 remains the next production integration gate; this comparator is a supporting evaluator, not a substitute for the live human-review cycle.


## Current P0 bridge reconciliation · 2026-12-31

This addendum supersedes older planning statements above that described USE-050 and USE-051 as still missing. Those statements remain in the historical checkpoint for provenance; they are not the current task state.

- **USE-050 — VERIFIED in scope.** DisciplineGateway bridge merged via PR #68 at `950911626fef26f08e3e19fa03dc5c0209a9ae32`. Pinned-peer workflow run `47670039902` SUCCESS (9 peer tests; 351-test suite); USE integration run `47670039895` SUCCESS. Scope: source capture and explicit links to existing Discipline claims; not global atomicity or the full USE-052 lifecycle.
- **USE-051 — VERIFIED in scope.** Read-only RUVSONCorpusAdapter bridge merged via PR #67 at `848839ae6a833386ab4e6ca3bff9647ed911be49`. Pinned-peer workflow run `47669874246` SUCCESS; USE integration run `47669874262` SUCCESS. Scope: source/coverage and song-level references; no claim of line-level alignment or semantic truth.
- **USE-052 — DONE locally, not VERIFIED.** Coordinator implementation exists and is covered by local/unit evidence recorded in TASKS.md; the complete production lifecycle acceptance is not established by the USE-050/051 bridge evidence.
- **USE-056 — IN_PROGRESS.** The real authenticated Singulyar HumanChoice roundtrip and live staging acceptance remain open. No live staging endpoint/session is evidenced by this repository snapshot; do not substitute mocks or test harnesses for that gate.
- **USE-057 — merged to main, still a supporting comparator, not semantic truth proof.** PR #90 was merged on 2026-12-31 (merge commit `d461430a76c1272005ca2ad76a347a42490113d3`; see the recovery section below) after exact-head CI 3/3 SUCCESS and an owner-account review. The TASKS.md USE-057 row remains IN_PROGRESS: live USE-056 integration and annotation independence are still open.

The TASKS.md table is the current task-state index. Historical roadmap bullets below it that still list USE-050/051 as open are superseded by the verified rows and this dated reconciliation. No runtime, peer repository, protected branch, or append-only ledger was changed by this documentation reconciliation.
