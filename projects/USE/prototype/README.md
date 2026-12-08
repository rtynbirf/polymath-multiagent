# USE — Universal Semantic Exchange 0.11.0 (integrated prototype)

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


## Authenticated browser-to-runtime ingress (USE-020 candidate)
`BrowserResultIngress` exposes a framework-neutral WSGI endpoint at `POST /v1/translation-results`. It accepts a result envelope from a browser host and stores successful idempotency receipts in SQLite (WAL, synchronous FULL).
- Browser clients authenticate with `Authorization: Bearer <capability>`. The authenticated host calls `issue_capability(request_id, source_evidence_id, ttl_seconds=120)` only after validating its user/session. The method is deliberately not exposed as an unauthenticated HTTP minting endpoint.
- Capabilities are 256-bit opaque random tokens; only SHA-256 token hashes are persisted. They are scoped to one request and one source evidence ID, expire (default 120 seconds; configurable maximum), and become consumed only after downstream success.
- Identical retries replay the durable receipt; a changed payload, mismatched request/source, expired token or unknown token is rejected. A downstream failure rolls back consumption so the same request can be retried.
- Trusted server-to-server relays may instead authenticate raw bytes using HMAC-SHA256 (`X-USE-Timestamp`, `X-USE-Signature: sha256=<hex>`); the HMAC secret must be at least 32 bytes and is never sent to browser code.
- The injected callback must connect the actual `SingulyarTranslationResultProcessor` + `TransformationPipeline`; ingress does not execute browser APIs.
- CORS: requests carrying an `Origin` outside the configured `allowed_origins` are rejected 403 `ORIGIN_NOT_ALLOWED`; allowlisted origins get exact-origin `Access-Control-Allow-Origin` plus `Vary: Origin`; `OPTIONS` preflight on the route is answered 204. Wildcard `*` origins are rejected at construction. Requests without an `Origin` header (trusted relays, same-host callers) are unaffected.

## Host capability endpoint and deployment hardening (USE-023 candidate)
`use.host` closes the production gap that remained after USE-020: the host application gets one WSGI app that authenticates the user session, calls the in-process `issue_capability`, and hands the short-lived capability to the browser.

```python
from use import BrowserResultIngress, make_singulyar_acceptor
from use import RateLimiter, SignedSessionAuthenticator, make_host_app

ingress = BrowserResultIngress(
    "data/ingress.sqlite3", ingress_secret, make_singulyar_acceptor(runtime, cas),
    allowed_origins=["https://app.example"],           # CORS allowlist, wildcard forbidden
    on_event=lambda event: print(json.dumps(event)),   # JSON-line monitoring stream
)
auth = SignedSessionAuthenticator(host_secret)         # HMAC-signed session cookie
app = make_host_app(
    ingress, auth,
    allowed_origins=["https://app.example"],
    capability_rate_limiter=RateLimiter(30, 60),       # per host session
    results_rate_limiter=RateLimiter(120, 60),         # per client IP on /v1/translation-results
    require_tls=True,                                  # HTTPS enforced outside loopback
    verify_source=runtime_has_evidence,                # refuse to mint for unknown evidence
)
```

- `POST /v1/capabilities` flow: TLS policy → CORS allowlist → session cookie verification (`SESSION_MISSING`/`SESSION_INVALID`/`SESSION_EXPIRED`) → per-session rate limit (429 `RATE_LIMITED`) → body validation → optional `verify_source` → `issue_capability(request_id, source_evidence_id, issued_by_session=...)`. The response returns the opaque token once with `Cache-Control: no-store`, TTL bounds inherited from the ingress.
- Session reference implementation: `SignedSessionAuthenticator.sign_session(user_id)` at login, cookie `use_session=<base64url>.<hmac-sha256>` with `HttpOnly; SameSite=Strict` (+ `Secure` by default); any existing web-framework auth stack can replace it — the endpoint only needs `.authenticate(headers)`.
- TLS: HTTPS is required for non-loopback clients; loopback keeps plain HTTP for development, mirroring the browser sender policy. Behind a TLS-terminating proxy set `trusted_proxy_headers=True` to honor `X-Forwarded-Proto`.
- Revocation: `ingress.revoke_capability(token)`, `revoke_request(request_id)` and `revoke_session(session_id)` (logout) kill unconsumed capabilities (401 `CAPABILITY_REVOKED`); an already-consumed capability keeps replaying only its exact-payload durable receipt. `purge_expired_capabilities()` deletes expired rows and runs automatically on every issuance; receipts are never deleted.
- Monitoring: `metrics.snapshot()` counters on the ingress, the endpoint and the host app; `app.monitoring()` returns one JSON-safe snapshot (counters + capability lifecycle summary: total/active/consumed/revoked). The `on_event` hook emits JSON lines (`capability.issued`, `result.accepted`, `result.replayed`, `request.rejected` with codes) that never contain tokens, payloads or secrets; a failing hook surfaces as `monitoring_hook_failed` instead of breaking transport.
- Browser side: the Singulyar `use-result-transport.js` module obtains the capability from this endpoint (session-cookie fetch) and then posts the result with the bearer token; both edges are covered by peer CI.

