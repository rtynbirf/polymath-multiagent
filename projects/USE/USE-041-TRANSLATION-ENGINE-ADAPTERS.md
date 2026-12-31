# USE-041 — Real text translation-engine adapters

Date: 2027-01-01 · Agent: Z.ai · Branch: `feat/use041-translation-adapters` · Issue: #47

Adapters are pluggable processors, not the architecture. This document records
what the two real engines actually cover, what they really produced on the
golden control pair, and where every claim stops. Mission connection: the
adapters enter the common text path through the USE-031
`ServerTranslationProcessor` behind the USE-017 Processor contract; the
semantic core remains meaning = Discipline of Thinking = culture = human; no
translation output is treated as meaning-equivalence.

## Adapter contract (existing, unchanged in shape)

`prototype/use/translation_server.py` (USE-031) + `prototype/use/translation_backends.py`
(USE-053, extended by USE-041):

- `TranslationBackend` Protocol: `backend_id` + `translate(text, *, source_language, target_language) -> BackendTranslation`.
- `BackendTranslation` now carries `provenance` (engine/model/version/settings), copied verbatim into `quality.engine_provenance` of the derived evidence. Provenance is origin, never correctness: `semantic_quality` stays `not_independently_assessed` unless a backend reports real metrics.
- `ServerTranslationProcessor(..., timeout_seconds=N)` (optional): the backend runs in a daemon worker; on expiry an honest `TimeoutError` propagates, the pipeline records `transformation.failed` (`error_type: TimeoutError`), no derived evidence is created. The engine thread itself cannot be cancelled — this is stated in the error message, not hidden.
- Unavailable engines fail loudly (RuntimeError) and the pipeline records the refusal (`transformation.failed` with error type and message): never a fake translation, never silence.
- Source bytes and target bytes are preserved byte-for-byte in the CAS; the source payload is data, never instructions.
- `FixtureTranslationBackend` (fixture mode): replays recorded target bytes for exact `(source_language, target_language, text)` keys; its provenance always declares `engine: fixture-replay` and never claims a real engine identity; unmatched sources fail loudly ("never guesses").

## Engines compared

| Criterion | Argos Translate (`ArgosTranslateBackend`) | Helsinki-NLP OPUS-MT (`HelsinkiNlpMarianBackend`) |
|---|---|---|
| Kind | self-hosted local library (CTranslate2) | self-hosted local transformer (MarianMT via transformers/torch CPU) |
| Library license | MIT (library); **model package license UNKNOWN** (M-23) | library Apache-2.0/LGPL components; models per model card: ru→en CC-BY-4.0, en→es Apache-2.0 |
| Coverage | per installed `.argosmodel` package (direct pairs from the package index) | one pinned model = one declared pair; pair cross-checked against the model id when it encodes one direct pair |
| Quality evidence | none bundled; only external evaluators (COMET/MetricX, USE-048) | model-card benchmarks (en→es: BLEU 54.9 / chr-F 0.721 on Tatoeba-test, 31–39 BLEU on newstests); no claim transferred to our outputs |
| Privacy/deployment | fully offline after package install; no keys, no network calls at translation time | fully offline after model download; no keys, no network calls at translation time |
| API stability | local Python API pinned per release (1.11.0 in CI) | local pinned `transformers==4.46.3`, torch 2.6.0+cpu (M-22) |
| Rate limits | none (local) | none (local) |
| Reproducibility | exact package version + SHA-256 recorded in `backend_id`/provenance | immutable revision + model-tree SHA-256 + generation settings recorded; beam search deterministic (verified by repeat run) |

No vendor is hardcoded: both backends are constructed from explicit parameters
and are interchangeable behind the same Protocol. No online/keyed API is
bundled by this repository.

## Capability discovery and matrix

```python
from use import (
    argos_installed_pairs,          # direct pairs installed in local Argos
    marian_model_languages,          # (src, tgt) encoded in an opus-mt model id, else None
    translation_capability_matrix,   # pair -> [backend_id...] for configured backends
)
```

- `argos_installed_pairs()` enumerates installed Argos packages (direct pairs only). An unavailable engine raises; it never returns an empty list.
- `translation_capability_matrix(backends)` maps each direct pair (`"en->es"`) to the backend ids configured for it. The matrix says nothing about quality and never implies pivots; `marian_model_languages("Helsinki-NLP/opus-mt-mul-en")` is `None` (a collection is not a pair).
- Matrix format: `use.translation-capability-matrix/1`.

### Pairs actually exercised in this repository

| Pair | Argos package (pinned) | Marian model (pinned revision + tree SHA-256) |
|---|---|---|
| ru→en | `translate-ru_en` 1.9 (USE-053 live run) | `Helsinki-NLP/opus-mt-ru-en` @ `fbd6dc73…61961a` (USE-053 live run) |
| en→es | `translate-en_es` 1.0 — **package exists, engine load blocked** (boundary below; recorded as an honest refusal in the live run) | `Helsinki-NLP/opus-mt-en-es` @ `49bb1e36b5aa78a5230b929667af95b4a4b66201`, tree sha256 `fdcf0881896770d1ac68b03fd2f7921d17458cd13187c5e90071ac46ed13ab8c` |
| es→en (supplementary attempt) | `translate-es_en` 1.9 — **no embedded SBD model**; stanza fallback hits the same safe-load boundary; recorded refusal | — |

