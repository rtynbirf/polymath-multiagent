"""USE -> rtynbirf/polymath-multiagent integration (USE-003).

AgentReport findings are OBSERVATIONS, never truth. Promotion to a USE Claim
is allowed only through :func:`promote_observation`, which first ingests the
finding content as Evidence (content-hash anchored, provenance source_ref)
and only then asserts a Claim referencing that evidence. The USE core gate
(``USE.assert_claim`` rejects unknown evidence refs) is the hard stop; the
gate here makes the required procedure explicit and refuses pre-packaged
claims that bypass evidence ingestion.
"""

from __future__ import annotations

from use import Claim

OBSERVATION_ONLY = "OBSERVATION_ONLY"


def observations_from_synthesis(synthesis):
    """Flatten an orchestrator Synthesis into observation-shaped records.

    Records carry source attribution (agent, skill, task) but no evidence
    references yet: evidence is created by promotion, anchored to content.
    """
    out = []
    for report in synthesis.reports:
        for i, finding in enumerate(report.findings):
            out.append({
                "kind": "agent.finding",
                "observation_id": f"{report.agent}:{report.skill}:{i}",
                "agent": report.agent,
                "skill": report.skill,
                "task": synthesis.task,
                "content": finding,
                "elapsed_seconds": report.seconds,
                "epistemic_status": OBSERVATION_ONLY,
                "promotion_requires_evidence": True,
            })
    return out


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
    if "claim" in observation or "evidence_refs" in observation:
        return {
            "allowed": False,
            "reason": "observation carries a pre-built claim/evidence_refs; "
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
