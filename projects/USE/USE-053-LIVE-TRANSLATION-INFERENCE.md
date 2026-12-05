# USE-053 — live production translation + COMET inference

**Purpose:** close the gap left by USE-052: replace the coordinator's fixture processor/evaluator with one real local NMT engine and one real neural MT evaluator, while retaining the existing Discipline, RUVSON and Nemoy links.

## Connected path

```text
RUVSON registered written source (track 2, clean TXT)
  → immutable USE source evidence + SHA-256
  → real Discipline source/claim/evidence capture
  → Argos Translate direct ru→en model package (v1.9)
  → derived USE evidence + output SHA-256
  → COMET WMT20 QE reference-free model inference
  → explicit test-harness decision (not a production human session)
  → receiver delivery record
  → Nemoy witness + independent chain/statement verification
```

The test uses the real RUVSON file `download/02_Цени_моменты_ЧИСТОВИК.txt`, not a hand-written fixture. The registry source-text SHA-256 is checked before the run. The Argos model package is selected by exact language pair and package version; its downloaded bytes are SHA-256 fingerprinted and the digest is embedded in the backend identity. The COMET checkpoint is loaded from the actual model artifact and its bytes are fingerprinted.

## Implemented

- `use.translation_server.ServerTranslationProcessor`: production backend adapter under the existing USE Processor/CAS/evidence contract.
- `use.translation_server.ArgosTranslateBackend`: optional local Argos runtime adapter. It refuses unconfigured source/target pairs and does not silently install or pivot languages.
- The backend identifier pins Argos library version, language direction, model-package version and model-package SHA-256.
- Missing word/segment alignment is explicitly recorded as `absent`; no alignment is fabricated.
- Backend identity is provenance, not a quality score. The result remains `not_independently_assessed` until an evaluator runs.
- `CometEvaluator` now accepts an explicit model-specific score-scale description. This matters because WMT20 COMET-QE is unbounded/noisy; the previous generic [0,1] label would have been false for this model.
- Live test joins the real Discipline server, registered RUVSON source, real Argos inference, real COMET model inference, explicit decision callback, receiver record, and actual Nemoy witness/checker.
- GitHub Actions workflow installs the real packages, downloads model artifacts, executes the opt-in live test and uploads the evidence bundle.

## Reproduce

From `projects/USE/prototype`, after installing `argostranslate==1.11.0` and `unbabel-comet`, and checking out the RUVSON, Discipline and Nemoy peer repositories:

```bash
export USE_LIVE_MT_INFERENCE=1
export USE_RUVSON_CATALOGUE_PATH=/path/to/ruvson-lyrics/data/RUVSON_vse_smysly.json
export USE_DISCIPLINE_PATH=/path/to/disciplina-myshleniya
export USE_NEMOY_PATH=/path/to/nemoy-svidetel
export USE_LIVE_RUN_OUTPUT_PATH=/path/to/live-run-artifact
python -m unittest discover -s tests -p test_live_translation_inference.py -v
```

The workflow is `.github/workflows/use-live-translation-inference.yml`. It uploads `live-run.json`, exact source and translated text, USE ledger and Nemoy ledger as `use-live-translation-comet-evidence`.

## Evidence fields

The manifest records:
- exact RUVSON source path, encoding, byte count and SHA-256;
- Argos processor version, library version, exact model-package version/hash and language direction;
- output evidence ID, byte count and SHA-256;
- COMET model ID, checkpoint SHA-256, actual raw model score, model-native scale/direction and model-card coverage note;
- Discipline source/positions and store verification;
- explicit decision, receiver delivery, Nemoy witness and independent verification;
- USE ledger verification and limitations.

## Boundaries — do not overclaim

- **Live CI result:** first real run completed successfully: [workflow run 47563072716](https://github.com/rtynbirf/polymath-multiagent/actions/runs/47563072716). Its uploaded artifact was downloaded and inspected. Exact provenance, scores, chain checks and counterexamples are recorded in [USE-053-LIVE-RUN-001.md](USE-053-LIVE-RUN-001.md). This verifies one technical end-to-end run only; semantic preservation remains UNKNOWN / NOT PASSED.
- **Decision callback:** this E2E uses an explicit test-harness decision to exercise the delivery gate. It is not a production human-facing approval UI.
- **COMET:** WMT20 QE score is unbounded and noisy. It is a model observation/ranking signal, not a truth verdict or an absolute quality threshold.
- **Language pair:** the model card lists Russian and English, but pair-specific reliability is not independently established by this run.
- **RUVSON:** the catalogue's meaning links are song-level. They are not line-level translation references; line-level semantic alignment remains `UNKNOWN`.
- **Alignment:** Argos does not provide token/segment alignment through this adapter; alignment remains explicitly absent.
- **MetricX:** its adapter remains contract-tested only; this live run exercises actual COMET inference, not MetricX inference.
- **Production deployment:** the engine is a real local NMT backend, but operational hosting, throughput, language-pair selection and broader quality benchmarking remain separate validation work.

## External implementation/model references

- Argos Translate official documentation: https://argos-translate.readthedocs.io/en/latest/
- Argos Translate upstream: https://github.com/argosopentech/argos-translate
- Argos package index: https://github.com/argosopentech/argospm-index
- COMET upstream: https://github.com/Unbabel/COMET
- Selected reference-free QE model card and Apache-2.0 license: https://huggingface.co/Unbabel/wmt20-comet-qe-da

**Technical integration acceptance:** VERIFIED for this one ru→en run. The workflow succeeded, the artifact was downloaded, source/output/model hashes were inspected, actual COMET inference was present, Discipline store verification succeeded, and Nemoy's 11-record chain plus independent statement hash check succeeded. **Semantic-quality acceptance remains OPEN:** the COMET score is not a truth verdict, preliminary translation counterexamples remain, line-level alignment is UNKNOWN, and the decision callback is not a production human session.
