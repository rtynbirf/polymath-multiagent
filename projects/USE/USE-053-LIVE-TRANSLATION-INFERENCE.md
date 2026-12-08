# USE-053 — live production translation + COMET inference

**Purpose:** close the gap left by USE-052: replace the coordinator's fixture processor/evaluator with two real local NMT engines and one real neural MT evaluator, while retaining the existing Discipline, RUVSON and Nemoy links.

## Connected path

```text
RUVSON registered written source (track 2, clean TXT)
  → immutable USE source evidence + SHA-256
  → real Discipline source/claim/evidence capture
  ├→ Argos Translate direct ru→en package (v1.9) → output A + SHA-256
  └→ Helsinki-NLP OPUS-MT ru→en (pinned revision) → output B + SHA-256
       ↓
  COMET WMT20 QE reference-free inference on each exact output
       ↓
  explicit test-harness decision / human-review hold (not a production human session)
       ↓
  receiver delivery gate + Nemoy witness and independent chain/statement verification
```

The workflow now runs against RUVSON track 64 (`rWpYxmFjm9g`), whose registered source is `download/64_Когда_теряем_feat_OutShadow_ЧИСТОВИК.txt` with SHA-256 `f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591`. The test remains parameterizable through `USE_LIVE_SONG_NUMBER` (default 2 for local reproduction). The registry source-text SHA-256 is checked before the run. The Argos model package is selected by exact language pair and package version; its downloaded bytes are SHA-256 fingerprinted and the digest is embedded in the backend identity. A second real engine, Helsinki-NLP OPUS-MT, is loaded from an immutable Hugging Face revision with a fingerprint of the exact model snapshot. Both outputs are evaluated by the same real COMET checkpoint. The two engines are not auto-ranked or auto-selected.

## Implemented

- `use.translation_server.ServerTranslationProcessor`: production backend adapter under the existing USE Processor/CAS/evidence contract.
- `use.translation_server.ArgosTranslateBackend`: optional local Argos runtime adapter. It refuses unconfigured source/target pairs and does not silently install or pivot languages.
- `use.translation_server.HelsinkiNlpMarianBackend`: pinned Helsinki-NLP OPUS-MT MarianMT adapter. It translates line-by-line, preserves blank lines/URLs/newline forms, emits exact Unicode-codepoint line spans, refuses silent truncation and labels these spans as structural—not semantic—alignment.
- The Argos backend identifier pins library version, language direction, package version and package SHA-256. Its package metadata does not declare a license; licensing for that community-contributed package remains UNKNOWN and must be cleared before deployment.
- The OPUS-MT backend identifier pins model ID, immutable revision, model snapshot SHA-256 and generation parameters. Its model card declares CC-BY-4.0; deployment must preserve attribution.
- Missing word/segment alignment is explicitly recorded as `absent`; no alignment is fabricated.
- Backend identity is provenance, not a quality score. The result remains `not_independently_assessed` until an evaluator runs.
- `CometEvaluator` now accepts an explicit model-specific score-scale description. This matters because WMT20 COMET-QE is unbounded/noisy; the previous generic [0,1] label would have been false for this model.
- Live test joins the real Discipline server, registered RUVSON source, both real translation engines, two actual COMET inferences, a test-harness delivery exercise for Argos, a separate hold-for-human-review decision for OPUS-MT, and actual Nemoy witness/checker.
- GitHub Actions workflow installs the real packages, downloads model artifacts, executes the opt-in live test and uploads the evidence bundle.

## Reproduce

From `projects/USE/prototype`, after installing `argostranslate==1.11.0`, `unbabel-comet`, and CPU PyTorch `2.6.0+cpu`, and checking out the RUVSON, Discipline and Nemoy peer repositories:

```bash
export USE_LIVE_MT_INFERENCE=1
export USE_RUVSON_CATALOGUE_PATH=/path/to/ruvson-lyrics/data/RUVSON_vse_smysly.json
export USE_DISCIPLINE_PATH=/path/to/disciplina-myshleniya
export USE_NEMOY_PATH=/path/to/nemoy-svidetel
export USE_LIVE_RUN_OUTPUT_PATH=/path/to/live-run-artifact
python -m unittest discover -s tests -p test_live_translation_inference.py -v
```

The workflow is `.github/workflows/use-live-translation-inference.yml`. It uploads `live-run.json`, `comparison-run.json`, exact source, both translated texts, USE ledger and Nemoy ledger as `use-live-translation-comet-evidence`. PyTorch 2.6.0+cpu is pinned because Transformers refuses unsafe `.bin` checkpoint loading on older PyTorch versions.

