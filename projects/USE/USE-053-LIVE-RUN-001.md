# USE-053 live run 001 — Argos ru→en + COMET-QE + D/R/N

**Run:** [GitHub Actions 47563072716](https://github.com/rtynbirf/polymath-multiagent/actions/runs/47563072716)  
**Evidence artifact:** `use-live-translation-comet-evidence`  
**Artifact ID:** `15951087609`  
**Artifact digest:** `sha256:72aad7dadcc2a756920eeac6764e0879bc940867128bd2c95ed1d6b630e3e6ed`  
**Run ID:** `USE-LIVE-ARGOS-COMET-1a3e8770c452`

## Verdict boundaries

| Layer | Result |
|---|---|
| Real Argos translation executed | PASS |
| Real COMET-QE model inference executed | PASS |
| USE source/output evidence and ledger | PASS |
| Discipline source/positions persisted and store verified | PASS |
| Human-decision gate exercised | PASS — test harness only |
| Receiver delivery path exercised | PASS |
| Nemoy witness chain and independent statement hash | PASS |
| Semantic preservation of the translation | **UNKNOWN / NOT PASSED** |
| Production human approval UI | NOT IMPLEMENTED |
| Line-level meaning alignment | UNKNOWN |
| MetricX real inference | NOT RUN |

The workflow success proves the integration path ran. It does **not** prove that the translation preserved meaning.

## Exact provenance

### Source
- Repository: `rtynbirf/ruvson-lyrics`
- File: `download/02_Цени_моменты_ЧИСТОВИК.txt`
- Encoding: UTF-8
- Bytes: `2964`
- SHA-256: `1a3e8770c452eb47f4955e31312307049a005d9f83cf1ad20e7a9017b11f3aed`
- Registry SHA-256: `4a74da5a274eb35f5d2eb2acd685fcbf7496b471d6553f0b3dc008357ae47640`

### Translation engine
- Processor: `use.server-translation`, `use.server-translation/1`
- Engine: Argos Translate `1.11.0`
- Direction: Russian → English
- Exact package: `translate-ru_en`, version `1.9`
- Package URL: https://argos-net.com/v1/translate-ru_en-1_9.argosmodel
- Package SHA-256: `e9ba8bf722d10a4a4c39f74289d5938fd47eac08dbe4ed0afd22d89445a5c3ac`
- Package license: **UNKNOWN from the Argos package metadata**. The package is community-contributed; a third-party Hugging Face mirror labels the artifact MIT, but that does not independently establish the upstream package/training-data rights. Do not treat this first baseline as deployment-cleared. See [Argos community model-license discussion](https://community.libretranslate.com/t/model-licenses-for-argos-translate/2442) and [the mirror model card](https://huggingface.co/TiberiuCristianLeon/Argostranslate/blob/87d203bb2f327468181aded3cfe89b2c57c5df70/translate-ru_en-1_9.argosmodel).
- Output evidence ID: `4edff72b-5f4c-4f4c-8a8e-dec8af8d5b07`
- Output bytes: `2023`
- Output SHA-256: `19aeb9abcd5135ecd461582c406ec38fb786b081ce9afd59e927701c05ccaff4`
- Token/segment alignment: absent; not fabricated.

### Independent evaluator
- Model: `Unbabel/wmt20-comet-qe-da`
- COMET library: `2.2.7`
- Model SHA-256: `05d892bf4a3e34b9a4de239109387d43107b2a8c55ad34b73a929ca6c1ede24e`
- Mode: reference-free QE
- Actual raw score: `-0.4543079435825348`
- Score semantics: unbounded/noisy; within-model signal only; no absolute threshold.
- Model card: https://huggingface.co/Unbabel/wmt20-comet-qe-da

The model card lists Russian and English among its covered languages. Pair-specific reliability is still UNKNOWN. The score is an evaluator observation, not a truth verdict.

## Evidence genealogy

1. Original source was hash-checked against the RUVSON registry.
2. USE ingested the exact source bytes as evidence `18cff715-09c5-43f3-90db-909cf585361a`.
3. Discipline recorded source `SRC-397af91fa981` and two song-level positions:
   - `I-01`: status UNKNOWN; line alignment UNKNOWN.
   - `I-02`: status UNKNOWN; line alignment UNKNOWN.
4. Argos produced derived evidence `4edff72b-5f4c-4f4c-8a8e-dec8af8d5b07`.
5. COMET evaluated the exact source/output pair; both hashes are present in its evaluation record.
6. The test harness explicitly selected the output. This is not a real production human session.
7. Receiver accepted the exact output evidence and recorded its SHA-256.
8. Nemoy wrote an 11-record chain. Chain verification and independent statement hash check succeeded.
9. USE ledger verification returned true; Discipline store verification returned `ok=true` with six events.

Nemoy did not attest truth: `truth_attested=false`; all five Nemoy gates remain UNKNOWN; `all_mandatory_passed=false`. This is the correct result for a registration snapshot, not a truth certificate.

## Translation audit — counterexamples for the next semantic stage

The produced English text is not accepted as semantically correct. The following source/output pairs are retained as review targets:

| Russian source | Argos output | Preliminary issue |
|---|---|---|
| «Цени того, кто рядом» | “Appreciate who is next” | “рядом” is reduced to “next”; relation/proximity may be changed. |
| «И если силы на исходе и мрак стоит стеной» | “And if the darkness and the darkness are on the wall” | Strength running out is lost; darkness is duplicated and the wall image is malformed. |
| «Твой путь не на бумаге, он выбит на руках» | “Your way is not on paper, it's in your hands” | “выбит на руках” is flattened to “in your hands”; the inscribed/earned trace is lost. |
| «Мы не кричим от боли, мы выгубили свет» | “We don't scream in pain, we've ruined the lights” | The source wording itself needs contextual review; the translation is not accepted as a stable interpretation. |

These are preliminary audit observations, not a completed semantic annotation. They must be linked to exact source spans, context and counterexample tests before any automatic verdict.

## What this run establishes

- A real local translation engine can be composed into USE Coordinator.
- The coordinator can run actual COMET model inference on the exact output.
- Source, processor package, evaluator checkpoint, output, D positions, human decision, delivery and Nemoy witness are all traceable.
- Unknown states and absence of alignment remain explicit.

## What it does not establish

- That Argos is an adequate final translator.
- That a negative COMET score maps to a particular semantic defect or absolute quality grade.
- That the two song-level RUVSON meaning units align to specific English lines.
- That a production user-facing human decision interface exists.
- That MetricX has run.

**Next acceptance target:** retain this run as the first real end-to-end baseline, add span-level source/target correspondence and adversarial semantic checks for negation, participants, relations, modality, quantities, time and omissions; compare another real translation engine on the same immutable source and evaluate both outputs with the same pinned COMET model. Do not select a winner from a single raw score.

## Follow-on engine comparison

A second, license-declared model is being added in parallel: [Helsinki-NLP/opus-mt-ru-en](https://huggingface.co/Helsinki-NLP/opus-mt-ru-en), pinned to revision `fbd6dc73284f95536648512cc21d57f19191961a` and declared CC-BY-4.0. Its line-level character spans are structural alignment only. A second real COMET inference and a hold-for-human-review decision are part of the comparison run; results are not yet included in this run-001 artifact.
