import unittest
from types import SimpleNamespace

from use import ArgosTranslateBackend, ServerTranslationProcessor


class FakeTranslation:
    def __init__(self, output):
        self.output = output
        self.seen = []

    def translate(self, text):
        self.seen.append(text)
        return self.output


class FakeLanguage:
    def __init__(self, code, translation=None):
        self.code = code
        self.translation = translation

    def get_translation(self, target):
        return self.translation if target.code == "en" else None


class FakeArgosModule:
    def __init__(self, languages):
        self.languages = languages

    def get_installed_languages(self):
        return self.languages


class ArgosBackendTests(unittest.TestCase):
    def setUp(self):
        self.model_sha = "a" * 64
        self.translation = FakeTranslation("The moments are precious.")
        self.module = FakeArgosModule([
            FakeLanguage("ru", self.translation),
            FakeLanguage("en"),
        ])

    def backend(self):
        return ArgosTranslateBackend(
            "ru", "en",
            model_package_version="1.2.3",
            model_package_sha256=self.model_sha,
            translate_module=self.module,
        )

    def test_runs_installed_argos_translation_and_pins_model_identity(self):
        backend = self.backend()
        result = backend.translate(
            "Цени моменты.", source_language="ru-RU", target_language="en-US"
        )
        self.assertEqual(result.text, "The moments are precious.")
        self.assertEqual(self.translation.seen, ["Цени моменты."])
        self.assertIn("ru->en", backend.backend_id)
        self.assertIn("package=1.2.3", backend.backend_id)
        self.assertIn(self.model_sha, backend.backend_id)

    def test_refuses_unconfigured_source_or_target_language(self):
        backend = self.backend()
        with self.assertRaisesRegex(ValueError, "source language"):
            backend.translate("text", source_language="de", target_language="en")
        with self.assertRaisesRegex(ValueError, "requested target"):
            backend.translate("text", source_language="ru", target_language="fr")

    def test_server_processor_records_backend_without_claiming_semantic_quality(self):
        processor = ServerTranslationProcessor(self.backend(), source_language="ru")
        result = processor.process(
            "Цени моменты.".encode(),
            target_language="en",
            target_media_type="text/plain",
        )
        self.assertEqual(result.payload.decode(), "The moments are precious.")
        self.assertEqual(result.quality["semantic_quality"], "not_independently_assessed")
        self.assertEqual(result.quality["alignment"], "absent")
        self.assertIn("sha256=" + self.model_sha, result.quality["backend_id"])
        self.assertTrue(any("no alignment" in warning for warning in result.warnings))

    def test_model_package_hash_is_required(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            ArgosTranslateBackend(
                "ru", "en", model_package_version="1.0", model_package_sha256="bad"
            )


if __name__ == "__main__":
    unittest.main()
