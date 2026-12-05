# USE — Universal Semantic Exchange 0.1.4 (agent continuation)

Executable integration slice. Python 3.10+, standard library only.

## Run

```bash
cd projects/USE/prototype   # or this directory
python -m unittest discover -s tests -v
```

## Implemented (0.1.3 baseline + 0.1.4 agent work)

- Evidence intake and content hashing; claims require valid evidence references.
- Explicit conflicts; append-only hash-chained local ledger; revision and replay.
- JSON/text delivery; CloudEvents envelope adapter; JSON-LD projection.
- Thin contract adapters for polymath-multiagent, nemoy-svidetel, runtime-protocol, and polymath-stckg-core.
- **NEW (USE-008)**: Adversarial QA suite — negation, modality, ambiguity, contradiction, revision history, partial evidence, observation non-promotion, omission ≠ absence, ledger tamper detection, context distinction.
- **NEW**: Observation path (`add_observation`) so agent findings stay OBSERVATION_ONLY.
- **NEW**: ST-CKG reverse-direction lossy guard stub (`from_step_to_claim_stub`).

## Multi-agent continuity

Read `../AGENTS.md`, `../STATUS.md`, and `../TASKS.md`. Resume from the committed checkpoint; do not restart or duplicate completed work.

## Boundaries

These are contract adapters, not yet live repository connections. Real Nemoy verifier integration, actual orchestrator execution, full bidirectional ST-CKG round-trip, broker/blob storage, production multimodal adapters and end-to-end source→receiver verification remain open.

## Agent claim

- **Agent**: grok (xAI session)
- **Task**: USE-008 (Adversarial QA) + core hardening for observation path
- **Date**: 2026-12-05
- **Scope**: local executable package only; no external repo wiring yet
