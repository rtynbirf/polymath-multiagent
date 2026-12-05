# USE — Universal Semantic Exchange 0.1.5

Production integration slice. Python 3.10+, standard library only (polymath package optional for live orchestrator tests).

## Run
```bash
python -m unittest discover -s tests -v
# 29 tests expected OK
```

## Implemented
- Evidence intake, content hashing, evidence-linked claims, conflicts, append-only ledger, revision, replay
- JSON/text delivery, CloudEvents, JSON-LD
- Observation path (never auto-promotes)
- **Nemoy**: LocalWitnessLedger + connect_use_to_nemoy (chain verify, tamper detect)
- **Polymath**: live orchestrator → observations; evidence-gated promotion
- **ST-CKG**: field-preserving export + explicit lossy round-trip accounting
- Adversarial QA + production E2E

## Boundaries
Remote broker/blob store, extra receivers, streaming adversarial cases remain open.
