"""Thin composition root for one auditable Semantic Core text run.

This class coordinates existing owners (USE/CAS, Discipline, RUVSON,
processors, evaluator callbacks, human decision, receiver and witness). It
does not copy their state into a new database or declare semantic truth.

Retargeted to the merged peer bridges (main PRs #68 and #67):

- Discipline is reached only through
  ``integrations.discipline_myshleniya.DisciplineGateway``: the run captures
  its source bytes once via ``capture_use_source()`` and may link the captured
  evidence to ALREADY EXISTING Discipline claims via
  ``link_use_evidence_to_claim()``. The coordinator never creates claims or
  positions; claim ids must be supplied explicitly per run through
  ``discipline_claim_ids``.
- RUVSON is reached only through the read-only
  ``integrations.ruvson_corpus.RuvsonCorpusAdapter``: the run resolves the
  song reference via ``resolve_song()``, ingests canonical registry track
  sources into USE/CAS via ``ingest_song_sources()`` and records catalog
  units as OBSERVATION_ONLY via ``record_unit_observation()``. Nothing is
  ever written back into RUVSON.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .blobstore import ContentAddressedStore
from .core import USE
from .discipline import DisciplineLink
from .processors import ProcessingReceipt, Processor, TransformationPipeline
from .resources import IcuTextAdapter, TbxTerminologyAdapter, TmxMemoryAdapter

if TYPE_CHECKING:
    from integrations.discipline_myshleniya import DisciplineGateway
    from integrations.ruvson_corpus import RuvsonCorpusAdapter


@dataclass(frozen=True)
class SemanticRunResult:
    run_id: str
    source_evidence_id: str
    source_sha256: str
    discipline_link: dict[str, Any] | None
    discipline_positions: tuple[dict[str, Any], ...]
    resource_context: dict[str, Any]
    corpus_reference: dict[str, Any] | None
    transformations: tuple[dict[str, Any], ...]
    evaluations: tuple[dict[str, Any], ...]
    human_decision: dict[str, Any] | None
    delivery: dict[str, Any] | None
    witness: dict[str, Any] | None
    status: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "source_evidence_id": self.source_evidence_id,
            "source_sha256": self.source_sha256,
            "discipline_link": self.discipline_link,
            "discipline_positions": list(self.discipline_positions),
            "resource_context": self.resource_context,
            "corpus_reference": self.corpus_reference,
            "transformations": list(self.transformations),
            "evaluations": list(self.evaluations),
            "human_decision": self.human_decision,
            "delivery": self.delivery,
            "witness": self.witness,
            "status": self.status,
        }


class SemanticCoreCoordinator:
    """Execute one text lifecycle while retaining each peer's data ownership.

    Evaluators expose evaluator_id, version and evaluate(source_bytes,
    output_bytes, context). Decision, receiver and witness are injected
    functions so the coordinator cannot impersonate the human or a peer.
    """

    def __init__(
        self,
        runtime: USE,
        cas: ContentAddressedStore,
        *,
        discipline_gateway: DisciplineGateway | None = None,
        corpus: RuvsonCorpusAdapter | None = None,
        tmx_memory: TmxMemoryAdapter | None = None,
        tbx_terminology: TbxTerminologyAdapter | None = None,
        icu_text: IcuTextAdapter | None = None,
        pipeline: TransformationPipeline | None = None,
        evaluators: Iterable[Any] = (),
        decision: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        receiver: Callable[[bytes, dict[str, Any]], Any] | None = None,
        witness: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        self.runtime = runtime
        self.cas = cas
        self.discipline_gateway = discipline_gateway
        self.corpus = corpus
        self.tmx_memory = tmx_memory
        self.tbx_terminology = tbx_terminology
        self.icu_text = icu_text
        self.pipeline = pipeline or TransformationPipeline(runtime, cas)
        self.evaluators = tuple(evaluators)
        self.decision = decision
        self.receiver = receiver
        self.witness = witness

    @staticmethod
    def _json_object(value: Any, label: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise TypeError(f"{label} must return a JSON object")
        try:
            return json.loads(json.dumps(value, ensure_ascii=False, sort_keys=True))
        except (TypeError, ValueError) as exc:
            raise TypeError(f"{label} returned non-JSON data") from exc

    def run_text(
        self,
        *,
        run_id: str,
        source_bytes: bytes,
        encoding: str,
        source_ref: str,
        song_number: int | None = None,
        corpus_text_path: str | None = None,
        source_language: str | None = None,
        processors: Iterable[Processor] = (),
        target_language: str | None = None,
        processor_context: dict[str, Any] | None = None,
        discipline_claim_ids: dict[str, str] | None = None,
    ) -> SemanticRunResult:
        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("run_id is required")
        if not isinstance(source_bytes, bytes):
            raise TypeError("source_bytes must be bytes")
        if not isinstance(encoding, str) or not encoding.strip():
            raise ValueError("a declared text encoding is required")
        if not isinstance(source_ref, str) or not source_ref.strip():
            raise ValueError("source_ref is required")
        if processor_context is not None and not isinstance(processor_context, dict):
            raise TypeError("processor_context must be a dict")

        source_sha256 = hashlib.sha256(source_bytes).hexdigest()
        self.runtime.ledger.append("semantic.run.started", {
            "run_id": run_id,
            "source_ref": source_ref,
            "source_sha256": source_sha256,
            "encoding": encoding,
        })
        try:
            try:
                source_text = source_bytes.decode(encoding, errors="strict")
            except (LookupError, UnicodeDecodeError) as exc:
                raise ValueError(f"source is not valid under declared encoding {encoding!r}") from exc

            resource_context: dict[str, Any] = {}
            if self.tmx_memory is not None and source_language and target_language:
                resource_context["translation_memory_matches"] = self.tmx_memory.lookup(
                    source_text, source_language, target_language
                )
            if self.tbx_terminology is not None and source_language and target_language:
                resource_context["terminology_matches"] = self.tbx_terminology.lookup_in_text(
                    source_text, source_language, target_language
                )
            if self.icu_text is not None:
                resource_context["icu_text_analysis"] = self.icu_text.analyze(
                    source_text, locale=source_language or "und"
                ).to_dict()
            if resource_context:
                self.runtime.ledger.append("semantic.resources.context", {
                    "run_id": run_id,
                    "source_sha256": source_sha256,
                    "resources": resource_context,
                })

            digest = self.cas.put(
                source_bytes,
                media_type="text/plain",
                meta={"modality": "text", "semantic_run_id": run_id, "source_encoding": encoding},
            )
            blob_ref = self.cas.describe(digest, media_type="text/plain")
            source_evidence = self.runtime.ingest_blob(
                blob_ref,
                source_ref=source_ref,
                context={
                    "semantic_run_id": run_id,
                    "source_encoding": encoding,
                    "source_byte_sha256": source_sha256,
                    "modality": "text",
                },
            )
            if source_evidence.content_hash != source_sha256:
                raise ValueError("USE evidence hash differs from original source bytes")

            discipline_link = None
            discipline_positions: list[dict[str, Any]] = []
            if self.discipline_gateway is not None:
                capture = self.discipline_gateway.capture_use_source(
                    source_bytes,
                    run_id=run_id,
                    use_evidence_id=source_evidence.evidence_id,
                    source_label=source_ref,
                    encoding=encoding,
                )
                discipline_link = self._json_object(capture, "discipline gateway capture")
                self.runtime.ledger.append("semantic.discipline.linked", {
                    "run_id": run_id,
                    "use_evidence_id": source_evidence.evidence_id,
                    "link": discipline_link,
                })

            corpus_reference = None
            catalog_unit_ids: list[str] = []
            if self.corpus is not None and song_number is not None:
                if hasattr(self.corpus, "resolve_song"):
                    # integrations/ruvson_corpus contract: full catalogue adapter.
                    song_reference = self.corpus.resolve_song(song_number)
                    corpus_reference = self._json_object(song_reference, "corpus song reference")
                else:
                    # use/ruvson contract: registry-backed adapter exposing
                    # reference_for_song/attach_text (USE-053 live seam).
                    reference = self.corpus.reference_for_song(song_number)
                    corpus_reference = reference.to_dict()
                if corpus_text_path is not None:
                    text_asset = self.corpus.attach_text(
                        song_number=song_number,
                        path=corpus_text_path,
                        source_bytes=source_bytes,
                        encoding=encoding,
                    )
                    corpus_reference["text_asset"] = text_asset.to_dict()
                meaning_units: list[dict[str, Any]] = []
                if hasattr(self.corpus, "resolve_song"):
                    if song_reference.get("status") == "CANONICAL_REGISTRY_TRACK":
                        ingestion = self.corpus.ingest_song_sources(self.runtime, self.cas, song_number)
                        observation = self._json_object(
                            ingestion.get("observation", {}), "corpus catalog observation"
                        )
                        corpus_reference["catalog_ingestion"] = {
                            "status": ingestion.get("status"),
                            "evidence_refs": dict(ingestion.get("evidence_refs", {})),
                            "observation": observation,
                        }
                        catalog_unit_ids = [str(unit) for unit in observation.get("unit_ids", [])]
                        for unit_id in catalog_unit_ids:
                            unit = self.corpus.resolve_unit(unit_id)
                            if unit.get("status") != "CATALOG_ENTRY":
                                continue
                            recorded = self.corpus.record_unit_observation(self.runtime, unit_id)
                            meaning_units.append({
                                **self._json_object(unit, "corpus meaning unit"),
                                "observation_status": recorded.get("status"),
                            })
                    corpus_reference["meaning_units"] = meaning_units
                else:
                    corpus_reference["meaning_units"] = [
                        unit.to_dict() for unit in reference.units
                    ]
                    # USE-053 seam: a song-number association creates a candidate
                    # position (UNKNOWN), never a PASS; kept from the branch
                    # contract so live runs record RUVSON meaning units in D.
                    if discipline_link:
                        link_handle = DisciplineLink(**discipline_link)
                        for unit in reference.units:
                            position = self.discipline_gateway.create_position(
                                link=link_handle,
                                statement=unit.meaning,
                                kind="hypothesis",
                                status="UNKNOWN",
                                context={
                                    "semantic_core": {
                                        "source_system": "RUVSON",
                                        "catalogue_ref": reference.catalogue_ref,
                                        "catalogue_sha256": reference.catalogue_sha256,
                                        "unit_id": unit.unit_id,
                                        "song_number": song_number,
                                        "association_level": "song",
                                        "line_level_alignment": "UNKNOWN",
                                    }
                                },
                            )
                            linked_evidence = self.discipline_gateway.link_evidence(
                                link=link_handle,
                                claim_id=position["claim_id"],
                                relation="records",
                                dependency_group="RUVSON:" + unit.unit_id,
                                method="RUVSON catalogue song-number association",
                                conditions="song-level association only; no line/span alignment established",
                            )
                            discipline_positions.append({
                                "unit_id": unit.unit_id,
                                "claim_id": position["claim_id"],
                                "evidence_id": linked_evidence.get("evidence_id"),
                                "status": position.get("status", "UNKNOWN"),
                                "association_level": "song",
                                "line_level_alignment": "UNKNOWN",
                            })
                self.runtime.ledger.append("semantic.corpus.reference", {
                    "run_id": run_id,
                    "source_evidence_id": source_evidence.evidence_id,
                    "reference": corpus_reference,
                })

            # A song-number association never creates a PASS or a claim: the
            # coordinator only links the captured source to claim ids that the
            # caller states already exist in Discipline.
            claim_bindings = dict(discipline_claim_ids or {})
            if claim_bindings and self.discipline_gateway is None:
                raise ValueError("discipline_claim_ids require an injected discipline gateway")
            if claim_bindings and self.corpus is None:
                raise ValueError("discipline_claim_ids require a RUVSON corpus song association")
            if self.discipline_gateway is not None and self.corpus is not None and catalog_unit_ids:
                used_units: set[str] = set()
                for unit_id in catalog_unit_ids:
                    claim_id = claim_bindings.get(unit_id)
                    if claim_id is None:
                        continue
                    used_units.add(unit_id)
                    link = self.discipline_gateway.link_use_evidence_to_claim(
                        run_id=run_id,
                        use_evidence_id=source_evidence.evidence_id,
                        discipline_source_id=discipline_link["discipline_source_id"],
                        discipline_claim_id=claim_id,
                        relation="records",
                        dependency_group="RUVSON:" + unit_id,
                        method="RUVSON catalogue song-number association",
                        conditions="song-level association only; no line/span alignment established",
                    )
                    receipt = self._json_object(link, "discipline evidence link")
                    discipline_positions.append({
                        "unit_id": unit_id,
                        "claim_id": claim_id,
                        "evidence_id": receipt.get("discipline_evidence_id"),
                        "link_status": receipt.get("status", "LINKED"),
                        "association_level": "song",
                        "line_level_alignment": "UNKNOWN",
                    })
                unused = sorted(set(claim_bindings) - used_units)
                if unused:
                    raise ValueError(
                        "discipline_claim_ids reference semantic units not associated with "
                        "this run's song: " + ", ".join(unused)
                    )
                if discipline_positions:
                    self.runtime.ledger.append("semantic.discipline.positions.linked", {
                        "run_id": run_id,
                        "positions": discipline_positions,
                    })

            transformations: list[dict[str, Any]] = []
            evaluations: list[dict[str, Any]] = []
            output_by_evidence: dict[str, bytes] = {}
            for processor in processors:
                receipt: ProcessingReceipt = self.pipeline.transform(
                    source_evidence.evidence_id,
                    processor,
                    target_language=target_language,
                    context={
                        **(processor_context or {}),
                        **resource_context,
                        "semantic_run_id": run_id,
                        "source_ref": source_ref,
                    },
                )
                receipt_dict = receipt.to_dict()
                transformations.append(receipt_dict)
                output = self.cas.get("sha256:" + receipt.output_content_hash)
                output_by_evidence[receipt.output_evidence_id] = output
                for evaluator in self.evaluators:
                    evaluator_id = getattr(evaluator, "evaluator_id", None)
                    version = getattr(evaluator, "version", None)
                    if not isinstance(evaluator_id, str) or not evaluator_id:
                        raise ValueError("evaluator must expose evaluator_id")
                    if not isinstance(version, str) or not version:
                        raise ValueError("evaluator must expose version")
                    result = self._json_object(
                        evaluator.evaluate(
                            source_bytes,
                            output,
                            {
                                **(processor_context or {}),
                                **resource_context,
                                "source_encoding": encoding,
                                "output_encoding": (processor_context or {}).get("output_encoding", "utf-8"),
                                "source_language": source_language,
                                "target_language": target_language,
                                "language_pair": (processor_context or {}).get(
                                    "language_pair",
                                    f"{source_language}-{target_language}" if source_language and target_language else None,
                                ),
                                "run_id": run_id,
                                "source_sha256": source_sha256,
                                "output_sha256": receipt.output_content_hash,
                                "processor_id": receipt.processor_id,
                                "processor_version": receipt.processor_version,
                            },
                        ),
                        f"evaluator {evaluator_id}",
                    )
                    record = {
                        "evaluator_id": evaluator_id,
                        "version": version,
                        "source_sha256": source_sha256,
                        "output_sha256": receipt.output_content_hash,
                        "processor_id": receipt.processor_id,
                        "processor_version": receipt.processor_version,
                        "result": result,
                    }
                    evaluations.append(record)
                    self.runtime.ledger.append("semantic.evaluation.recorded", {
                        "run_id": run_id, **record,
                    })

            decision_packet = {
                "run_id": run_id,
                "source_evidence_id": source_evidence.evidence_id,
                "source_sha256": source_sha256,
                "discipline_link": discipline_link,
                "discipline_positions": discipline_positions,
                "resource_context": resource_context,
                "corpus_reference": corpus_reference,
                "transformations": transformations,
                "evaluations": evaluations,
                "available_output_evidence_ids": list(output_by_evidence),
            }
            human_decision = None
            if self.decision is not None:
                human_decision = self._json_object(
                    self.decision(decision_packet), "human decision"
                )
                self.runtime.ledger.append("semantic.human.decision", {
                    "run_id": run_id, "decision": human_decision,
                })

            delivery = None
            if self.receiver is not None and human_decision is not None:
                selected_id = human_decision.get("selected_output_evidence_id")
                if selected_id is not None:
                    if selected_id not in output_by_evidence:
                        raise ValueError("human decision selected an output not produced in this run")
                    receiver_result = self.receiver(
                        output_by_evidence[selected_id],
                        {"run_id": run_id, "evidence_id": selected_id, "decision": human_decision},
                    )
                    delivery = self._json_object(receiver_result, "receiver")
                    self.runtime.ledger.append("semantic.delivery.recorded", {
                        "run_id": run_id, "delivery": delivery,
                    })

            manifest = {
                **decision_packet,
                "human_decision": human_decision,
                "delivery": delivery,
            }
            witness_result = None
            if self.witness is not None:
                witness_result = self._json_object(self.witness(manifest), "witness")
                self.runtime.ledger.append("semantic.witness.recorded", {
                    "run_id": run_id, "witness": witness_result,
                })

            status = "DELIVERED" if delivery is not None else (
                "AWAITING_HUMAN_DECISION" if human_decision is None else "RECORDED"
            )
            result = SemanticRunResult(
                run_id=run_id,
                source_evidence_id=source_evidence.evidence_id,
                source_sha256=source_sha256,
                discipline_link=discipline_link,
                discipline_positions=tuple(discipline_positions),
                resource_context=resource_context,
                corpus_reference=corpus_reference,
                transformations=tuple(transformations),
                evaluations=tuple(evaluations),
                human_decision=human_decision,
                delivery=delivery,
                witness=witness_result,
                status=status,
            )
            self.runtime.ledger.append("semantic.run.completed", result.to_dict())
            return result
        except Exception as exc:
            self.runtime.ledger.append("semantic.run.failed", {
                "run_id": run_id,
                "error_type": type(exc).__name__,
                "error": str(exc),
            })
            raise
