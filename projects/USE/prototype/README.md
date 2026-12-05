# USE — Universal Semantic Exchange 0.5.1

Executable integration, durable event, content-addressed payload and durable delivery layers. Python 3.10+.

## Run tests
```bash
python -m unittest discover -s tests -v
```

Peer-connected mode: set `USE_NEMOY_PATH`, `USE_RUNTIME_PROTOCOL_PATH` and `USE_POLYMATH_PATH` to peer checkouts (the CI workflow `.github/workflows/use-integration-tests.yml` clones the real peer repositories and runs the same suite); the steward witness path additionally accepts `NEMOY_SVIDETEL_PATH` or sibling-clone discovery, with the pinned mirror engine in `integrations/witness_ledger.py` as the labeled fallback.

## Durable event ledger
```python
from use import USE
runtime = USE(ledger_path="data/use-events.jsonl")
evidence = runtime.ingest({"text": "source payload"}, "application/json")
runtime.refresh()
```
The file-backed ledger serializes appends with an OS lock, reloads the latest head under that lock, flushes and fsyncs each event, validates the full hash chain, and reconstructs runtime state on restart.

## Shared CAS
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
Delivery is at-least-once, not exactly-once. Receiver-side idempotency is required.

## Supervised worker
Run as a supervised process:
```bash
python -m use.outbox_worker --url https://receiver.example/events --ledger data/use-outbox.jsonl
```
Use --once for a single batch or --dry-run only for explicit offline tests. The worker emits JSON-line lifecycle and batch metrics and handles SIGINT/SIGTERM. It starts no hidden background thread.

## Transport and receivers
The shared pipeline provides CloudEvents 1.0, InMemoryBus, HttpWebhookTransport, FileOutboxTransport, JsonReceiver, MarkdownReceiver and CloudEventsReceiver. deliver_all() fans out from canonical semantic_state without mutation. The E2E suite covers source→USE→CAS→bus→multi-receiver.

## Repository-connected integrations
CI executes real Nemoy Svidetel, runtime-protocol and polymath-multiagent APIs:
- Nemoy writer, chain verifier, persisted replay, independent statement check and predecessor tamper detection.
- Real PolymathOrchestrator execution and observation ingestion without automatic claim promotion.
- Real runtime-protocol fold_with replay.
- ST-CKG ten-field JSON round-trip and explicit lossy Claim→Step report.

## Steward p0-integrations union (USE-002/003/004/008)
Merged alongside the peer and colleague lines; two declared contracts coexist per module:
- Nemoy witness path: `resolve_backend` upstream→mirror→injected, `append_snapshot`, `statement_hash` byte-compatible with upstream `IndependentChecker` (upstream `canonical_hash` == `use.core.digest`, verified); the mirror is a fallback, never reported as a repository connection.
- Orchestrator evidence gate: `evidence_gate`/`promote_observation` — promotion only via ingest-then-assert; pre-built claims or non-empty pre-set evidence refs are denied; agent authority is not a confidence source (claims carry `confidence=None`).
- ST-CKG full-fidelity bridge: injective `IdRegistry` (uuid↔ℕ, no hash-to-int fabrication), per-field accounting EXACT/TRANSFORMED/DEFAULT_FILL/SIDECAR_ONLY/REGISTRY, sidecar preservation incl. 0.2.x `temporal`/`assumptions`, `from_stckg_claim` refuses silent defaults without the sidecar; executable `toStep_not_injective` counterexample (`step_collision`).
- Adversarial QA suite: negation, modality, ambiguity, contradiction, temporal, omissions, revisions, partial streaming; two core weaknesses kept visible (conflicts ignore modality divergence; empty `evidence_refs` accepted and marked).

## Preservation boundaries
- Agent findings remain observations; they do not become claims without evidence.
- USE snapshots are not DGF-NCG findings; Nemoy gates stay UNKNOWN and receipt is not truth.
- ST-CKG envelope is a field-preserving JSON bridge, not yet native Lean serialization/FFI.
- Durable event ledger, CAS and outbox are local components, not a distributed consensus system.
- Production multimodal source adapters, external receiver connectors, broker integration and receiver-side dedup remain open.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, `../TASKS.md`, and `../INTEGRATION_STATUS.md`. Continue from main and preserve the 0.1.4 adversarial work and colleague's transport/CAS/receiver pipeline.


