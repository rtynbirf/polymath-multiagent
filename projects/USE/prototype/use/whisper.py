"""Thin subprocess adapter for the upstream voice-atlas-llm Faster-Whisper CLI."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from .processors import ProcessingResult


_TRANSCRIPT_MEDIA_TYPE = "application/vnd.use.transcript+json"
_AUDIO_SUFFIXES = {
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/mp4": ".m4a",
    "audio/aac": ".aac",
    "audio/ogg": ".ogg",
    "audio/flac": ".flac",
    "audio/webm": ".webm",
}


class FasterWhisperProcessor:
    """Invoke voice-atlas-llm's generic USE transcript CLI.

    Model weights are not bundled. For offline use, model_name_or_path must
    point to an already installed local Faster-Whisper model directory.
    """

    processor_id = "voice-atlas-llm.faster-whisper"
    version = "use.transcript/1"

    def __init__(
        self,
        script_path: str | Path,
        *,
        model_name_or_path: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        cpu_threads: int = 2,
        language: str | None = None,
        beam_size: int = 5,
        vad_filter: bool = False,
        word_timestamps: bool = True,
        python_executable: str = sys.executable,
        timeout: float = 300.0,
        default_audio_suffix: str = ".wav",
    ) -> None:
        self.script_path = Path(script_path)
        self.model_name_or_path = model_name_or_path
        self.device = device
        self.compute_type = compute_type
        self.cpu_threads = cpu_threads
        self.language = language
        self.beam_size = beam_size
        self.vad_filter = vad_filter
        self.word_timestamps = word_timestamps
        self.python_executable = python_executable
        self.timeout = timeout
        self.default_audio_suffix = default_audio_suffix
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if cpu_threads < 1 or beam_size < 1:
            raise ValueError("cpu_threads and beam_size must be positive")

    @classmethod
    def from_voice_atlas_checkout(cls, repository_path: str | Path, **kwargs):
        """Construct from a checked-out rtynbirf/voice-atlas-llm repository."""
        script = Path(repository_path) / "scripts" / "use_whisper_processor.py"
        return cls(script, **kwargs)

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
            raise TypeError("FasterWhisperProcessor payload must be bytes")
        if not self.script_path.is_file():
            raise FileNotFoundError(f"voice-atlas USE Whisper script not found: {self.script_path}")

        source_media_type = (context or {}).get("source_media_type", "audio/wav")
        if not isinstance(source_media_type, str) or not source_media_type.startswith("audio/"):
            raise ValueError(f"Faster-Whisper requires audio/* input, got {source_media_type!r}")
        suffix = _AUDIO_SUFFIXES.get(source_media_type, self.default_audio_suffix)

        with tempfile.TemporaryDirectory(prefix="use-whisper-") as directory:
            audio_path = Path(directory) / ("source" + suffix)
            audio_path.write_bytes(payload)
            command = [
                self.python_executable,
                str(self.script_path),
                "--audio", str(audio_path),
                "--model", self.model_name_or_path,
                "--device", self.device,
                "--compute-type", self.compute_type,
                "--cpu-threads", str(self.cpu_threads),
                "--beam-size", str(self.beam_size),
                "--output", "-",
            ]
            if self.language:
                command.extend(["--language", self.language])
            if self.vad_filter:
                command.append("--vad-filter")
            if not self.word_timestamps:
                command.append("--no-word-timestamps")
            try:
                completed = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    check=True,
                )
            except subprocess.CalledProcessError as exc:
                detail = (exc.stderr or exc.stdout or str(exc)).strip()
                raise RuntimeError(f"voice-atlas Faster-Whisper failed: {detail}") from exc

        try:
            transcript = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise ValueError("voice-atlas Faster-Whisper returned invalid JSON") from exc
        if transcript.get("schema") != "use.transcript/1":
            raise ValueError("unsupported voice-atlas transcript schema")
        if not isinstance(transcript.get("segments"), list):
            raise ValueError("transcript segments must be a list")

        encoded = json.dumps(
            transcript, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return ProcessingResult(
            payload=encoded,
            media_type=_TRANSCRIPT_MEDIA_TYPE,
            language=transcript.get("language"),
            alignment=transcript["segments"],
            warnings=[],
            quality={
                "language_probability": transcript.get("language_probability"),
                "engine": transcript.get("engine", {}),
                "word_timestamps": self.word_timestamps,
            },
        )
