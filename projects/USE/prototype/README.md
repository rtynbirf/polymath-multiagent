# USE — Universal Semantic Exchange 0.2.0 integration candidate

Executable integration layer built on the 0.1.4 mainline. Python 3.10+.

## Run the local suite
```bash
python -m unittest discover -s tests -v
```

## Repository-connected test harness
The workflow .github/workflows/use-integration-tests.yml clones the real peer repositories and sets:
- USE_NEMOY_PATH
- USE_RUNTIME_PROTOCOL_PATH
- USE_POLYMATH_PATH

It then executes the peer API integration tests and the preserved 0.1.4 adversarial suite.

## Connected APIs
- Nemoy: append_to_ledger, verify_ledger, IndependentChecker.verify_statement.
- Polymath: Agent, AgentReport, PolymathOrchestrator.solve, Synthesis.
- Runtime protocol: fold.fold_with.
- ST-CKG: all ten Claim fields in a strict versioned JSON envelope; lossy Claim→Step projection requires explicit consent and reports eight discarded fields.

## Preservation boundaries
- Agent findings remain observations; they do not become claims without evidence.
- USE snapshots are not DGF-NCG findings; Nemoy gates stay UNKNOWN and receipt is not truth.
- The ST-CKG envelope is a field-preserving JSON bridge, not yet native Lean serialization/FFI.
- CI appends to a temporary Nemoy checkout; durable publication into the canonical ledger is not enabled.
- Persistent event/blob storage, broker transport, production multimodal sources, real receivers and end-to-end acceptance remain open.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, `../TASKS.md`, and `../INTEGRATION_STATUS.md`. Continue from the committed checkpoint and preserve the 0.1.4 adversarial work.
