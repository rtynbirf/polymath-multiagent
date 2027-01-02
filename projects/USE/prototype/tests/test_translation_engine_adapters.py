"""USE-041: real text translation-engine adapters — capability discovery,
structured provenance, honest unavailability/timeouts and fixture mode.

This suite is fully offline: every engine is a deterministic double injected
through the same seams the real libraries use (``translate_module`` /
``model`` / ``tokenizer`` / ``torch_module``), and "library missing" paths
are forced deterministically by pinning ``sys.modules`` entries to ``None``.
It verifies the honesty contract, not MT quality:

- capability discovery reports direct pairs only and fails loudly when the
  engine or its metadata is unavailable (never an empty list, never a guess);
- engine/model/version/settings provenance reaches the derived evidence and
  source/target bytes are preserved byte-for-byte;
- a successful engine response is never treated as correctness
  (``semantic_quality`` stays ``not_independently_assessed``);
- an unavailable or hung engine is an honest recorded failure;
- the fixture backend replays recorded bytes deterministically and never
  claims a real engine identity.

The opt-in live run of the same golden EN→ES pair on both real engines is
``test_live_engine_comparison.py`` (gated by environment variables in the
live workflow).
"""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from use import (
    ArgosTranslateBackend,
    BackendTranslation,
    ContentAddressedStore,
    FixtureTranslationBackend,
    HelsinkiNlpMarianBackend,
    ServerTranslationProcessor,
    TextSourceAdapter,
    TransformationPipeline,
    USE,
    argos_installed_pairs,
    marian_model_languages,
    translation_capability_matrix,
)

GOLDEN_SOURCE = "Alice did not send three items to Bob."
GOLDEN_TARGET = "Alicia no envió tres artículos a Bob."


class FakeArgosTranslation:
    def __init__(self, output):
        self.output = output
        self.seen = []

    def translate(self, text):
        self.seen.append(text)
        return self.output


class FakeArgosLanguage:
    def __init__(self, code, translation=None, translation_target=None):
        self.code = code
        self.translation = translation
        self.translation_target = translation_target

    def get_translation(self, target):
        if self.translation is None or self.translation_target is None:
            return None
        return self.translation if target.code == self.translation_target else None


class FakeArgosModule:
    def __init__(self, languages):
        self.languages = languages

    def get_installed_languages(self):
        return self.languages


class FakeArgosPackage:
    def __init__(self, from_code, to_code, package_version):
        self.from_code = from_code
        self.to_code = to_code
        self.package_version = package_version


class FakeArgosPackageModule:
    def __init__(self, packages):
        self.packages = packages

    def get_installed_packages(self):
        return self.packages


class FakeBatchIds:
    def __init__(self, texts):
        self.texts = list(texts)
        self.shape = (len(self.texts), max(len(x.split()) for x in self.texts) + 1)

    def __len__(self):
        return len(self.texts)


class FakeTokenizer:
    def __call__(self, texts, **kwargs):
        return {"input_ids": FakeBatchIds(texts), "attention_mask": [1] * len(texts)}

    def batch_decode(self, generated, **kwargs):
        return generated


class FakeModel:
    def eval(self):
        return self

    def generate(self, input_ids, **kwargs):
        return ["ES:" + text for text in input_ids.texts]


class FakeInferenceMode:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeTorch:
    @staticmethod
    def inference_mode():
        return FakeInferenceMode()


class ScriptedBackend:
    backend_id = "scripted-mt/test"

    def __init__(self, result, *, error=None, delay=0.0):
        self.result = result
        self.error = error
        self.delay = delay
        self.received = []

    def translate(self, text, *, source_language, target_language):
        self.received.append((text, source_language, target_language))
        if self.delay:
            time.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return self.result


def argos_en_es_backend(translation_output="La salida registrada del motor."):
    translation = FakeArgosTranslation(translation_output)
    module = FakeArgosModule([
        FakeArgosLanguage("en", translation, translation_target="es"),
        FakeArgosLanguage("es"),
    ])
    return ArgosTranslateBackend(
        "en", "es",
        model_package_version="1.0",
        model_package_sha256="a" * 64,
        translate_module=module,
    )


def marian_en_es_backend():
    return HelsinkiNlpMarianBackend(
        model_id="Helsinki-NLP/opus-mt-en-es",
        revision="49bb1e36b5aa78a5230b929667af95b4a4b66201",
        model_sha256="c" * 64,
        model=FakeModel(),
        tokenizer=FakeTokenizer(),
        torch_module=FakeTorch(),
        source_language="en",
        target_language="es",
    )


