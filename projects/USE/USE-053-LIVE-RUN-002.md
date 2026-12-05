# USE-053 live run 002 — two real ru→en engines, two COMET inferences

**Workflow:** [GitHub Actions 47563927229](https://github.com/rtynbirf/polymath-multiagent/actions/runs/47563927229)  
**Evidence artifact:** `use-live-translation-comet-evidence`  
**Artifact ID:** `15951382047`  
**Artifact ZIP SHA-256:** `06c70aeecfb06bbd05b59842324b7c82e26f6f6fa2b8c1a39c5d7d22268850c4`  
**Source run:** `USE-LIVE-ARGOS-COMET-1a3e8770c452`  
**Comparison run:** `USE-LIVE-MARIAN-COMET-1a3e8770c452`

## Verdict

The workflow succeeded. Two distinct real local NMT engines translated the same registered RUVSON written source. The same pinned COMET-QE model performed actual inference on each output. Both outputs, model identities, hashes, decisions and witness records are retained.

**No engine was selected automatically.** Argos was accepted only by an explicit test-harness callback to exercise the receiver path. The OPUS-MT result was explicitly held for human review and was not delivered. Neither callback is a production human session.

Semantic preservation remains **UNKNOWN / NOT PASSED**.

## Immutable source

- Repository: `rtynbirf/ruvson-lyrics`
- File: `download/02_Цени_моменты_ЧИСТОВИК.txt`
- Encoding: UTF-8
- Bytes: `2964`
- SHA-256: `1a3e8770c452eb47f4955e31312307049a005d9f83cf1ad20e7a9017b11f3aed`
- Registry SHA-256: `4a74da5a274eb35f5d2eb2acd685fcbf7496b471d6553f0b3dc008357ae47640`

## Two real translation engines

| Field | Argos Translate | Helsinki-NLP OPUS-MT |
|---|---|---|
| Engine | Argos Translate 1.11.0 | Transformers MarianMT |
| Direction | ru→en | ru→en |
| Model | `translate-ru_en` v1.9 | `Helsinki-NLP/opus-mt-ru-en` |
| Revision | package version 1.9 | `fbd6dc73284f95536648512cc21d57f19191961a` |
| Model/package SHA-256 | `e9ba8bf722d10a4a4c39f74289d5938fd47eac08dbe4ed0afd22d89445a5c3ac` | `d1c3e4b424d0052d9fd27aeec91b0d6a2f0228dbd11392b52d3a62cece96f15e` |
| Declared license | UNKNOWN in package metadata | CC-BY-4.0 |
| Output bytes | 2,023 | 2,087 |
| Output SHA-256 | `19aeb9abcd5135ecd461582c406ec38fb786b081ce9afd59e927701c05ccaff4` | `b019383136f95cc614ae261defdcd9701ee692918e7cbc6e35f833de64897cd4` |
| Alignment | absent | line-level Unicode-codepoint spans; structural only |

Argos package metadata does not declare a license. Treat that package's deployment clearance as UNKNOWN. OPUS-MT declares CC-BY-4.0 and requires attribution. The model and runtime revision are pinned in the artifact.

## Actual independent COMET inference

Same model, same immutable source, two distinct candidate outputs:

| Candidate | COMET model-native raw score |
|---|---:|
| Argos | `-0.4543079435825348` |
| Helsinki OPUS-MT | `-0.5138712525367737` |
| Difference (Argos − OPUS-MT) | `+0.05956330895423889` |

Evaluator provenance:
- Model: `Unbabel/wmt20-comet-qe-da`
- COMET library: `2.2.7`
- Mode: reference-free QE
- Model SHA-256: `05d892bf4a3e34b9a4de239109387d43107b2a8c55ad34b73a929ca6c1ede24e`
- Score direction: higher is better
- Scale: unbounded and noisy; use only as a within-model ranking signal, not an absolute threshold.

The score ranks Argos above OPUS-MT on this one input. It does **not** establish that Argos preserves meaning better. The model is not a truth oracle, and the outputs contain different defects.

## Preliminary source/target counterexamples

These observations are deliberately not promoted to automatic truth labels:

| Source phrase | Argos | OPUS-MT | Review finding |
|---|---|---|---|
| «Цени моменты, их не поставить на повтор» | “do not put them on repeat” | “don't bet on them again” | Argos preserves the repeat concept more closely; OPUS changes it to betting. |
| «Цени того, кто рядом» | “who is next” | “who's around” | OPUS better preserves proximity; Argos shifts toward sequence/order. |
| «И если силы на исходе и мрак стоит стеной» | “the darkness and the darkness are on the wall” | “the forces are running out and the darkness is standing on the wall” | OPUS preserves more propositions; Argos omits the strength-running-out clause and duplicates darkness. |
| «Твой путь не на бумаге, он выбит на руках» | “it's in your hands” | “it's out of your hands” | Both lose or reverse the source image; requires context-aware human interpretation. |
| «Припев» | “Singer” | “The chorus” | OPUS is more appropriate. |
| «Аутро» | “Outro” | “Aumorrow” | Argos is more appropriate. |

The examples show why neither one aggregate COMET score nor one engine can be declared correct. A stronger evaluator/selection mechanism must preserve span-level counterexamples, context and uncertainty.

## Evidence genealogy

- Source hash checked against the RUVSON registry before processing.
- USE recorded exact source bytes and a separate output evidence item for each engine.
- Discipline linked both runs to the same source hash and the two RUVSON song-level meaning units `I-01` and `I-02`.
- Both positions remain `UNKNOWN`; line-level semantic alignment remains `UNKNOWN`.
- COMET evaluation records bind each score to the exact source/output hashes and pinned evaluator model.
- Argos test-harness decision selected its output only to exercise the delivery path; receiver recorded the exact output evidence and hash.
- OPUS-MT test-harness decision was `hold-for-human-review`; selected output is null and delivery is null.
- Nemoy ledger has 12 records; chain valid; independent statement hash check true.
- Nemoy truth attestation is false; `all_mandatory_passed=false`; all five gates remain UNKNOWN.
- USE ledger contains 29 records; ledger verification true.
- Discipline store verification is `ok=true`.

## What is established

1. Two actual local translation engines can be connected through the same USE processor contract.
2. The coordinator can run actual COMET inference on each exact output.
3. The coordinator preserves separate source/output evidence, engine/model provenance, evaluator results and decisions.
4. The delivery gate can be exercised, and a separate candidate can be held without delivery.
5. The evidence genealogy survives both runs and is independently hash-checkable.

## What is not established

- No human production session approved either translation.
- No engine has passed semantic-preservation acceptance.
- Song-level RUVSON meanings do not provide line-level reference translations.
- OPUS-MT line spans are structural alignment, not semantic alignment.
- Argos model package license is UNKNOWN.
- MetricX inference has not been run.
- Throughput, service uptime, deployment packaging and broader language coverage have not been qualified.

**Next engineering target:** use the two outputs to build a traceable span-level semantic audit: source/target proposition anchors, relation/participant/negation/modality/quantity/time checks, omissions/additions, explicit UNKNOWN states and human adjudication. Retain both engines as alternatives; do not select by COMET score alone.
