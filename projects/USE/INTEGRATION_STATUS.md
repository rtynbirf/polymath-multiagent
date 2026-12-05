# USE 0.2.0 — peer integration evidence

| Peer | Actual API inspected | USE integration | Verification configured | Boundary |
|---|---|---|---|---|
| nemoy-svidetel | nemoy_witness.append_to_ledger, verify_ledger; branch_reconciliation.IndependentChecker.verify_statement | append_to_nemoy | append to peer checkout, chain check, independent statement hash check | CI checkout is ephemeral; canonical cross-repo publication not enabled |
| polymath-multiagent | Agent, AgentReport, PolymathOrchestrator.solve, Synthesis | run_polymath, observations_from_synthesis, synthesis_observation_bundle | actual async agents executed in peer checkout | AgentReport findings are text observations, not evidence artifacts |
| runtime-protocol | fold.fold_with(reducer, events, init) | fold_use_history | actual peer fold replay + non-mutation assertion | adapter currently reduces event counts and last hash/sequence; not a full domain-state fold |
| polymath-stckg-core | STCKG.Claim (10 fields), Claim.toStep, toStep_not_injective | encode_claim, decode_claim, round_trip_claim, project_to_step | exact ten-field round-trip; 8-field loss accounting for Step | JSON contract is not yet a native Lean serializer/FFI |

## Key preservation decisions
- Nemoy's own ledger writer and chain verifier remain authoritative for that ledger. USE does not replace its hash format.
- A USE snapshot is not a DGF-NCG domain finding. Its mandatory gates are UNKNOWN; independent verification checks statement structure/hash, not truth.
- Agent findings retain report provenance and remain OBSERVATION_ONLY. Evidence references are not invented.
- ST-CKG Claim is carried in a tagged envelope with all ten fields. The known non-injective Step projection cannot silently replace it.

## Acceptance state
Implementation and tests are committed to the integration branch. The CI workflow is configured to clone the real peer repositories. Mark these connections VERIFIED only after the branch workflow passes. Durable production publication, native Lean serialization, and source-to-receiver operation are separate acceptance gates.
