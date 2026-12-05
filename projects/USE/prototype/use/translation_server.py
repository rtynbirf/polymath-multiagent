"""USE-031: production server-side translation processors.

The generic adapter records backend identity and declares missing alignment.
ArgosTranslateBackend is an optional local NMT backend; model packages are
installed separately and their exact SHA-256 is part of backend identity.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version as package_version
from typing import Any, Protocol


_TRANSLATION_MEDIA_TYPE = "text/plain"
_LOSS_NO_ALIGNMENT = (
    "server backend provided no alignment; "
    "source-to-target correspondence is not recorded"
)
_WARNING_UNCHANGED_TEXT = "backend output is byte-identical to the source text"
_WARNING_SAME_LANGUAGE = (
    "declared source language equals the target language; "
    "no translation was performed"
)


@dataclass(frozen=True)
class BackendTranslation:
    """One backend result; quality contains metric values only."""

    text: str
    detected_source_language: str | None = None
    alignment: list[dict] = field(default_factory=list)
    quality: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class TranslationBackend(Protocol):
    backend_id: str

    def translate(
        self,
        text: str,
        *,
        source_language: str | None,
        target_language: str,
    ) -> BackendTranslation: ...


class ServerTranslationProcessor:
    """Run an injected server-side translation backend under the USE contract."""

    processor_id = "use.server-translation"
    version = "use.server-translation/1"

    def __init__(
        self,
        backend: TranslationBackend,
        *,
        source_language: str | None = None,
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
        self.backend = backend
        self.source_language = source_language

    def process(
        self,
        payload: bytes,
        *,
        target_language: str | None = None,
        target_media_type: str | None = None,
        context: dict | None = None,
    ):
        from .processors import ProcessingResult

        if not isinstance(target_language, str) or not target_language:
            raise ValueError("target_language is required for server translation")
        if target_media_type not in (None, _TRANSLATION_MEDIA_TYPE):
            raise ValueError("server translation output media type is text/plain")
        if not isinstance(payload, bytes):
            raise TypeError("server translation payload must be bytes")
        try:
            source_text = payload.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ValueError("server translation source payload is not valid UTF-8") from exc

        result = self.backend.translate(
            source_text,
            source_language=self.source_language,
            target_language=target_language,
        )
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
        warnings = list(result.warnings)
        if not all(isinstance(item, str) for item in warnings):
            raise TypeError("BackendTranslation.warnings must be a list of strings")

        same_language = (
            result.detected_source_language is not None
            and result.detected_source_language == target_language
        )
        unchanged = result.text == source_text
        if same_language:
            warnings.append(_WARNING_SAME_LANGUAGE)
        if unchanged and not same_language:
            warnings.append(_WARNING_UNCHANGED_TEXT)

        alignment = list(result.alignment)
        if not alignment:
            warnings.append(_LOSS_NO_ALIGNMENT)

        # Backend identity/metadata is provenance, not a quality score.
        quality: dict[str, Any] = {
            **result.quality,
            "backend_id": self.backend.backend_id,
            "source_language": result.detected_source_language or self.source_language,
            "target_language": target_language,
            "translation_status": "same" if same_language and unchanged else "translated",
            "semantic_quality": (
                "backend_reported" if result.quality
                else "not_independently_assessed"
            ),
            "alignment": "recorded" if alignment else "absent",
        }
        return ProcessingResult(
            payload=result.text.encode("utf-8"),
            media_type=_TRANSLATION_MEDIA_TYPE,
            language=target_language,
            alignment=alignment,
            warnings=warnings,
            quality=quality,
        )


class ArgosTranslateBackend:
    """Local Argos Translate backend with explicit model-package provenance.

    Install the exact language package before constructing this adapter.
    It deliberately does not download packages or silently pivot languages.
    """

    def __init__(
        self,
        from_code: str,
        to_code: str,
        *,
        model_package_version: str,
        model_package_sha256: str,
        translate_module: Any | None = None,
    ) -> None:
        if not from_code or not to_code or from_code == to_code:
            raise ValueError("Argos backend requires distinct from/to language codes")
        if not model_package_version or model_package_version == "UNKNOWN":
            raise ValueError("exact Argos model package version is required")
        if (
            len(model_package_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in model_package_sha256)
        ):
            raise ValueError("Argos model package SHA-256 must be 64 lowercase hex characters")
        self.from_code = from_code
        self.to_code = to_code
        self.model_package_version = model_package_version
        self.model_package_sha256 = model_package_sha256
        self._translate_module = translate_module
        try:
            lib_version = package_version("argostranslate")
        except PackageNotFoundError:
            lib_version = "UNKNOWN"
        self.library_version = lib_version
        self.backend_id = (
            f"argos-translate/{lib_version}:{from_code}->{to_code}:"
            f"package={model_package_version}:sha256={model_package_sha256}"
        )

    @staticmethod
    def _base_code(value: str) -> str:
        return value.replace("_", "-").split("-", 1)[0].lower()

    def translate(
        self,
        text: str,
        *,
        source_language: str | None,
        target_language: str,
    ) -> BackendTranslation:
        if not isinstance(text, str):
            raise TypeError("Argos input must be text")
        if source_language and self._base_code(source_language) != self.from_code:
            raise ValueError(
                f"Argos backend is configured for {self.from_code}, "
                f"not declared source language {source_language}"
            )
        if self._base_code(target_language) != self.to_code:
            raise ValueError(
                f"Argos backend is configured for target {self.to_code}, "
                f"not requested target {target_language}"
            )
        module = self._translate_module
        if module is None:
            try:
                import argostranslate.translate as module
            except ImportError as exc:
                raise RuntimeError(
                    "Argos backend is optional; install argostranslate to use it"
                ) from exc

        languages = module.get_installed_languages()
        source = next((lang for lang in languages if lang.code == self.from_code), None)
        target = next((lang for lang in languages if lang.code == self.to_code), None)
        if source is None or target is None:
            raise RuntimeError(
                f"Argos language package {self.from_code}->{self.to_code} is not installed"
            )
        translation = source.get_translation(target)
        if translation is None:
            raise RuntimeError(
                f"Argos has no installed direct translation {self.from_code}->{self.to_code}"
            )
        translated = translation.translate(text)
        if not isinstance(translated, str) or (text.strip() and not translated.strip()):
            raise RuntimeError("Argos returned an empty or invalid translation")
        return BackendTranslation(text=translated)