class ArgosCapabilityDiscoveryTests(unittest.TestCase):
    def test_lists_installed_direct_pairs_sorted(self):
        module = FakeArgosPackageModule([
            FakeArgosPackage("en", "es", "1.0"),
            FakeArgosPackage("ru", "en", "1.9"),
            FakeArgosPackage("es", "en", "1.9"),
        ])
        pairs = argos_installed_pairs(module)
        self.assertEqual(pairs, [
            {"engine": "argos-translate", "from_code": "en", "to_code": "es", "package_version": "1.0"},
            {"engine": "argos-translate", "from_code": "es", "to_code": "en", "package_version": "1.9"},
            {"engine": "argos-translate", "from_code": "ru", "to_code": "en", "package_version": "1.9"},
        ])

    def test_unavailable_engine_is_an_honest_error_not_an_empty_list(self):
        with mock.patch.dict(sys.modules, {"argostranslate.package": None}):
            with self.assertRaisesRegex(RuntimeError, "install argostranslate"):
                argos_installed_pairs()

    def test_incomplete_package_metadata_refuses_to_guess(self):
        module = FakeArgosPackageModule([FakeArgosPackage("en", "es", None)])
        with self.assertRaisesRegex(RuntimeError, "refusing to guess"):
            argos_installed_pairs(module)

    def test_wrong_module_shape_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "get_installed_packages"):
            argos_installed_pairs(object())


class MarianModelLanguageTests(unittest.TestCase):
    def test_direct_pairs_are_parsed(self):
        self.assertEqual(
            marian_model_languages("Helsinki-NLP/opus-mt-ru-en"), ("ru", "en")
        )
        self.assertEqual(
            marian_model_languages("Helsinki-NLP/opus-mt-en-es"), ("en", "es")
        )
        self.assertEqual(marian_model_languages("opus-mt-en-es"), ("en", "es"))

    def test_non_direct_ids_return_none_not_a_guess(self):
        self.assertIsNone(marian_model_languages("Helsinki-NLP/opus-mt-mul-en"))
        self.assertIsNone(marian_model_languages("Helsinki-NLP/opus-mt-en-ROMANCE"))
        self.assertIsNone(marian_model_languages(""))
        self.assertIsNone(marian_model_languages(None))
        self.assertIsNone(marian_model_languages("Helsinki-NLP/marian-something"))


class CapabilityMatrixTests(unittest.TestCase):
    def test_matrix_maps_each_direct_pair_to_its_backends(self):
        argos = ArgosTranslateBackend(
            "ru", "en",
            model_package_version="1.9",
            model_package_sha256="a" * 64,
            translate_module=FakeArgosModule([]),
        )
        marian = marian_en_es_backend()
        argos_en_es = argos_en_es_backend()
        matrix = translation_capability_matrix([argos, marian, argos_en_es])
        self.assertEqual(matrix["schema"], "use.translation-capability-matrix/1")
        self.assertEqual(
            matrix["pairs"]["en->es"],
            sorted([marian.backend_id, argos_en_es.backend_id]),
        )
        self.assertEqual(matrix["pairs"]["ru->en"], [argos.backend_id])
        self.assertNotIn("es->ru", matrix["pairs"])
        by_id = {record["backend_id"]: record for record in matrix["backends"]}
        self.assertTrue(by_id[argos.backend_id]["direct_pair"])
        self.assertTrue(any("pivot" in note for note in matrix["notes"]))

    def test_backends_without_declared_pair_do_not_claim_coverage(self):
        fixture = FixtureTranslationBackend(
            [{
                "source_language": "en",
                "target_language": "es",
                "source_text": GOLDEN_SOURCE,
                "target_text": GOLDEN_TARGET,
            }],
            recorded_from="scripted-mt/test",
        )
        matrix = translation_capability_matrix([fixture])
        self.assertEqual(matrix["pairs"], {})
        self.assertFalse(matrix["backends"][0]["direct_pair"])

    def test_backends_must_expose_identity(self):
        with self.assertRaises(TypeError):
            translation_capability_matrix([object()])


