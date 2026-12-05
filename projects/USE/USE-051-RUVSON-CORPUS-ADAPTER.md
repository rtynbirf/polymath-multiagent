# USE-051 — RUVSON corpus adapter

## Implemented boundary

`use.ruvson.RuvsonCorpusAdapter` is a read-only adapter for the existing
`rtynbirf/ruvson-lyrics` catalogue at
`data/RUVSON_vse_smysly.json`.

The adapter:
- verifies the exact catalogue bytes by SHA-256 before parsing when an expected
  digest is supplied;
- parses the existing `meta / axes / classes / groups / units` structure;
- preserves each unit's ID, class, group, essence, meaning, song-number
  references and axes;
- indexes units by song number without inventing line-level alignments;
- accepts lyric bytes separately with an explicit repository path and encoding;
- retains the original byte hash separately from the UTF-8 text hash;
- emits a coverage manifest that explicitly marks line-level alignment UNKNOWN.

## Verified source

- Repository: `rtynbirf/ruvson-lyrics`
- Path: `data/RUVSON_vse_smysly.json`
- Retrieved Git blob SHA-1: `c3247d783ccfc88025031f42d8850943334fa298`
- Independently calculated file SHA-256: `6165cdd7f20060b6bd9160b5ef45b855f7f32b6ba791a8ba33924edf7490b3ee`
- Catalogue version: `2.2`
- Declared unique track count in `meta.corpus.tracks`: `70`

The catalogue's own rules state that it contains meaning formulations, not
authorial lyric lines, and that units refer to songs by number. Therefore this
adapter deliberately reports `coverage_granularity=song` and
`line_level_alignment=UNKNOWN`. It does not infer a line, phrase, or span
relationship from a song-number association.

The repository README describes 71 karaoke axes and 70 unique songs. These
are different counting units; the adapter preserves the catalogue's declared
track count and separately reports the song numbers actually referenced by
meaning units.

## API

```python
from pathlib import Path
from use.ruvson import RuvsonCorpusAdapter

raw = Path("data/RUVSON_vse_smysly.json").read_bytes()
corpus = RuvsonCorpusAdapter.from_file_bytes(
    raw,
    expected_sha256="6165cdd7f20060b6bd9160b5ef45b855f7f32b6ba791a8ba33924edf7490b3ee",
)
reference = corpus.reference_for_song(2)
manifest = corpus.coverage_manifest()
```

For an exact lyric file, pass its actual bytes and path to `attach_text()`.
The adapter does not guess file names or map lyrics to lines in the meaning
catalogue.

## Tests

- Synthetic contract tests cover hash mismatch, strict decoding, multi-song
  references, duplicate unit IDs and coverage boundaries.
- CI checks out the real `ruvson-lyrics` repository and loads the catalogue
  using its known SHA-256. A changed upstream catalogue fails closed until its
  new bytes are inspected and the expected digest is deliberately updated.

## Explicit non-claims

- No claim of complete lyric-file inventory.
- No line-level semantic coverage.
- No claim that every song has a meaning unit.
- No promotion of catalogue descriptions to verified text-span evidence.
- No writes to the RUVSON source repository.
