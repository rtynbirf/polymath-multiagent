"""USE-053: real translation backends (Argos Translate, Helsinki-NLP OPUS-MT Marian).

Backends are optional and lazy: nothing downloads, nothing pivots silently.
Each backend pins exact model provenance (package/model version + SHA-256)
into ``backend_id`` so every derived-evidence context can carry it. Backends
build the ``BackendTranslation`` declared by ``use.translation_server`` (the
USE-031 production translation path behind the same Processor contract).
Structural alignment (e.g. line-level character spans) is reported inside
``quality`` and never claimed as semantic equivalence.
"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from typing import Any

from .translation_server import BackendTranslation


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


class HelsinkiNlpMarianBackend:
    """Pinned Helsinki-NLP OPUS-MT model using Transformers/MarianMT.

    Translation is performed line by line so exact character-span alignment
    can be recorded. This is structural alignment, not a semantic guarantee.
    The model/tokenizer may be injected for tests; production loading is lazy.
    """

    def __init__(
        self,
        *,
        model_id: str,
        revision: str,
        model_sha256: str,
        model: Any | None = None,
        tokenizer: Any | None = None,
        torch_module: Any | None = None,
        num_beams: int = 6,
        max_new_tokens: int = 128,
    ) -> None:
        if not model_id or not revision:
            raise ValueError("Marian model_id and immutable revision are required")
        if revision in ("main", "master", "latest"):
            raise ValueError("Marian model revision must be an immutable commit")
        if (
            len(model_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in model_sha256)
        ):
            raise ValueError("Marian model SHA-256 must be 64 lowercase hex characters")
        if num_beams < 1 or max_new_tokens < 1:
            raise ValueError("generation limits must be positive")
        self.model_id = model_id
        self.revision = revision
        self.model_sha256 = model_sha256
        self._model = model
        self._tokenizer = tokenizer
        self._torch = torch_module
        self.num_beams = num_beams
        self.max_new_tokens = max_new_tokens
        self.backend_id = (
            f"helsinki-nlp-marian/{model_id}@{revision}:sha256={model_sha256}:"
            f"beams={num_beams}:max_new_tokens={max_new_tokens}"
        )

    @staticmethod
    def _base_code(value: str) -> str:
        return value.replace("_", "-").split("-", 1)[0].lower()

    def _load(self) -> None:
        if self._model is not None and self._tokenizer is not None and self._torch is not None:
            return
        try:
            import torch
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "Marian backend requires torch and transformers"
            ) from exc
        if self._tokenizer is None:
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_id, revision=self.revision
            )
        if self._model is None:
            self._model = AutoModelForSeq2SeqLM.from_pretrained(
                self.model_id, revision=self.revision
            )
        self._model.eval()
        self._torch = torch

    def translate(
        self,
        text: str,
        *,
        source_language: str | None,
        target_language: str,
    ) -> BackendTranslation:
        if not isinstance(text, str):
            raise TypeError("Marian input must be text")
        if source_language and self._base_code(source_language) != "ru":
            raise ValueError("Helsinki OPUS-MT backend is configured for Russian source")
        if self._base_code(target_language) != "en":
            raise ValueError("Helsinki OPUS-MT backend is configured for English target")
        self._load()

        # Keep every original line boundary. URLs and blank lines are preserved.
        lines = text.splitlines(keepends=True)
        if not lines and text:
            lines = [text]
        bodies: list[str] = []
        endings: list[str] = []
        source_spans: list[tuple[int, int, str]] = []
        source_cursor = 0
        for raw in lines:
            if raw.endswith("\r\n"):
                body, ending = raw[:-2], "\r\n"
            elif raw.endswith(("\n", "\r")):
                body, ending = raw[:-1], raw[-1:]
            else:
                body, ending = raw, ""
            source_spans.append((source_cursor, source_cursor + len(body), body))
            source_cursor += len(raw)
            bodies.append(body)
            endings.append(ending)

        indices = [
            i for i, body in enumerate(bodies)
            if body.strip() and not body.strip().startswith(("http://", "https://"))
        ]
        translated_by_index: dict[int, str] = {}
        if indices:
            batch = [bodies[i] for i in indices]
            encoded = self._tokenizer(
                batch,
                return_tensors="pt",
                padding=True,
                truncation=False,
            )
            input_ids = encoded.get("input_ids")
            if input_ids is None:
                raise RuntimeError("Marian tokenizer did not return input_ids")
            if int(input_ids.shape[-1]) > 512:
                raise ValueError(
                    "one or more source lines exceed the model's 512-token context; "
                    "refusing silent truncation"
                )
            with self._torch.inference_mode():
                generated = self._model.generate(
                    **encoded,
                    num_beams=self.num_beams,
                    max_new_tokens=self.max_new_tokens,
                    do_sample=False,
                )
            decoded = self._tokenizer.batch_decode(
                generated, skip_special_tokens=True
            )
            if len(decoded) != len(indices):
                raise RuntimeError("Marian returned a different number of lines than requested")
            for index, value in zip(indices, decoded):
                value = value.strip()
                if not value:
                    raise RuntimeError(f"Marian returned an empty translation for line {index}")
                translated_by_index[index] = value

        output_parts: list[str] = []
        alignment: list[dict] = []
        target_cursor = 0
        for index, (body, ending) in enumerate(zip(bodies, endings)):
            translated = translated_by_index.get(index, body)
            output_parts.append(translated + ending)
            source_start, source_end, _ = source_spans[index]
            alignment.append({
                "source_start": source_start,
                "source_end": source_end,
                "target_start": target_cursor,
                "target_end": target_cursor + len(translated),
                "offset_unit": "unicode_codepoint",
                "granularity": "line",
                "kind": "translated" if index in translated_by_index else "preserved",
            })
            target_cursor += len(translated) + len(ending)

        return BackendTranslation(
            text="".join(output_parts),
            alignment=alignment,
            # quality stays empty: structural alignment is not a backend metric.
            # The policy lives in warnings, the granularity in every alignment
            # entry, so the server keeps semantic_quality="not_independently_assessed".
            warnings=[
                "line-level character-span alignment is structural, not semantic alignment",
                "source language is configured as Russian; automatic language detection was not performed",
            ],
        )
