# USE 0.2.1 — peer integration evidence

**State: MERGED AND CI VERIFIED**

- PR #9 merged: a8a626aad4dfc1b95de9adb8e21851c887cc49ee.
- PR #10 merged: 25232c85e18b3ebcec32590b71224924819bc4cf.

| Peer | Actual API inspected and used | CI result | Boundary |
|---|---|---|---|
| nemoy-svidetel | append_to_ledger, read_ledger, verify_ledger, IndependentChecker.verify_statement | append, persisted replay, independent statement check and predecessor-tamper detection passed | ephemeral checkout; canonical publication remains open |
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
- PR #9 pre-merge: runs 47517098168 and 47517098172 — success.
- PR #9 post-merge: runs 47517138793 and 47517138782 — success.
- PR #10 pre-merge: runs 47517355800 and 47517355834 — success; 26 tests, OK.
- Nemoy tamper test corrupts a predecessor record in the temporary checkout; the next record's prev_hash exposes the change. Original bytes are restored in finally.

## Remaining production gates
Durable Nemoy publication, persistent USE event/blob storage, native Lean serialization, broker transport, production source/receiver adapters and full source-to-receiver acceptance.