## Evidence-preserving source adapters (0.6.0 candidate)
```python
from use import USE, ContentAddressedStore, TextSourceAdapter, StructuredSourceAdapter, BinarySourceAdapter
runtime = USE(ledger_path="data/use-events.jsonl")
cas = ContentAddressedStore("data/cas")
text_evidence = TextSourceAdapter().ingest(runtime, cas, incoming_text, language_hint=None)
json_evidence = StructuredSourceAdapter().ingest(runtime, cas, structured_object)
binary_evidence = BinarySourceAdapter().ingest(runtime, cas, media_stream, media_type="audio/example")
```
Text bytes are preserved; language_hint is metadata only. Binary payloads are streamed into CAS and represented in the event ledger by compact references.

Chunked media:
```python
from use import ChunkedSourceAdapter
chunks = ChunkedSourceAdapter(runtime, cas)
chunks.ingest_chunk("stream-1", 0, first_bytes, media_type="audio/example", offset=0,
                    timestamp_start_ms=0, timestamp_end_ms=500)
chunks.ingest_chunk("stream-1", 1, next_bytes, media_type="audio/example", offset=first_size,
                    timestamp_start_ms=500, timestamp_end_ms=1000, is_final=True)
manifest = chunks.finalize("stream-1")
original_bytes = chunks.reassemble("stream-1")
```
The manifest preserves sequence, byte offsets, SHA-256 references and optional timing. It can be reconstructed after restarting the USE runtime.

These adapters preserve source content and provenance; they do not themselves perform ASR, OCR, translation, codec decoding or semantic interpretation.


## Pluggable transformation pipeline (0.7.0 candidate)
```python
from use import TransformationPipeline
pipeline = TransformationPipeline(runtime, cas)
receipt = pipeline.transform(
    source_evidence.evidence_id,
    processor,  # injected ASR/OCR/translation/TTS/codec backend
    target_language="target-language-code",
    target_media_type="text/plain",
)
derived_evidence = runtime.evidence[receipt.output_evidence_id]
```
The processor must expose processor_id/version and return ProcessingResult. The pipeline stores the output separately, keeps source evidence immutable, and records start/completion/failure genealogy with alignment, warnings and quality metadata. No built-in translation or recognition model is implied by this interface.


## Voice-atlas Faster-Whisper ASR adapter (0.8.0 candidate)
```python
from use import FasterWhisperProcessor, TransformationPipeline
processor = FasterWhisperProcessor.from_voice_atlas_checkout(
    "voice-atlas-llm",
    model_name_or_path="/models/faster-whisper-small",
    device="cpu",
    compute_type="int8",
    language=None,
)
receipt = TransformationPipeline(runtime, cas).transform(
    audio_evidence.evidence_id,
    processor,
    target_media_type="application/vnd.use.transcript+json",
)
transcript_evidence = runtime.evidence[receipt.output_evidence_id]
```
The adapter calls the upstream `voice-atlas-llm/scripts/use_whisper_processor.py` CLI and returns the `use.transcript/1` schema with language probability, segment timestamps and word alignment. Model weights are not bundled. ASR detects the source language; it does not accept a target language or perform translation.


## Singulyar browser translation result adapter
The browser-side bridge is in the upstream `rtynbirf/singulyar` repository and imports its existing SINGULYAR-LINK translator core. It returns `use.translation.result/1`; the Python adapter validates and ingests that result:
```python
from use import SingulyarTranslationResultProcessor, TransformationPipeline
processor = SingulyarTranslationResultProcessor(
    browser_result_envelope,
    expected_request_id="request-id-from-browser",
)
receipt = TransformationPipeline(runtime, cas).transform(
    source_text_evidence.evidence_id,
    processor,
    target_language="es",
    target_media_type="text/plain",
)
translated_evidence = runtime.evidence[receipt.output_evidence_id]
```
Only `translated` and `same` statuses produce derived text. `no-api`, `no-source`, `downloadable`, `downloading`, `unavailable`, `need-action` and `error` remain explicit statuses/failures. The browser-to-runtime relay is tracked separately; the host application must transport the result while preserving request and evidence IDs.
