# USE — Universal Semantic Exchange 0.5.0 candidate

Executable integration, durable event, content-addressed payload and durable delivery layers. Python 3.10+.

## Run tests
```bash
python -m unittest discover -s tests -v
```

## Durable event ledger
The default runtime remains in-memory. For a durable local JSONL ledger:

```python
from use import USE
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest({"text": "source payload"}, "application/json")
runtime.refresh()
```

The file-backed ledger serializes appends with an OS lock, reloads the latest head under that lock, flushes and fsyncs each event, validates the full hash chain, and reconstructs runtime state on restart. Revisions are represented as one append-only supersession event carrying the replacement.

## Shared CAS
Large binary content uses ContentAddressedStore:

```python
from use import ContentAddressedStore, USE
cas = ContentAddressedStore("data/cas")
digest = cas.put_stream(source_stream, media_type="video/mp4")
blob_ref = cas.describe(digest)
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest_blob(blob_ref, source_ref="capture://segment/42")
chunk = cas.get_range(digest, 0, 4096)
```

## Durable delivery outbox
Do not use the in-memory bus as a durable queue. Persist events before sending:

```python
from use import FileOutboxTransport, HttpWebhookTransport, make_ce
webhook = HttpWebhookTransport("https://receiver.example/events")
outbox = FileOutboxTransport(
    "data/use-outbox.jsonl", sender=webhook.publish,
    base_delay=1, max_delay=60, max_attempts=5,
)
outbox.publish(make_ce("com.use.semantic_state.updated", "urn:use", {"x": 1}))
outbox.drain()
```

The outbox records enqueue, attempts, retry schedule, delivery and DLQ transitions in an append-only ledger. Delivery is at-least-once, not exactly-once. A crash after a successful send but before the delivered marker may cause a retry; receiver-side idempotency is required. HttpWebhookTransport propagates failures; dry_run=True is only for tests/offline preview.

## Transport and receivers
The shared pipeline provides CloudEvents 1.0, InMemoryBus, HttpWebhookTransport, FileOutboxTransport, JsonReceiver, MarkdownReceiver and CloudEventsReceiver. deliver_all() fans out from canonical semantic_state without mutation. The E2E suite covers source→USE→CAS→bus→multi-receiver.

## Repository-connected integrations
CI executes real Nemoy Svidetel, runtime-protocol and polymath-multiagent APIs:
- Nemoy writer, chain verifier, persisted replay, independent statement check and predecessor tamper detection.
- Real PolymathOrchestrator execution and observation ingestion without automatic claim promotion.
- Real runtime-protocol fold_with replay.
- ST-CKG ten-field JSON round-trip and explicit lossy Claim→Step report.

## Preservation boundaries
- Agent findings remain observations; they do not become claims without evidence.
- USE snapshots are not DGF-NCG findings; Nemoy gates stay UNKNOWN and receipt is not truth.
- ST-CKG envelope is a field-preserving JSON bridge, not yet native Lean serialization/FFI.
- Durable event ledger, CAS and outbox are local components, not a distributed consensus system.
- Production multimodal source adapters, external receiver connectors, broker-grade transport and end-to-end acceptance against real external services remain open.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, `../TASKS.md`, and `../INTEGRATION_STATUS.md`. Continue from main and preserve the 0.1.4 adversarial work and colleague's transport/CAS/receiver pipeline.
