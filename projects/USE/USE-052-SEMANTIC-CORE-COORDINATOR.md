# USE-052 — SemanticCoreCoordinator (first executable composition)

## Implemented

`use.coordinator.SemanticCoreCoordinator` composes the existing runtime and
adapters for one written-text run. It is deliberately a thin composition root,
not a replacement for any peer's state model.

One `run_text()` call:
1. validates the declared encoding strictly;
2. stores the exact source bytes in USE CAS and registers the source evidence;
3. optionally sends the same bytes through DisciplineGateway and records the
   returned cross-system link;
4. optionally resolves RUVSON song-level meaning references and records their
   catalogue provenance and explicit coverage level;
5. when both D and R are connected, creates D hypothesis positions with status
   UNKNOWN for each referenced RUVSON meaning unit and links the catalogue
   association as evidence, explicitly retaining song-level-only scope;
6. runs supplied USE Processor implementations through the existing
   TransformationPipeline;
7. calls each injected evaluator independently and records its own version,
   source/output hashes and result without averaging scores;
8. presents the collected run packet to an injected human decision function;
9. delivers only an output explicitly selected by that decision;
10. optionally passes the manifest to an injected witness adapter;
11. records completion or failure in the append-only USE ledger.

## Ownership and limits

- USE owns original bytes, CAS objects, transformation receipts and run events.
- Discipline owns its own source/claim/evidence model; the coordinator stores
  only the returned link.
- RUVSON remains read-only. Song-level catalogue references are not converted
  into line-level annotations.
- Evaluators are independent callbacks; their results are retained separately.
- A machine cannot fabricate the human decision: without a decision callback,
  no output is delivered. A receiver cannot deliver an output ID that this run
  did not produce.
- Nemoy/witness is an injected peer boundary. The coordinator does not claim
  independent witnessing unless an actual witness adapter is supplied and
  returns a verifiable result.

## Executable tests

`tests/test_coordinator.py` composes USE/CAS, a Discipline peer stub, RUVSON
catalogue fixture, a real Processor contract, an evaluator, explicit human
selection, receiver and witness callback. `test_repository_integrations.py`
also starts the actual Discipline server, loads the real RUVSON catalogue,
registry and song-2 LRC file, and calls the real Nemoy `append_to_nemoy()` peer
writer plus `IndependentChecker` in one end-to-end run. It verifies D candidate
claims remain UNKNOWN, evidence links exist, all source hashes reconcile, the
Nemoy chain verifies, and the independent detached-statement hash verifies. The suite also checks no-delivery-without-
choice, rejection of foreign output IDs, and fail-closed encoding errors.

This is the first executable D/U/R/P/A/H/N composition seam. It is not yet a
production deployment: external evaluator and witness implementations still
need their concrete peer adapters, and the complete real-peer end-to-end test
must be added after those adapters are connected.


## CI evidence
On source-code commit `c93dc4b1133ff5af15b578f4a7e772f373ae9692`, both USE workflows
passed with 283 tests. The real D + RUVSON + P + evaluator + human-choice +
receiver + Nemoy witness run passed, as did all 68 registered LRC hash checks.
TMX/TBX/ICU resource context also passed the coordinator integration test.
The peer workflow also passed the upstream Singulyar translation and voice-atlas
Whisper contract suites. The only later commit before the current PR head changes
the append-only `dm/ledger.jsonl` and `dm/state.json` automation records; no
source or test files changed.
