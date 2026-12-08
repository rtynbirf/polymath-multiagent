"""Opt-in live E2E: real Argos NMT + real COMET-QE + D + RUVSON + Nemoy.

This is deliberately excluded from ordinary unit CI. The dedicated workflow
sets USE_LIVE_MT_INFERENCE=1 and installs/downloads the real model artifacts.
No fixture processor or fake evaluator is used in this test.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import threading
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from http.server import ThreadingHTTPServer

LIVE = os.environ.get("USE_LIVE_MT_INFERENCE") == "1"
DISCIPLINE = os.environ.get("USE_DISCIPLINE_PATH")
NEMOY = os.environ.get("USE_NEMOY_PATH")
CATALOGUE = os.environ.get("USE_RUVSON_CATALOGUE_PATH")
for peer_path in (DISCIPLINE, NEMOY):
    if peer_path and str(Path(peer_path).resolve()) not in sys.path:
        sys.path.insert(0, str(Path(peer_path).resolve()))
MODEL_ID = "Unbabel/wmt20-comet-qe-da"
TRACK64_SHA256 = "f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591"
TRACK64_YOUTUBE_ID = "rWpYxmFjm9g"
LIVE_SONG_NUMBER = int(os.environ.get("USE_LIVE_SONG_NUMBER", "2"))
MARIAN_MODEL_ID = "Helsinki-NLP/opus-mt-ru-en"
MARIAN_REVISION = "fbd6dc73284f95536648512cc21d57f19191961a"
ARGOS_FROM = "ru"
ARGOS_TO = "en"
ARGOS_PACKAGE_VERSION = "1.9"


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


@unittest.skipUnless(
    LIVE and DISCIPLINE and NEMOY and CATALOGUE,
    "live model inference workflow and all three peer checkouts are required",
)
class LiveTranslationInferenceTests(unittest.TestCase):
    def test_real_argos_translation_comet_qe_and_full_evidence_genealogy(self):
        import argostranslate.package
        import nemoy_witness
        from comet import download_model, load_from_checkpoint
        from huggingface_hub import snapshot_download
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        import torch
        from branch_reconciliation import IndependentChecker
        from integrations.nemoy_svidetel import append_to_nemoy
        from thinking_engine.server import App, Handler
        from use import (
            ArgosTranslateBackend,
            HelsinkiNlpMarianBackend,
            CometEvaluator,
            ContentAddressedStore,
            SemanticCoreCoordinator,
            ServerTranslationProcessor,
            USE,
        )
        from use.discipline import DisciplineGateway
        from use.ruvson import RuvsonCorpusAdapter

        # Install one exact direct Argos model; no pivot or fixture fallback.
        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()
        candidates = [
            item for item in available
            if item.from_code == ARGOS_FROM
            and item.to_code == ARGOS_TO
            and item.package_version == ARGOS_PACKAGE_VERSION
        ]
        self.assertEqual(len(candidates), 1, "the pinned ru->en Argos package must be unique")
        argos_package = candidates[0]
        package_path = Path(argos_package.download())
        package_sha256 = sha256_file(package_path)
        with zipfile.ZipFile(package_path) as archive:
            metadata_entries = [
                name for name in archive.namelist()
                if name == "metadata.json" or name.endswith("/metadata.json")
            ]
            if len(metadata_entries) != 1:
                raise RuntimeError(
                    f"Argos model archive must contain exactly one metadata.json; found {metadata_entries}"
                )
            argos_package_metadata = json.loads(
                archive.read(metadata_entries[0]).decode("utf-8")
            )
        argostranslate.package.install_from_path(package_path)

        backend = ArgosTranslateBackend(
            ARGOS_FROM,
            ARGOS_TO,
            model_package_version=ARGOS_PACKAGE_VERSION,
            model_package_sha256=package_sha256,
        )

        # COMET WMT20 QE is reference-free and Apache-2.0. Load the real
        # checkpoint and fingerprint the exact downloaded artifact.
        checkpoint = Path(download_model(MODEL_ID))
        model_sha256 = sha256_tree(checkpoint)
        comet_model = load_from_checkpoint(str(checkpoint))
        evaluator = CometEvaluator(
            model=comet_model,
            model_id=MODEL_ID,
            reference_free=True,
            gpus=0,
            model_digest=model_sha256,
            score_scale="unbounded and noisy; use as a within-model ranking signal only; no absolute threshold",
        )

        catalogue_path = Path(CATALOGUE)
        data_dir = catalogue_path.parent
        repository_root = data_dir.parent
        registry_path = data_dir / "lyrics" / "registry.json"
        corpus = RuvsonCorpusAdapter(
            catalogue_path.read_bytes(),
            catalogue_ref="https://github.com/rtynbirf/ruvson-lyrics/blob/main/data/RUVSON_vse_smysly.json",
            expected_sha256="6165cdd7f20060b6bd9160b5ef45b855f7f32b6ba791a8ba33924edf7490b3ee",
            raw_registry=registry_path.read_bytes(),
                    )
        track = corpus.track_for_song(LIVE_SONG_NUMBER)
        self.assertIsNotNone(track)
        self.assertTrue(track.source_text_path)
        source_path = repository_root / track.source_text_path
        source_bytes = source_path.read_bytes()
        source_asset = corpus.attach_text(
            song_number=LIVE_SONG_NUMBER,
            path=track.source_text_path,
            source_bytes=source_bytes,
            encoding="utf-8",
        )
        self.assertEqual(source_asset.source_sha256, track.source_text_sha256)

        nemoy_ledger_path = nemoy_witness.LEDGER_PATH
        nemoy_ledger_existed = nemoy_ledger_path.exists()
        nemoy_ledger_original = nemoy_ledger_path.read_bytes() if nemoy_ledger_existed else b""
        checker = IndependentChecker()
        source_sha256 = hashlib.sha256(source_bytes).hexdigest()
        song_id = TRACK64_YOUTUBE_ID if LIVE_SONG_NUMBER == 64 else None
        if LIVE_SONG_NUMBER == 64:
            self.assertEqual(source_sha256, TRACK64_SHA256)
        witness_id = f"USE-LIVE-TRACK-{LIVE_SONG_NUMBER}-ARGOS-COMET-" + source_sha256[:12]

        def witness_callback_for(finding_id):
            def callback(manifest):
                return append_to_nemoy(
                    manifest,
                    finding_id,
                    datetime.now(timezone.utc).isoformat(),
                    nemoy_module=nemoy_witness,
                    checker=checker,
                )
            return callback

        witness_callback = witness_callback_for(witness_id)

        with tempfile.TemporaryDirectory(prefix="use-live-semantic-") as home:
            root = Path(home)
            Handler.app = App(root / "discipline")
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            runtime = USE(ledger_path=root / "use-ledger.jsonl")
            cas = ContentAddressedStore(root / "cas")
            try:
                coordinator = SemanticCoreCoordinator(
                    runtime,
                    cas,
                    discipline_gateway=DisciplineGateway(
                        f"http://127.0.0.1:{server.server_port}"
                    ),
                    corpus=corpus,
                    evaluators=[evaluator],
                    decision=lambda packet: {
                        "selected_output_evidence_id": packet["transformations"][0]["output_evidence_id"],
                        "decision": "accept-for-live-integration-test",
                        "decision_actor": "test-harness; not a production human session",
                    },
                    receiver=lambda payload, context: {
                        "delivered": True,
                        "output_sha256": hashlib.sha256(payload).hexdigest(),
                        "evidence_id": context["evidence_id"],
                    },
                    witness=witness_callback,
                )
                result = coordinator.run_text(
                    run_id=witness_id,
                    source_bytes=source_bytes,
                    encoding="utf-8",
                    source_ref=(
                        "https://github.com/rtynbirf/ruvson-lyrics/blob/main/"
                        + track.source_text_path
                    ),
                    song_number=LIVE_SONG_NUMBER,
                    corpus_text_path=track.source_text_path,
                    source_language="ru",
                    target_language="en",
                    processors=[ServerTranslationProcessor(backend, source_language="ru")],
                    processor_context={
                        "language_pair": "ru-en",
                        "language_coverage": (
                            "COMET model card lists Russian and English; "
                            "pair-specific reliability is not independently established"
                        ),
                        "output_encoding": "utf-8",
                    },
                )

                self.assertEqual(result.status, "DELIVERED")
                self.assertEqual(len(result.transformations), 1)
                self.assertEqual(len(result.evaluations), 1)
                self.assertEqual(result.evaluations[0]["evaluator_id"], "comet")
                score = result.evaluations[0]["result"]["raw_score"]
                self.assertIsInstance(score, (int, float))
                self.assertTrue(result.witness["ledger"]["valid"])
                self.assertTrue(result.witness["independent_statement_check"]["hash_ok"])
                self.assertFalse(result.witness["truth_attested"])
                self.assertEqual(runtime.ledger.verify()[0], True)
                self.assertTrue(Handler.app.store.verify()["ok"])

                output_evidence_id = result.transformations[0]["output_evidence_id"]
                output_hash = result.transformations[0]["output_content_hash"]
                translated_bytes = cas.get("sha256:" + output_hash)
                translated_text = translated_bytes.decode("utf-8")
                self.assertTrue(translated_text.strip())
                self.assertEqual(
                    result.evaluations[0]["output_sha256"],
                    hashlib.sha256(translated_bytes).hexdigest(),
                )

                # Second independent real translator: pinned Helsinki-NLP
                # OPUS-MT model (CC-BY-4.0), evaluated by the same COMET model.
                marian_snapshot = Path(snapshot_download(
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
                marian_model_sha256 = sha256_tree(marian_snapshot)
                marian_tokenizer = AutoTokenizer.from_pretrained(
                    str(marian_snapshot), local_files_only=True
                )
                marian_model = AutoModelForSeq2SeqLM.from_pretrained(
                    str(marian_snapshot), local_files_only=True
                )
                marian_model.eval()
                marian_backend = HelsinkiNlpMarianBackend(
                    model_id=MARIAN_MODEL_ID,
                    revision=MARIAN_REVISION,
                    model_sha256=marian_model_sha256,
                    model=marian_model,
                    tokenizer=marian_tokenizer,
                    torch_module=torch,
                    num_beams=6,
                    max_new_tokens=128,
                )
                marian_run_id = f"USE-LIVE-TRACK-{LIVE_SONG_NUMBER}-MARIAN-COMET-" + source_sha256[:12]
                marian_coordinator = SemanticCoreCoordinator(
                    runtime,
                    cas,
                    discipline_gateway=DisciplineGateway(
                        f"http://127.0.0.1:{server.server_port}"
                    ),
                    corpus=corpus,
                    evaluators=[evaluator],
                    decision=lambda packet: {
                        "decision": "hold-for-human-review",
                        "decision_actor": "test-harness; no production human session",
                        "selected_output_evidence_id": None,
                    },
                    receiver=lambda payload, context: {
                        "delivered": True,
                        "output_sha256": hashlib.sha256(payload).hexdigest(),
                        "evidence_id": context["evidence_id"],
                    },
                    witness=witness_callback_for(marian_run_id),
                )
                marian_result = marian_coordinator.run_text(
                    run_id=marian_run_id,
                    source_bytes=source_bytes,
                    encoding="utf-8",
                    source_ref=(
                        "https://github.com/rtynbirf/ruvson-lyrics/blob/main/"
                        + track.source_text_path
                    ),
                    song_number=LIVE_SONG_NUMBER,
                    corpus_text_path=track.source_text_path,
                    source_language="ru",
                    target_language="en",
                    processors=[ServerTranslationProcessor(marian_backend, source_language="ru")],
                    processor_context={
                        "language_pair": "ru-en",
                        "language_coverage": (
                            "Helsinki-NLP model card declares Russian→English; "
                            "this run does not establish semantic correctness"
                        ),
                        "output_encoding": "utf-8",
                    },
                )
                self.assertEqual(marian_result.status, "RECORDED")
                self.assertEqual(len(marian_result.transformations), 1)
                self.assertEqual(len(marian_result.evaluations), 1)
                self.assertIsNone(marian_result.delivery)
                self.assertEqual(
                    marian_result.human_decision["decision"],
                    "hold-for-human-review",
                )
                self.assertTrue(marian_result.witness["ledger"]["valid"])
                self.assertTrue(
                    marian_result.witness["independent_statement_check"]["hash_ok"]
                )
                marian_score = marian_result.evaluations[0]["result"]["raw_score"]
                self.assertIsInstance(marian_score, (int, float))
                marian_output_hash = marian_result.transformations[0]["output_content_hash"]
                marian_output_bytes = cas.get("sha256:" + marian_output_hash)
                marian_output_text = marian_output_bytes.decode("utf-8")
                self.assertTrue(marian_output_text.strip())
                self.assertEqual(
                    marian_result.evaluations[0]["output_sha256"],
                    hashlib.sha256(marian_output_bytes).hexdigest(),
                )
                self.assertEqual(runtime.ledger.verify()[0], True)
                self.assertTrue(Handler.app.store.verify()["ok"])

                artifact_dir = Path(os.environ.get("USE_LIVE_RUN_OUTPUT_PATH", "live-run-artifact"))
                artifact_dir.mkdir(parents=True, exist_ok=True)
                (artifact_dir / "source.txt").write_bytes(source_bytes)
                (artifact_dir / "translation.txt").write_bytes(translated_bytes)
                (artifact_dir / "marian-translation.txt").write_bytes(marian_output_bytes)
                (artifact_dir / "use-ledger.jsonl").write_bytes(
                    (root / "use-ledger.jsonl").read_bytes()
                )
                nemoy_bytes = nemoy_ledger_path.read_bytes() if nemoy_ledger_path.exists() else b""
                (artifact_dir / "nemoy-ledger.jsonl").write_bytes(nemoy_bytes)
                comparison_manifest = {
                    "schema": "use.live-engine-comparison/1",
                    "song_number": LIVE_SONG_NUMBER,
                    "song_id": song_id,
                    "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
                    "source_path": track.source_text_path,
                    "engines": [
                        {
                            "engine": "Argos Translate",
                            "backend_id": backend.backend_id,
                            "output_sha256": hashlib.sha256(translated_bytes).hexdigest(),
                            "comet_raw_score": score,
                            "decision": result.human_decision,
                            "delivery": result.delivery,
                        },
                        {
                            "engine": "Helsinki-NLP OPUS-MT",
                            "backend_id": marian_backend.backend_id,
                            "model_id": MARIAN_MODEL_ID,
                            "revision": MARIAN_REVISION,
                            "license": "CC-BY-4.0",
                            "model_sha256": marian_model_sha256,
                            "output_sha256": hashlib.sha256(marian_output_bytes).hexdigest(),
                            "comet_raw_score": marian_score,
                            "decision": marian_result.human_decision,
                            "delivery": marian_result.delivery,
                            "alignment": "line-level character spans; not semantic alignment",
                        },
                    ],
                    "selection": "NO_ENGINE_SELECTED_BY_SYSTEM",
                    "limitations": [
                        "COMET-QE scores are unbounded/noisy and are not truth verdicts.",
                        "A model score is not a sufficient selection rule.",
                        "Helsinki output is held for human review; no receiver delivery occurred.",
                    ],
                }
                (artifact_dir / "comparison-run.json").write_text(
                    json.dumps(comparison_manifest, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                manifest = {
                    "schema": "use.live-semantic-run/1",
                    "song_number": LIVE_SONG_NUMBER,
                    "song_id": song_id,
                    "run_id": witness_id,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "source": {
                        "repository": "rtynbirf/ruvson-lyrics",
                        "repository_ref": os.environ.get("USE_RUVSON_REF", "UNPINNED"),
                        "song_number": LIVE_SONG_NUMBER,
                        "song_id": song_id,
                        "title": track.title,
                        "path": track.source_text_path,
                        "encoding": "utf-8",
                        "sha256": hashlib.sha256(source_bytes).hexdigest(),
                        "bytes": len(source_bytes),
                    },
                    "translation": {
                        "processor_id": "use.server-translation",
                        "processor_version": "use.server-translation/1",
                        "backend_id": backend.backend_id,
                        "model_package": argos_package_metadata,
                        "model_package_download_urls": list(argos_package.links),
                        "model_package_sha256": package_sha256,
                        "source_language": "ru",
                        "target_language": "en",
                        "output_evidence_id": output_evidence_id,
                        "output_sha256": hashlib.sha256(translated_bytes).hexdigest(),
                        "output_bytes": len(translated_bytes),
                        "alignment": "absent",
                    },
                    "evaluator": {
                        "id": "comet",
                        "model_id": MODEL_ID,
                        "model_sha256": model_sha256,
                        "comet_library_version": __import__("importlib.metadata", fromlist=["version"]).version("unbabel-comet"),
                        "reference_free": True,
                        "raw_score": score,
                        "score_scale": "unbounded and noisy; ranking signal only",
                        "direction": "higher_is_better",
                        "language_coverage": "model card lists ru and en; pair reliability UNKNOWN",
                        "model_card": "https://huggingface.co/Unbabel/wmt20-comet-qe-da",
                    },
                    "discipline": {
                        "link": result.discipline_link,
                        "positions": list(result.discipline_positions),
                        "store_verification": Handler.app.store.verify(),
                    },
                    "human_decision": result.human_decision,
                    "delivery": result.delivery,
                    "nemoy_witness": result.witness,
                    "marian_comparison": {
                        "run_id": marian_run_id,
                        "backend_id": marian_backend.backend_id,
                        "model_id": MARIAN_MODEL_ID,
                        "model_revision": MARIAN_REVISION,
                        "model_sha256": marian_model_sha256,
                        "license": "CC-BY-4.0",
                        "output_sha256": hashlib.sha256(marian_output_bytes).hexdigest(),
                        "output_bytes": len(marian_output_bytes),
                        "comet_raw_score": marian_score,
                        "decision": marian_result.human_decision,
                        "delivery": marian_result.delivery,
                        "witness": marian_result.witness,
                    },
                    "use_ledger_verification": runtime.ledger.verify()[0],
                    "limitations": [
                        "COMET-QE is an evaluator observation, not a semantic truth verdict.",
                        "The COMET-QE score is unbounded/noisy; no absolute threshold is applied.",
                        "RUVSON song-level meaning references are not line-level translation references.",
                        "The decision actor is an integration-test harness, not a production human session.",
                        "Argos backend supplies no token/segment alignment; alignment remains absent.",
                    ],
                }
                (artifact_dir / "live-run.json").write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                print(json.dumps({
                    "run_id": witness_id,
                    "source_sha256": manifest["source"]["sha256"],
                    "output_sha256": manifest["translation"]["output_sha256"],
                    "backend_id": backend.backend_id,
                    "comet_model": MODEL_ID,
                    "comet_model_sha256": model_sha256,
                    "comet_raw_score": score,
                    "status": result.status,
                    "marian_status": marian_result.status,
                    "marian_comet_raw_score": marian_score,
                    "marian_output_sha256": hashlib.sha256(marian_output_bytes).hexdigest(),
                    "witness_valid": result.witness["ledger"]["valid"],
                    "artifact_dir": str(artifact_dir),
                }, ensure_ascii=False))
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)
                Handler.app.store.close()
                if nemoy_ledger_existed:
                    nemoy_ledger_path.write_bytes(nemoy_ledger_original)
                else:
                    nemoy_ledger_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
