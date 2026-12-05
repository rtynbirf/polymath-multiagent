"""Adapter for results emitted by Singulyar SINGULYAR-LINK browser translation bridge."""
from __future__ import annotations

from .processors import ProcessingResult


class SingulyarTranslationStatusError(RuntimeError):
    def __init__(self, status: str, warnings: list[str] | None = None) -> None:
        self.status = status
        self.warnings = list(warnings or [])
        detail = "; ".join(self.warnings) if self.warnings else "no translation output"
        super().__init__(f"Singulyar translation status={status}: {detail}")


class SingulyarTranslationResultProcessor:
    """Turn a validated use.translation.result/1 envelope into a USE result.

    The browser-side bridge performs the translation. This adapter does not
    emulate browser APIs; it validates the returned envelope and lets the
    TransformationPipeline persist the translated artifact and provenance.
    """

    processor_id = "singulyar.browser-translator"
    version = "0.7.0"

    def __init__(self, result: dict, *, expected_request_id: str | None = None) -> None:
        self.result = result
        self.expected_request_id = expected_request_id

    def process(
        self,
        payload: bytes,
        *,
        target_language: str | None = None,
        target_media_type: str | None = None,
        context: dict | None = None,
    ) -> ProcessingResult:
        result = self.result
        if not isinstance(result, dict):
            raise TypeError("Singulyar result must be an object")
        if result.get("schema") != "use.translation.result/1":
            raise ValueError("unsupported Singulyar translation result schema")
        if result.get("processor_id") != self.processor_id:
            raise ValueError("translation result processor_id mismatch")
        if result.get("processor_version") != self.version:
            raise ValueError("translation result processor_version mismatch")
        if result.get("media_type") != "text/plain":
            raise ValueError("translation result media_type must be text/plain")
        if not isinstance(result.get("request_id"), str) or not result["request_id"]:
            raise ValueError("translation result request_id is required")
        if self.expected_request_id and result["request_id"] != self.expected_request_id:
            raise ValueError("translation result request_id mismatch")
        source_evidence_id = (context or {}).get("source_evidence_id")
        if not source_evidence_id or result.get("source_evidence_id") != source_evidence_id:
            raise ValueError("translation result source_evidence_id mismatch")
        if not isinstance(target_language, str) or not target_language:
            raise ValueError("target_language is required")
        if result.get("target_language") != target_language:
            raise ValueError("translation result target_language mismatch")
        if target_media_type not in (None, "text/plain"):
            raise ValueError("Singulyar browser translation output is text/plain")
        if not isinstance(payload, bytes):
            raise TypeError("source text payload must be bytes")
        warnings = result.get("warnings", [])
        alignment = result.get("alignment", [])
        quality = result.get("quality", {})
        if not isinstance(warnings, list) or not all(isinstance(item, str) for item in warnings):
            raise TypeError("translation warnings must be a list of strings")
        if not isinstance(alignment, list) or not isinstance(quality, dict):
            raise TypeError("translation alignment/quality fields have invalid types")

        status = result.get("status")
        if status not in {"translated", "same"}:
            raise SingulyarTranslationStatusError(
                str(status or "missing-status"), warnings
            )
        translated_text = result.get("translated_text")
        if not isinstance(translated_text, str):
            raise ValueError("successful translation result must include translated_text")
        if status == "same":
            source_text = payload.decode("utf-8")
            if translated_text != source_text:
                raise ValueError("same-status result must preserve the original text")
            warnings = [*warnings, "source and target language are identical; no translation was performed"]

        return ProcessingResult(
            payload=translated_text.encode("utf-8"),
            media_type="text/plain",
            language=target_language,
            alignment=alignment,
            warnings=warnings,
            quality={
                **quality,
                "source_language": result.get("source_language"),
                "target_language": target_language,
                "translation_status": status,
            },
        )
