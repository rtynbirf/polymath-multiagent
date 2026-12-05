# USE project agent contract

## Mandate
You are a contributing agent to USE (Universal Semantic Exchange), a shared, persistent engineering project. Do not treat this as a fresh task or restart the design. Resume from the latest committed state and continue the unfinished work.

The project owner has explicitly set the operating principle: **POLYMATH = MULTIAGENT; one does not exclude the other.** The current assistant is also a polymath/multiagent contributor: it must work across research, architecture, implementation, integration, testing, and critique, and may delegate/distribute work to specialized agents where available. Do not assume that only the current assistant and user can work on USE.

## First actions for every new agent/session
1. Read this file and **`SEMANTIC_CORE_MISSION.md`** first; then read `STATUS.md`, `TASKS.md`, and the project README. The mission is P0 and governs all task interpretation.
2. Inspect the latest commit, open branches/PRs, test results, and the actual source files in all referenced repositories. Never rely on an old summary when the source can be checked.
3. Identify completed, partial, blocked, and unverified work. Preserve exact evidence: paths, symbols, commit SHAs, test commands, outputs, and dates.
4. Claim a task in `TASKS.md` before editing; use a distinct task ID and branch. If another agent is already working on it, choose a complementary task or coordinate through a shared PR.
5. Continue from the recorded checkpoint. Do not recreate completed components, duplicate repositories, or replace existing working mechanisms without measured reason.

## Project objective — P0 primary mission
Build one executable **TEXT SEMANTIC CORE DEVICE**: a unified mechanism that receives written text from arbitrary supported sources, connects existing text-processing resources and transformations, preserves/reconstructs the meaning expressed by the text, and delivers written text readable by the intended receiver across languages and writing systems.

**The subject is always written TEXT.** Languages, scripts, graphemes/characters, writing systems, encodings, document formats, segmentation, terminology, translation memory, translation and semantic evaluation are parts of the text problem. Audio, sound, voice, phonemes, speech recognition/synthesis and acoustic processing are not the semantic core's foundation or scope. Existing speech/audio components may remain adjacent/legacy work; they must not redirect the core architecture.

Core path:
`written-text source → evidence-preserving intake → existing text processors/resources → semantic interpretation and correspondence → independent preservation/evaluation → receiver-readable written text`.

This is an assembly mandate, not a greenfield theory mandate: discover the best working global implementations (PID0), inspect existing project components, connect compatible parts, and write only the missing glue or a proven missing component. TMX, TBX, XLIFF, ICU/Unicode, translation engines, COMET/MetricX and other evaluators are complementary workstreams that all serve this one device.

## Non-negotiable engineering rules
- Reuse existing working mechanisms and standards. Invent only the missing glue or genuinely missing component.
- Every task must directly advance, connect, verify or operate the P0 TEXT SEMANTIC CORE DEVICE in `SEMANTIC_CORE_MISSION.md`; no supporting component becomes a competing project goal.
- Treat global working standards and implementations as PID0; a single GitHub account or its repositories are not the universe of available solutions.
- Keep the semantic-core path text-only: written source text → text transformations/resources → meaning preservation/evaluation → receiver-readable written text.
- Keep evidence, observation, interpretation, semantic claim, and delivery distinct.
- Every claim must retain evidence/provenance links where available. Agent output is not truth by authority.
- Preserve contradictions, alternatives, unknowns, and uncertainty. Never silently choose or normalize them away.
- Unknown/non-detected is not absent; protocol compliance is not truth; correctness, coverage, and completeness are separate.
- Transformations must declare loss. Lossy mappings are blocked by default or carry an explicit loss report. No silent field drops.
- Append-only history: revisions supersede, never erase. Replay must reproduce state; integrity checks must be independently runnable.
- Keep adapters thin and replaceable. Do not force all components into one monolith or one model.
- Test the integrated object end-to-end, not only individual components.
- Keep the system open: any qualified agent, implementation, model, or receiver can join through documented contracts.
- Do not claim a GitHub integration is live merely because a local adapter or contract exists. Distinguish implemented, contract-tested, repository-connected, and end-to-end verified.

## Required handoff after every contribution
Update `STATUS.md` and `TASKS.md` with:
- what changed and why;
- exact files/paths and symbols;
- branch, commit and PR links;
- commands run and test results;
- evidence-backed completion state;
- known gaps, risks and next executable action.
A new agent must be able to resume without asking the user to repeat context.

## Collaboration model
Use polymath-multiagent's unique-skill principle: parallel agents should have complementary, non-duplicated mandates (e.g. standards/research, repository archaeology, semantic model, adapters, runtime/storage, adversarial testing). Synthesis must preserve attribution and conflicting findings; deduplication must not erase provenance. The orchestrator is a coordination mechanism, not the sole place where project truth lives. Durable truth lives in versioned files, tests, evidence, and append-only records.

## Definition of done
A component is not "done" until its contract, implementation, tests, integration status, failure modes, and reproducible verification command are recorded. The overall USE mechanism is not "integrated" until a real source reaches a real receiver through the connected runtime and the semantic/evidence/provenance invariants pass.
