# USE shared task register

| ID | Priority | State | Skill/mandate | Deliverable / acceptance |
|---|---:|---|---|---|
| USE-001 | P0 | VERIFIED | Integration/release | 0.1.3 package + CI; PR #5 |
| USE-002 | P0 | DONE | Nemoy integration | LocalWitnessLedger + connect_use_to_nemoy; chain verify; tamper detection; multi-append. Real nemoy_witness optional via path/env. |
| USE-003 | P0 | DONE | Multiagent runtime | Live PolymathOrchestrator → observations; promote_observation_with_evidence requires evidence_refs. |
| USE-004 | P0 | DONE | ST-CKG bridge | round_trip_claim field accounting; export_full_claim preserving; lossy guards both ways. |
| USE-005 | P1 | OPEN | Transport/runtime | NATS/Kafka/HTTP/CloudEvents behind protocol-neutral contract |
| USE-006 | P1 | OPEN | Evidence/blob storage | Content-addressed storage for large payloads |
| USE-007 | P1 | OPEN | Receiver adapters | ≥2 structurally different receivers |
| USE-008 | P0 | DONE | Adversarial QA | 11 counterexample tests; 0.1.4 |
| USE-009 | P1 | OPEN | Standards/research | Map standards to USE interfaces |
| USE-010 | P1 | OPEN | Performance/streaming | Latency, backpressure, revision cost |

## Completion log
USE-001: PR #5 merged; CI green.
USE-008: PR #6 merged; 20 tests → adversarial suite.
USE-002/003/004: agent=grok 2026-12-05; branch use/production-slice-0.1.5; 29/29 tests OK.
  - Nemoy: LocalWitnessLedger append/verify/tamper
  - Orchestrator: live solve → OBSERVATION_ONLY; gated promotion
  - ST-CKG: round_trip_claim + field_inventory
  - E2E: source→claim→observations→nemoy→delivery→replay
