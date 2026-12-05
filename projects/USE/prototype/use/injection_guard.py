"""USE-033: reusable data-not-instructions boundary for the Processor contract.

Prompt injection is risk #1 in the OWASP LLM Top-10 (scalar verified in
FORECAST_2026-12-05-r2.md). House rule (projects/USE/AGENTS.md): "Agent output
is not truth by authority" — source content must stay distinct from control.

USE-031 already documented this boundary for one processor in
``use/translation_server.py`` ("source payload is data, never instructions").
This module generalizes it into a contract any Processor can run behind:

- content travels only as payload bytes and evidence refs, never as control;
- processor-visible metadata is restricted to a declared control surface
  (an allowlist of context keys; the pipeline-supplied source identity keys
  are always included);
- context keys outside the surface are stripped before the inner processor
  runs, and every strip is recorded in the result quality — enforcement is
  recorded, never silent;
- control parameters (``target_language``, ``target_media_type``) pass through
  exactly as the caller requested and are never derived from the payload or
  the context.

Pure functions and contract enforcement only: no I/O, no prints.
"""
from __future__ import annotations

from typing import Any

from .processors import ProcessingResult, Processor

DEFAULT_CONTROL_SURFACE: frozenset[str] = frozenset(
    {"source_evidence_id", "source_content_hash", "source_media_type"}
)


def make_control_surface(*extra: str) -> frozenset[str]:
    """Union the pipeline source-identity keys with extra allowed context keys.

    Every extra key must be a non-empty string; anything else is rejected with
    ValueError so a typo cannot silently widen (or zero out) the surface.
    """
    for key in extra:
        if not isinstance(key, str) or not key:
            raise ValueError("control surface keys must be non-empty strings")
    return DEFAULT_CONTROL_SURFACE | frozenset(extra)


def isolated_context(
    context: dict | None, surface: frozenset[str]
) -> tuple[dict, list[str]]:
    """Restrict ``context`` to ``surface``; return (restricted, stripped_keys).

    ``restricted_context`` keeps ONLY surface keys present in the input;
    ``stripped_keys`` is the sorted list of dropped key names. Pure function:
    the input dict is never mutated.
    """
    source = context or {}
    restricted = {key: value for key, value in source.items() if key in surface}
    stripped = sorted(key for key in source if key not in surface)
    return restricted, stripped


class DataNotInstructionsProcessor:
    """Wrap any Processor so untrusted content cannot become control flow.

    The source payload and the caller-supplied context are treated strictly as
    data: the payload is forwarded byte-identical, the context is restricted to
    the declared control surface, and the requested control parameters are
    passed through exactly as received. Enforcement is recorded in the result
    quality instead of being applied silently. Provenance stays truthful: the
    wrapper delegates ``processor_id``/``version`` to the inner processor, so
    the real engine — not the guard — is recorded downstream.
    """

    def __init__(
        self,
        inner: Processor,
        *,
        control_surface: frozenset[str] | None = None,
    ) -> None:
        inner_processor_id = getattr(inner, "processor_id", None)
        inner_version = getattr(inner, "version", None)
        if not isinstance(inner_processor_id, str) or not inner_processor_id:
            raise TypeError("inner processor must expose a non-empty processor_id")
        if not isinstance(inner_version, str) or not inner_version:
            raise TypeError("inner processor must expose a non-empty version")
        if not callable(getattr(inner, "process", None)):
            raise TypeError("inner processor must expose a callable process()")
        self._inner = inner
        self._surface = (
            DEFAULT_CONTROL_SURFACE if control_surface is None else frozenset(control_surface)
        )

    @property
    def processor_id(self) -> str:
        """Delegate to the inner processor: provenance must name the real engine."""
        return self._inner.processor_id

    @property
    def version(self) -> str:
        """Delegate to the inner processor: provenance must name the real version."""
        return self._inner.version

    def process(
        self,
        payload: bytes,
        *,
        target_language: str | None = None,
        target_media_type: str | None = None,
        context: dict | None = None,
    ) -> ProcessingResult:
        """Run the inner processor behind the data-not-instructions boundary."""
        # Control parameters are forwarded exactly as received — never derived
        # from the payload or the context, which are data.
        restricted, stripped = isolated_context(context, self._surface)
        result = self._inner.process(
            payload,
            target_language=target_language,
            target_media_type=target_media_type,
            context=restricted,
        )
        if not isinstance(result, ProcessingResult):
            raise TypeError("inner processor.process must return ProcessingResult")
        quality: dict[str, Any] = {
            **result.quality,
            "content_isolation": "enforced",
            "content_isolation_surface": sorted(self._surface),
            "stripped_context_keys": stripped,
        }
        # Reconstruct a NEW frozen result; the inner result is never mutated.
        return ProcessingResult(
            payload=result.payload,
            media_type=result.media_type,
            language=result.language,
            alignment=result.alignment,
            warnings=result.warnings,
            quality=quality,
        )
