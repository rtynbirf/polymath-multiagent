# USE 0.4.1 — integration and storage evidence

**State: MERGED; PR #17 CI VERIFIED**

- PR #9: a8a626aad4dfc1b95de9adb8e21851c887cc49ee.
- PR #10: 25232c85e18b3ebcec32590b71224924819bc4cf.
- PR #13: a39658d43c4d49f206e77fd0caf78c977e6f5817.
- PR #14 (colleague transport/CAS/receivers): cd3e8019b667d6d20590cf3fb006d71dc9dbec11.
- PR #17 (shared CAS streaming integration): eda584b7fa0ff23139ce9a8b55d1577e5f1865fb.

| Component | Executed contract | CI result | Boundary |
|---|---|---|---|
| Nemoy | append_to_ledger, read_ledger, verify_ledger, IndependentChecker.verify_statement | append, persisted replay, independent statement check and predecessor-tamper detection passed | ephemeral checkout; canonical publication remains open |
| Polymath | Agent, AgentReport, PolymathOrchestrator.solve, Synthesis | real orchestrator executed; observations ingested without claim promotion | AgentReport strings are not evidence artifacts |
| Runtime protocol | fold.fold_with(reducer, events, init) | replay and non-mutation checks passed | current reducer summarizes event kinds and last chain head |
| ST-CKG | ten-field Claim envelope; Claim.toStep non-injective projection | exact round-trip and eight-field loss report passed | JSON envelope, not native Lean serializer/FFI |
| Transport | InMemoryBus, HttpWebhookTransport, CloudEvents 1.0, idempotency and DLQ | colleague E2E fanout suite passed | webhook/in-memory adapters are not a durable broker |
| Receivers | JsonReceiver, MarkdownReceiver, CloudEventsReceiver, deliver_all | canonical-state fanout and no-mutation tests passed | production external receiver connectors remain open |
| CAS | ContentAddressedStore, put_stream, verify, get_range, describe | streaming, dedupe, range, tamper, path validation and evidence reference tests passed | local CAS; GC, replication and partial Merkle proofs remain open |
| USE event store | file-backed JSONL, OS lock, fsync, restart reconstruction, atomic revision | 31 tests passed in PR #13 | local durable log, not distributed consensus |

## PR #17 test evidence
- USE integration run 47518797198 — success.
- USE peer integration run 47518797186 — success.
- Test log: 50 tests run, OK.

## Preservation invariants
- Nemoy's writer and chain verifier remain authoritative.
- USE snapshots are observations, not DGF-NCG findings; all five gates remain UNKNOWN.
- Agent findings remain OBSERVATION_ONLY; evidence refs are attached only by a real resolver.
- ST-CKG Claim travels in a tagged envelope; non-injective Step projection cannot silently replace it.
- Revisions supersede rather than delete; durable USE revisions are a single append-only event containing the replacement.
- One shared ContentAddressedStore is used; no duplicate BlobStore implementation remains.

## Remaining production gates
Durable Nemoy publication, broker-grade transport, CAS GC/replication/backup, production source adapters, external receiver connectors, native Lean serialization, streaming/performance testing and distributed event-log replication.
