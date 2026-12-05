# USE — Universal Semantic Exchange 0.1.3

Executable integration slice. Python 3.10+, standard library only.

## Run
```bash
python -m unittest discover -s tests -v
```

## Implemented
- Evidence intake and content hashing; claims require valid evidence references.
- Explicit conflicts; append-only hash-chained local ledger; revision and replay.
- JSON/text delivery; CloudEvents envelope adapter; JSON-LD projection; AsyncAPI message contract.
- Thin contract adapters for polymath-multiagent, nemoy-svidetel, runtime-protocol, and polymath-stckg-core.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, and `../TASKS.md`. Resume from the committed checkpoint; do not restart or duplicate completed work.

## Boundaries
These are contract adapters, not yet live repository connections. Real Nemoy verifier integration, actual orchestrator execution, bidirectional ST-CKG round-trip, broker/blob storage, production multimodal adapters and end-to-end source→receiver verification remain open.
