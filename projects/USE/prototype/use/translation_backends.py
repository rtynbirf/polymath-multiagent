"""USE-053/USE-041: real translation backends (Argos Translate, Helsinki-NLP OPUS-MT Marian).

Backends are optional and lazy: nothing downloads, nothing pivots silently.
Each backend pins exact model provenance (package/model version + SHA-256)
into ``backend_id`` so every derived-evidence context can carry it. Backends
build the ``BackendTranslation`` declared by ``use.translation_server`` (the
USE-031 production translation path behind the same Processor contract).
Structural alignment (e.g. line-level character spans) is reported inside
``quality`` and never claimed as semantic equivalence.

USE-041 adds on top of the two real engines:
- ``BackendTranslation.provenance`` with engine/model/version/settings for
  every real backend (copied verbatim into derived evidence by the server
  processor; a successful engine response is never treated as correctness);
- language-pair capability discovery (``argos_installed_pairs``,
  ``marian_model_languages``) and a direct-pair ``translation_capability_matrix``
  (no pivot coverage is ever implied);
- ``FixtureTranslationBackend``: a deterministic fixture-replay mode whose
  provenance always declares itself a fixture and never a real engine.
"""
from __future__ import annotations

import re
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from typing import Any, Iterable

from .translation_server import BackendTranslation, TranslationBackend

_MARIAN_MODEL_PAIR_RE = re.compile(r"opus-mt-([a-z]{2,3})-([a-z]{2,3})$")
# "mul" is the ISO code for "multiple languages": such models are collections,
# not one direct pair, and must not be treated as a declared language.
_MARIAN_NON_LANGUAGE_CODES = {"mul"}


def marian_model_languages(model_id: str) -> tuple[str, str] | None:
    """Return the ``(source, target)`` pair encoded in an OPUS-MT model id.

    Returns ``None`` for ids that do not encode exactly one direct pair
    (multilingual collections, ROMANCE-style groups). Unknown is returned as
    ``None``, never guessed.
    """
    if not isinstance(model_id, str) or not model_id:
        return None
    name = model_id.rsplit("/", 1)[-1]
    match = _MARIAN_MODEL_PAIR_RE.search(name)
    if match is None:
        return None
    if match.group(1) in _MARIAN_NON_LANGUAGE_CODES or match.group(2) in _MARIAN_NON_LANGUAGE_CODES:
        return None
    return match.group(1), match.group(2)


def argos_installed_pairs(
    translate_module: Any | None = None,
) -> list[dict[str, str]]:
    """Enumerate the language pairs installed in the local Argos Translate.

    Only *direct* installed packages are reported; pivot translations are
    deliberately not implied. Raises ``RuntimeError`` when the argostranslate
    library is unavailable: an unavailable engine is an honest error, never an
    empty capability list.
    """
    if translate_module is None:
        try:
            import argostranslate.package as translate_module
        except ImportError as exc:
            raise RuntimeError(
                "Argos capability discovery is unavailable; install argostranslate"
            ) from exc
    try:
        packages = translate_module.get_installed_packages()
    except AttributeError as exc:
        raise RuntimeError(
            "Argos package module does not expose get_installed_packages(); "
            "engine interface changed or wrong module injected"
        ) from exc
    records: list[dict[str, str]] = []
    for package in packages:
        from_code = getattr(package, "from_code", None)
        to_code = getattr(package, "to_code", None)
        package_version_value = getattr(package, "package_version", None)
        if not from_code or not to_code or not package_version_value:
            raise RuntimeError(
                "Argos installed package did not report from_code/to_code/"
                "package_version; refusing to guess capabilities"
            )
        records.append({
            "engine": "argos-translate",
            "from_code": str(from_code),
            "to_code": str(to_code),
            "package_version": str(package_version_value),
        })
    return sorted(
        records,
        key=lambda record: (record["from_code"], record["to_code"], record["package_version"]),
    )


def translation_capability_matrix(
    backends: Iterable[TranslationBackend],
) -> dict[str, Any]:
    """Map each direct language pair to the backends that cover it.

    The matrix answers one question only: which configured backend is able to
    translate which declared direct pair. It says nothing about translation
    quality, pivots or unsupported pairs (absent means "not covered by any
    configured backend", not "impossible").
    """
    pairs: dict[str, list[str]] = {}
    backend_records: list[dict[str, Any]] = []
    for backend in backends:
        backend_id = getattr(backend, "backend_id", None)
        if not isinstance(backend_id, str) or not backend_id:
            raise TypeError("capability matrix backends must expose non-empty backend_id")
        source = getattr(backend, "from_code", None)
        target = getattr(backend, "to_code", None)
        backend_records.append({
            "backend_id": backend_id,
            "from_code": source,
            "to_code": target,
            "direct_pair": bool(source and target),
        })
        if source and target:
            pairs.setdefault(f"{source}->{target}", []).append(backend_id)
    return {
        "schema": "use.translation-capability-matrix/1",
        "pairs": {pair: sorted(ids) for pair, ids in sorted(pairs.items())},
        "backends": backend_records,
        "notes": [
            "direct pairs only; pivot translation is not implied",
            "coverage says the engine is configured for the pair, not that output is correct",
        ],
    }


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
        return BackendTranslation(
            text=translated,
            provenance={
                "engine": "argos-translate",
                "engine_library_version": self.library_version,
                "from_code": self.from_code,
                "to_code": self.to_code,
                "model_package_version": self.model_package_version,
                "model_package_sha256": self.model_package_sha256,
                "settings": {},
            },
        )


