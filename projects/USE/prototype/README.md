# USE — Universal Semantic Exchange 0.4.1 candidate

Executable integration, durable event, transport, receiver and content-addressed payload layers. Python 3.10+.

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

## Existing CAS with streaming and USE evidence
Large binary content uses the shared ContentAddressedStore; no duplicate BlobStore:

```python
from use import ContentAddressedStore, USE

cas = ContentAddressedStore("data/cas")
digest = cas.put_stream(source_stream, media_type="video/mp4")
blob_ref = cas.describe(digest)
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest_blob(blob_ref, source_ref="capture://segment/42")
chunk = cas.get_range(digest, 0, 4096)
```

The CAS retains its sha256:<hex> fanout layout and metadata sidecar. Streaming writes use bounded chunks and fsync before returning the address. Reads and byte ranges verify the full digest and size. USE stores the compact reference and original binary hash, not the payload bytes.

## Transport and receivers
The merged 0.3.0 pipeline provides:
- CloudEvents 1.0 event envelope.
- InMemoryBus with idempotent publish, ordered dispatch and dead-letter quarantine.
- HttpWebhookTransport as a thin outbound adapter.
- JsonReceiver, MarkdownReceiver and CloudEventsReceiver.
- deliver_all() fans out from canonical semantic_state without mutation.
- E2E source→USE→CAS→bus→multi-receiver test.

## Repository-connected integrations
CI clones and executes the real Nemoy Svidetel, runtime-protocol and polymath-multiagent repositories:
- Nemoy writer, chain verifier, persisted replay, independent statement check and predecessor tamper detection.
- Real PolymathOrchestrator execution and observation ingestion without automatic claim promotion.
- Real runtime-protocol fold_with replay.
- ST-CKG ten-field JSON round-trip and explicit lossy Claim→Step report.

## Preservation boundaries
- Agent findings remain observations; they do not become claims without evidence.
- USE snapshots are not DGF-NCG findings; Nemoy gates stay UNKNOWN and receipt is not truth.
- ST-CKG envelope is a field-preserving JSON bridge, not yet native Lean serialization/FFI.
- Durable event ledger and CAS are local components; replication, backup, retention and garbage collection remain open.
- Production multimodal source adapters, broker-grade transport and end-to-end acceptance against real external receivers remain open.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, `../TASKS.md`, and `../INTEGRATION_STATUS.md`. Continue from main and preserve the 0.1.4 adversarial work and colleague's transport/CAS/receiver pipeline.
