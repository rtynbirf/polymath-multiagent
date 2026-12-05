"""Adapter to the real polymath-multiagent AgentReport/Synthesis API."""
from __future__ import annotations
import hashlib
from typing import Callable, Iterable

async def run_polymath(agents: Iterable, task: str, orchestrator_type=None):
    """Run the actual PolymathOrchestrator and return its Synthesis."""
    if orchestrator_type is None:
        from polymath import PolymathOrchestrator
        orchestrator_type = PolymathOrchestrator
    return await orchestrator_type(agents).solve(task)

def observations_from_synthesis(synthesis, evidence_resolver: Callable | None = None):
    """Preserve every report/finding; agent text is an observation, not evidence by itself."""
    out = []
    task = getattr(synthesis, "task", None)
    for report_index, report in enumerate(synthesis.reports):
        for finding_index, finding in enumerate(report.findings):
            stable = "\\0".join((str(task), str(report.agent), str(report.skill),
                                   str(report_index), str(finding_index), str(finding)))
            observation_id = hashlib.sha256(stable.encode("utf-8")).hexdigest()
            refs = list(evidence_resolver(report, finding, finding_index)) if evidence_resolver else []
            out.append({
                "kind": "agent.finding", "observation_id": observation_id, "task": task,
                "agent": report.agent, "skill": report.skill, "content": finding,
                "elapsed_seconds": getattr(report, "seconds", None),
                "report_index": report_index, "finding_index": finding_index,
                "source": "polymath-multiagent.AgentReport", "evidence_refs": refs,
                "epistemic_status": "OBSERVATION_ONLY", "promotion_requires_evidence": True,
            })
    return out

def ingest_observations(use_runtime, observations):
    """Attach observations to USE without asserting claims."""
    return [use_runtime.add_observation(obs) for obs in observations]

def synthesis_observation_bundle(synthesis, evidence_resolver=None):
    """Return report-derived observations and the orchestrator's deduplicated view."""
    return {
        "source": "polymath-multiagent.Synthesis",
        "task": getattr(synthesis, "task", None),
        "seconds": getattr(synthesis, "seconds", None),
        "agents_count": getattr(synthesis, "agents_count", len(synthesis.reports)),
        "deduplicated_findings": list(getattr(synthesis, "findings", ())),
        "observations": observations_from_synthesis(synthesis, evidence_resolver),
        "report_count": len(synthesis.reports),
    }
