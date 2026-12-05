# USE — Universal Semantic Exchange 0.4.0 candidate

Executable integration, durable event and content-addressed payload layers. Python 3.10+.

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

## Content-addressed payloads
Large binary content is stored outside the event ledger:

```python
from use import BlobStore, USE

blobs = BlobStore("data/blobs")
ref = blobs.put_stream(source_stream, "video/mp4")
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest_blob(ref, source_ref="capture://segment/42")
chunk = blobs.read_range(ref, offset=0, length=4096)
```

Blob paths are SHA-256-addressed. Streaming ingestion uses bounded chunks; payload and directory metadata are fsync'd before the reference is returned. Reads and byte ranges verify the full blob digest and declared size. The USE evidence record stores the compact reference and the original binary hash, not the payload bytes.

The ledger and blob store are local durable components, not a distributed consensus/storage system. Replication, backup/retention, garbage collection, torn-write recovery and chunk/Merkle proofs remain open.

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
- Cross-repository publication, broker transport, production multimodal source/receiver adapters and end-to-end acceptance remain open.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, `../TASKS.md`, and `../INTEGRATION_STATUS.md`. Continue from the committed checkpoint and preserve all previous tests.
