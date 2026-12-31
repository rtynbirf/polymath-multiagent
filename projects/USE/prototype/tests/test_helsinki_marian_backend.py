import unittest
from types import SimpleNamespace

from use import HelsinkiNlpMarianBackend, ServerTranslationProcessor


class FakeBatchIds:
    def __init__(self, texts):
        self.texts = list(texts)
        self.shape = (len(self.texts), max((len(x.split()) for x in self.texts), default=0) + 1)

    def __len__(self):
        return len(self.texts)


class FakeTokenizer:
    def __call__(self, texts, **kwargs):
        return {
            "input_ids": FakeBatchIds(texts),
            "attention_mask": [1] * len(texts),
        }

    def batch_decode(self, generated, **kwargs):
        return generated


class FakeModel:
    def eval(self):
        return self

    def generate(self, input_ids, **kwargs):
        return ["EN:" + text for text in input_ids.texts]


class FakeInferenceMode:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeTorch:
    @staticmethod
    def inference_mode():
        return FakeInferenceMode()


class HelsinkiMarianBackendTests(unittest.TestCase):
    def setUp(self):
        self.backend = HelsinkiNlpMarianBackend(
            model_id="Helsinki-NLP/opus-mt-ru-en",
            revision="fbd6dc73284f95536648512cc21d57f19191961a",
            model_sha256="b" * 64,
            model=FakeModel(),
            tokenizer=FakeTokenizer(),
            torch_module=FakeTorch(),
        )

    def test_line_translation_preserves_blank_lines_urls_and_line_endings(self):
        source = "Заголовок\n\nhttps://example.test/x\r\nЦени моменты.\n"
        result = self.backend.translate(
            source, source_language="ru-RU", target_language="en-US"
        )
        self.assertEqual(
            result.text,
            "EN:Заголовок\n\nhttps://example.test/x\r\nEN:Цени моменты.\n",
        )
        self.assertTrue(all(a["granularity"] == "line" for a in result.alignment))
        self.assertEqual(len(result.alignment), 4)
        self.assertEqual(result.alignment[1]["kind"], "preserved")
        self.assertEqual(result.alignment[2]["kind"], "preserved")
        self.assertTrue(all(x["offset_unit"] == "unicode_codepoint" for x in result.alignment))
        self.assertTrue(any("not semantic alignment" in x for x in result.warnings))

    def test_server_processor_records_line_alignment_without_claiming_semantic_quality(self):
        processor = ServerTranslationProcessor(self.backend, source_language="ru")
        result = processor.process(
            "Цени моменты.".encode(),
            target_language="en",
            target_media_type="text/plain",
        )
        self.assertEqual(result.quality["alignment"], "recorded")
        self.assertEqual(result.quality["semantic_quality"], "not_independently_assessed")

    def test_rejects_wrong_language_pair(self):
        with self.assertRaisesRegex(ValueError, "ru source"):
            self.backend.translate("text", source_language="de", target_language="en")
        with self.assertRaisesRegex(ValueError, "en target"):
            self.backend.translate("text", source_language="ru", target_language="fr")

    def test_english_spanish_pair_is_configurable_and_pinned(self):
        backend = HelsinkiNlpMarianBackend(
            model_id="Helsinki-NLP/opus-mt-en-es",
            revision="49bb1e36b5aa78a5230b929667af95b4a4b66201",
            model_sha256="c" * 64,
            model=FakeModel(),
            tokenizer=FakeTokenizer(),
            torch_module=FakeTorch(),
            source_language="en",
            target_language="es",
        )
        result = backend.translate(
            "Alice did not send three items to Bob.",
            source_language="en-US",
            target_language="es-ES",
        )
        self.assertEqual(
            result.text, "EN:Alice did not send three items to Bob."
        )
        self.assertEqual(backend.backend_id.count("en->es"), 1)
        self.assertEqual(
            result.provenance["model_id"], "Helsinki-NLP/opus-mt-en-es"
        )
        self.assertEqual(result.provenance["settings"]["num_beams"], 6)
        self.assertEqual(result.provenance["settings"]["do_sample"], False)
        with self.assertRaisesRegex(ValueError, "en source"):
            backend.translate("text", source_language="ru", target_language="es")
        with self.assertRaisesRegex(ValueError, "es target"):
            backend.translate("text", source_language="en", target_language="de")

    def test_model_id_pair_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "encodes pair"):
            HelsinkiNlpMarianBackend(
                model_id="Helsinki-NLP/opus-mt-en-es",
                revision="49bb1e36b5aa78a5230b929667af95b4a4b66201",
                model_sha256="c" * 64,
                source_language="ru",
                target_language="en",
            )

    def test_multilingual_model_ids_do_not_encode_a_direct_pair(self):
        # multilingual collections do not encode one direct pair; the explicit
        # configuration is trusted and recorded, never guessed from the name
        backend = HelsinkiNlpMarianBackend(
            model_id="Helsinki-NLP/opus-mt-mul-en",
            revision="49bb1e36b5aa78a5230b929667af95b4a4b66201",
            model_sha256="c" * 64,
            source_language="de",
            target_language="en",
        )
        self.assertEqual(backend.from_code, "de")
        self.assertEqual(backend.to_code, "en")

    def test_requires_immutable_revision_and_model_digest(self):
        with self.assertRaisesRegex(ValueError, "immutable"):
            HelsinkiNlpMarianBackend(
                model_id="Helsinki-NLP/opus-mt-ru-en",
                revision="main",
                model_sha256="b" * 64,
            )
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            HelsinkiNlpMarianBackend(
                model_id="Helsinki-NLP/opus-mt-ru-en",
                revision="fbd6dc73284f95536648512cc21d57f19191961a",
                model_sha256="bad",
            )

    def test_refuses_silent_truncation(self):
        backend = HelsinkiNlpMarianBackend(
            model_id="Helsinki-NLP/opus-mt-ru-en",
            revision="fbd6dc73284f95536648512cc21d57f19191961a",
            model_sha256="b" * 64,
            model=FakeModel(),
            tokenizer=FakeTokenizer(),
            torch_module=FakeTorch(),
        )
        backend._tokenizer = type(
            "LongTokenizer",
            (),
            {
                "__call__": lambda self, texts, **kwargs: {
                    "input_ids": SimpleNamespace(shape=(len(texts), 513)),
                    "attention_mask": [1] * len(texts),
                },
                "batch_decode": lambda self, generated, **kwargs: generated,
            },
        )()
        with self.assertRaisesRegex(ValueError, "refusing silent truncation"):
            backend.translate("very long", source_language="ru", target_language="en")


if __name__ == "__main__":
    unittest.main()