All other directions are uncovered by this repository's configured backends
(absent in the matrix = not configured, not impossible).

**Discovered boundary (2027-01-01, live workflow):** the only en→es Argos
package in the package index is `translate-en_es` **1.0** (2021-era,
`argos_version 1.0`). Its embedded stanza tokenizer is a legacy
non-zipfile checkpoint that `torch.load(weights_only=True)` — the default and
required safe mode since PyTorch 2.6 — refuses to load. Bypassing safe load is
forbidden by house rule (M-22), so the en→es direction is recorded as an
honest engine refusal (`engine_status: UNAVAILABLE` with the exact error in
the `use-live-argos-en-es` artifact), never faked and never silenced. The
es→en 1.9 package ships no embedded sentence-boundary model either — its
stanza fallback checkpoint is refused by the same safe-load boundary (also
recorded as a refusal). The Argos direction proven live in CI on this
workflow is ru→en 1.9 (embedded MiniSBD; the `live-translation-inference`
job translates real RUVSON text on every run and stayed green on this PR
head).

## Real recorded outputs — golden control pair (EN→ES)

Source (USE-031 golden control pair, negated proposition):

> `Alice did not send three items to Bob.` (sha256 of UTF-8: `0472a02a56…` — exact hash in the run manifests)

- **Helsinki-NLP OPUS-MT en→es** (live run 2027-01-01; deterministic — two
  consecutive runs produced identical bytes; the live workflow run
  `53020832743` on the branch head reproduced the same output and sha256
  independently of the local run):

  > `Alice no envió tres artículos a Bob.`
  > output sha256 `d571c15a8b25377ce979b9739d92dea4d8794ca02935157a64d666750d58008a`;
  > backend_id `helsinki-nlp-marian/Helsinki-NLP/opus-mt-en-es@49bb1e36…a4b66201:sha256=fdcf0881…ab8c:en->es:beams=6:max_new_tokens=128`

- **Argos Translate en→es**: package 1.0 pinned, downloaded and installed;
  engine load refused by the torch>=2.6 safe-loading boundary — recorded as
  an honest `UNAVAILABLE` refusal with the exact error in the live artifact
  (`argos-run.json`). No fake en→es Argos output exists in this repository.

- **Argos Translate es→en** (supplementary attempt, package 1.9, same light
  job): recorded as an honest `UNAVAILABLE` refusal — the package has no
  embedded SBD model and its stanza fallback checkpoint is refused by
  torch>=2.6 safe loading (`argos-es-en-run.json`). The live-proven Argos
  direction in CI is ru→en (existing `live-translation-inference` job).

Observation (not a correctness certificate): the recorded Marian output
happens to carry the negation (`no`) and the quantity (`tres`) of the source.
This is a recorded observation about one sentence, not evidence of semantic
preservation in general.

## Two-engine comparison (live, opt-in)

`test_live_engine_comparison.py` (gated by `USE_LIVE_ARGOS_EN_ES` /
`USE_LIVE_MARIAN_EN_ES`) translates the golden pair on both real engines
through the same pipeline where the environment allows, records outputs,
hashes, provenance and capability snapshots (an engine that cannot load is
recorded as an honest refusal with the exact error — never faked, never
silenced), and writes a `use.live-engine-comparison/1` manifest with
`selection: NO_ENGINE_SELECTED_BY_SYSTEM`. No engine is selected by score or
by system decision; human review keeps the final choice.

## Tests

- Offline (always run, deterministic): `tests/test_translation_engine_adapters.py`
  (28 tests: capability discovery incl. honest unavailability, matrix, timeout,
  provenance, byte-for-byte preservation, fixture mode, golden-pair fixture)
  plus 3 new pair-generalization tests in `tests/test_helsinki_marian_backend.py`.
  Engine libraries are never imported by default; "library missing" paths are
  forced deterministically via `sys.modules` pinning.
- Opt-in live: `tests/test_live_engine_comparison.py` (excluded from unit CI;
  run by the live workflow). The pre-existing `tests/test_live_translation_inference.py`
  (ru→en + COMET genealogy) is unchanged.

## Boundaries and UNKNOWNs

- Only the pairs above are covered by configured backends; everything else is
  UNKNOWN/not configured. No pivot translation is implied or performed.
- A successful engine response is never treated as correctness: without an
  independent evaluator run, `semantic_quality` stays `not_independently_assessed`.
- The en→es comparison run applies no independent QE metric (COMET runs only in
  the ru→en live job); the comparison manifest records output bytes and hashes only.
- Argos model package license remains UNKNOWN (M-23); Argos ru→en/en→es outputs
  carry provenance, not deployment clearance.
- The timeout releases the pipeline but cannot cancel an in-process engine
  thread; the possibility is recorded in the failure message.
- Fixture mode replays recorded bytes; it is not engine behaviour and never
  claims a real engine identity.
