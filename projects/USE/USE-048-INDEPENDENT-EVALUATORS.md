# USE-048 — independent COMET and MetricX evaluators

## Implemented adapters

`use.evaluators.CometEvaluator`
- Lazy-loads `unbabel-comet`; the core USE install does not download model weights.
- Supports reference-based COMET models such as `Unbabel/wmt22-comet-da`.
- Supports reference-free COMET-Kiwi models when `reference_free=True`.
- Returns the model-native segment score, direction, model ID/digest, language-pair
  context and available metadata/error spans.
- Language coverage defaults to UNKNOWN unless an independently checked coverage
  declaration is supplied; upstream COMET warns that uncovered language pairs
  can produce unreliable results.
- Requires explicit `reference_text` for reference-based models; it never
  substitutes a RUVSON meaning formulation as a translation reference.

`use.evaluators.MetricXEvaluator`
- Calls the upstream `metricx24.predict` or `metricx23.predict` module through
  the documented JSONL CLI contract.
- Supports MetricX-24 hybrid reference-based and QE modes.
- Supports MetricX-23 reference-based and QE input schemas.
- Returns the model-native error score and preserves `lower_is_better`.
- Uses temporary input/output files and checks process status, output shape and
  numeric prediction before accepting a result.

Both adapters:
- implement the coordinator evaluator interface;
- are lazy/optional and can be contract-tested without downloading models;
- preserve separate evaluator records; scores are never averaged or promoted
  to semantic truth;
- reject invalid UTF-8 rather than silently coercing text.

## Official upstream interfaces inspected

- COMET: `https://github.com/Unbabel/COMET`
  - Python API: `download_model()`, `load_from_checkpoint()`,
    `model.predict([{src, mt, ref}], ...)`.
  - Reference-free model family includes COMET-Kiwi.
  - XCOMET can additionally expose error spans.
- MetricX: `https://github.com/google-research/metricx`
  - CLI modules: `metricx24.predict` and `metricx23.predict`.
  - MetricX-24 uses source/hypothesis/reference; QE mode supplies an empty
    reference and `--qe`.
  - MetricX-23 reference-based mode uses hypothesis/reference; QE mode uses
    source/hypothesis.
  - MetricX scores are error scores in [0,25], lower is better. The upstream
    repository explicitly says it is not an officially supported Google
    product.

## Example

```python
from use import CometEvaluator, MetricXEvaluator, SemanticCoreCoordinator

evaluators = [
    CometEvaluator(model_id="Unbabel/wmt22-comet-da"),
    MetricXEvaluator(
        family="metricx24",
        model_name_or_path="google/metricx-24-hybrid-xl-v2p6",
    ),
]
# Pass explicit reference_text and language_pair through processor_context
# only when a genuine reference translation exists.
```

Reference-free example:
```python
CometEvaluator(
    model_id="Unbabel/wmt22-cometkiwi-da",
    reference_free=True,
)
MetricXEvaluator(
    family="metricx24",
    model_name_or_path="google/metricx-24-hybrid-xl-v2p6",
    reference_free=True,
)
```

## Model and truth boundary

The adapters do not download models at import time and do not claim a model has
been executed merely because an adapter is configured. Runtime installation,
model access, checkpoint identity, language coverage and hardware must be
available in the deployment. Set `model_digest` when a checkpoint digest is
known and independently verified.

COMET and MetricX are translation-quality estimators. Their outputs are
evaluator observations with different scales and directions, not proof that
meaning is preserved. The coordinator stores each record separately and leaves
the human/discipline decision distinct.


## Verification
The adapter contract suite covers reference-based COMET, reference-free COMET-Kiwi,
XCOMET metadata conversion, MetricX-23/24 input schemas, lower-is-better score
direction, required references and declared legacy encodings. It runs without
installing COMET or downloading MetricX checkpoints. On source-code commit
`c93dc4b1133ff5af15b578f4a7e772f373ae9692`, the complete USE suite passed
283 tests in both standard and peer-integration workflows. This verifies the
adapter contracts, not actual inference with heavyweight model checkpoints.
