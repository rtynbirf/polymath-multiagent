# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Version:** 0.1.5  
**Date:** 2026-12-05  
**State:** production integration slice — Nemoy ledger, live polymath orchestrator, ST-CKG field accounting, E2E source→receiver path verified in-process.

## Objective
Arbitrary source → evidence-preserving intake → observations → semantic claims/relations/context → conflict-aware reconciliation → receiver-specific delivery.

## Durable source location
`projects/USE/prototype/`:
- `use/core.py` — evidence, claims, conflicts, append-only ledger, replay, delivery, observations
- `use/graph.py` — JSON-LD projection
- `integrations/nemoy_svidetel.py` — **LocalWitnessLedger + connect_use_to_nemoy** (real nemoy_witness optional); append + verify + tamper detection
- `integrations/polymath_multiagent.py` — **live orchestrator path** + evidence-gated promotion
- `integrations/stckg.py` — **round_trip_claim + field_inventory**; lossy guards both directions
- `integrations/runtime_protocol.py` — reducer / fold adapter
- `tests/test_use.py` — **29** tests (contract + adversarial + production)

## Reproducible verification
```bash
cd projects/USE/prototype
python -m unittest discover -s tests -v
# Ran 29 tests — OK (2026-12-05)
```

## Verified
- [x] 0.1.3 baseline + CI (PR #5)
- [x] 0.1.4 adversarial QA (USE-008, PR #6)
- [x] **0.1.5 production slice**
  - [x] USE-002: Nemoy-compatible append-only ledger, chain verify, multi-append, tamper breaks chain
  - [x] USE-003: live PolymathOrchestrator → observations only; promotion requires evidence
  - [x] USE-004: bidirectional field accounting; round_trip_claim report; full export preserves all
  - [x] E2E: source → claim → orchestrator observations → nemoy snapshot → dual receivers → replay

## Still open
- Wire to *remote* nemoy-svidetel WITNESS_LEDGER.jsonl in CI (path/env)
- External broker / blob storage (USE-005/006)
- Additional structurally different receivers (USE-007)
- Streaming/partial-chunk adversarial cases
- Performance measurements (USE-010)

## Resume instruction
Read AGENTS.md, this file, TASKS.md. Next: external transport or CI wiring of real nemoy path. Do not restart architecture.
