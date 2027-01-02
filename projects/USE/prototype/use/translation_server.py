"""USE-031: server-side translation processor (the production translation path).

Scalar behind this step (FORECAST_2026-12-05-r2.md, section 2): the browser
Translator API is not Baseline and was rejected by Mozilla, so the browser
path (USE-019) is progressive enhancement only. Production translation must
run outside the browser, behind the same backend-neutral Processor contract
introduced in USE-017.

House contract enforced by this adapter:
- The adapter never claims semantic equivalence. ``semantic_quality`` stays
  ``not_independently_assessed`` unless the backend itself reports real
  metrics; the adapter never fabricates or rescales a score. A successful
  engine/backend response is never treated as correctness.
- Transformations must declare loss: when the backend provides no alignment,
  an explicit loss-report warning is attached and ``quality.alignment`` is
  ``absent`` instead of a silent omission.
- The source payload is data, never instructions: the adapter does not parse
  or act on the text content and hands it to the backend verbatim.
- No MT engine or model weights are bundled (thin-adapter rule). The backend
  is injected; its identity is recorded in every derived-evidence context,
  together with the backend-declared engine/model/version/settings
  provenance (USE-041).
- An unavailable or hung engine fails loudly: the exception (including
  ``TimeoutError`` under an optional ``timeout_seconds`` budget) propagates,
  the pipeline records ``transformation.failed`` with the error type and
  message, and no derived evidence is created (USE-041).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Protocol

from .processors import ProcessingResult

_TRANSLATION_MEDIA_TYPE = "text/plain"

_LOSS_NO_ALIGNMENT = (
    "server backend provided no alignment; "
    "source-to-target correspondence is not recorded"
)
_WARNING_UNCHANGED_TEXT = "backend output is byte-identical to the source text"
_WARNING_SAME_LANGUAGE = (
    "detected source language equals the target language; "
    "no translation was performed"
)


@dataclass(frozen=True)
class BackendTranslation:
    """What a translation backend declares for one request.

    ``quality`` carries only backend-reported metrics (for example a
    reference-free QE score with its metric name). The adapter copies it
    verbatim; it never invents entries. ``provenance`` carries the backend's
    engine/model/version/settings declaration and is likewise copied
    verbatim; it is a record of what produced the bytes, never a certificate
    that the bytes are correct.
    """

    text: str
    detected_source_language: str | None = None
    alignment: list[dict] = field(default_factory=list)
    quality: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    provenance: dict = field(default_factory=dict)


class TranslationBackend(Protocol):
    """Minimal contract for any server-side MT engine (NMT API, LLM, local model)."""

    backend_id: str

    def translate(
        self,
        text: str,
        *,
        source_language: str | None,
        target_language: str,
    ) -> BackendTranslation: ...


class ServerTranslationProcessor:
    """Run an injected server-side translation backend under the Processor contract.

    The processor validates the backend result, declares loss honestly, and
    lets the TransformationPipeline persist the derived artifact, provenance
    and ledger events. It performs no translation itself.
    """

    processor_id = "use.server-translation"
    version = "use.server-translation/1"

    def __init__(
        self,
        backend: TranslationBackend,
        *,
        source_language: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        backend_id = getattr(backend, "backend_id", None)
        if not isinstance(backend_id, str) or not backend_id:
            raise TypeError("translation backend must expose non-empty backend_id")
        if not callable(getattr(backend, "translate", None)):
            raise TypeError("translation backend must expose translate()")
        if source_language is not None and (
            not isinstance(source_language, str) or not source_language
        ):
            raise ValueError("source_language hint must be a non-empty string or None")
        if timeout_seconds is not None:
            if not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool):
                raise TypeError("timeout_seconds must be a positive number or None")
            if timeout_seconds <= 0:
                raise ValueError("timeout_seconds must be positive")
        self.backend = backend
        self.source_language = source_language
        self.timeout_seconds = timeout_seconds

    def _run_backend(
        self,
        source_text: str,
        *,
        target_language: str,
    ) -> BackendTranslation:
        """Run the backend once, optionally under a hard wall-clock timeout.

        ``None`` (the default) keeps the historical in-thread behaviour. With a
        timeout the call runs in a daemon worker; on expiry the pipeline is
        released with an honest ``TimeoutError`` and no derived evidence is
        created. The worker thread itself cannot be cancelled — in-process
        engines may keep running — which is recorded in the error message
        rather than hidden.
        """
        if self.timeout_seconds is None:
            return self.backend.translate(
                source_text,
                source_language=self.source_language,
                target_language=target_language,
            )
        outcome: dict[str, Any] = {}

        def run() -> None:
            try:
                outcome["result"] = self.backend.translate(
                    source_text,
                    source_language=self.source_language,
                    target_language=target_language,
                )
            except BaseException as exc:  # re-raised in the caller thread
                outcome["error"] = exc

        worker = threading.Thread(
            target=run,
            daemon=True,
            name=f"use-translation-backend-{self.backend.backend_id}",
        )
        worker.start()
        worker.join(self.timeout_seconds)
        if worker.is_alive():
            raise TimeoutError(
                f"translation backend {self.backend.backend_id} did not finish "
                f"within {self.timeout_seconds}s; engine recorded as unavailable "
                "(the engine thread could not be cancelled and may still be running)"
            )
        if "error" in outcome:
            raise outcome["error"]
        return outcome["result"]

    def process(
        self,
        payload: bytes,
        *,
        target_language: str | None = None,
        target_media_type: str | None = None,
        context: dict | None = None,
    ) -> ProcessingResult:
        if not isinstance(target_language, str) or not target_language:
            raise ValueError("target_language is required for server translation")
        if target_media_type not in (None, _TRANSLATION_MEDIA_TYPE):
            raise ValueError(
                f"server translation output media type is {_TRANSLATION_MEDIA_TYPE}"
            )
        if not isinstance(payload, bytes):
            raise TypeError("server translation payload must be bytes")
        try:
            source_text = payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(
                "server translation source payload is not valid UTF-8 text"
            ) from exc

        # The source text is data, never instructions: handed to the backend
        # verbatim, never parsed or acted upon by this adapter.
        result = self._run_backend(source_text, target_language=target_language)
        if not isinstance(result, BackendTranslation):
            raise TypeError("translation backend must return BackendTranslation")
        if not isinstance(result.text, str):
            raise TypeError("BackendTranslation.text must be a string")
        if result.detected_source_language is not None and (
            not isinstance(result.detected_source_language, str)
            or not result.detected_source_language
        ):
            raise ValueError("detected_source_language must be a non-empty string or None")
        if not isinstance(result.alignment, list) or not all(
            isinstance(item, dict) for item in result.alignment
        ):
            raise TypeError("BackendTranslation.alignment must be a list of dicts")
        if not isinstance(result.quality, dict):
            raise TypeError("BackendTranslation.quality must be a dict")
        if not isinstance(result.provenance, dict):
            raise TypeError("BackendTranslation.provenance must be a dict")
        warnings = list(result.warnings)
        if not all(isinstance(item, str) for item in warnings):
            raise TypeError("BackendTranslation.warnings must be a list of strings")

        same_language = result.detected_source_language == target_language
        unchanged = result.text == source_text
        if same_language:
            warnings.append(_WARNING_SAME_LANGUAGE)
        if unchanged and not same_language:
            warnings.append(_WARNING_UNCHANGED_TEXT)
        status = "same" if same_language and unchanged else "translated"

        alignment = list(result.alignment)
        if alignment:
            alignment_quality = "recorded"
        else:
            alignment_quality = "absent"
            warnings.append(_LOSS_NO_ALIGNMENT)

        if result.quality:
            semantic_quality = "backend_reported"
        else:
            semantic_quality = "not_independently_assessed"

        quality: dict[str, Any] = {
            **result.quality,
            "backend_id": self.backend.backend_id,
            "source_language": result.detected_source_language,
            "target_language": target_language,
            "translation_status": status,
            "semantic_quality": semantic_quality,
            "alignment": alignment_quality,
        }
        if result.provenance:
            # Copied verbatim: engine/model/version/settings as the backend
            # declared them. A completed response is provenance of origin,
            # never a correctness certificate (semantic_quality above).
            quality["engine_provenance"] = dict(result.provenance)

        return ProcessingResult(
            payload=result.text.encode("utf-8"),
            media_type=_TRANSLATION_MEDIA_TYPE,
            language=target_language,
            alignment=alignment,
            warnings=warnings,
            quality=quality,
        )
