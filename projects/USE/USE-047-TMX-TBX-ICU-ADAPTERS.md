# USE-047 — TMX, TBX and ICU resource adapters

## Implemented

`use.resources.TmxMemoryAdapter`
- Reads TMX 1.4-compatible XML without modifying the source file.
- Preserves translation-unit IDs, language variants and properties.
- Provides exact source-segment lookup for a requested source/target language pair.
- Returns all exact candidates with source path and SHA-256; it does not rank or
  silently select a translation.

`use.resources.TbxTerminologyAdapter`
- Reads the supported TBX/MARTIF Basic-compatible subset.
- Preserves concept IDs, language-specific terms, definitions and subject fields.
- Finds exact terms at Unicode token boundaries and returns target-language
  candidates with concept provenance.
- Does not replace text or force a terminology choice.

`use.resources.IcuTextAdapter`
- Uses optional PyICU for NFC/NFD/NFKC/NFKD normalization and ICU sentence /
  grapheme boundary iteration.
- Produces a derived text analysis object; original source bytes remain in USE
  CAS unchanged.
- Imports PyICU lazily; core USE does not require the native ICU dependency.

## Coordinator integration

`SemanticCoreCoordinator` accepts optional TMX, TBX and ICU adapters. When
source and target languages are declared, exact TMX matches and TBX term
candidates are added to the run context. ICU analysis is added independently.
All three are passed to processors and retained in the run manifest and
append-only ledger. Suggestions are context, not automatic substitutions.

## Security and evidence boundaries

- XML resources are size-limited and DTD/entity declarations are rejected.
- Exact TMX matches are not fuzzy matches.
- TBX term matches are candidates, not proof of correct use in context.
- ICU normalization is a derived representation, never a rewrite of the source.
- Resource hashes and source references are retained for audit.

## Tests

Synthetic tests cover TMX exact lookup and provenance, TBX concept lookup,
DTD rejection, hash mismatch, ICU normalization/boundaries, and the complete
coordinator path that makes TMX/TBX/ICU context available to a processor.


## CI evidence
On source-code commit `f547f90614768dd4d8e58c0695631f4cb09b8bd9`, the USE integration
and peer-integration workflows both passed with 283 tests. The resource-specific
coordinator test verified TMX/TBX/ICU context reaches the Processor and remains
in the run manifest.
