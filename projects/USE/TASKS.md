# USE shared task register

Task states: OPEN, IN_PROGRESS, BLOCKED, DONE, VERIFIED. Update this file in every task PR. One agent per task ID; parallel tasks must have complementary scopes.

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-001 | P0 | VERIFIED | Core baseline/release | 0.1.3 source merged; prior unit CI run passed. |
| USE-002 | P0 | VERIFIED | Nemoy integration | Actual append_to_ledger + read_ledger replay + verify_ledger + IndependentChecker.verify_statement; predecessor tamper detected through next prev_hash link in peer CI. Canonical publication remains open. |
| USE-003 | P0 | VERIFIED | Multiagent runtime | Actual PolymathOrchestrator run; AgentReport findings retained as observations; evidence refs only via resolver; no automatic claim promotion. |
| USE-004 | P0 | VERIFIED | ST-CKG bridge contract | Strict ten-field versioned envelope; exact round-trip; explicit Claim→Step eight-field loss accounting; native Lean serializer/FFI remains a separate production task. |
| USE-005 | P1 | DONE | Transport/runtime — colleague PR #14 | InMemoryBus, HttpWebhookTransport, CloudEvents, idempotency, DLQ and E2E fanout. |
| USE-006 | P1 | DONE | Evidence/blob storage — colleague PR #14 | Shared ContentAddressedStore with SHA-256, verify-on-read, atomic write, fanout, dedup and E2E pipeline; PR #17 adds streaming/range/evidence integration. |
| USE-007 | P1 | DONE | Receiver adapters — colleague PR #14 | JSON, Markdown and CloudEvents receivers; canonical state fanout without mutation. |
| USE-008 | P0 | DONE | Adversarial QA — colleague session | 20 unit/contract + adversarial tests on 0.1.4; preserve and extend with streaming cases. |
| USE-009 | P1 | OPEN | Standards/research | Map existing standards and executable implementations to concrete USE interfaces; evidence per claim. |
| USE-010 | P1 | OPEN | Performance/streaming | Measure chunk latency, backpressure, retraction/revision cost, memory, throughput; separate quality from latency. |
| USE-011 | P0 | VERIFIED | Repository-connected integration CI | Actual Nemoy/runtime-protocol/Polymath peer repositories cloned and executed; 26/26 tests passed pre-merge and post-merge. |
| USE-012 | P0 | VERIFIED | Durable event store | File-backed JSONL ledger; OS file locks; append reloads head under lock; fsync; restart reconstruction; strict tamper detection; concurrent append and atomic revision tests. |
| USE-013 | P1 | VERIFIED | Streaming CAS + USE evidence integration | Extended shared ContentAddressedStore with bounded-chunk put_stream, fsync, verified get_range, describe and USE.ingest_blob; duplicate CAS removed; 50-test CI passed. |
| USE-014 | P0 | VERIFIED | Durable delivery outbox | Persist-before-send, idempotent enqueue, cross-process dispatch lock, append-only attempts/retries/delivery/DLQ, explicit at-least-once semantics; 56-test CI passed. |
| USE-015 | P1 | VERIFIED | Supervised outbox worker | CLI/process worker, bounded batch metrics, signal shutdown and concurrent-drain protection; no hidden background thread; 58-test CI passed. |
| USE-016 | P0 | VERIFIED | Evidence-preserving source adapters | Text/JSON/binary/chunked intake; preserve source bytes, provenance, offsets and timing; restart/reassemble from CAS manifest; 64-test CI passed. |
| USE-017 | P0 | VERIFIED | Pluggable transformation pipeline | Backend-neutral processor contract; immutable source/derived evidence; transformation genealogy, alignment, warnings, quality and failure records; 70-test CI passed. |
| USE-018 | P0 | VERIFIED | Voice-atlas Faster-Whisper ASR | Thin subprocess adapter to upstream use.transcript/1 CLI; pinned peer checkout, timestamped transcript, language probability and provenance; 75-test CI passed. |
| USE-017 | P0 | IN_PROGRESS | Pluggable transformation pipeline — GPT-6 session, branch use/processor-pipeline-0.7.0 | Backend-neutral processor contract; immutable source/derived evidence; transformation genealogy, alignment, warnings, quality and failure records. |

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

- USE-019: upstream Singulyar PR #116 merged as 17d2d8d9367f020243633188a53ce3c2b2ab0ce3; 21 upstream bridge tests passed. USE result adapter and Node→Python integration test added; awaiting CI.
- USE-020: OPEN — browser-to-runtime relay/transport. Current bridge is browser-side; result envelope must be transported to USE without pretending the browser API is server-side.
