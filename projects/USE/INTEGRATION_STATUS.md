# USE 0.2.0 — peer integration evidence

| Peer | Actual API inspected | USE integration | CI acceptance | Boundary |
|---|---|---|---|---|
| nemoy-svidetel | nemoy_witness.append_to_ledger, verify_ledger; IndependentChecker.verify_statement | append_to_nemoy | append, verify chain and statement hash in peer checkout | ephemeral checkout; canonical publication remains open |
| polymath-multiagent | Agent, AgentReport, PolymathOrchestrator.solve, Synthesis | run_polymath, observations_from_synthesis, ingest_observations | execute real orchestrator and ingest observations | AgentReport strings are not evidence artifacts |
| runtime-protocol | fold.fold_with(reducer, events, init) | fold_use_history | replay and non-mutation check | current reducer summarizes event kinds and last chain head |
| polymath-stckg-core | STCKG.Claim (10 fields), Claim.toStep, toStep_not_injective | encode_claim, decode_claim, round_trip_claim, project_to_step | exact ten-field round-trip; explicit eight-field loss report | JSON envelope, not native Lean serializer/FFI |

## Preservation invariants
- Nemoy's own writer and chain verifier remain authoritative; USE does not replace the peer ledger protocol.
- USE snapshots are observations, not DGF-NCG domain findings. All five mandatory gates remain UNKNOWN.
- Agent findings preserve report attribution and stay OBSERVATION_ONLY; evidence refs are attached only by a real resolver.
- ST-CKG Claim travels in a tagged envelope with all ten fields. The non-injective Step projection cannot silently replace it.
- 0.1.4 adversarial QA and reverse-direction lossy guard are preserved.

## Acceptance state
Code and peer integration tests are on branch use/real-integrations-0.2.2. CI must pass before these connections are marked VERIFIED. Durable Nemoy publication, native Lean serialization and full source-to-receiver operation are separate production gates.