class HelsinkiNlpMarianBackend:
    """Pinned Helsinki-NLP OPUS-MT model using Transformers/MarianMT.

    The language pair is declared explicitly (defaults keep the original
    Russian→English behaviour) and cross-checked against the pair encoded in
    the model id when the id names exactly one direct pair, so a mispinned
    model cannot silently translate the wrong direction. Translation is
    performed line by line so exact character-span alignment can be recorded.
    This is structural alignment, not a semantic guarantee. The
    model/tokenizer may be injected for tests; production loading is lazy.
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
        source_language: str = "ru",
        target_language: str = "en",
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
        self.source_language = self._base_code(source_language)
        self.target_language = self._base_code(target_language)
        if self.source_language == self.target_language:
            raise ValueError("Marian backend requires distinct source and target languages")
        encoded_pair = marian_model_languages(model_id)
        if (
            encoded_pair is not None
            and encoded_pair != (self.source_language, self.target_language)
        ):
            raise ValueError(
                f"Marian model {model_id} encodes pair "
                f"{encoded_pair[0]}->{encoded_pair[1]}, not the configured "
                f"{self.source_language}->{self.target_language}"
            )
        self.model_id = model_id
        self.revision = revision
        self.model_sha256 = model_sha256
        self.from_code = self.source_language
        self.to_code = self.target_language
        self._model = model
        self._tokenizer = tokenizer
        self._torch = torch_module
        self.num_beams = num_beams
        self.max_new_tokens = max_new_tokens
        self.backend_id = (
            f"helsinki-nlp-marian/{model_id}@{revision}:sha256={model_sha256}:"
            f"{self.source_language}->{self.target_language}:"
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
        if source_language and self._base_code(source_language) != self.source_language:
            raise ValueError(
                f"Helsinki OPUS-MT backend is configured for "
                f"{self.source_language} source, not {source_language}"
            )
        if self._base_code(target_language) != self.target_language:
            raise ValueError(
                f"Helsinki OPUS-MT backend is configured for "
                f"{self.target_language} target, not {target_language}"
            )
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
            provenance={
                "engine": "helsinki-nlp-marian",
                "model_id": self.model_id,
                "model_revision": self.revision,
                "model_sha256": self.model_sha256,
                "from_code": self.source_language,
                "to_code": self.target_language,
                "settings": {
                    "num_beams": self.num_beams,
                    "max_new_tokens": self.max_new_tokens,
                    "do_sample": False,
                    "max_source_tokens_per_line": 512,
                },
            },
            # quality stays empty: structural alignment is not a backend metric.
            # The policy lives in warnings, the granularity in every alignment
            # entry, so the server keeps semantic_quality="not_independently_assessed".
            warnings=[
                "line-level character-span alignment is structural, not semantic alignment",
                "source language is configured, not detected; automatic language "
                "detection was not performed",
            ],
        )


class FixtureTranslationBackend:
    """Deterministic fixture-replay backend (USE-041 fixture mode).

    Replays recorded target texts for exact ``(source_language, target_language,
    text)`` keys. This exists so the full translation path can be exercised
    deterministically offline with *recorded real outputs*: the provenance it
    reports always declares a fixture, never a real engine identity, and an
    unmatched source fails loudly instead of passing through unchanged. A
    fixture replay is not evidence of engine behaviour beyond the recorded
    bytes themselves.
    """

    def __init__(
        self,
        fixtures: list[dict[str, str]],
        *,
        recorded_from: str | None = None,
    ) -> None:
        if not fixtures:
            raise ValueError("fixture backend requires at least one recorded fixture")
        seen: dict[tuple[str, str, str], str] = {}
        for fixture in fixtures:
            try:
                source_language = fixture["source_language"]
                target_language = fixture["target_language"]
                source_text = fixture["source_text"]
                target_text = fixture["target_text"]
            except (KeyError, TypeError) as exc:
                raise ValueError(
                    "each fixture requires source_language, target_language, "
                    "source_text and target_text"
                ) from exc
            key = (str(source_language), str(target_language), str(source_text))
            if key in seen:
                raise ValueError(f"conflicting duplicate fixture for {key[0]}->{key[1]}")
            if not target_text:
                raise ValueError("fixture target_text must be non-empty")
            seen[key] = str(target_text)
        self._fixtures = seen
        self._recorded_from = recorded_from
        self.backend_id = "use-fixture/replay:1"
        if recorded_from:
            self.backend_id += f":recorded_from={recorded_from}"

    def translate(
        self,
        text: str,
        *,
        source_language: str | None,
        target_language: str,
    ) -> BackendTranslation:
        if not isinstance(text, str):
            raise TypeError("fixture input must be text")
        key = (
            self._base_code(source_language or ""),
            self._base_code(target_language),
            text,
        )
        recorded = self._fixtures.get(key)
        if recorded is None:
            raise ValueError(
                "no fixture recorded for this exact source text and language pair; "
                "fixture mode never guesses or passes text through"
            )
        provenance = {
            "engine": "fixture-replay",
            "fixture_mode": True,
            "settings": {"exact_match_only": True},
        }
        if self._recorded_from:
            provenance["recorded_from_backend_id"] = self._recorded_from
        return BackendTranslation(
            text=recorded,
            provenance=provenance,
            warnings=[
                "fixture replay returns recorded bytes; it is not engine behaviour",
            ],
        )

    @staticmethod
    def _base_code(value: str) -> str:
        return value.replace("_", "-").split("-", 1)[0].lower()
