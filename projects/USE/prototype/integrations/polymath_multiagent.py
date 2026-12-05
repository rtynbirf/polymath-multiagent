"""Adapter to the real polymath-multiagent AgentReport/Synthesis API."""
from __future__ import annotations
import hashlib
from typing import Callable, Iterable

async def run_polymath(agents: Iterable, task: str, orchestrator_type=None):
    """Run the repository's actual PolymathOrchestrator and return Synthesis."""
    if orchestrator_type is None:
        from polymath import PolymathOrchestrator
        orchestrator_type = PolymathOrchestrator
    return await orchestrator_type(agents).solve(task)

def observations_from_synthesis(synthesis, evidence_resolver: Callable | None = None):
    """Preserve each report/finding; agent text is not automatically evidence."""
    out = []
    for report_index, report in enumerate(synthesis.reports):
        for finding_index, finding in enumerate(report.findings):
            stable = "\\0".join((str(synthesis.task), str(report.agent), str(report.skill),
                                   str(report_index), str(finding_index), str(finding)))
            observation_id = hashlib.sha256(stable.encode("utf-8")).hexdigest()
            refs = list(evidence_resolver(report, finding, finding_index)) if evidence_resolver else []
            out.append({
                "kind": "agent.finding", "observation_id": observation_id,
                "task": synthesis.task, "agent": report.agent, "skill": report.skill,
                "content": finding, "elapsed_seconds": report.seconds,
                "report_index": report_index, "finding_index": finding_index,
                "source": "polymath-multiagent.AgentReport", "evidence_refs": refs,
                "epistemic_status": "OBSERVATION_ONLY", "promotion_requires_evidence": True,
            })
    return out

def synthesis_observation_bundle(synthesis, evidence_resolver=None):
    """Return reports plus observations without losing duplicate findings."""
    return {
        "source": "polymath-multiagent.Synthesis", "task": synthesis.task,
        "seconds": synthesis.seconds, "agents_count": synthesis.agents_count,
        "deduplicated_findings": list(synthesis.findings),
        "observations": observations_from_synthesis(synthesis, evidence_resolver),
        "report_count": len(synthesis.reports),
    }
