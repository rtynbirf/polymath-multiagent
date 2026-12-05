"""USE -> rtynbirf/polymath-multiagent integration (USE-003, merged line).

AgentReport findings are OBSERVATIONS, never truth. Two contracts coexist:
* run_polymath/synthesis_observation_bundle/ingest_observations (peer-CI path,
  PR #9): findings stay observations; evidence refs only via evidence_resolver.
* evidence_gate/promote_observation (steward path): promotion of one
  observation to a Claim is allowed ONLY via ingest-then-assert; pre-built
  claims or non-empty pre-set evidence refs are a bypass and are denied.
The USE core gate (assert_claim rejects unknown evidence refs) is the hard stop.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable

from use import Claim

OBSERVATION_ONLY = "OBSERVATION_ONLY"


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


def evidence_gate(runtime, observation):
    """Verdict on promoting one observation. Pure: never mutates the runtime.

    allowed=True prescribes the ONLY valid promotion procedure:
    ingest observation['content'] as Evidence, then assert a Claim whose
    evidence_refs point at that evidence. Caller-supplied evidence references
    are never trusted; a pre-built claim attached to the observation is a
    promotion bypass and is denied.
    """
    if observation.get("kind") != "agent.finding":
        return {"allowed": False, "reason": f"unsupported observation kind: {observation.get('kind')!r}"}
    content = observation.get("content")
    if not isinstance(content, str) or not content.strip():
        return {"allowed": False, "reason": "observation has no substantive content to ingest as evidence"}
    preset_refs = observation.get("evidence_refs")
    if "claim" in observation or preset_refs:
        return {
            "allowed": False,
            "reason": "observation carries a pre-built claim or non-empty evidence_refs; "
                      "promotion bypass rejected — evidence must be created from content by promote_observation",
        }
    return {
        "allowed": True,
        "reason": "ingest content as evidence, then assert claim referencing it",
        "procedure": "ingest_then_promote",
        "source_ref": f"agent:{observation['agent']}:{observation['skill']}",
    }


def promote_observation(runtime, observation):
    """Gate-checked promotion: observation -> (Evidence, Claim).

    The claim is anchored to freshly ingested evidence (content-hash verified
    by use.core.Evidence.make), keeps agent/skill provenance in evidence
    source_ref and context, and records confidence=None: agent authority is
    not a confidence source.
    """
    verdict = evidence_gate(runtime, observation)
    if not verdict["allowed"]:
        raise ValueError(f"EVIDENCE_GATE_DENY: {verdict['reason']}")
    ev = runtime.ingest(
        observation["content"],
        media_type="text/plain",
        source_ref=verdict["source_ref"],
        context={
            "epistemic_status": OBSERVATION_ONLY,
            "promotion_requires_evidence": True,
            "observation_id": observation.get("observation_id"),
            "task": observation.get("task"),
        },
    )
    claim = Claim.make(
        f"agent:{observation['agent']}",
        f"finding:{observation['skill']}",
        observation["content"],
        evidence_refs=[ev.evidence_id],
        modality="asserted",
        confidence=None,
    )
    runtime.assert_claim(claim)  # core gate: unknown evidence refs raise
    return ev, claim
