# USE-051 — RUVSON corpus and lyric registry adapter

## Implemented

`use.ruvson.RuvsonCorpusAdapter` is a read-only adapter for two existing
sources in `rtynbirf/ruvson-lyrics`:

- `data/RUVSON_vse_smysly.json`: meaning units, classes, groups, axes and
  song-number references;
- `data/lyrics/registry.json`: exact LRC paths and per-file SHA-256 values.

The adapter:
- verifies catalogue and registry bytes by SHA-256 when expected digests are
  supplied;
- parses the existing `meta / axes / classes / groups / units` structure;
- indexes meaning units by their existing song-number references;
- verifies the exact registered path and SHA-256 before attaching an LRC or
  source-text asset;
- retains original-byte SHA-256 separately from the decoded UTF-8 SHA-256;
- emits a coverage manifest that explicitly marks line-level alignment UNKNOWN.

## Verified source inventory

Meaning catalogue:
- Git blob SHA-1: `c3247d783ccfc88025031f42d8850943334fa298`
- File SHA-256: `6165cdd7f20060b6bd9160b5ef45b855f7f32b6ba791a8ba33924edf7490b3ee`
- Catalogue version: `2.2`
- Meaning units: `70`
- Unique song-number references: `70`

Lyric registry:
- Schema: `lrc-registry/1`\n- Registry file SHA-256: `4a74da5a274eb35f5d2eb2acd685fcbf7496b471d6553f0b3dc008357ae47640`
- Registry declares: `68` tracks
- Live `data/lyrics/` directory: `68` numbered LRC files plus `registry.json`
- All `68` registry paths resolve to files.
- Meaning references `69` and `70` have no registered LRC entry.

The catalogue says its units are meaning formulations, not authorial lyric
lines, and that units refer to songs by number. The adapter therefore reports
song-level references and does not infer a line, phrase, or span relationship.
The repository README's 71 karaoke axes are a separate count and are not
treated as 71 LRC files.

## API

```python
from pathlib import Path
from use.ruvson import RuvsonCorpusAdapter

data = Path("data")
corpus = RuvsonCorpusAdapter.from_file_bytes(
    (data / "RUVSON_vse_smysly.json").read_bytes(),
    raw_registry=(data / "lyrics" / "registry.json").read_bytes(),
    expected_sha256="6165cdd7f20060b6bd9160b5ef45b855f7f32b6ba791a8ba33924edf7490b3ee",
)
reference = corpus.reference_for_song(2)
track = corpus.track_for_song(2)
manifest = corpus.coverage_manifest()
```

For an exact lyric file, pass the registry's exact path and the file's original
bytes to `attach_text()`. With the registry loaded, any path or byte hash that
does not match the record is rejected. Songs 69 and 70 cannot be attached as
LRC assets through this registry because no such entries exist there.

## Tests

- Synthetic tests cover hash mismatch, strict decoding, multi-song references,
  duplicate unit IDs, registered-path enforcement and text hash mismatch.
- CI checks out the real `ruvson-lyrics` repository, loads the real catalogue
  and registry, then opens and SHA-256-verifies all 68 registered LRC files.
- The real-corpus test asserts the 70 meaning references versus 68 registered
  lyric files and preserves the exact gap `[69, 70]`.

## Explicit non-claims

- No line-level semantic coverage.
- No claim that all meaning units align to all lines in a referenced song.
- No claim that missing registry entries imply that no text exists elsewhere.
- No promotion of catalogue descriptions to verified text-span evidence.
- No writes to the RUVSON source repository.
