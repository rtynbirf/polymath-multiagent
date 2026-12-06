"""USE-026: Qwen3-ASR processor behind the shared use.transcript/1 contract.

The second ASR processor proves the transformation contract is backend-neutral:
any object satisfying the AsrBackend protocol can be injected, and the output
stays byte-compatible with the media type the Faster-Whisper adapter already
serves. The processor owns no model weights and never quotes leaderboard
quality: WER helpers accept only caller-provided own data (USE-010) and the
backend's self-reported identity label is preserved verbatim in provenance.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from .processors import ProcessingResult

_TRANSCRIPT_MEDIA_TYPE = "application/vnd.use.transcript+json"
_TRANSCRIPT_SCHEMA = "use.transcript/1"


@dataclass(frozen=True)
class WordTiming:
    """One word-level timing entry reported by a backend or aligner."""

    word: str
    start: float
    end: float


@runtime_checkable
class AsrBackend(Protocol):
    """Structural contract for an ASR engine injected into Qwen3AsrProcessor.

    Implementations are duck-typed: no inheritance and no model imports are
    required from this module. transcribe must return a complete
    AsrTranscription whose backend_reported label is the engine's own.
    """

    def transcribe(
        self, audio: bytes, *, language: str | None = None
    ) -> AsrTranscription: ...


@dataclass(frozen=True)
class AsrTranscription:
    """Immutable transcription value object produced by an AsrBackend.

    word_level_timing follows the recorded/absent rule: it is either a
    non-empty tuple of WordTiming entries (recorded) or None (absent). An
    empty sequence is rejected because "measured, zero words" must never be
    confusable with "not measured" — absence stays explicit.
    """

    text: str
    backend_reported: str
    language: str | None = None
    word_level_timing: tuple[WordTiming, ...] | None = None


def validate_transcription(transcription: AsrTranscription) -> AsrTranscription:
    """Validate an AsrBackend result before it reaches the USE ledger.

    A foreign object is reported as ValueError, keeping one uniform
    validation surface for every AsrBackend failure mode; TRY004's TypeError
    preference is deliberately declined here.
    """
    if not isinstance(transcription, AsrTranscription):
        raise ValueError(  # noqa: TRY004
            f"ASR backend must return AsrTranscription, got {type(transcription).__name__}"
        )
    if not isinstance(transcription.text, str) or not transcription.text.strip():
        raise ValueError("transcription text must be a non-empty string")
    if (
        not isinstance(transcription.backend_reported, str)
        or not transcription.backend_reported.strip()
    ):
        raise ValueError("backend_reported must be a non-empty engine label")
    if transcription.language is not None and not isinstance(transcription.language, str):
        raise ValueError("language must be a string or None")
    timing = transcription.word_level_timing
    if timing is not None:
        if not isinstance(timing, tuple) or len(timing) == 0:
            raise ValueError(
                "word_level_timing must be None (absent) or a non-empty tuple "
                "(recorded); an empty sequence is ambiguous and is rejected"
            )
        for entry in timing:
            if not isinstance(entry, WordTiming):
                # Uniform ValueError surface for every backend contract breach;
                # TRY004's TypeError preference is deliberately declined.
                raise ValueError(  # noqa: TRY004
                    "word_level_timing entries must be WordTiming"
                )
            if not isinstance(entry.word, str) or not entry.word:
                raise ValueError("WordTiming.word must be a non-empty string")
            for value in (entry.start, entry.end):
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ValueError(  # noqa: TRY004
                        "WordTiming start/end must be numbers"
                    )
            if entry.start < 0 or entry.end < entry.start:
                raise ValueError("WordTiming must satisfy 0 <= start <= end")
    return transcription


class Qwen3AsrProcessor:
    """USE-026 second ASR processor: Qwen3-ASR behind the shared contract.

    An AsrBackend is injected; the processor validates its result, measures
    latency around the backend call and republishes the transcription as
    use.transcript/1 — the same media type and schema the Faster-Whisper
    adapter serves — so downstream receivers stay backend-neutral.
    """

    processor_id = "use.qwen3-asr"
    version = "use.transcript/1"

    def __init__(self, backend: AsrBackend) -> None:
        if not isinstance(backend, AsrBackend):
            raise TypeError("Qwen3AsrProcessor requires an AsrBackend")
        self.backend = backend

    def process(
        self,
        payload: bytes,
        *,
        target_language: str | None = None,
        target_media_type: str | None = None,
        context: dict | None = None,
    ) -> ProcessingResult:
        if target_language is not None:
            raise ValueError("ASR detects source language; it does not accept target_language")
        if target_media_type not in (None, _TRANSCRIPT_MEDIA_TYPE):
            raise ValueError(f"ASR output media type is {_TRANSCRIPT_MEDIA_TYPE}")
        if not isinstance(payload, bytes):
            raise TypeError("Qwen3AsrProcessor payload must be bytes")

        started = time.monotonic()
        transcription = validate_transcription(self.backend.transcribe(payload))
        latency_ms = (time.monotonic() - started) * 1000.0

        timing = transcription.word_level_timing
        if timing is None:
            segment = {"start": None, "end": None, "text": transcription.text, "words": []}
        else:
            segment = {
                "start": timing[0].start,
                "end": timing[-1].end,
                "text": transcription.text,
                "words": [
                    {"word": entry.word, "start": entry.start, "end": entry.end}
                    for entry in timing
                ],
            }
        engine = {
            "name": "qwen3-asr",
            "backend_reported": transcription.backend_reported,
            "latency_ms": round(latency_ms, 3),
            "word_level_timing": "recorded" if timing is not None else "absent",
        }
        transcript = {
            "schema": _TRANSCRIPT_SCHEMA,
            "language": transcription.language,
            "segments": [segment],
            "engine": engine,
        }
        encoded = json.dumps(
            transcript, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return ProcessingResult(
            payload=encoded,
            media_type=_TRANSCRIPT_MEDIA_TYPE,
            language=transcription.language,
            alignment=[segment],
            warnings=[],
            quality={
                "engine": engine,
                "latency_ms": round(latency_ms, 3),
                "word_level_timing_recorded": timing is not None,
            },
        )


def wer(hypothesis: str, reference: str) -> float:
    """Word error rate: (substitutions + deletions + insertions) / reference words.

    Dynamic-programming Levenshtein alignment over whitespace word tokens.
    WER against an empty reference is undefined and raises ValueError.
    """
    for name, value in (("hypothesis", hypothesis), ("reference", reference)):
        if not isinstance(value, str):
            raise ValueError(  # noqa: TRY004
                f"wer {name} must be a string, got {type(value).__name__}"
            )
    reference_words = reference.split()
    if not reference_words:
        raise ValueError("wer reference must contain at least one word")
    hypothesis_words = hypothesis.split()
    previous = list(range(len(hypothesis_words) + 1))
    for i, ref_word in enumerate(reference_words, start=1):
        current = [i]
        for j, hyp_word in enumerate(hypothesis_words, start=1):
            substitution = 0 if ref_word == hyp_word else 1
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + substitution,
                )
            )
        previous = current
    return previous[-1] / len(reference_words)


def wer_own_data(hypothesis: str, reference: str, *, dataset_ref: str) -> dict:
    """WER on the caller's own data — the only WER USE quotes (USE-010 rule).

    The caller supplies both the reference transcription and the dataset
    provenance (dataset_ref). The returned record repeats that provenance so
    the number travels only with the exact data it was measured on; a
    leaderboard or third-party score must never be substituted for it.
    """
    if not isinstance(dataset_ref, str) or not dataset_ref.strip():
        raise ValueError("wer_own_data dataset_ref must name the caller's dataset")
    return {
        "wer": wer(hypothesis, reference),
        "dataset_ref": dataset_ref,
        "provenance": (
            "WER measured against a caller-provided reference; the value is valid "
            "only for the dataset named in dataset_ref and must not be read as a "
            "general or leaderboard score"
        ),
    }
