# USE shared task register

Task states: OPEN, IN_PROGRESS, BLOCKED, DONE, VERIFIED. Update this file in every task PR. One agent per task ID; parallel tasks must have complementary scopes.

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-001 | P0 | VERIFIED | Core baseline/release | 0.1.3 source merged; prior unit CI run passed. |
| USE-002 | P0 | IN_PROGRESS | Nemoy integration — GPT-6 session, branch use/real-integrations-0.2.1 | Real append_to_ledger + verify_ledger + IndependentChecker.verify_statement; peer checkout test. Durable cross-repo publication remains open. |
| USE-003 | P0 | IN_PROGRESS | Multiagent runtime — GPT-6 session, branch use/real-integrations-0.2.1 | Run actual PolymathOrchestrator; preserve every AgentReport finding as observation; evidence refs only via resolver; no claim promotion. |
| USE-004 | P0 | IN_PROGRESS | ST-CKG bridge — GPT-6 session, branch use/real-integrations-0.2.1 | Strict ten-field versioned envelope and exact round-trip; explicit Claim→Step loss accounting; native Lean serializer remains open. |
| USE-005 | P1 | OPEN | Transport/runtime | Compare and connect transport adapters behind protocol-neutral contract; measure replay, ordering, delivery semantics. |
| USE-006 | P1 | OPEN | Evidence/blob storage | Content-addressed storage for large payloads; hash verification, range/temporal references, retention. |
| USE-007 | P1 | OPEN | Receiver adapters | At least two structurally different receivers; render from canonical state without mutation. |
| USE-008 | P0 | DONE | Adversarial QA — colleague session | 20 unit/contract + adversarial tests on 0.1.4 mainline; preserve and extend with streaming cases. |
| USE-009 | P1 | OPEN | Standards/research | Map existing standards and executable implementations to concrete USE interfaces; evidence per claim. |
| USE-010 | P1 | OPEN | Performance/streaming | Measure chunk latency, backpressure, retraction/revision cost, memory, throughput; separate quality from latency. |
| USE-011 | P0 | IN_PROGRESS | Repository-connected integration CI — GPT-6 session, branch use/real-integrations-0.2.1 | Clone actual Nemoy/runtime-protocol/Polymath peer repositories and run tests against their committed APIs. |

## Agent claim protocol
Before starting, add agent/branch and timestamp beside the task row. If two agents need the same task, split by explicit interface or coordinate through a shared PR. Do not edit the same file concurrently.

## Completion log
- USE-001: 0.1.3 source package and continuity contract merged in PR #5; merge commit fe145da693c903f38d89f5a3a5896e3a0e56518f. CI run 47513238161 passed.
- USE-008: colleague session recorded 20/20 tests green on 0.1.4; negation, modality, ambiguity, contradiction, context, omissions, revisions, partial evidence, observation non-promotion and ledger tamper covered.
- USE-002/003/004/011: GPT-6 session; implementation and real-peer CI harness committed to branch use/real-integrations-0.2.1. Awaiting CI result; do not mark VERIFIED before it passes.
