# USE-057 — Evidence-bound semantic span audit

**State:** IN_PROGRESS · implementation slice · not a semantic-preservation verdict  
**Scope:** deterministic comparison of separately supplied source/target annotations.

## Why this exists

The existing `test_semantic_preservation_audit.py` is a test-owned oracle for the browser-ingress and receiver pipeline. It checks preservation of structured claim fields and deliberately mutated values, but it does not yet provide a reusable comparator over exact source and target text spans. USE-057 adds that narrow evaluator contract; it does not replace the existing audit or create another semantic store.

## Contract

Implementation: `prototype/use/semantic_audit.py`.

- `SpanRef` binds a span to an exact artifact ID, UTF-8 artifact SHA-256, Unicode-codepoint offsets, and quote SHA-256.
- `AnnotationSet` records an immutable annotation reference, artifact identity/hash, annotator, method, declared coverage, and proposition annotations.
- `Proposition` carries a caller-supplied cross-text proposition ID and the annotated dimensions: event, relation, participants/roles, polarity, modality, quantities/units, and temporal fact.
- `audit_annotations()` compares only those explicit annotations and emits field-level findings with source/target span refs. When both sides refer to the same artifact identity and bytes, differing spans for a shared proposition produce `span_alignment: UNKNOWN` rather than a silent PASS; the comparator cannot decide whether the boundary difference is harmless or changes the evidence.

The shared `proposition_id` is an explicit cross-text alignment supplied by the annotation process. This module does not infer that alignment or establish a universal ontology.

## Verdict rules

- `PASS`: both sides explicitly annotate the same value for a dimension.
- `FAIL`: both sides annotate different values, or a proposition is absent from the other side's annotation whose coverage is declared `COMPLETE`.
- `UNKNOWN`: either side leaves a dimension unspecified; missing/additional propositions cannot be established because the opposite annotation is not declared complete; either annotation set has incomplete coverage; or there are no propositions to compare.
- Overall verdict: `FAIL` dominates; otherwise `UNKNOWN` dominates; only all-PASS findings yield `PASS`.

Artifact and span hashes are verified before comparison. A source annotation cannot be compared against itself by reusing the same annotation ID/reference.

## Explicit non-claims

- No NLP/LLM parser or automatic semantic extraction is implemented here.
- A declared `COMPLETE` coverage value is an annotation claim, not independently verified coverage; the report labels this boundary.
- Different annotator IDs or annotation references do not prove statistical or methodological independence. The report always says `NOT_ESTABLISHED_BY_THIS_COMPARATOR`.
- A matching frame is agreement between supplied annotations, not proof that either annotation is true.
- No RUVSON line-level gold labels are invented. The current RUVSON catalogue remains song-level; USE-056 must supply traceable span annotations before a real track64 semantic verdict can be produced.
- This slice is not yet wired into the live USE-056 coordinator, ReviewPackage, or Singulyar HumanChoice roundtrip.

## Reproduction

From `projects/USE/prototype`:

```bash
python -m unittest discover -s tests -p 'test_semantic_audit.py' -v
```

The focused suite exercises negation loss, participant-role swaps, quantity/unit drift, relation/modality/time changes, additions, omissions, incomplete coverage, missing dimensions, exact artifact/span hash binding, Unicode-codepoint offsets, and self-comparison rejection.
