"""USE receivers: projections from canonical semantic_state."""
from __future__ import annotations

from typing import Protocol

from use.graph import CONTEXT, _claim_node


class Receiver(Protocol):
    name: str

    def render(self, semantic_state: dict) -> dict: ...


class JsonReceiver:
    """Machine receiver: full semantic state as application/json."""

    name = "json-canonical"

    def render(self, semantic_state: dict) -> dict:
        return {
            "receiver": self.name,
            "format": "application/json",
            "body": semantic_state,
            "claim_count": len(semantic_state.get("claims", [])),
            "observation_count": len(semantic_state.get("observations", [])),
            "conflict_count": len(semantic_state.get("conflicts", [])),
            "divergence_count": len(semantic_state.get("interpretation_divergences", [])),
        }


class JsonLdReceiver:
    """Linked-data projection with every Claim field and both diagnostics."""

    name = "jsonld-graph"

    def render(self, semantic_state: dict) -> dict:
        claims = semantic_state.get("claims", [])
        graph = [_claim_node(claim, claim["claim_id"]) for claim in claims]
        return {
            "receiver": self.name,
            "format": "application/ld+json",
            "body": {
                "@context": CONTEXT,
                "@graph": graph,
                "use:conflicts": semantic_state.get("conflicts", []),
                "use:interpretationDivergences": semantic_state.get("interpretation_divergences", []),
                "use:ledgerHead": semantic_state.get("ledger_head"),
            },
            "claim_count": len(claims),
            "conflict_count": len(semantic_state.get("conflicts", [])),
            "divergence_count": len(semantic_state.get("interpretation_divergences", [])),
        }


class MarkdownReceiver:
    """Human-readable projection; structured fidelity is available in JSON/JSON-LD."""

    name = "markdown-human"

    def render(self, semantic_state: dict) -> dict:
        lines = ["# USE Semantic State", ""]
        claims = semantic_state.get("claims", [])
        if claims:
            lines.append("## Claims")
            for claim in claims:
                negation = "**NOT** " if not claim.get("polarity", True) else ""
                modality = (
                    f" _{claim.get('modality', 'asserted')}_"
                    if claim.get("modality") != "asserted" else ""
                )
                lines.append(
                    f"- {claim.get('subject')} — {negation}{claim.get('predicate')}"
                    f"{modality} — {claim.get('object')}"
                )
                lines.append("  - metadata: " + repr({
                    "claim_id": claim.get("claim_id"),
                    "confidence": claim.get("confidence"),
                    "evidence_refs": claim.get("evidence_refs"),
                    "context_refs": claim.get("context_refs"),
                    "language": claim.get("language"),
                    "temporal": claim.get("temporal"),
                    "assumptions": claim.get("assumptions"),
                }))
            lines.append("")
        conflicts = semantic_state.get("conflicts", [])
        if conflicts:
            lines.append("## Unresolved Conflicts")
            for conflict in conflicts:
                lines.append(
                    f"- {conflict.get('subject')} / {conflict.get('predicate')}: "
                    f"{conflict.get('values')} [{conflict.get('status')}]"
                )
            lines.append("")
        divergences = semantic_state.get("interpretation_divergences", [])
        if divergences:
            lines.append(
                "## Interpretation divergences "
                "(same content, different framing; not contradictions)"
            )
            for divergence in divergences:
                lines.append(
                    f"- {divergence.get('subject')} / {divergence.get('predicate')} "
                    f"= {divergence.get('object')}: modalities {divergence.get('modalities')}, "
                    f"confidences {divergence.get('confidences')}, "
                    f"languages {divergence.get('languages')} [{divergence.get('status')}]"
                )
            lines.append("")
        observations = semantic_state.get("observations", [])
        if observations:
            lines.append(f"## Observations ({len(observations)}) — not promoted to claims")
            for observation in observations[:20]:
                lines.append(
                    f"- [{observation.get('agent', '?')}/{observation.get('skill', '?')}] "
                    f"{observation.get('content')}"
                )
            lines.append("")
        lines.append(f"ledger_head: {semantic_state.get('ledger_head')}")
        return {
            "receiver": self.name,
            "format": "text/markdown",
            "body": "\n".join(lines),
            "claim_count": len(claims),
            "conflict_count": len(conflicts),
            "divergence_count": len(divergences),
        }


class CloudEventsReceiver:
    """CloudEvents 1.0 envelope for semantic-state delivery."""

    name = "cloudevents-wire"

    def render(self, semantic_state: dict) -> dict:
        from use.transport import make_cloudevent

        event = make_cloudevent(
            type_="com.use.semantic_state.delivery",
            source="urn:use:receiver:cloudevents",
            data=semantic_state,
            subject=semantic_state.get("ledger_head"),
            idempotency_key=semantic_state.get("ledger_head"),
        )
        return {
            "receiver": self.name,
            "format": "application/cloudevents+json",
            "body": event,
            "claim_count": len(semantic_state.get("claims", [])),
            "conflict_count": len(semantic_state.get("conflicts", [])),
            "divergence_count": len(semantic_state.get("interpretation_divergences", [])),
        }


def deliver_all(semantic_state: dict, receivers: list | None = None) -> list[dict]:
    """Fan out the same state to all standard projections without mutation."""
    if receivers is None:
        receivers = [
            JsonReceiver(), JsonLdReceiver(), MarkdownReceiver(), CloudEventsReceiver()
        ]
    return [receiver.render(semantic_state) for receiver in receivers]