## Evidence fields

The manifest records:
- exact RUVSON source path, encoding, byte count and SHA-256;
- Argos processor/library version, package version/hash and language direction;
- OPUS-MT model ID, immutable revision, model snapshot SHA-256, generation parameters and license/attribution;
- separate output evidence IDs, byte counts and SHA-256 values;
- one actual COMET raw score for each output, shared evaluator model SHA-256, model-native scale/direction and model-card coverage note;
- Discipline source/positions and store verification;
- explicit decision, receiver delivery, Nemoy witness and independent verification;
- USE ledger verification and limitations.

## Boundaries — do not overclaim

- **Live CI result:** first real run completed successfully: [workflow run 47563072716](https://github.com/rtynbirf/polymath-multiagent/actions/runs/47563072716). Its uploaded artifact was downloaded and inspected. Exact provenance, scores, chain checks and counterexamples are recorded in [USE-053-LIVE-RUN-001.md](USE-053-LIVE-RUN-001.md). This verifies the first Argos-only technical run. A second two-engine comparison run is being executed; it will be recorded separately. Semantic preservation remains UNKNOWN / NOT PASSED.
- **Decision callback:** this E2E uses an explicit test-harness decision to exercise the delivery gate. It is not a production human-facing approval UI.
- **COMET:** WMT20 QE score is unbounded and noisy. It is a model observation/ranking signal, not a truth verdict or an absolute quality threshold.
- **Language pair:** the model card lists Russian and English, but pair-specific reliability is not independently established by this run.
- **RUVSON:** the catalogue's meaning links are song-level. They are not line-level translation references; line-level semantic alignment remains `UNKNOWN`.
- **Alignment:** Argos does not provide token/segment alignment through this adapter; alignment remains explicitly absent. OPUS-MT provides only line-level Unicode-codepoint spans, not semantic alignment.
- **Model license:** the Argos ru→en package metadata has no license declaration. OPUS-MT declares CC-BY-4.0; attribution is required. Neither statement alone establishes production deployment readiness.
- **MetricX:** its adapter remains contract-tested only; both live runs exercise actual COMET inference, not MetricX inference.
- **Production deployment:** the engine is a real local NMT backend, but operational hosting, throughput, language-pair selection and broader quality benchmarking remain separate validation work.

## External implementation/model references

- Argos Translate official documentation: https://argos-translate.readthedocs.io/en/latest/
- Argos Translate upstream: https://github.com/argosopentech/argos-translate
- Argos package index: https://github.com/argosopentech/argospm-index
- OPUS-MT Russian→English model and CC-BY-4.0 model card: https://huggingface.co/Helsinki-NLP/opus-mt-ru-en
- COMET upstream: https://github.com/Unbabel/COMET
- Selected reference-free QE model card and Apache-2.0 license: https://huggingface.co/Unbabel/wmt20-comet-qe-da

**Technical integration acceptance:** VERIFIED for two local ru→en engines and two actual COMET inferences on the same immutable source. Both workflows succeeded; both artifacts were downloaded; source/output/model hashes were checked; Discipline verification and the 12-record Nemoy chain plus independent statement hash check succeeded. The comparison explicitly held OPUS-MT for human review and did not auto-select an engine. **Semantic-quality acceptance remains OPEN:** COMET scores are not truth verdicts, both outputs contain different counterexamples, RUVSON line-level alignment is UNKNOWN, Argos package licensing is UNKNOWN, and no production human session/UI exists.


## USE-056 track 64 continuation (2026-12-08)

The live workflow now selects `USE_LIVE_SONG_NUMBER=64` and pins the exact RUVSON lyrics (`5334178d6cead4038eaa9e90c0b534595cb4a3c7`), Discipline (`28f353e9c98ea493529e25e3af18902d39c0e299`) and Nemoy (`3dc3f524fafbe35f20ecdfe093f216fda16aa2f5`) peer commits. The test asserts the canonical track-64 source SHA-256 before running both real translation backends and COMET inference. The old registry-file SHA pin is removed because the immutable peer commit plus per-track source/LRC hashes are the reproducible provenance boundary; the adapter still verifies the exact registered track assets. This run's test-harness choice is not a production human session. ReviewPackage/HumanChoice live roundtrip and independent semantic mutation audit remain outstanding.
