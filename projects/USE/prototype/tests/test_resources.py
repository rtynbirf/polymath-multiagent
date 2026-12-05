from __future__ import annotations

import hashlib
import tempfile
import unicodedata
import unittest

from use import ContentAddressedStore, ProcessingResult, SemanticCoreCoordinator, USE
from use.resources import (
    IcuTextAdapter,
    ResourceFormatError,
    TbxTerminologyAdapter,
    TmxMemoryAdapter,
)


TMX = """<?xml version="1.0" encoding="UTF-8"?>
<tmx version="1.4">
  <header srclang="en" creationtool="fixture" creationtoolversion="1"/>
  <body>
    <tu tuid="tu-1">
      <prop type="domain">general</prop>
      <tuv xml:lang="en"><seg>Hello house.</seg></tuv>
      <tuv xml:lang="ru"><seg>Привет, дом.</seg></tuv>
    </tu>
  </body>
</tmx>
""".encode("utf-8")

TBX = """<?xml version="1.0" encoding="UTF-8"?>
<martif type="TBX-Basic">
  <text><body>
    <termEntry id="concept-house">
      <descrip type="subjectField">Architecture</descrip>
      <langSet xml:lang="en">
        <tig><term>house</term></tig>
        <descrip type="definition">A building for human habitation.</descrip>
      </langSet>
      <langSet xml:lang="ru">
        <tig><term>дом</term></tig>
      </langSet>
    </termEntry>
  </body></text>
</martif>
""".encode("utf-8")


class FakeNormalizer:
    def normalize(self, text):
        return unicodedata.normalize("NFC", text)


class FakeNormalizer2:
    @staticmethod
    def getNFCInstance():
        return FakeNormalizer()

    @staticmethod
    def getNFDInstance():
        return FakeNormalizer()

    @staticmethod
    def getNFKCInstance():
        return FakeNormalizer()

    @staticmethod
    def getNFKDInstance():
        return FakeNormalizer()


class FakeBreakIterator:
    def __init__(self, mode):
        self.mode = mode
        self.text = ""

    def setText(self, text):
        self.text = text

    def __iter__(self):
        if self.mode == "sentence":
            for i, char in enumerate(self.text):
                if char in ".!?":
                    yield i + 1
            if not self.text or self.text[-1] not in ".!?":
                yield len(self.text)
        else:
            for i in range(len(self.text)):
                yield i + 1


class FakeIcu:
    Normalizer2 = FakeNormalizer2

    class Locale:
        def __init__(self, value):
            self.value = value

    class BreakIterator:
        @staticmethod
        def createSentenceInstance(locale):
            return FakeBreakIterator("sentence")

        @staticmethod
        def createCharacterInstance(locale):
            return FakeBreakIterator("character")


class ResourceAdapterTests(unittest.TestCase):
    def test_tmx_exact_lookup_preserves_resource_provenance(self):
        adapter = TmxMemoryAdapter(TMX, source_ref="urn:test:tmx")
        matches = adapter.lookup("Hello house.", "en", "ru")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["target_candidates"], ["Привет, дом."])
        self.assertEqual(matches[0]["match_mode"], "exact")
        self.assertEqual(matches[0]["resource_sha256"], hashlib.sha256(TMX).hexdigest())
        self.assertEqual(adapter.lookup("hello house.", "en", "ru"), [])

    def test_tmx_hash_mismatch_and_dtd_are_rejected(self):
        with self.assertRaises(ResourceFormatError):
            TmxMemoryAdapter(TMX, source_ref="urn:test", expected_sha256="0" * 64)
        with self.assertRaises(ResourceFormatError):
            TmxMemoryAdapter(
                b'<!DOCTYPE tmx [<!ENTITY x "boom">]><tmx version="1.4"><body/></tmx>',
                source_ref="urn:test",
            )

    def test_tbx_finds_terms_at_token_boundaries_and_returns_concept(self):
        adapter = TbxTerminologyAdapter(TBX, source_ref="urn:test:tbx")
        matches = adapter.lookup_in_text("The house is old.", "en", "ru")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["matched_source_term"], "house")
        self.assertEqual(matches[0]["target_candidates"], ["дом"])
        self.assertEqual(matches[0]["concept"]["concept_id"], "concept-house")
        self.assertEqual(matches[0]["concept"]["subjects"], ["Architecture"])

    def test_icu_normalization_and_text_boundaries_are_derived_only(self):
        adapter = IcuTextAdapter(icu_module=FakeIcu)
        original = "Cafe\u0301. Next."
        result = adapter.analyze(original, locale="fr", normalization_form="NFC")
        self.assertEqual(result.normalized_text, "Café. Next.")
        self.assertTrue(result.normalization_changed)
        self.assertEqual(result.sentence_segments, ("Café.", " Next."))
        self.assertEqual(result.original_text, original)
        self.assertEqual(result.normalization_form, "NFC")



class CoordinatorResourceIntegrationTests(unittest.TestCase):
    def test_tmx_tbx_and_icu_context_reaches_processor_and_run_manifest(self):
        class ContextProcessor:
            processor_id = "resource-context-fixture"
            version = "1"

            def __init__(self):
                self.context = None

            def process(self, payload, **kwargs):
                self.context = kwargs.get("context", {})
                return ProcessingResult(
                    payload=payload,
                    media_type="text/plain",
                    language="ru",
                )

        with tempfile.TemporaryDirectory() as home:
            processor = ContextProcessor()
            coordinator = SemanticCoreCoordinator(
                USE(),
                ContentAddressedStore(home),
                tmx_memory=TmxMemoryAdapter(TMX, source_ref="urn:test:tmx"),
                tbx_terminology=TbxTerminologyAdapter(TBX, source_ref="urn:test:tbx"),
                icu_text=IcuTextAdapter(icu_module=FakeIcu),
            )
            result = coordinator.run_text(
                run_id="resource-context-001",
                source_bytes="Hello house.".encode("utf-8"),
                encoding="utf-8",
                source_ref="urn:test:source",
                source_language="en",
                target_language="ru",
                processors=[processor],
            )
            self.assertEqual(len(result.resource_context["translation_memory_matches"]), 1)
            self.assertEqual(len(result.resource_context["terminology_matches"]), 1)
            self.assertEqual(result.resource_context["icu_text_analysis"]["normalized_text"], "Hello house.")
            self.assertIn("translation_memory_matches", processor.context)
            self.assertIn("terminology_matches", processor.context)
            self.assertIn("icu_text_analysis", processor.context)
            self.assertEqual(coordinator.runtime.ledger.events[-1]["kind"], "semantic.run.completed")


if __name__ == "__main__":
    unittest.main()
