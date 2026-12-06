"""Optional independent translation-evaluator adapters.

The wrappers preserve each metric's native scale and direction. They do not
normalize, average or promote model scores to semantic truth. Heavy model
packages are imported/launched lazily and are not required for USE's core.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any


class EvaluatorError(RuntimeError):
    """An evaluator could not produce a verifiable result."""


def _decode_text(payload: bytes, label: str, encoding: str = "utf-8") -> str:
    if not isinstance(payload, bytes):
        raise TypeError(f"{label} must be bytes")
    try:
        return payload.decode(encoding, errors="strict")
    except UnicodeDecodeError as exc:
        raise EvaluatorError(f"{label} is not valid under declared encoding {encoding!r}; evaluator input was not coerced") from exc


def _plain(value: Any) -> Any:
    """Convert common model output containers into JSON-compatible values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "tolist"):
        return _plain(value.tolist())
    if hasattr(value, "__dict__"):
        return _plain(vars(value))
    return str(value)


class CometEvaluator:
    """Lazy adapter for Unbabel/COMET and XCOMET checkpoints.

    Reference-based models require context['reference_text']. Reference-free
    COMET-Kiwi models are configured with reference_free=True. The caller must
    select a model appropriate for the language pair; unsupported languages
    are not silently treated as covered.
    """

    evaluator_id = "comet"

    def __init__(
        self,
        model_id: str = "Unbabel/wmt22-comet-da",
        *,
        reference_free: bool = False,
        batch_size: int = 8,
        gpus: int = 0,
        model: Any | None = None,
        model_loader: Callable[[str], Any] | None = None,
        model_digest: str | None = None,
        score_scale: str | None = None,
    ) -> None:
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("COMET model_id is required")
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("batch_size must be positive")
        if type(gpus) is not int or gpus < 0:
            raise ValueError("gpus must be non-negative")
        self.model_id = model_id
        self.version = model_id
        self.reference_free = reference_free
        self.batch_size = batch_size
        self.gpus = gpus
        self.model_digest = model_digest
        # M-24 (was M-22): score scale and direction belong to the specific model,
        # not to the metric family. A caller that pins the exact checkpoint may
        # override the generic default scale text.
        self.score_scale = score_scale
        self._model = model
        self._model_loader = model_loader

    def _load_model(self):
        if self._model is None:
            if self._model_loader is not None:
                self._model = self._model_loader(self.model_id)
            else:
                try:
                    from comet import download_model, load_from_checkpoint
                except ImportError as exc:
                    raise EvaluatorError(
                        "COMET is optional; install unbabel-comet to run this evaluator"
                    ) from exc
                checkpoint = download_model(self.model_id)
                self._model = load_from_checkpoint(checkpoint)
        return self._model

    def evaluate(self, source_bytes: bytes, output_bytes: bytes, context: dict | None = None) -> dict:
        context = dict(context or {})
        source = _decode_text(source_bytes, "source", context.get("source_encoding", "utf-8"))
        hypothesis = _decode_text(output_bytes, "hypothesis", context.get("output_encoding", "utf-8"))
        reference = context.get("reference_text")
        if self.reference_free:
            if reference is not None:
                raise ValueError("reference_free COMET mode must not receive a reference")
        elif not isinstance(reference, str) or not reference.strip():
            raise ValueError("reference-based COMET requires context['reference_text']")

        sample = {"src": source, "mt": hypothesis}
        if not self.reference_free:
            sample["ref"] = reference
        prediction = self._load_model().predict(
            [sample],
            batch_size=self.batch_size,
            gpus=self.gpus,
            progress_bar=False,
        )
        scores = _plain(getattr(prediction, "scores", None))
        if not isinstance(scores, list) or len(scores) != 1:
            raise EvaluatorError("COMET must return exactly one segment score")
        try:
            score = float(scores[0])
        except (TypeError, ValueError) as exc:
            raise EvaluatorError("COMET returned a non-numeric score") from exc
        metadata = _plain(getattr(prediction, "metadata", None))
        return {
            "evaluator_id": self.evaluator_id,
            "model_id": self.model_id,
            "model_digest": self.model_digest,
            "reference_free": self.reference_free,
            "language_pair": context.get("language_pair"),
            "language_coverage": context.get("language_coverage", "UNKNOWN"),
            "raw_score": score,
            "score_scale": self.score_scale or "COMET model-native [0,1] (model-specific)",
            "direction": "higher_is_better",
            "system_score": _plain(getattr(prediction, "system_score", None)),
            "metadata": metadata,
            "interpretation_limit": "metric output is an evaluator observation, not a semantic truth verdict",
        }


