"""Opt-in live EN→ES run: both real engines on the USE-031 golden control pair.

USE-041 live evidence. Two genuinely different local backends translate the
same golden negated-proposition source (EN→ES) through the same
``ServerTranslationProcessor`` pipeline:

- Argos Translate (installed ``en→es`` model package, pinned version);
- Helsinki-NLP OPUS-MT Marian (pinned model snapshot via transformers).

The run records real outputs, hashes and capability snapshots, and compares
the two engine outputs with each other. It deliberately performs no quality
verdict: a successful engine response is never treated as correctness, no
engine is selected, and ``semantic_quality`` stays
``not_independently_assessed`` because no independent metric runs here.

Excluded from ordinary unit CI: the dedicated live workflow sets
``USE_LIVE_ARGOS_EN_ES=1`` (light job) and ``USE_LIVE_MARIAN_EN_ES=1``
(heavy opt-in job) and installs the real model artifacts.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

LIVE_ARGOS = os.environ.get("USE_LIVE_ARGOS_EN_ES") == "1"
LIVE_MARIAN = os.environ.get("USE_LIVE_MARIAN_EN_ES") == "1"

GOLDEN_SOURCE = "Alice did not send three items to Bob."
GOLDEN_TARGET_ES = "Alicia no envió tres artículos a Bob."
ARGOS_FROM = "en"
ARGOS_TO = "es"
ARGOS_PACKAGE_VERSION = "1.0"
# Supplementary live control direction: the modern Argos package generation
# (es→en 1.9) is loadable under torch>=2.6 safe loading; en→es 1.0 (2021-era)
# is not — its embedded stanza tokenizer is a legacy non-zipfile checkpoint
# that weights_only=True refuses (bypassing safe load is forbidden, M-22).
ARGOS_REVERSE_FROM = "es"
ARGOS_REVERSE_TO = "en"
ARGOS_REVERSE_PACKAGE_VERSION = "1.9"
KNOWN_SAFE_LOAD_BOUNDARY = "weights_only"
MARIAN_MODEL_ID = "Helsinki-NLP/opus-mt-en-es"
MARIAN_REVISION = "49bb1e36b5aa78a5230b929667af95b4a4b66201"
MARIAN_LICENSE = "apache-2.0 (model card; verified from the pinned snapshot)"
NO_ENGINE_SELECTED = "NO_ENGINE_SELECTED_BY_SYSTEM"

LIMITATIONS = [
    "a completed engine response is provenance of origin, never a correctness certificate",
    "no independent QE metric ran in this comparison; semantic_quality stays not_independently_assessed",
    "single control sentence; no generalization to arbitrary inputs is claimed",
    "engine outputs are recorded and compared byte-wise; no engine is selected by the system",
    "the 2021-era Argos en->es 1.0 package embeds a legacy stanza tokenizer that "
    "torch>=2.6 safe loading (weights_only=True) refuses to load; bypassing safe "
    "load is forbidden (M-22), so this direction is recorded as an honest refusal",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_tree(path: Path) -> str:
    if path.is_file():
        return sha256_file(path)
    digest = hashlib.sha256()
    for item in sorted(p for p in path.rglob("*") if p.is_file()):
        digest.update(item.relative_to(path).as_posix().encode("utf-8"))
        digest.update(bytes.fromhex(sha256_file(item)))
    return digest.hexdigest()


def _artifact_dir() -> Path:
    return Path(os.environ.get("USE_LIVE_EN_ES_OUTPUT_PATH", "live-en-es-artifact"))


def _run_engine_live(
    backend,
    source_text: str,
    *,
    source_language: str,
    target_language: str,
) -> dict:
    """Translate ``source_text`` through the real pipeline and record evidence."""
    from use import (
        ContentAddressedStore,
        ServerTranslationProcessor,
        TextSourceAdapter,
        TransformationPipeline,
        USE,
        translation_capability_matrix,
    )

    with tempfile.TemporaryDirectory(prefix="use041-live-") as home:
        root = Path(home)
        runtime = USE(ledger_path=root / "events.jsonl")
        cas = ContentAddressedStore(root / "cas")
        source = TextSourceAdapter().ingest(
            runtime, cas, source_text,
            source_ref="golden://negated-proposition/use-041",
            language_hint=source_language,
        )
        pipeline = TransformationPipeline(runtime, cas)
        receipt = pipeline.transform(
            source.evidence_id,
            ServerTranslationProcessor(
                backend, source_language=source_language
            ),
            target_language=target_language,
            target_media_type="text/plain",
            context={
                "language_pair": f"{source_language}-{target_language}",
                "purpose": "USE-041 live golden control pair",
            },
        )
        output = runtime.evidence[receipt.output_evidence_id]
        output_bytes = cas.get("sha256:" + output.content_hash)
        source_bytes = cas.get("sha256:" + source.content_hash)
        quality = runtime.context[output.evidence_id]["quality"]
        # Byte-for-byte preservation contract, checked on the real run.
        assert source_bytes == source_text.encode("utf-8"), "source bytes changed"
        assert quality["semantic_quality"] == "not_independently_assessed", (
            "no independent metric ran; correctness must not be claimed"
        )
        assert output_bytes.decode("utf-8").strip(), "engine returned empty output"
        return {
            "backend_id": backend.backend_id,
            "engine_provenance": quality.get("engine_provenance"),
            "output_text": output_bytes.decode("utf-8"),
            "output_sha256": hashlib.sha256(output_bytes).hexdigest(),
            "output_bytes": len(output_bytes),
            "semantic_quality": quality["semantic_quality"],
            "translation_status": quality["translation_status"],
            "capability_matrix": translation_capability_matrix([backend]),
            "ledger_verified": runtime.ledger.verify()[0],
        }


def _install_argos_package(from_code: str, to_code: str, package_version: str):
    """Download+install one exact pinned Argos package; return its SHA-256."""
    import argostranslate.package

    argostranslate.package.update_package_index()
    available = argostranslate.package.get_available_packages()
    candidates = [
        item for item in available
        if item.from_code == from_code
        and item.to_code == to_code
        and item.package_version == package_version
    ]
    assert len(candidates) == 1, f"pinned {from_code}->{to_code} Argos package must be unique"
    package_path = Path(candidates[0].download())
    package_sha256 = sha256_file(package_path)
    argostranslate.package.install_from_path(package_path)
    return package_sha256


@unittest.skipUnless(LIVE_ARGOS, "USE_LIVE_ARGOS_EN_ES=1 (live workflow) required")
class LiveArgosEnEsTests(unittest.TestCase):
    def test_real_argos_en_es_golden_pair(self):
        from use import ArgosTranslateBackend, argos_installed_pairs

        package_sha256 = _install_argos_package(
            ARGOS_FROM, ARGOS_TO, ARGOS_PACKAGE_VERSION
        )
        backend = ArgosTranslateBackend(
            ARGOS_FROM,
            ARGOS_TO,
            model_package_version=ARGOS_PACKAGE_VERSION,
            model_package_sha256=package_sha256,
        )

        artifact_dir = _artifact_dir()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        (artifact_dir / "source.txt").write_bytes(GOLDEN_SOURCE.encode("utf-8"))
        base_manifest = {
            "schema": "use.live-engine-run/1",
            "engine": "argos-translate",
            "source_text": GOLDEN_SOURCE,
            "source_sha256": hashlib.sha256(GOLDEN_SOURCE.encode("utf-8")).hexdigest(),
            "model_package_version": ARGOS_PACKAGE_VERSION,
            "model_package_sha256": package_sha256,
            "library_version": backend.library_version,
            "installed_argos_pairs": argos_installed_pairs(),
            "limitations": LIMITATIONS,
        }
        try:
            run = _run_engine_live(
                backend, GOLDEN_SOURCE,
                source_language="en", target_language="es",
            )
        except Exception as exc:  # honest refusal, never a fake translation
            import traceback

            chain = traceback.format_exc()
            self.assertIn(
                KNOWN_SAFE_LOAD_BOUNDARY, chain,
                "unknown Argos failure mode; refusing to record it as the known "
                f"safe-load boundary. Full error:\n{chain}",
            )
            # The 2021-era en->es package cannot be loaded under torch>=2.6
            # safe loading. Record the refusal exactly; do not bypass (M-22).
            manifest = {
                **base_manifest,
                "engine_status": "UNAVAILABLE",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "boundary": (
                    "Argos en->es package 1.0 embeds a legacy stanza tokenizer "
                    "checkpoint; torch>=2.6 safe loading (weights_only=True) "
                    "refuses it and bypassing safe load is forbidden (M-22)"
                ),
            }
            (artifact_dir / "argos-run.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(json.dumps({
                "engine": "argos-translate",
                "engine_status": "UNAVAILABLE",
                "error_type": type(exc).__name__,
                "boundary": manifest["boundary"],
                "installed_pairs": manifest["installed_argos_pairs"],
            }, ensure_ascii=False))
            return

        (artifact_dir / "argos-translation.txt").write_text(
            run["output_text"], encoding="utf-8"
        )
        manifest = {
            **base_manifest,
            "engine_status": "TRANSLATED",
            **{key: value for key, value in run.items()
               if key not in ("output_text", "capability_matrix")},
            "capability_matrix": run["capability_matrix"],
        }
        (artifact_dir / "argos-run.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps({
            "engine": "argos-translate",
            "backend_id": backend.backend_id,
            "output_text": run["output_text"],
            "output_sha256": run["output_sha256"],
            "installed_pairs": manifest["installed_argos_pairs"],
        }, ensure_ascii=False))

    def test_real_argos_es_en_supplementary_control_run(self):
        """Supplementary real Argos attempt on the es→en package (1.9).

        Same honest-refusal discipline as the golden en→es run: the recorded
        outcome is either a real translation or the exact refusal. (The live
        ru→en Argos translation itself is already proven by the main
        `live-translation-inference` job on every run of this workflow.)
        """
        from use import ArgosTranslateBackend

        package_sha256 = _install_argos_package(
            ARGOS_REVERSE_FROM, ARGOS_REVERSE_TO, ARGOS_REVERSE_PACKAGE_VERSION
        )
        backend = ArgosTranslateBackend(
            ARGOS_REVERSE_FROM,
            ARGOS_REVERSE_TO,
            model_package_version=ARGOS_REVERSE_PACKAGE_VERSION,
            model_package_sha256=package_sha256,
        )
        base_manifest = {
            "schema": "use.live-engine-run/1",
            "engine": "argos-translate",
            "direction": "es->en",
            "source_text": GOLDEN_TARGET_ES,
            "source_sha256": hashlib.sha256(
                GOLDEN_TARGET_ES.encode("utf-8")
            ).hexdigest(),
            "model_package_version": ARGOS_REVERSE_PACKAGE_VERSION,
            "model_package_sha256": package_sha256,
            "library_version": backend.library_version,
            "limitations": LIMITATIONS,
        }
        try:
            run = _run_engine_live(
                backend, GOLDEN_TARGET_ES, source_language="es", target_language="en"
            )
        except Exception as exc:  # honest refusal, never a fake translation
            import traceback

            chain = traceback.format_exc()
            self.assertIn(
                KNOWN_SAFE_LOAD_BOUNDARY, chain,
                "unknown Argos failure mode; refusing to record it as the known "
                f"safe-load boundary. Full error:\n{chain}",
            )
            manifest = {
                **base_manifest,
                "engine_status": "UNAVAILABLE",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "boundary": (
                    "the es->en 1.9 package ships no embedded sentence-boundary "
                    "model; the stanza fallback checkpoint is refused by "
                    "torch>=2.6 safe loading (weights_only=True) and bypassing "
                    "safe load is forbidden (M-22)"
                ),
            }
            (artifact_dir := _artifact_dir()).mkdir(parents=True, exist_ok=True)
            (artifact_dir / "argos-es-en-run.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(json.dumps({
                "engine": "argos-translate",
                "direction": "es->en",
                "engine_status": "UNAVAILABLE",
                "error_type": type(exc).__name__,
                "boundary": manifest["boundary"],
            }, ensure_ascii=False))
            return

        (artifact_dir := _artifact_dir()).mkdir(parents=True, exist_ok=True)
        (artifact_dir / "argos-es-en-run.json").write_text(
            json.dumps({
                **base_manifest,
                "engine_status": "TRANSLATED",
                **{key: value for key, value in run.items()
                   if key != "output_text"},
                "output_text": run["output_text"],
            }, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps({
            "engine": "argos-translate",
            "direction": "es->en",
            "output_text": run["output_text"],
            "output_sha256": run["output_sha256"],
        }, ensure_ascii=False))


@unittest.skipUnless(LIVE_MARIAN, "USE_LIVE_MARIAN_EN_ES=1 (opt-in live job) required")
class LiveMarianEnEsComparisonTests(unittest.TestCase):
    def test_real_marian_en_es_golden_pair_and_two_engine_comparison(self):
        import torch
        from huggingface_hub import snapshot_download
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        from use import HelsinkiNlpMarianBackend

        snapshot = Path(snapshot_download(
            repo_id=MARIAN_MODEL_ID,
            revision=MARIAN_REVISION,
            allow_patterns=[
                "config.json",
                "generation_config.json",
                "pytorch_model.bin",
                "source.spm",
                "target.spm",
                "tokenizer_config.json",
                "vocab.json",
                "special_tokens_map.json",
            ],
        ))
        model_sha256 = sha256_tree(snapshot)
        tokenizer = AutoTokenizer.from_pretrained(str(snapshot), local_files_only=True)
        model = AutoModelForSeq2SeqLM.from_pretrained(str(snapshot), local_files_only=True)
        model.eval()
        backend = HelsinkiNlpMarianBackend(
            model_id=MARIAN_MODEL_ID,
            revision=MARIAN_REVISION,
            model_sha256=model_sha256,
            model=model,
            tokenizer=tokenizer,
            torch_module=torch,
            source_language="en",
            target_language="es",
            num_beams=6,
            max_new_tokens=128,
        )

        run = _run_engine_live(
            backend, GOLDEN_SOURCE, source_language="en", target_language="es"
        )
        # Determinism evidence for the pinned local engine: the same source,
        # model and settings must produce the same bytes twice.
        repeat = _run_engine_live(
            backend, GOLDEN_SOURCE, source_language="en", target_language="es"
        )
        self.assertEqual(run["output_sha256"], repeat["output_sha256"],
                         "pinned Marian beam search must be deterministic")

        artifact_dir = _artifact_dir()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        (artifact_dir / "source.txt").write_bytes(GOLDEN_SOURCE.encode("utf-8"))
        (artifact_dir / "marian-translation.txt").write_text(
            run["output_text"], encoding="utf-8"
        )
        marian_record = {
            "engine": "helsinki-nlp-marian",
            "model_id": MARIAN_MODEL_ID,
            "revision": MARIAN_REVISION,
            "model_sha256": model_sha256,
            "license": MARIAN_LICENSE,
            "deterministic_repeat_output_sha256": repeat["output_sha256"],
            **{key: value for key, value in run.items()
               if key != "output_text"},
            "output_text": run["output_text"],
        }

        argos_dir = os.environ.get("USE_LIVE_EN_ES_ARGOS_DIR")
        argos_record = None
        argos_manifest_path = (
            Path(argos_dir) / "argos-run.json" if argos_dir else None
        )
        argos_translation_path = (
            Path(argos_dir) / "argos-translation.txt" if argos_dir else None
        )
        if argos_manifest_path and argos_manifest_path.is_file():
            argos_manifest = json.loads(argos_manifest_path.read_text(encoding="utf-8"))
            argos_source = (Path(argos_dir) / "source.txt").read_bytes()
            self.assertEqual(
                argos_source, GOLDEN_SOURCE.encode("utf-8"),
                "the Argos artifact must cover the same golden source",
            )
            if argos_manifest.get("engine_status") == "UNAVAILABLE":
                argos_record = {
                    "engine": "argos-translate",
                    "engine_status": "UNAVAILABLE",
                    "model_package_version": argos_manifest["model_package_version"],
                    "model_package_sha256": argos_manifest["model_package_sha256"],
                    "library_version": argos_manifest["library_version"],
                    "error_type": argos_manifest.get("error_type"),
                    "boundary": argos_manifest.get("boundary"),
                }
            else:
                argos_record = {
                    "engine": "argos-translate",
                    "engine_status": "TRANSLATED",
                    "backend_id": argos_manifest["backend_id"],
                    "output_text": (argos_translation_path.read_text(encoding="utf-8")
                                    if argos_translation_path
                                    and argos_translation_path.is_file() else None),
                    "output_sha256": argos_manifest["output_sha256"],
                    "model_package_version": argos_manifest["model_package_version"],
                    "model_package_sha256": argos_manifest["model_package_sha256"],
                    "library_version": argos_manifest["library_version"],
                    "semantic_quality": argos_manifest["semantic_quality"],
                }
        else:
            argos_record = {
                "engine": "argos-translate",
                "engine_status": "NOT_RUN",
                "reason": (
                    "no Argos artifact directory supplied; the light Argos "
                    "live job did not run in this workflow"
                ),
            }

        supplementary_argos_path = (
            Path(argos_dir) / "argos-es-en-run.json" if argos_dir else None
        )
        supplementary = None
        if supplementary_argos_path and supplementary_argos_path.is_file():
            supplementary = json.loads(
                supplementary_argos_path.read_text(encoding="utf-8")
            )

        comparison = {
            "schema": "use.live-engine-comparison/1",
            "source_text": GOLDEN_SOURCE,
            "source_sha256": hashlib.sha256(GOLDEN_SOURCE.encode("utf-8")).hexdigest(),
            "engines": [argos_record, marian_record],
            "supplementary_argos_es_en_run": supplementary,
            "outputs_equal": (
                argos_record.get("output_sha256") == run["output_sha256"]
                if argos_record.get("engine_status") == "TRANSLATED" else None
            ),
            "selection": NO_ENGINE_SELECTED,
            "limitations": LIMITATIONS,
        }
        (artifact_dir / "comparison-run.json").write_text(
            json.dumps(comparison, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps({
            "engine": "helsinki-nlp-marian",
            "backend_id": backend.backend_id,
            "output_text": run["output_text"],
            "output_sha256": run["output_sha256"],
            "outputs_equal": comparison["outputs_equal"],
        }, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
