# USE — Universal Semantic Exchange 0.2.0

Executable integration candidate. Python 3.10+, standard library in USE itself.

## Run locally
From this directory:
```bash
python -m unittest discover -s tests -v
```

Repository-connected CI additionally checks out the peer repositories and sets:
- USE_NEMOY_PATH
- USE_RUNTIME_PROTOCOL_PATH
- USE_POLYMATH_PATH

## Implemented
- Evidence intake, content hashing, evidence-linked claims and explicit conflicts.
- Append-only hash-chained local ledger, revision/supersession, replay and JSON/text delivery.
- CloudEvents envelope, JSON-LD projection and AsyncAPI event contract.
- Nemoy adapter calls the actual append_to_ledger and verify_ledger APIs, then checks the detached statement with IndependentChecker.
- Multiagent adapter runs the actual PolymathOrchestrator and preserves per-AgentReport findings as observations.
- Runtime adapter uses the actual runtime-protocol.fold.fold_with.
- ST-CKG adapter carries all ten Claim fields in a versioned JSON envelope and tests exact structural round-trip. Claim→Step remains an explicit lossy projection with eight dropped fields, blocked by default.

## Evidence and boundaries
- Agent findings are observations, not automatically verified claims. Evidence references are empty unless a real resolver supplies them.
- Nemoy gates remain UNKNOWN for a USE snapshot. Ledger registration and statement hash verification do not prove truth.
- ST-CKG JSON round-trip is a field-preserving transport contract, not yet a native Lean serializer/FFI.
- CI writes to an ephemeral checkout of Nemoy. Durable publication into Nemoy's canonical ledger is still open.
- Persistent event/blob storage, broker transport, production multimodal source adapters, real receiver adapters and end-to-end source→receiver acceptance remain open.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, `../TASKS.md`, and `../INTEGRATION_STATUS.md`. Resume from the committed checkpoint; do not restart or duplicate completed work.
