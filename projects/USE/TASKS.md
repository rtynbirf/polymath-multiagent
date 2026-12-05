# USE shared task register

Task states: `OPEN`, `IN_PROGRESS`, `BLOCKED`, `DONE`, `VERIFIED`. Update this file in every task PR. One agent per task ID; parallel tasks must have complementary scopes.

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-001 | P0 | VERIFIED | Integration/release steward | Committed 0.1.3 executable source under projects/USE/prototype; CI entrypoint; merged PR #5. |
| USE-002 | P0 | OPEN | Nemoy integration | Connect USE record to actual `nemoy_witness.append_to_ledger`; run independent verifier against produced ledger; test tampering and replay. |
| USE-003 | P0 | OPEN | Multiagent runtime | Run real polymath orchestrator; convert AgentReport findings into observations with source/evidence references; prohibit claim promotion without evidence. Adapter + observation path ready. |
| USE-004 | P0 | OPEN | ST-CKG formal/data bridge | Implement bidirectional mapping; round-trip every field; classify any non-injective mapping and prove lossy path blocked by default. Lossy guards both directions present. |
| USE-005 | P1 | OPEN | Transport/runtime | Compare and connect transport adapters (e.g. NATS/JetStream, Kafka, HTTP/CloudEvents) behind protocol-neutral contract; measure replay, ordering, delivery semantics. |
| USE-006 | P1 | OPEN | Evidence/blob storage | Add content-addressed storage for large payloads; hash verification, range/temporal references, retention policy. |
| USE-007 | P1 | OPEN | Receiver adapters | Add at least two structurally different receivers; render from canonical semantic state without mutating it. |
| USE-008 | P0 | DONE | Adversarial QA | Golden and counterexample suite: negation, modality, ambiguity, contradiction, context, omissions, revisions, partial evidence, observation non-promotion, ledger tamper. 20/20 tests green. |
| USE-009 | P1 | OPEN | Standards/research | Map existing standards and executable implementations to concrete USE interfaces; evidence per claim; identify missing glue, not hypothetical blockers. |
| USE-010 | P1 | OPEN | Performance/streaming | Measure chunk latency, backpressure, retraction/revision cost, memory, throughput; no quality/latency conflation. |

## Agent claim protocol
Before starting, add agent/branch and timestamp beside the task row. If two agents need the same task, split by explicit interface or coordinate via PR. Do not edit the same file concurrently.

## Required completion record
For each task, append below:
- task ID and agent;
- branch/commit/PR;
- files changed;
- commands and test output;
- acceptance criteria results;
- remaining gaps and next task.

## Completion log
USE-001: source package and continuity handoff are committed on branch use/continuity-contract-0.1.3; local archive verification passed 9/9 on 2026-12-05. Merged via PR #5. CI run 47513238161 success.

USE-008: agent=grok (xAI session), 2026-12-05.
- Branch: use/adversarial-qa-0.1.4
- Files: `use/core.py`, `use/graph.py`, `use/__init__.py`, `integrations/*`, `tests/test_use.py`, `README.md`, `STATUS.md`, `TASKS.md`
- Command: `python -m unittest discover -s tests -v` → **20/20 OK**
- Acceptance: negation, modality, ambiguity, contradiction, revision history, partial evidence block, observation non-promotion, omission≠absence, ST-CKG bidirectional lossy guards, ledger tamper detection, context distinction — all covered.
- Gaps: streaming/partial-chunk cases not yet in suite; external-repo live integration still open (USE-002/003/004).
- Next: USE-002 or USE-003.

## Release update — 2026-12-05
- USE-001 source package and multi-agent continuity contract merged into `main`.
- PR: https://github.com/rtynbirf/polymath-multiagent/pull/5
- Merge commit: `fe145da693c903f38d89f5a3a5896e3a0e56518f`
- CI workflow: `.github/workflows/use-tests.yml`; explicit least-privilege permission `contents: read`.
- Post-merge GitHub Actions run 47513238161 completed with conclusion `success`; job `test` and step `Run USE tests` both succeeded.