## Complete browser-to-runtime path
The Singulyar bridge and USE ingress are now connected by two explicit edges:
1. Browser host calls the existing SINGULYAR-LINK translation bridge and obtains a use.translation.result/1 envelope.
2. The browser fetches a short-lived capability from the host application's `POST /v1/capabilities` endpoint (authenticated host session cookie), then sends the envelope with the bearer capability using the upstream use-result-transport.js helper.
3. USE ingress validates the capability and envelope, then make_singulyar_acceptor routes the result through SingulyarTranslationResultProcessor and TransformationPipeline.
4. The runtime keeps original source evidence immutable, stores translated output as derived evidence, and exposes the same semantic state through JSON, Markdown and CloudEvents receivers.

The callback includes request-level recovery: if the transformation ledger completed but the ingress receipt transaction did not commit, a retry finds the completed transformation by request ID + canonical envelope hash and returns the original receipt instead of creating duplicate evidence.


## Current integration checkpoint (2026-12-05)
The browser translation path and runtime ingress are integrated and verified in main (PR #27; USE integration and peer-integration workflows passed). The host capability WSGI prototype is in `host/session_endpoint.py`; its nine focused tests are in `tests/test_host_capability.py` and run with the full suite.

**Development boundary:** `/v1/session` is a test bootstrap, not production authentication. A production host must inject its real authenticated session/identity provider. TLS termination, deployed CORS policy, distributed rate limiting and operational controls are deferred; do not treat this prototype as production-ready.

**Next semantic work:** audit the existing Claim, graph, ST-CKG, translation-result and provenance contracts for temporal/context/alignment coverage before extending them. Preserve original modality payloads and loss reports; do not introduce a forced single canonical ontology.


## Live production translation + independent COMET inference (USE-053)

A dedicated opt-in E2E now uses the real local Argos Translate ru→en NMT package and the real Unbabel WMT20 COMET-QE checkpoint, not a fixture processor or fake evaluator. It runs a registered RUVSON written source through USE Coordinator, the real Discipline peer, the actual COMET inference, an explicit test-harness decision, receiver delivery and the Nemoy witness/checker.

See [USE-053](../USE-053-LIVE-TRANSLATION-INFERENCE.md) and workflow [use-live-translation-inference.yml](../../../.github/workflows/use-live-translation-inference.yml).

Both live runs succeeded and their artifacts were downloaded and inspected: [Argos baseline 47563072716](https://github.com/rtynbirf/polymath-multiagent/actions/runs/47563072716) and [two-engine comparison 47563927229](https://github.com/rtynbirf/polymath-multiagent/actions/runs/47563927229). The bundles fingerprint the exact source, both translator models, COMET checkpoint and outputs, and include the USE and Nemoy ledgers. Detailed results: [run 001](../USE-053-LIVE-RUN-001.md) and [run 002](../USE-053-LIVE-RUN-002.md). Technical integration is verified for both engines; semantic preservation remains UNKNOWN / NOT PASSED.

Boundaries: the test decision is not a production human approval UI; COMET-QE is unbounded/noisy and not a truth verdict; song-level RUVSON references do not establish line-level alignment; Argos alignment remains absent; MetricX remains contract-tested only.


## Singulyar authenticated HumanChoice session adapter (USE-056)

The canonical HumanChoice WSGI ingress can authenticate directly against the existing Singulyar Server API. Configure the adapter with the HTTPS origin of the running Singulyar server:

```python
from integrations.singulyar_session_auth import SingulyarSessionAuthenticator
from use.review_choice import ReviewDecisionIngress, ReviewPackageRegistry

auth = SingulyarSessionAuthenticator("https://<your-singulyar-origin>")
ingress = ReviewDecisionIngress(
    database="data/human-choice.sqlite",
    session_authenticator=auth,
    registry=ReviewPackageRegistry("data/human-choice.sqlite"),
    discipline_gateway=discipline_nemoy_gateway,
)
```

For each request, the adapter forwards the browser's Bearer token to Singulyar `GET /api/me`, derives `user_id` only from the authenticated response, and returns a one-way SHA-256 session correlation handle. It does not persist or log the bearer token. Non-loopback HTTP is rejected; upstream auth denial is 401 and an unavailable/invalid upstream is 503 (fail closed).

Existing host-side source confirmed in `rtynbirf/singulyar`:
- `СИНГУЛЯР_19_ЧЕЛОВЕК.html` already implements challenge→signature→verify, keeps the bearer token in an in-memory closure, and sends it in `Authorization: Bearer` for `/api/me`.
- `server/server.mjs` implements `/api/auth/challenge`, `/api/auth/verify` and authenticated `/api/me`.
- The Door 53 v1.0 bundle is a standalone P2P interface: its HTML and index do not call `/api/auth`, `/api/me`, or send an Authorization header. Therefore the review panel must be embedded in the already-authenticated Door 19 session (or use an explicitly designed same-origin session bridge); it must not mint a second identity or ask the person to authenticate again.

Deployment boundary discovered in the existing Singulyar server:
- bearer sessions and live collaboration sessions are in-memory Maps; a server restart invalidates bearer tokens and drops live session state. The user can authenticate again, but the live HumanChoice integration must handle 401/re-auth and must not claim session continuity across a server restart.
- the server README explicitly labels production deployment UNKNOWN; HTTPS proxy, durable data volume, backup/restore, health monitoring and real host operation have not been established by repository presence alone.
- This adapter is code-level authentication against the existing API; it is not evidence that a running Singulyar server or USE WSGI service is deployed.
