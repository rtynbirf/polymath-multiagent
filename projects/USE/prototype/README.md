# USE — Universal Semantic Exchange 0.3.1 (durable ledger + p0-integrations union)

Executable integration layer built on the 0.1.4 mainline. Python 3.10+.

## Run the local suite
```bash
python -m unittest discover -s tests -v
```

Repository-connected mode: set `USE_NEMOY_PATH`, `USE_RUNTIME_PROTOCOL_PATH`,
`USE_POLYMATH_PATH` to peer checkouts (the CI workflow `.github/workflows/use-integration-tests.yml`
clones the real peer repositories and runs the same suite), or rely on
`NEMOY_SVIDETEL_PATH`/sibling-clone discovery used by the witness mirror path.
Without peers the pinned mirror engine in `integrations/witness_ledger.py`
covers the contract and the peer-harness tests skip.

## Implemented
- Evidence intake and content hashing; claims require valid evidence references.
- Explicit conflicts; append-only hash-chained ledger (in-memory or durable JSONL file store with OS file locks, fsync, restart reconstruction); revision and replay; CloudEvents envelope adapter; JSON-LD projection; AsyncAPI message contract.
- Nemoy witness integration, two declared contracts: steward dual-backend path (real `nemoy_witness.append_to_ledger` when importable, pinned mirror otherwise, injected append_fn labeled contract-only) and peer direct path `append_to_nemoy` (writer + chain verifier + `IndependentChecker.verify_statement`); `statement_hash` byte-compatible with the upstream checker; tamper/replay tests.
- Multiagent runtime: real `PolymathOrchestrator` run; observations stay OBSERVATION_ONLY; evidence refs only via resolver; claim promotion only through `evidence_gate`/`promote_observation` (ingest-then-assert; pre-built claims or non-empty pre-set refs denied).
- ST-CKG bridge, two declared contracts: strict ten-field versioned envelope with exact round-trip (missing/extra fields and unknown versions rejected) and steward full-fidelity bridge (injective `IdRegistry` uuid↔ℕ, per-field accounting EXACT/TRANSFORMED/DEFAULT_FILL/SIDECAR_ONLY/REGISTRY, sidecar preservation incl. 0.2.x `temporal`/`assumptions`, `from_stckg_claim` refuses silent defaults without sidecar); lossy `project_to_step` blocked by default for both input shapes with exact loss reports; executable `toStep_not_injective` counterexample.
- Adversarial QA suite (negation, modality, ambiguity, contradiction, temporal, omissions, revisions, partial streaming) with two documented core weaknesses kept visible.
- Durable event store: `USE(ledger_path=...)`, safe replay, concurrent append, tamper rejection (USE-012).

## Connected APIs
- Nemoy: append_to_ledger, verify_ledger, read_ledger, IndependentChecker.verify_statement, canonical_hash.
- Polymath: Agent, AgentReport, PolymathOrchestrator.solve, Synthesis.
- Runtime protocol: fold.fold_with.
- ST-CKG: all ten Claim fields (strict envelope) plus the full-fidelity mirrored bridge.

## Preservation boundaries
- Agent findings remain observations; they do not become claims without evidence.
- USE snapshots are not DGF-NCG findings; Nemoy gates stay UNKNOWN and receipt is not truth.
- ST-CKG contracts are JSON bridges, not native Lean serialization/FFI.
- CI appends to a temporary Nemoy checkout; durable publication into the canonical ledger is not enabled.
- Broker transport, content-addressed blob storage, production multimodal sources, ≥2 structurally different receivers and end-to-end acceptance remain open (USE-005..007).

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, `../TASKS.md`, and `../INTEGRATION_STATUS.md`. Continue from the committed checkpoint; do not restart or duplicate completed work.
