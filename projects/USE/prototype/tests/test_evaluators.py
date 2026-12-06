from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from use.evaluators import CometEvaluator, EvaluatorError, MetricXEvaluator


class FakeCometModel:
    def __init__(self):
        self.data = None
        self.kwargs = None

    def predict(self, data, **kwargs):
        self.data = data
        self.kwargs = kwargs
        return SimpleNamespace(
            scores=[0.91],
            system_score=0.91,
            metadata=SimpleNamespace(error_spans=[[{"start": 0, "end": 2, "severity": "minor"}]]),
        )


class EvaluatorAdapterTests(unittest.TestCase):
    def test_comet_model_specific_score_scale_is_preserved(self):
        evaluator = CometEvaluator(
            model=FakeCometModel(),
            model_id="Unbabel/wmt20-comet-qe-da",
            reference_free=True,
            score_scale="unbounded and noisy; ranking signal only; no absolute threshold",
        )
        result = evaluator.evaluate(b"source", b"candidate")
        self.assertEqual(
            result["score_scale"],
            "unbounded and noisy; ranking signal only; no absolute threshold",
        )

    def test_comet_reference_based_preserves_model_score_and_error_spans(self):
        model = FakeCometModel()
        evaluator = CometEvaluator(model=model)
        result = evaluator.evaluate(
            "source".encode(),
            "translation".encode(),
            {"reference_text": "reference", "language_pair": "en-ru"},
        )
        self.assertEqual(model.data[0], {"src": "source", "mt": "translation", "ref": "reference"})
        self.assertEqual(model.kwargs["gpus"], 0)
        self.assertEqual(result["raw_score"], 0.91)
        self.assertEqual(result["direction"], "higher_is_better")
        self.assertEqual(result["language_coverage"], "UNKNOWN")
        self.assertEqual(result["metadata"]["error_spans"][0][0]["severity"], "minor")

    def test_comet_reference_free_omits_reference_and_requires_no_reference(self):
        model = FakeCometModel()
        evaluator = CometEvaluator(model=model, model_id="Unbabel/wmt22-cometkiwi-da", reference_free=True)
        result = evaluator.evaluate(b"source", b"candidate", {"language_pair": "en-ru"})
        self.assertEqual(model.data[0], {"src": "source", "mt": "candidate"})
        self.assertTrue(result["reference_free"])
        with self.assertRaises(ValueError):
            evaluator.evaluate(b"source", b"candidate", {"reference_text": "must not be passed"})

    def test_comet_requires_reference_for_reference_based_model(self):
        evaluator = CometEvaluator(model=FakeCometModel())
        with self.assertRaises(ValueError):
            evaluator.evaluate(b"source", b"candidate")

    def test_comet_rejects_non_utf8_instead_of_coercing(self):
        evaluator = CometEvaluator(model=FakeCometModel())
        with self.assertRaises(EvaluatorError):
            evaluator.evaluate(b"\xff", b"candidate", {"reference_text": "reference"})

    def test_comet_uses_explicit_non_utf8_source_and_output_encodings(self):
        model = FakeCometModel()
        evaluator = CometEvaluator(model=model)
        evaluator.evaluate(
            "источник".encode("windows-1251"),
            "перевод".encode("windows-1251"),
            {
                "reference_text": "эталон",
                "source_encoding": "windows-1251",
                "output_encoding": "windows-1251",
            },
        )
        self.assertEqual(model.data[0]["src"], "источник")
        self.assertEqual(model.data[0]["mt"], "перевод")

    def test_metricx24_qe_uses_empty_reference_and_lower_is_better(self):
        captured = {}

        def runner(command, **kwargs):
            input_path = Path(command[command.index("--input_file") + 1])
            output_path = Path(command[command.index("--output_file") + 1])
            captured["input"] = json.loads(input_path.read_text(encoding="utf-8"))
            captured["command"] = command
            output_path.write_text(
                json.dumps({**captured["input"], "prediction": 4.25}) + "\n",
                encoding="utf-8",
            )
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        evaluator = MetricXEvaluator(reference_free=True, runner=runner)
        result = evaluator.evaluate(b"source", b"candidate", {"language_pair": "en-ru"})
        self.assertEqual(captured["input"], {
            "source": "source", "hypothesis": "candidate", "reference": ""
        })
        self.assertIn("--qe", captured["command"])
        self.assertEqual(result["raw_score"], 4.25)
        self.assertEqual(result["direction"], "lower_is_better")
        self.assertEqual(result["language_coverage"], "UNKNOWN")

    def test_metricx23_qe_omits_reference_field(self):
        captured = {}

        def runner(command, **kwargs):
            input_path = Path(command[command.index("--input_file") + 1])
            output_path = Path(command[command.index("--output_file") + 1])
            captured["input"] = json.loads(input_path.read_text(encoding="utf-8"))
            output_path.write_text('{"prediction": 6.0}\n', encoding="utf-8")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        evaluator = MetricXEvaluator(
            family="metricx23",
            model_name_or_path="google/metricx-23-qe-xl-v2p0",
            reference_free=True,
            runner=runner,
        )
        evaluator.evaluate(b"source", b"candidate")
        self.assertEqual(captured["input"], {"source": "source", "hypothesis": "candidate"})

    def test_metricx_reference_based_requires_reference(self):
        evaluator = MetricXEvaluator(runner=lambda *args, **kwargs: None)
        with self.assertRaises(ValueError):
            evaluator.evaluate(b"source", b"candidate")


if __name__ == "__main__":
    unittest.main()