class UnavailableEngineTests(unittest.TestCase):
    def test_argos_library_missing_is_an_honest_error(self):
        backend = ArgosTranslateBackend(
            "en", "es",
            model_package_version="1.0",
            model_package_sha256="a" * 64,
        )
        with mock.patch.dict(sys.modules, {"argostranslate.translate": None}):
            with self.assertRaisesRegex(RuntimeError, "install argostranslate"):
                backend.translate("text", source_language="en", target_language="es")

    def test_argos_language_package_missing_is_an_honest_error(self):
        module = FakeArgosModule([FakeArgosLanguage("en"), FakeArgosLanguage("de")])
        backend = ArgosTranslateBackend(
            "en", "es",
            model_package_version="1.0",
            model_package_sha256="a" * 64,
            translate_module=module,
        )
        with self.assertRaisesRegex(RuntimeError, "not installed"):
            backend.translate("text", source_language="en", target_language="es")

    def test_argos_no_direct_translation_is_an_honest_error(self):
        # both languages installed, but the only installed direct translation
        # from English goes to French, not Spanish — no silent pivot
        translation = FakeArgosTranslation("unused")
        module = FakeArgosModule([
            FakeArgosLanguage("en", translation, translation_target="fr"),
            FakeArgosLanguage("es"),
        ])
        backend = ArgosTranslateBackend(
            "en", "es",
            model_package_version="1.0",
            model_package_sha256="a" * 64,
            translate_module=module,
        )
        with self.assertRaisesRegex(RuntimeError, "no installed direct translation"):
            backend.translate("text", source_language="en", target_language="es")

    def test_argos_empty_output_is_an_honest_error(self):
        backend = argos_en_es_backend(translation_output="   ")
        with self.assertRaisesRegex(RuntimeError, "empty or invalid"):
            backend.translate("real text", source_language="en", target_language="es")

    def test_marian_missing_dependencies_are_an_honest_error(self):
        backend = HelsinkiNlpMarianBackend(
            model_id="Helsinki-NLP/opus-mt-en-es",
            revision="49bb1e36b5aa78a5230b929667af95b4a4b66201",
            model_sha256="c" * 64,
            source_language="en",
            target_language="es",
        )
        with mock.patch.dict(sys.modules, {"torch": None, "transformers": None}):
            with self.assertRaisesRegex(RuntimeError, "requires torch and transformers"):
                backend.translate("text", source_language="en", target_language="es")

    def test_engine_unavailability_is_recorded_not_faked(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        runtime = USE(ledger_path=root / "events.jsonl")
        cas = ContentAddressedStore(root / "cas")
        source = TextSourceAdapter().ingest(
            runtime, cas, GOLDEN_SOURCE,
            source_ref="capture://text/use-041-unavailable",
            language_hint="en",
        )
        pipeline = TransformationPipeline(runtime, cas)
        module = FakeArgosModule([FakeArgosLanguage("en")])
        backend = ArgosTranslateBackend(
            "en", "es",
            model_package_version="1.0",
            model_package_sha256="a" * 64,
            translate_module=module,
        )
        processor = ServerTranslationProcessor(backend, source_language="en")
        before = len(runtime.evidence)
        with self.assertRaises(RuntimeError):
            pipeline.transform(
                source.evidence_id, processor,
                target_language="es", target_media_type="text/plain",
            )
        self.assertEqual(len(runtime.evidence), before, "no derived evidence may exist")
        started, failed = pipeline.history
        self.assertEqual(started["kind"], "transformation.started")
        self.assertEqual(failed["kind"], "transformation.failed")
        self.assertEqual(failed["data"]["error_type"], "RuntimeError")
        self.assertIn("not installed", failed["data"]["error"])


class TimeoutTests(unittest.TestCase):
    def _pipeline(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        runtime = USE(ledger_path=root / "events.jsonl")
        cas = ContentAddressedStore(root / "cas")
        source = TextSourceAdapter().ingest(
            runtime, cas, GOLDEN_SOURCE,
            source_ref="capture://text/use-041-timeout",
            language_hint="en",
        )
        return runtime, cas, source, TransformationPipeline(runtime, cas)

    def test_hung_engine_times_out_and_records_honest_failure(self):
        runtime, _cas, source, pipeline = self._pipeline()
        slow = ScriptedBackend(
            BackendTranslation(text=GOLDEN_TARGET, detected_source_language="en"),
            delay=5.0,
        )
        processor = ServerTranslationProcessor(slow, source_language="en", timeout_seconds=0.25)
        before = len(runtime.evidence)
        with self.assertRaises(TimeoutError):
            pipeline.transform(
                source.evidence_id, processor,
                target_language="es", target_media_type="text/plain",
            )
        self.assertEqual(len(runtime.evidence), before)
        started, failed = pipeline.history
        self.assertEqual(failed["data"]["error_type"], "TimeoutError")
        self.assertIn("did not finish", failed["data"]["error"])
        self.assertIn("could not be cancelled", failed["data"]["error"])
        self.assertIn(slow.backend_id, failed["data"]["error"])

    def test_backend_error_inside_the_worker_propagates_unwrapped(self):
        failing = ScriptedBackend(
            BackendTranslation(text=GOLDEN_TARGET),
            error=RuntimeError("engine exploded"),
        )
        processor = ServerTranslationProcessor(failing, source_language="en", timeout_seconds=30)
        with self.assertRaisesRegex(RuntimeError, "engine exploded"):
            processor.process(
                GOLDEN_SOURCE.encode("utf-8"), target_language="es",
            )

    def test_backend_completing_within_the_timeout_succeeds(self):
        quick = ScriptedBackend(
            BackendTranslation(text=GOLDEN_TARGET, detected_source_language="en")
        )
        processor = ServerTranslationProcessor(quick, source_language="en", timeout_seconds=30)
        result = processor.process(
            GOLDEN_SOURCE.encode("utf-8"), target_language="es",
        )
        self.assertEqual(result.payload.decode("utf-8"), GOLDEN_TARGET)
        self.assertEqual(quick.received, [(GOLDEN_SOURCE, "en", "es")])

    def test_timeout_must_be_a_positive_number(self):
        with self.assertRaises(ValueError):
            ServerTranslationProcessor(
                ScriptedBackend(BackendTranslation(text="x")),
                timeout_seconds=0,
            )
        with self.assertRaises(ValueError):
            ServerTranslationProcessor(
                ScriptedBackend(BackendTranslation(text="x")),
                timeout_seconds=-1,
            )
        with self.assertRaises(TypeError):
            ServerTranslationProcessor(
                ScriptedBackend(BackendTranslation(text="x")),
                timeout_seconds="10",
            )


class ProvenanceTests(unittest.TestCase):
    def _transform(self, processor):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        runtime = USE(ledger_path=root / "events.jsonl")
        cas = ContentAddressedStore(root / "cas")
        source = TextSourceAdapter().ingest(
            runtime, cas, GOLDEN_SOURCE,
            source_ref="capture://text/use-041-provenance",
            language_hint="en",
        )
        receipt = TransformationPipeline(runtime, cas).transform(
            source.evidence_id, processor,
            target_language="es", target_media_type="text/plain",
        )
        output = runtime.evidence[receipt.output_evidence_id]
        return {
            "source_bytes": cas.get("sha256:" + source.content_hash),
            "output_bytes": cas.get("sha256:" + output.content_hash),
            "quality": runtime.context[output.evidence_id]["quality"],
        }

    def test_argos_engine_provenance_reaches_derived_evidence(self):
        result = self._transform(
            ServerTranslationProcessor(argos_en_es_backend(), source_language="en")
        )
        provenance = result["quality"]["engine_provenance"]
        self.assertEqual(provenance["engine"], "argos-translate")
        self.assertEqual(provenance["model_package_version"], "1.0")
        self.assertEqual(provenance["model_package_sha256"], "a" * 64)
        self.assertEqual(provenance["from_code"], "en")
        self.assertEqual(provenance["to_code"], "es")
        self.assertIn("engine_library_version", provenance)
        self.assertEqual(provenance["settings"], {})
        self.assertEqual(result["source_bytes"], GOLDEN_SOURCE.encode("utf-8"))
        self.assertEqual(
            result["output_bytes"], "La salida registrada del motor.".encode("utf-8")
        )

    def test_marian_engine_provenance_reaches_derived_evidence(self):
        result = self._transform(
            ServerTranslationProcessor(marian_en_es_backend(), source_language="en")
        )
        provenance = result["quality"]["engine_provenance"]
        self.assertEqual(provenance["engine"], "helsinki-nlp-marian")
        self.assertEqual(provenance["model_id"], "Helsinki-NLP/opus-mt-en-es")
        self.assertEqual(
            provenance["model_revision"], "49bb1e36b5aa78a5230b929667af95b4a4b66201"
        )
        self.assertEqual(provenance["model_sha256"], "c" * 64)
        self.assertEqual(provenance["settings"]["num_beams"], 6)
        self.assertEqual(provenance["settings"]["do_sample"], False)
        self.assertEqual(result["quality"]["alignment"], "recorded")
        self.assertEqual(result["source_bytes"], GOLDEN_SOURCE.encode("utf-8"))
        self.assertEqual(
            result["output_bytes"],
            "ES:Alice did not send three items to Bob.".encode("utf-8"),
        )

    def test_successful_response_never_claims_correctness(self):
        for backend in (argos_en_es_backend(), marian_en_es_backend()):
            with self.subTest(backend=backend.backend_id):
                result = self._transform(
                    ServerTranslationProcessor(backend, source_language="en")
                )
                quality = result["quality"]
                self.assertEqual(
                    quality["semantic_quality"], "not_independently_assessed"
                )
                self.assertEqual(quality["backend_id"], backend.backend_id)
                self.assertNotIn("qe_score", quality)

    def test_provenance_must_be_a_dict(self):
        invalid = ScriptedBackend(BackendTranslation(text="x", provenance=["not-a-dict"]))
        processor = ServerTranslationProcessor(invalid, source_language="en")
        with self.assertRaises(TypeError):
            processor.process(GOLDEN_SOURCE.encode("utf-8"), target_language="es")


class FixtureModeTests(unittest.TestCase):
    def _fixture_backend(self):
        return FixtureTranslationBackend(
            [{
                "source_language": "en",
                "target_language": "es",
                "source_text": GOLDEN_SOURCE,
                "target_text": GOLDEN_TARGET,
            }],
            recorded_from="scripted-mt/recorded",
        )

    def _run_pipeline(self, backend):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        runtime = USE(ledger_path=root / "events.jsonl")
        cas = ContentAddressedStore(root / "cas")
        source = TextSourceAdapter().ingest(
            runtime, cas, GOLDEN_SOURCE,
            source_ref="capture://text/use-041-fixture",
            language_hint="en",
        )
        receipt = TransformationPipeline(runtime, cas).transform(
            source.evidence_id,
            ServerTranslationProcessor(backend, source_language="en"),
            target_language="es", target_media_type="text/plain",
        )
        output = runtime.evidence[receipt.output_evidence_id]
        return {
            "content_hash": output.content_hash,
            "bytes": cas.get("sha256:" + output.content_hash),
            "quality": runtime.context[output.evidence_id]["quality"],
        }

    def test_fixture_replays_recorded_bytes_deterministically(self):
        first = self._run_pipeline(self._fixture_backend())
        second = self._run_pipeline(self._fixture_backend())
        self.assertEqual(first["bytes"], GOLDEN_TARGET.encode("utf-8"))
        self.assertEqual(first["content_hash"], second["content_hash"])

    def test_fixture_provenance_declares_fixture_mode_not_an_engine(self):
        result = self._run_pipeline(self._fixture_backend())
        provenance = result["quality"]["engine_provenance"]
        self.assertEqual(provenance["engine"], "fixture-replay")
        self.assertTrue(provenance["fixture_mode"])
        self.assertEqual(
            provenance["recorded_from_backend_id"], "scripted-mt/recorded"
        )
        self.assertFalse(
            provenance["engine"].startswith(("argos", "helsinki")),
            "fixture mode must never claim a real engine identity",
        )

    def test_fixture_rejects_unrecorded_source_loudly(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        runtime = USE(ledger_path=root / "events.jsonl")
        cas = ContentAddressedStore(root / "cas")
        source = TextSourceAdapter().ingest(
            runtime, cas, "Unrecorded source sentence.",
            source_ref="capture://text/use-041-fixture-unmatched",
            language_hint="en",
        )
        pipeline = TransformationPipeline(runtime, cas)
        before = len(runtime.evidence)
        with self.assertRaisesRegex(ValueError, "never guesses"):
            pipeline.transform(
                source.evidence_id,
                ServerTranslationProcessor(self._fixture_backend(), source_language="en"),
                target_language="es", target_media_type="text/plain",
            )
        self.assertEqual(len(runtime.evidence), before)
        failed = pipeline.history[-1]
        self.assertEqual(failed["kind"], "transformation.failed")

    def test_fixture_construction_requires_complete_records(self):
        with self.assertRaises(ValueError):
            FixtureTranslationBackend([])
        with self.assertRaises(ValueError):
            FixtureTranslationBackend([{"source_language": "en"}])
        with self.assertRaises(ValueError):
            FixtureTranslationBackend([{
                "source_language": "en", "target_language": "es",
                "source_text": GOLDEN_SOURCE, "target_text": "",
            }])
        with self.assertRaises(ValueError):
            FixtureTranslationBackend(
                [
                    {
                        "source_language": "en", "target_language": "es",
                        "source_text": GOLDEN_SOURCE, "target_text": GOLDEN_TARGET,
                    },
                    {
                        "source_language": "en", "target_language": "es",
                        "source_text": GOLDEN_SOURCE, "target_text": "different",
                    },
                ]
            )

    def test_golden_pair_fixture_preserves_negation_and_quantity(self):
        translated = self._run_pipeline(self._fixture_backend())["bytes"].decode("utf-8")
        self.assertEqual(translated, GOLDEN_TARGET)
        words = translated.split()
        self.assertIn("no", words)
        self.assertIn("tres", words)
        self.assertIn("Alicia", words)
        self.assertIn("Bob.", words)


if __name__ == "__main__":
    unittest.main()