class MetricXEvaluator:
    """Adapter for the official google-research/metricx CLI inference modules.

    MetricX-24 is hybrid: QE mode uses the same source/hypothesis/reference
    schema with an empty reference. MetricX-23 QE omits the reference field.
    MetricX outputs an error score (lower is better), not a 0..1 quality score.
    """

    evaluator_id = "metricx"

    def __init__(
        self,
        model_name_or_path: str = "google/metricx-24-hybrid-xl-v2p6",
        *,
        family: str = "metricx24",
        tokenizer: str = "google/mt5-xl",
        reference_free: bool = False,
        max_input_length: int | None = None,
        batch_size: int = 1,
        python_executable: str = sys.executable,
        timeout_seconds: int = 3600,
        runner: Callable[..., Any] = subprocess.run,
        model_digest: str | None = None,
    ) -> None:
        if family not in {"metricx23", "metricx24"}:
            raise ValueError("family must be metricx23 or metricx24")
        if not isinstance(model_name_or_path, str) or not model_name_or_path.strip():
            raise ValueError("MetricX model_name_or_path is required")
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("batch_size must be positive")
        if type(timeout_seconds) is not int or timeout_seconds < 1:
            raise ValueError("timeout_seconds must be positive")
        self.model_name_or_path = model_name_or_path
        self.version = model_name_or_path
        self.family = family
        self.tokenizer = tokenizer
        self.reference_free = reference_free
        self.max_input_length = max_input_length or (1536 if family == "metricx24" else 1024)
        self.batch_size = batch_size
        self.python_executable = python_executable
        self.timeout_seconds = timeout_seconds
        self.runner = runner
        self.model_digest = model_digest

    def _input_record(self, source: str, hypothesis: str, reference: str | None) -> dict:
        if self.family == "metricx24":
            return {
                "source": source,
                "hypothesis": hypothesis,
                "reference": "" if self.reference_free else reference,
            }
        if self.reference_free:
            return {"source": source, "hypothesis": hypothesis}
        return {"hypothesis": hypothesis, "reference": reference}

    def evaluate(self, source_bytes: bytes, output_bytes: bytes, context: dict | None = None) -> dict:
        context = dict(context or {})
        source = _decode_text(source_bytes, "source", context.get("source_encoding", "utf-8"))
        hypothesis = _decode_text(output_bytes, "hypothesis", context.get("output_encoding", "utf-8"))
        reference = context.get("reference_text")
        if not self.reference_free and (not isinstance(reference, str) or not reference.strip()):
            raise ValueError("reference-based MetricX requires context['reference_text']")

        with tempfile.TemporaryDirectory(prefix="use-metricx-") as directory:
            root = Path(directory)
            input_path = root / "input.jsonl"
            output_path = root / "output.jsonl"
            input_path.write_text(
                json.dumps(self._input_record(source, hypothesis, reference), ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            command = [
                self.python_executable,
                "-m",
                self.family + ".predict",
                "--tokenizer",
                self.tokenizer,
                "--model_name_or_path",
                self.model_name_or_path,
                "--max_input_length",
                str(self.max_input_length),
                "--batch_size",
                str(self.batch_size),
                "--input_file",
                str(input_path),
                "--output_file",
                str(output_path),
            ]
            if self.reference_free:
                command.append("--qe")
            try:
                completed = self.runner(
                    command,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=self.timeout_seconds,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise EvaluatorError(f"MetricX process could not complete: {exc}") from exc
            if completed.returncode != 0:
                raise EvaluatorError(
                    "MetricX inference failed: "
                    + (completed.stderr or completed.stdout or "no process output")[-4000:]
                )
            try:
                rows = [
                    json.loads(line)
                    for line in output_path.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
            except (OSError, json.JSONDecodeError) as exc:
                raise EvaluatorError("MetricX output is missing or invalid JSONL") from exc
            if len(rows) != 1 or not isinstance(rows[0].get("prediction"), (int, float)):
                raise EvaluatorError("MetricX must return exactly one numeric prediction")
            score = float(rows[0]["prediction"])

        return {
            "evaluator_id": self.evaluator_id,
            "model_family": self.family,
            "model_id": self.model_name_or_path,
            "model_digest": self.model_digest,
            "reference_free": self.reference_free,
            "language_pair": context.get("language_pair"),
            "language_coverage": context.get("language_coverage", "UNKNOWN"),
            "raw_score": score,
            "score_scale": "MetricX error score [0,25] (model-family specific)",
            "direction": "lower_is_better",
            "interpretation_limit": "metric output is an evaluator observation, not a semantic truth verdict",
        }
