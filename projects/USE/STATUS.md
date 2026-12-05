# USE — current checkpoint

**Project:** Universal Semantic Exchange (USE)  
**Checkpoint:** 0.1.2 local integration slice; 0.1.3 shared-agent continuity contract  
**Last checkpoint recorded:** 2026-12-05  
**State:** executable local prototype exists; project-specific multi-agent handoff is being established. This is not yet a production end-to-end system.

## Objective
Arbitrary source → preserved evidence → structured observations → semantic claims/relations/context → conflict-aware reconciliation → receiver-specific delivery. Languages and modalities are variable inputs/outputs, not fixed architecture.

## Existing local implementation (0.1.2)
Package: `use-prototype-0.1.2.zip` in the originating ChatGPT work session; source directory `use-prototype/`.

Implemented in the local package:
- `use/core.py`: evidence intake, evidence-linked claims, conflict register, append-only hash-chained local ledger, revision/supersession, replay, JSON/text delivery, CloudEvents envelope adapter.
- `use/graph.py`: JSON-LD projection with evidence/provenance links.
- `asyncapi.yaml`: AsyncAPI 3.0 event boundary.
- `schemas/use-event.schema.json`: initial event schema.
- `integrations/polymath_multiagent.py`: findings become observations, not trusted claims.
- `integrations/nemoy_svidetel.py`: builds a finding-shaped snapshot and dependency-injects Nemoy's existing append function.
- `integrations/runtime_protocol.py`: reducer adapter for runtime-protocol's fold contract.
- `integrations/stckg.py`: preserves full claims and blocks lossy projection unless explicitly allowed.
- Tests: previously reported 9/9 passing in local runtime. Re-run before relying on this result.

## Existing repository surfaces inspected
- `rtynbirf/nemoy-svidetel`: `nemoy_witness.py` exposes `append_to_ledger(record)`; witness ledger is append-only with hash-chain and independent dossier verification. USE adapter currently prepares a record but has NOT yet been connected to the actual repository runtime/verifier.
- `rtynbirf/runtime-protocol`: `fold.py` exposes generic `fold_with(reducer, events, init)`. USE adapter currently supplies a reducer but has NOT yet run against the installed package/repository in CI.
- `rtynbirf/polymath-multiagent`: AgentReport/Synthesis and parallel orchestrator exist. USE adapter currently converts findings to observation-shaped dictionaries; real executor integration and evidence attachment are NOT complete.
- `rtynbirf/polymath-stckg-core`: `docs/BRIDGE_STATUS.md` documents a non-injective Claim→ProofGraph.Step mapping retaining 2/10 fields. USE adapter blocks implicit lossy projection; bidirectional field-preserving mapping and round-trip tests are NOT complete.

## Verified versus unverified
- Local prototype and adapters were reported as 9/9 tests passing in the working session; rerun tests from the checked-out package.
- GitHub repository adapters are source-informed contracts, not live connections.
- No production ASR/OCR/vision/audio/video model adapters.
- No external broker (NATS/Kafka/etc.) connected.
- No content-addressed media/blob storage.
- Only JSON/text output renderers.
- No real source→receiver end-to-end acceptance test yet.
- No USE source repository has been designated/created. This checkpoint is stored in polymath-multiagent so any agent can discover and resume the work.

## Immediate continuation
1. Make this handoff discoverable from the polymath-multiagent README and merge this continuity contract.
2. Bring the local USE prototype into a durable, versioned project location (without duplicating existing organs).
3. Connect the actual Nemoy writer and independent verifier in an integration test.
4. Connect real polymath-multiagent AgentReport/Synthesis execution; add source evidence references and explicit promotion gate.
5. Implement bidirectional USE↔ST-CKG serialization with exact field round-trip and declared loss tests.
6. Select and connect a transport + blob store using adapter contracts; do not prematurely hardwire one broker.
7. Run multi-source/multi-receiver end-to-end tests and record latency, semantic preservation, uncertainty/conflict handling, provenance completeness, and failure recovery.

## Resume instruction
Start at TASKS.md. Pick the highest-priority unblocked task, inspect the current repositories and current source, implement it, test it, and update this checkpoint. Do not ask the project owner to restate the goal or repeat already documented context.
