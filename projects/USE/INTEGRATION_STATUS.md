# USE 0.2.0 — peer integration evidence

**State: MERGED AND CI VERIFIED**

PR #9 merged to main: a8a626aad4dfc1b95de9adb8e21851c887cc49ee.

| Peer | Actual API inspected and used | CI result | Boundary |
|---|---|---|---|
| nemoy-svidetel | nemoy_witness.append_to_ledger, verify_ledger; IndependentChecker.verify_statement | append, chain verification and independent statement hash check passed | ephemeral checkout; canonical publication and tamper/replay battery remain open |
| polymath-multiagent | Agent, AgentReport, PolymathOrchestrator.solve, Synthesis | real orchestrator executed; observations ingested without claim promotion | AgentReport strings are not evidence artifacts |
| runtime-protocol | fold.fold_with(reducer, events, init) | replay and non-mutation checks passed | reducer currently summarizes event kinds and last chain head |
| polymath-stckg-core | STCKG.Claim (10 fields), Claim.toStep, toStep_not_injective | exact ten-field round-trip and eight-field loss report passed | JSON envelope, not native Lean serializer/FFI |

## Preservation invariants
- Nemoy's writer and chain verifier remain authoritative; USE does not replace the peer ledger protocol.
- USE snapshots are observations, not DGF-NCG domain findings. All five mandatory gates remain UNKNOWN.
- Agent findings preserve report attribution and stay OBSERVATION_ONLY; evidence refs are attached only by a real resolver.
- ST-CKG Claim travels in a tagged envelope with all ten fields. The non-injective Step projection cannot silently replace it.
- 0.1.4 adversarial QA and reverse-direction lossy guard are preserved.

## Test evidence
- Pre-merge: run 47517098168 (USE integration tests) and 47517098172 (USE peer integration tests), both success.
- Post-merge: run 47517138793 (USE integration tests) and 47517138782 (USE peer integration tests), both success.
- Test log: 26 tests run, OK.

## Remaining production gates
Durable Nemoy publication, Nemoy tamper/replay, persistent USE event/blob storage, native Lean serialization, broker transport, production source/receiver adapters and full source-to-receiver acceptance.
