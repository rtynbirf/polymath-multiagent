"""USE ↔ polymath-multiagent integration.

Production path:
  PolymathOrchestrator.solve(task) → Synthesis
  → observations_from_synthesis (OBSERVATION_ONLY)
  → ingest_observations(use_runtime, …)
  → optional evidence-gated promotion via promote_observation_with_evidence
"""
from __future__ import annotations

from typing import Any, Sequence


def observations_from_synthesis(synthesis) -> list[dict]:
    out = []
    for report in synthesis.reports:
        for i, finding in enumerate(report.findings):
            out.append(
                {
                    "kind": "agent.finding",
                    "observation_id": f"{report.agent}:{report.skill}:{i}",
                    "agent": report.agent,
                    "skill": report.skill,
                    "content": finding,
                    "elapsed_seconds": getattr(report, "seconds", None),
                    "epistemic_status": "OBSERVATION_ONLY",
                    "promotion_requires_evidence": True,
                    "source_task": getattr(synthesis, "task", None),
                }
            )
    return out


def ingest_observations(use_runtime, observations: Sequence[dict]) -> list[dict]:
    recorded = []
    for obs in observations:
        recorded.append(use_runtime.add_observation(dict(obs)))
    return recorded


def promote_observation_with_evidence(
    use_runtime,
    observation_id: str,
    *,
    subject: str,
    predicate: str,
    object: Any,
    evidence_refs: list[str],
    polarity: bool = True,
    modality: str = "asserted",
    confidence: float | None = None,
):
    from use.core import Claim

    obs = None
    for o in use_runtime.observations:
        if o.get("observation_id") == observation_id:
            obs = o
            break

    claim = Claim.make(
        subject,
        predicate,
        object,
        polarity=polarity,
        modality=modality,
        confidence=confidence,
        evidence_refs=evidence_refs,
    )
    use_runtime.assert_claim(claim)
    use_runtime.ledger.append(
        "observation.promoted",
        {
            "observation_id": observation_id,
            "claim_id": claim.claim_id,
            "had_observation": obs is not None,
            "evidence_refs": evidence_refs,
        },
    )
    return claim


async def run_orchestrator_into_use(use_runtime, orchestrator, task: str) -> dict:
    synthesis = await orchestrator.solve(task)
    obs = observations_from_synthesis(synthesis)
    recorded = ingest_observations(use_runtime, obs)
    return {
        "task": task,
        "agents": synthesis.agents_count,
        "findings_unique": len(synthesis.findings),
        "observations_recorded": len(recorded),
        "claims_after": len(use_runtime.semantic_state()["claims"]),
        "seconds": synthesis.seconds,
        "epistemic_status": "OBSERVATION_ONLY",
    }


def run_orchestrator_into_use_sync(use_runtime, orchestrator, task: str) -> dict:
    import asyncio
    return asyncio.run(run_orchestrator_into_use(use_runtime, orchestrator, task))
