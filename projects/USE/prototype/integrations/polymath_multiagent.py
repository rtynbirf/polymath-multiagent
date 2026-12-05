def observations_from_synthesis(synthesis):
    """Map Synthesis findings → observations. Never promote to claims without evidence."""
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
                }
            )
    return out


def ingest_observations(use_runtime, observations):
    """Attach observations to a USE runtime without asserting claims."""
    recorded = []
    for obs in observations:
        recorded.append(use_runtime.add_observation(obs))
    return recorded
