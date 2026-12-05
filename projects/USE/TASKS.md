# USE shared task register

Task states: OPEN, IN_PROGRESS, BLOCKED, DONE, VERIFIED. Update this file in every task PR. One agent per task ID; parallel tasks must have complementary scopes.

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-001 | P0 | VERIFIED | Core baseline/release | 0.1.3 source merged; prior unit CI run passed. |
| USE-002 | P0 | VERIFIED | Nemoy integration | Actual append_to_ledger + read_ledger replay + verify_ledger + IndependentChecker.verify_statement; predecessor tamper detected through next prev_hash link in peer CI. Canonical publication remains open. |
| USE-003 | P0 | VERIFIED | Multiagent runtime | Actual PolymathOrchestrator run; AgentReport findings retained as observations; evidence refs only via resolver; no automatic claim promotion. |
| USE-004 | P0 | VERIFIED | ST-CKG bridge contract | Strict ten-field versioned envelope; exact round-trip; explicit Claim→Step eight-field loss accounting; native Lean serializer/FFI remains a separate production task. |
| USE-005 | P1 | OPEN | Transport/runtime | Compare and connect transport adapters behind protocol-neutral contract; measure replay, ordering, delivery semantics. |
| USE-006 | P1 | OPEN | Evidence/blob storage | Content-addressed storage for large payloads; hash verification, range/temporal references, retention. |
| USE-007 | P1 | OPEN | Receiver adapters | At least two structurally different receivers; render from canonical state without mutation. |
| USE-008 | P0 | DONE | Adversarial QA — colleague session | 20 unit/contract + adversarial tests on 0.1.4; preserve and extend with streaming cases. |
| USE-009 | P1 | OPEN | Standards/research | Map existing standards and executable implementations to concrete USE interfaces; evidence per claim. |
| USE-010 | P1 | OPEN | Performance/streaming | Measure chunk latency, backpressure, retraction/revision cost, memory, throughput; separate quality from latency. |
| USE-011 | P0 | VERIFIED | Repository-connected integration CI | Actual Nemoy/runtime-protocol/Polymath peer repositories cloned and executed; 26/26 tests passed pre-merge and post-merge. |
| USE-012 | P0 | IN_PROGRESS | Durable event store — GPT-6 session, branch use/persistent-ledger-0.3.0 | File-backed JSONL event ledger; restart/replay; process-safe append; fsync; integrity checks; single-event revision semantics. |

## Agent claim protocol
Before starting, add agent/branch and timestamp beside the task row. If two agents need the same task, split by explicit interface or coordinate through a shared PR. Do not edit the same file concurrently.

## Completion log
- USE-001: 0.1.3 source package and continuity contract merged in PR #5; merge commit fe145da693c903f38d89f5a3a5896e3a0e56518f. CI run 47513238161 passed.
- USE-008: colleague session recorded 20/20 tests green on 0.1.4; negation, modality, ambiguity, contradiction, context, omissions, revisions, partial evidence, observation non-promotion and ledger tamper covered.
- USE-002/003/004/011: PR #9 merged to main as a8a626aad4dfc1b95de9adb8e21851c887cc49ee. Peer-connected integration tests passed (26 tests).
- USE-002 hardening: PR #10 merged to main as 25232c85e18b3ebcec32590b71224924819bc4cf.
  - Added replay from persisted Nemoy JSONL, independent statement recheck, and predecessor tamper test with guaranteed byte restoration.
  - CI runs 47517355800 and 47517355834 — success; 26 tests, OK.
- USE-012: opened as next P0 task for GPT-6 session; durable local event-store implementation not yet started.

- USE-012: GPT-6 session, branch use/persistent-ledger-0.3.0. Implementing file-backed JSONL ledger, OS-level append lock, fsync, restart reconstruction, tamper rejection, concurrent sequence tests and atomic single-event revisions. Awaiting CI.
