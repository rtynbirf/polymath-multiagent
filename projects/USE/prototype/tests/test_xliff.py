"""XLIFF 2.x text bridge tests.

Written against unittest.TestCase so the canonical CI runner
(`python -m unittest discover -s tests`) collects them; pytest runs them too.
"""
import unittest

from use.xliff import XLIFFError, parse_xliff


XLIFF = """<?xml version="1.0"?>
<xliff xmlns="urn:oasis:names:tc:xliff:document:2.0"
       version="2.1" srcLang="pt-BR" trgLang="ug">
  <file id="f1">
    <unit id="u1">
      <segment id="s1">
        <source>Não envie <ph id="1" equiv="three"/> itens.</source>
        <target state="translated">ئۈچ تۈرنى ئەۋەتمەڭ.</target>
      </segment>
    </unit>
  </file>
</xliff>"""


class XLIFFBridge(unittest.TestCase):
    def test_imports_text_and_language_metadata(self):
        [segment] = parse_xliff(XLIFF)
        self.assertEqual((segment.unit_id, segment.segment_id), ("u1", "s1"))
        self.assertEqual(segment.source_language, "pt-BR")
        self.assertEqual(segment.target_language, "ug")
        self.assertEqual(segment.source_text, "Não envie  itens.")
        self.assertEqual(segment.target_text, "ئۈچ تۈرنى ئەۋەتمەڭ.")
        self.assertEqual(segment.state, "translated")

    def test_preserves_inline_markup_separately_from_plain_text(self):
        [segment] = parse_xliff(XLIFF)
        self.assertIn("<ph", segment.source_xml)
        self.assertIn('equiv="three"', segment.source_xml)
        # Inline elements must serialize with a default xmlns declaration,
        # not ElementTree-generated prefixes (regression guard for ns0:).
        self.assertNotIn("ns0:", segment.source_xml)

    def test_rejects_non_xliff_xml(self):
        with self.assertRaisesRegex(XLIFFError, "OASIS XLIFF"):
            parse_xliff("<root/>")

    def test_rejects_unsupported_version(self):
        with self.assertRaisesRegex(XLIFFError, "Unsupported XLIFF"):
            parse_xliff(
                '<xliff xmlns="urn:oasis:names:tc:xliff:document:2.0" version="1.2"/>'
            )

    def test_rejects_malformed_xml(self):
        with self.assertRaisesRegex(XLIFFError, "Malformed"):
            parse_xliff("<xliff")
