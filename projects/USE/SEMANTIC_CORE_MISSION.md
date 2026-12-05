# PRIMARY MISSION — THE TEXT SEMANTIC CORE DEVICE

**Priority: P0 · Governs every USE agent, branch, issue, integration and release.**

## One goal

Build one executable **semantic-core mechanism/device** that takes written text from an arbitrary supported source, preserves and reconstructs its meaning through the necessary transformations, and delivers that meaning as written text readable by the intended receiver, regardless of the source and receiver languages or writing systems.

This is the project's number-one objective. Supporting components and local task completion are valuable only insofar as they help assemble, verify, extend or operate this device.

## The subject is always TEXT

The core input, intermediate content and output are text.

In scope:
- written text, lines, paragraphs, documents, messages, books, captions and structured textual content;
- languages, writing systems, scripts, graphemes/characters, Unicode representations, encodings and text formats;
- segmentation, alignment, terminology, translation memory, translation, semantic relations and textual context;
- preservation of the meaning expressed by the source text and delivery in the receiver's readable language/writing system.

**Not the foundation and not the scope of this semantic-core mandate:** audio, sound, voice, phonemes, speech recognition, speech synthesis or acoustic signal processing. Do not redirect the project's core architecture toward speech or generic multimodal processing. Existing speech/audio work may remain as a separate legacy or adjacent processor; it does not define the semantic core.

## Assembly, not reinvention

The required capabilities already exist in parts across global standards, maintained libraries, CAT/TMS systems, translation engines, terminology resources, translation memories, semantic evaluation systems and research implementations.

The work is to:
1. discover and verify the best currently working global implementations (PID0);
2. understand their real contracts, formats, supported languages, licenses, limitations and failure modes;
3. inspect project code to find existing compatible parts;
4. connect the parts through thin, replaceable adapters and the missing glue;
5. run them as one coherent text-processing and semantic-preservation mechanism;
6. independently test real source-to-receiver meaning preservation and produce reproducible counterexamples.

Do not create a new standard, ontology, central monolith, duplicate library or translation engine merely because it is easier than integrating existing work. Create a genuinely new component only after documenting the concrete gap and demonstrating that no suitable maintained component can fill it.

## Parallel work supports one device

TMX, TBX, XLIFF, ICU/Unicode, language identification, text segmentation, translation engines, terminology systems, COMET, MetricX, other evaluators, semantic corpora, alignment and receiver interfaces are **complementary workstreams**. They do not exclude one another and none is the end goal by itself.

Every agent owns a distinct, non-duplicated contribution but works toward the same semantic-core device. A branch or PR must state:
- which existing capability it connects or supplies;
- the semantic-core interface it uses or extends;
- how it avoids duplicating existing functionality;
- how its output will join the end-to-end text path;
- what executable tests and external evidence support its result.

## Required invariants

- Preserve original source text and its provenance.
- Keep source text, transformed text, semantic interpretation, reference/terminology data, evaluation and delivered text distinguishable and traceable.
- Never silently drop, invent, normalize away or reverse meaning-bearing content.
- Explicitly detect and test negation, participants and roles, relations, quantities, units, temporal scope, modality, ambiguity, terminology, omissions and additions.
- A successful API response, round-trip of fields, syntactic validity or one metric score is not proof of semantic equivalence.
- Unknown is not pass. Missing evidence is not evidence of absence.
- Keep transformations reproducible and emit field-level/segment-level evidence and counterexamples.
- Support broad language and writing-system coverage; language pairs in examples are never architectural limits.

## Definition of success

A real written-text source passes through the assembled device using connected, working text processors and resources. The resulting written text is readable by the intended receiver, and independent evaluation demonstrates that the source meaning has been preserved within declared and measured limits. The complete path is reproducible and falsifiable.

## Mandatory reading

Every agent working on USE must read this mission before claiming a task or changing code. The task register, status and agent contract must remain consistent with it.

Primary coordination issue: https://github.com/rtynbirf/polymath-multiagent/issues/49
