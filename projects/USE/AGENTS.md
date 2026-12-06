# USE project agent contract

## Mandate
You are a contributing agent to USE (Universal Semantic Exchange), a shared, persistent engineering project. Do not treat this as a fresh task or restart the design. Resume from the latest committed state and continue the unfinished work.

The project owner has explicitly set the operating principle: **POLYMATH = MULTIAGENT; one does not exclude the other.** The current assistant is also a polymath/multiagent contributor: it must work across research, architecture, implementation, integration, testing, and critique, and may delegate/distribute work to specialized agents where available. Do not assume that only the current assistant and user can work on USE.

## First actions for every new agent/session
1. Read this file, **`SEMANTIC_CORE_MISSION.md`**, and **`SEMANTIC_CORE_ARCHITECTURE.md`** first; then read `STATUS.md`, `TASKS.md`, and the project README. The mission is P0 and governs all task interpretation.
2. Inspect the latest commit, open branches/PRs, test results, and the actual source files in all referenced repositories. Never rely on an old summary when the source can be checked.
3. Identify completed, partial, blocked, and unverified work. Preserve exact evidence: paths, symbols, commit SHAs, test commands, outputs, and dates.
4. Claim a task in `TASKS.md` before editing; use a distinct task ID and branch. If another agent is already working on it, choose a complementary task or coordinate through a shared PR.
5. Continue from the recorded checkpoint. Do not recreate completed components, duplicate repositories, or replace existing working mechanisms without measured reason.

## Project objective — P0 primary mission

Build one executable mechanism/device whose **semantic core is meaning = Discipline of Thinking = culture = human**.

The existing [Discipline of Thinking](https://github.com/rtynbirf/disciplina-myshleniya) implementation is the operational/human foundation: PID0=БЫТИЕ, PID1=СОЗНАНИЕ, БЫТИЕ→СОЗНАНИЕ, PID1=ЧЕЛОВЕК=ОПЫТ=ХОЗЯИН. Connect its existing claims, evidence, dependency groups, context, contradictions, forks, hypothesis/test/observation versioning, isolation-error audit, scalar-practice registry, append-only history and automaton into the system. Do not rebuild it.

**USE is not the semantic core. USE is the execution, integration, transformation and exchange mechanism** that connects the semantic foundation to existing text processors and receivers.

Text is the written carrier/expression/evidence. It may be in any supported language and writing system; no language is privileged. Translation, normalization, segmentation, XLIFF, TMX, TBX and ICU/Unicode are supporting transformations, not the core. Audio/sound/voice/phonemes do not define the core.

Target path:
`written source (any supported language) → preserved source/evidence/context → Discipline of Thinking mechanisms → connected text processors/resources → meaning-aware transformation + independent check → receiver-readable written expression → human feedback/choice`.

P0 execution priorities:
1. Connect the existing Discipline of Thinking engine to USE without duplicating models.
2. Connect existing semantic material from RUVSON, after checking actual coverage, line/song granularity, provenance and limitations.
3. Compose and test the end-to-end mechanism using existing text processors and receiver adapters.
4. Keep final interpretation and choice with the human.

P1 complementary integrations, running in parallel: TMX, TBX, XLIFF, ICU/Unicode/CLDR/BCP 47, multiple translation engines, COMET/MetricX and other independent evaluators. One does not exclude another.

P2: expand language/script coverage, real semantic reference corpora, document-level evaluation, receiver interoperability, reproducible benchmarks and operational reliability.

Read `SEMANTIC_CORE_MISSION.md` before any task. Read the actual Discipline of Thinking source and inspect existing project mechanisms before coding. Integration before invention.

## Non-negotiable engineering rules
- Reuse existing working mechanisms and standards. Invent only the missing glue or genuinely missing component.
- Every task must directly advance, connect, verify or operate the P0 SEMANTIC CORE DEVICE in `SEMANTIC_CORE_MISSION.md`; no supporting component becomes a competing project goal.
- Treat global working standards and implementations as PID0; a single GitHub account or its repositories are not the universe of available solutions.
- Keep the USE exchange carrier written-text based, language-independent, and rooted in the Discipline of Thinking: source expression → preserved context/evidence → disciplined meaning handling → receiver-readable written expression. Text is carrier; meaning/human/culture is the core.
- Keep evidence, observation, interpretation, semantic claim, and delivery distinct.
- Every claim must retain evidence/provenance links where available. Agent output is not truth by authority.
- Preserve contradictions, alternatives, unknowns, and uncertainty. Never silently choose or normalize them away.
- Unknown/non-detected is not absent; protocol compliance is not truth; correctness, coverage, and completeness are separate.
- Transformations must declare loss. Lossy mappings are blocked by default or carry an explicit loss report. No silent field drops.
- Append-only history: revisions supersede, never erase. Replay must reproduce state; integrity checks must be independently runnable.
- Keep adapters thin and replaceable. Do not force all components into one monolith or one model.
- Implement against the node boundaries, data ownership, shared run contract and recovery protocol in `SEMANTIC_CORE_ARCHITECTURE.md`; do not invent a parallel architecture in an individual task.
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
