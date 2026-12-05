# USE — Universal Semantic Exchange 0.1.4

Executable integration slice. Python 3.10+, standard library only.

## Run
```bash
python -m unittest discover -s tests -v
```

Optional repository-connected mode: set `NEMOY_SVIDETEL_PATH` to a local clone
of `rtynbirf/nemoy-svidetel` (or place the clone as a sibling of this
repository). Without it the pinned mirror engine in
`integrations/witness_ledger.py` covers the contract, and the 4
upstream-connected tests are skipped.

## Implemented
- Evidence intake and content hashing; claims require valid evidence references.
- Explicit conflicts; append-only hash-chained local ledger; revision and replay.
- JSON/text delivery; CloudEvents envelope adapter; JSON-LD projection; AsyncAPI message contract.
- Nemoy witness integration: real `nemoy_witness.append_to_ledger` when the repo is importable, pinned mirror otherwise; `statement_hash` byte-compatible with upstream `IndependentChecker`; tamper/replay tests.
- Multiagent runtime: real `PolymathOrchestrator` run; observation→claim promotion only through evidence ingestion (`evidence_gate`/`promote_observation`); bypass attempts denied.
- ST-CKG bridge: bidirectional USE↔Claim mapping with field-by-field accounting and sidecar preservation; injective `IdRegistry` (uuid↔ℕ); lossy `project_to_step` blocked by default with exact loss report; executable `toStep_not_injective` counterexample.
- Adversarial QA suite (negation, modality, ambiguity, contradiction, temporal, omissions, revisions, partial streaming) with documented core weaknesses.

## Multi-agent continuity
Read `../AGENTS.md`, `../STATUS.md`, and `../TASKS.md`. Resume from the committed checkpoint; do not restart or duplicate completed work.

## Boundaries
Transport adapters (NATS/Kafka/HTTP), content-addressed blob storage, production multimodal source adapters, ≥2 structurally different receivers, and the end-to-end source→receiver acceptance run remain open (USE-005..007). The Nemoy and orchestrator integrations are repository-connected and verified locally against real upstream heads, but not yet end-to-end inside GitHub-hosted CI of those repositories.
