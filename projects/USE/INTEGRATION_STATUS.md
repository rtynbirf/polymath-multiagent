# USE 0.3.0 — integration and storage evidence

**State: MERGED; pre-merge CI VERIFIED**

- PR #9: a8a626aad4dfc1b95de9adb8e21851c887cc49ee.
- PR #10: 25232c85e18b3ebcec32590b71224924819bc4cf.
- PR #13: a39658d43c4d49f206e77fd0caf78c977e6f5817.

| Component | Executed contract | CI result | Boundary |
|---|---|---|---|
| Nemoy | append_to_ledger, read_ledger, verify_ledger, IndependentChecker.verify_statement | append, persisted replay, independent statement check and predecessor-tamper detection passed | ephemeral checkout; canonical publication remains open |
| Polymath | Agent, AgentReport, PolymathOrchestrator.solve, Synthesis | real orchestrator executed; observations ingested without claim promotion | AgentReport strings are not evidence artifacts |
| Runtime protocol | fold.fold_with(reducer, events, init) | replay and non-mutation checks passed | current reducer summarizes event kinds and last chain head |
| ST-CKG | ten-field Claim envelope; Claim.toStep non-injective projection | exact round-trip and eight-field loss report passed | JSON envelope, not native Lean serializer/FFI |
| USE storage | file-backed JSONL, process lock, fsync, restart reconstruction | 31 tests passed, including concurrency, restart, tamper and invalid revision | local file store, not distributed consensus or replicated storage |

## Test evidence
- PR #9 post-merge: runs 47517138793 and 47517138782 — success.
- PR #10 pre-merge: runs 47517355800 and 47517355834 — success.
- PR #13 pre-merge: runs 47517808315 and 47517808349 — success; 31 tests, OK.

## Preservation invariants
- Nemoy's writer and chain verifier remain authoritative.
- USE snapshots are observations, not DGF-NCG findings; all five gates remain UNKNOWN.
- Agent findings remain OBSERVATION_ONLY; evidence refs are attached only by a real resolver.
- ST-CKG Claim travels in a tagged envelope; non-injective Step projection cannot silently replace it.
- Revisions supersede rather than delete; durable USE revisions are a single append-only event containing the replacement.

## Remaining production gates
Durable Nemoy publication, content-addressed blob storage, broker transport, production source/receiver adapters, native Lean serialization, streaming/performance testing, and distributed replication/backup/retention.
