"""USE receivers (USE-007) — structurally different renderers.

Rule: render from canonical semantic_state; never mutate the runtime.
World practice: multiple projections of one truth; receivers are thin.
"""
from __future__ import annotations

from typing import Protocol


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


class MarkdownReceiver:
    """Human receiver: readable markdown projection (structurally different)."""

    name = "markdown-human"

    def render(self, semantic_state: dict) -> dict:
        lines = ["# USE Semantic State", ""]
        claims = semantic_state.get("claims", [])
        if claims:
            lines.append("## Claims")
            for c in claims:
                neg = "**NOT** " if not c.get("polarity", True) else ""
                mod = f" _{c.get('modality', 'asserted')}_" if c.get("modality") != "asserted" else ""
                lines.append(f"- `{c.get('subject')}` — {neg}{c.get('predicate')}{mod} — `{c.get('object')}`")
            lines.append("")
        conflicts = semantic_state.get("conflicts", [])
        if conflicts:
            lines.append("## Unresolved Conflicts")
            for conf in conflicts:
                lines.append(
                    f"- **{conf.get('subject')} / {conf.get('predicate')}**: "
                    f"{conf.get('values')} [{conf.get('status')}]"
                )
            lines.append("")
        divergences = semantic_state.get("interpretation_divergences", [])
        if divergences:
            lines.append("## Interpretation divergences (same content, different framing; not contradictions)")
            for div in divergences:
                lines.append(
                    f"- **{div.get('subject')} / {div.get('predicate')}** = `{div.get('object')}`: "
                    f"modalities {div.get('modalities')}, confidences {div.get('confidences')}, "
                    f"languages {div.get('languages')} [{div.get('status')}]"
                )
            lines.append("")
        obs = semantic_state.get("observations", [])
        if obs:
            lines.append(f"## Observations ({len(obs)}) — not promoted to claims")
            for o in obs[:20]:
                lines.append(f"- [{o.get('agent', '?')}/{o.get('skill', '?')}] {o.get('content')}")
            lines.append("")
        lines.append(f"_ledger_head_: `{semantic_state.get('ledger_head')}`")
        return {
            "receiver": self.name,
            "format": "text/markdown",
            "body": "\n".join(lines),
            "claim_count": len(claims),
            "conflict_count": len(conflicts),
            "divergence_count": len(divergences),
        }


class CloudEventsReceiver:
    """Wire receiver: wrap state in a CloudEvents 1.0 envelope for transport."""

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
        }


def deliver_all(semantic_state: dict, receivers: list | None = None) -> list[dict]:
    """Fan-out to multiple receivers without mutating state."""
    if receivers is None:
        receivers = [JsonReceiver(), MarkdownReceiver(), CloudEventsReceiver()]
    return [r.render(semantic_state) for r in receivers]
