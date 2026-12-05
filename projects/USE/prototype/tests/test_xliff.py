import pytest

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


def test_imports_text_and_language_metadata():
    [segment] = parse_xliff(XLIFF)
    assert (segment.unit_id, segment.segment_id) == ("u1", "s1")
    assert segment.source_language == "pt-BR"
    assert segment.target_language == "ug"
    assert segment.source_text == "Não envie three itens."
    assert segment.target_text == "ئۈچ تۈرنى ئەۋەتمەڭ."
    assert segment.state == "translated"


def test_preserves_inline_markup_separately_from_plain_text():
    [segment] = parse_xliff(XLIFF)
    assert "<ph" in segment.source_xml
    assert 'equiv="three"' in segment.source_xml


def test_rejects_non_xliff_xml():
    with pytest.raises(XLIFFError, match="OASIS XLIFF"):
        parse_xliff("<root/>")


def test_rejects_unsupported_version():
    with pytest.raises(XLIFFError, match="Unsupported XLIFF"):
        parse_xliff(
            '<xliff xmlns="urn:oasis:names:tc:xliff:document:2.0" version="1.2"/>'
        )


def test_rejects_malformed_xml():
    with pytest.raises(XLIFFError, match="Malformed"):
        parse_xliff("<xliff")
