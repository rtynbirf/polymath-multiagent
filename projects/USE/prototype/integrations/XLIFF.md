# XLIFF 2.x text bridge

This is an integration of an existing OASIS exchange format into USE, not a new
translation engine and not a new semantic representation.

## Implemented

`use.xliff.parse_xliff(document)` reads XLIFF 2.0/2.1 and returns one
`XLIFFSegment` per `unit/segment`, carrying:

- unit and segment identifiers;
- source and target plain text;
- source and target language tags from `srcLang` / `trgLang`;
- target state;
- serialized inner XML for source and target, retaining inline elements such
  as `ph` rather than silently discarding their markup.

The bridge deliberately does not translate, normalize, infer equivalence, or
claim semantic preservation. A placeholder's `equiv` attribute remains in
`source_xml`; it is not silently inserted into `source_text`.

## Use

Run from `projects/USE/prototype`:

```python
from use.xliff import parse_xliff

segments = parse_xliff(open("job.xlf", encoding="utf-8").read())
for segment in segments:
    print(segment.source_language, segment.target_language)
    print(segment.source_text, "=>", segment.target_text)
```

## Boundaries / next integration work

- This first bridge imports XLIFF only; export and round-trip fidelity are not
  implemented.
- It handles `unit/segment` content and does not yet implement the complete
  XLIFF module/validation model.
- XML serialization preserves inline structure semantically, but not original
  byte-for-byte prefixes, whitespace, or attribute ordering.
- Run the prototype test suite and add real CAT-tool-produced XLIFF fixtures
  before treating this adapter as production-ready.

Specification: OASIS XLIFF Version 2.1,
https://docs.oasis-open.org/xliff/xliff-core/v2.1/os/xliff-core-v2.1-os.html
