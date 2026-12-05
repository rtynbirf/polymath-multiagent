# USE 0.5.1 — integration, storage and delivery evidence

**State: MERGED; PR #20 CI VERIFIED**

- PR #9: a8a626aad4dfc1b95de9adb8e21851c887cc49ee.
- PR #10: 25232c85e18b3ebcec32590b71224924819bc4cf.
- PR #13: a39658d43c4d49f206e77fd0caf78c977e6f5817.
- PR #14 (colleague transport/CAS/receivers): cd3e8019b667d6d20590cf3fb006d71dc9dbec11.
- PR #17 (shared CAS streaming integration): eda584b7fa0ff23139ce9a8b55d1577e5f1865fb.
- PR #18 (durable outbox): 53eb4a49e46eb97cb21742363df913405ff1ddae.
- PR #20 (supervised worker): 1219927f1d2b8149d6ce09177590d61782bff9f9.

| Component | Executed contract | CI result | Boundary |
|---|---|---|---|
| Nemoy | append_to_ledger, read_ledger, verify_ledger, IndependentChecker.verify_statement | append, persisted replay, independent statement check and predecessor-tamper detection passed | ephemeral checkout; canonical publication remains open |
| Polymath | Agent, AgentReport, PolymathOrchestrator.solve, Synthesis | real orchestrator executed; observations ingested without claim promotion | AgentReport strings are not evidence artifacts |
| Runtime protocol | fold.fold_with(reducer, events, init) | replay and non-mutation checks passed | current reducer summarizes event kinds and last chain head |
| ST-CKG | ten-field Claim envelope; Claim.toStep non-injective projection | exact round-trip and eight-field loss report passed | JSON envelope, not native Lean serializer/FFI |
| Transport | InMemoryBus, HttpWebhookTransport, CloudEvents 1.0, FileOutboxTransport | idempotent enqueue, retry across restart, delivery, DLQ and HTTP failure propagation passed | at-least-once; exactly-once requires receiver-side dedup |
| Worker | OutboxWorker, CLI, stop event, bounded batch metrics, cross-worker dispatch lock | two concurrent workers did not double-claim; batch metrics passed | deployment manifests and external supervisor configuration remain open |
| Receivers | JsonReceiver, MarkdownReceiver, CloudEventsReceiver, deliver_all | canonical-state fanout and no-mutation tests passed | production external receiver connectors remain open |
| CAS | ContentAddressedStore, put_stream, verify, get_range, describe | streaming, dedupe, range, tamper, path validation and evidence reference tests passed | local CAS; GC, replication and partial Merkle proofs remain open |
| USE event store | file-backed JSONL, OS lock, fsync, restart reconstruction, atomic revision | 31 tests passed in PR #13 | local durable log, not distributed consensus |

## PR #18 test evidence
- USE integration run 47519156957 — success.
- USE peer integration run 47519156953 — success.
- Test log: 56 tests run, OK.

## PR #20 test evidence
- USE integration run 47519383080 — success.
- USE peer integration run 47519383019 — success.
- Test log: 58 tests run, OK.

## Delivery invariants
- Outbox enqueue is durable before sender invocation.
- Every attempt/retry/delivery/DLQ transition is append-only and replayable.
- Event IDs remain stable across retries; HTTP sends Idempotency-Key.
- A crash after successful send but before delivered marker can cause duplicate delivery. This is at-least-once, not exactly-once.
- Webhook network/HTTP failures propagate; they are not converted into successful return values.
- Worker is a supervised process; no hidden background thread is started.

## Remaining production gates
Receiver-side dedup, broker integration, DLQ replay operator workflow, deployment manifests, alerting, CAS GC/replication/backup, production source adapters, external receiver connectors, native Lean serialization, streaming/performance testing and distributed event-log replication.
