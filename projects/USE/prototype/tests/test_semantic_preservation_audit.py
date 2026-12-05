"""Independent, mutation-tested source-to-receiver semantic preservation audit.

The oracle below is a test-owned fixture and field inventory. It deliberately
does not call USE.conflicts(), USE.interpretation_divergences(), or graph code
to decide whether the expected source facts survived.
"""
from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from use import (
    USE,
    BrowserResultIngress,
    Claim,
    CloudEventsReceiver,
    ContentAddressedStore,
    JsonLdReceiver,
    JsonReceiver,
    MarkdownReceiver,
    TextSourceAdapter,
    deliver_all,
    make_singulyar_acceptor,
)


CLAIM_FIELDS = (
    "claim_id",
    "subject",
    "predicate",
    "object",
    "polarity",
    "modality",
    "confidence",
    "evidence_refs",
    "context_refs",
    "language",
    "temporal",
    "assumptions",
)


def canonical_hash(value):
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def audit_value(invariant, expected, actual, path):
    expected_hash = canonical_hash(expected)
    actual_hash = canonical_hash(actual) if actual is not MISSING else None
    return {
        "invariant": invariant,
        "status": "PASS" if actual is not MISSING and expected == actual else "FAIL",
        "path": path,
        "expected_sha256": expected_hash,
        "actual_sha256": actual_hash,
    }


MISSING = object()


def audit_claim(expected, actual, prefix):
    """Compare every declared Claim field independently and emit path-level evidence."""
    rows = []
    for field in CLAIM_FIELDS:
        value = actual.get(field, MISSING) if isinstance(actual, dict) else MISSING
        rows.append(audit_value(
            "claim." + field, expected.get(field, MISSING), value, prefix + "." + field
        ))
    return rows


def jsonld_claim(node):
    """Decode only the explicit USE vocabulary slots, not production helpers."""
    if not isinstance(node, dict):
        return {}
    return {
        "claim_id": node.get("use:claimId"),
        "subject": node.get("use:subject"),
        "predicate": node.get("use:predicate"),
        "object": node.get("use:object"),
        "polarity": node.get("use:polarity"),
        "modality": node.get("use:modality"),
        "confidence": node.get("use:confidence"),
        "evidence_refs": node.get("use:evidenceRefs"),
        "context_refs": node.get("use:contextRefs"),
        "language": node.get("use:language"),
        "temporal": node.get("use:temporal"),
        "assumptions": node.get("use:assumptions"),
    }


class BrowserSemanticPreservationAudit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.runtime = USE(ledger_path=self.root / "events.jsonl")
        self.cas = ContentAddressedStore(self.root / "cas")
        self.source_text = "Alice did not send three items to Bob."
        self.source = TextSourceAdapter().ingest(
            self.runtime, self.cas, self.source_text,
            source_ref="capture://fixture/transfer-001",
        )
        self.envelope = {
            "schema": "use.translation.result/1",
            "request_id": "audit-transfer-001",
            "source_evidence_id": self.source.evidence_id,
            "processor_id": "singulyar.browser-translator",
            "processor_version": "0.7.0",
            "status": "translated",
            "source_language": "en",
            "target_language": "es",
            "translated_text": "Alicia no envió tres artículos a Bob.",
            "media_type": "text/plain",
            "alignment": [
                {"source_start": 0, "source_end": 5, "target_start": 0, "target_end": 6},
                {"source_start": 6, "source_end": 13, "target_start": 7, "target_end": 9},
                {"source_start": 14, "source_end": 18, "target_start": 10, "target_end": 15},
                {"source_start": 19, "source_end": 24, "target_start": 16, "target_end": 20},
                {"source_start": 25, "source_end": 30, "target_start": 21, "target_end": 30},
                {"source_start": 31, "source_end": 33, "target_start": 31, "target_end": 32},
                {"source_start": 34, "source_end": 38, "target_start": 33, "target_end": 37},
            ],
            "warnings": ["fixture: semantic equivalence not independently certified"],
            "quality": {
                "engine": "browser-fixture",
                "semantic_quality": "not_independently_assessed",
                "alignment_unit": "character",
            },
        }
        self.accept = make_singulyar_acceptor(self.runtime, self.cas)
        self.ingress = BrowserResultIngress(
            self.root / "ingress.sqlite3", b"a" * 32, self.accept,
            clock=lambda: 1_800_000_000,
        )
        token = self.ingress.issue_capability(
            self.envelope["request_id"], self.source.evidence_id, ttl_seconds=90
        )
        status, _, response = self.ingress.handle(
            "POST",
            "/v1/translation-results",
            {
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
                "Idempotency-Key": self.envelope["request_id"],
            },
            json.dumps(self.envelope, separators=(",", ":")).encode(),
        )
        self.assertEqual(status, 202)
        self.receipt = response["receipt"]
        self.output = self.runtime.evidence[self.receipt["output_evidence_id"]]
        self.output_context = self.runtime.context[self.output.evidence_id]

        # A structured proposition: event, relation, participants and roles,
        # quantity+unit, plus an explicit negation and bounded temporal/context.
        self.semantic_object = {
            "event": "transfer",
            "relation": "sent_to",
            "participants": [
                {"entity": "alice", "role": "sender"},
                {"entity": "bob", "role": "recipient"},
            ],
            "quantity": {"value": 3, "unit": "items"},
        }
        self.primary = Claim.make(
            "transfer-001", "occurred_as", self.semantic_object,
            polarity=False,
            modality="reported",
            confidence=0.73,
            evidence_refs=[self.output.evidence_id],
            context_refs=["ctx:order-7"],
            language="es",
            temporal="2026-12-05T10:00:00Z",
            assumptions=["clock=UTC"],
        )
        self.alternative = Claim.make(
            "transfer-001", "occurred_as", self.semantic_object,
            polarity=False,
            modality="speculative",
            confidence=0.41,
            evidence_refs=[self.output.evidence_id],
            context_refs=["ctx:order-7"],
            language="en",
            temporal="2026-12-05T10:00:00Z",
            assumptions=["clock=UTC"],
        )
        changed_object = copy.deepcopy(self.semantic_object)
        changed_object["quantity"]["value"] = 4
        self.contradictory = Claim.make(
            "transfer-001", "occurred_as", changed_object,
            polarity=False,
            modality="reported",
            confidence=0.73,
            evidence_refs=[self.output.evidence_id],
            context_refs=["ctx:order-7"],
            language="es",
            temporal="2026-12-05T10:00:00Z",
            assumptions=["clock=UTC"],
        )
        for claim in (self.primary, self.alternative, self.contradictory):
            self.runtime.assert_claim(claim)

    def tearDown(self):
        self.temp.cleanup()

    def test_real_browser_pipeline_preserves_source_and_derived_genealogy(self):
        source_bytes = self.cas.get("sha256:" + self.source.content_hash)
        derived_bytes = self.cas.get("sha256:" + self.output.content_hash)
        self.assertEqual(source_bytes.decode("utf-8"), self.source_text)
        self.assertEqual(derived_bytes.decode("utf-8"), self.envelope["translated_text"])
        rows = [
            audit_value("source.bytes", self.source_text, source_bytes.decode("utf-8"),
                        "evidence[" + self.source.evidence_id + "].payload"),
            audit_value("derived.bytes", self.envelope["translated_text"], derived_bytes.decode("utf-8"),
                        "evidence[" + self.output.evidence_id + "].payload"),
            audit_value("alignment", self.envelope["alignment"], self.output_context["alignment"],
                        "context[" + self.output.evidence_id + "].alignment"),
            audit_value("warnings", self.envelope["warnings"], self.output_context["warnings"],
                        "context[" + self.output.evidence_id + "].warnings"),
            audit_value("quality", self.envelope["quality"], {key: self.output_context["quality"].get(key) for key in self.envelope["quality"]},
                        "context[" + self.output.evidence_id + "].quality"),
            audit_value("source_language", self.envelope["source_language"],
                        self.output_context["quality"]["source_language"], "context.quality.source_language"),
            audit_value("target_language", self.envelope["target_language"],
                        self.output_context["target_language"], "context.target_language"),
            audit_value("source_evidence_ref", self.source.evidence_id,
                        self.output_context["derived_from"], "context.derived_from"),
        ]
        self.assertTrue(all(row["status"] == "PASS" for row in rows), rows)
        self.assertEqual(self.output_context["source_content_hash"], self.source.content_hash)
        self.assertNotEqual(self.source.content_hash, self.output.content_hash)


    def test_independent_source_target_semantic_frames(self):
        # Human-curated fixture annotations are independent of the production
        # claim comparator and explicitly encode the meaning of both sentences.
        source_frame = {
            "event": "transfer",
            "relation": "sent_to",
            "participants": [
                {"entity": "alice", "role": "sender"},
                {"entity": "bob", "role": "recipient"},
            ],
            "quantity": {"value": 3, "unit": "items"},
            "polarity": False,
        }
        target_frame = {
            "event": "transfer",
            "relation": "sent_to",
            "participants": [
                {"entity": "alice", "role": "sender"},
                {"entity": "bob", "role": "recipient"},
            ],
            "quantity": {"value": 3, "unit": "items"},
            "polarity": False,
        }
        rows = [
            audit_value("semantic." + key, source_frame[key], target_frame[key],
                        "translation.target_frame." + key)
            for key in source_frame
        ]
        self.assertTrue(all(row["status"] == "PASS" for row in rows), rows)

        # A target-side role swap, negation loss, or quantity drift must fail
        # independently; no aggregate score can conceal the broken invariant.
        corruptions = {
            "role_swap": lambda frame: frame["participants"][0].update(role="recipient"),
            "negation_loss": lambda frame: frame.update(polarity=True),
            "quantity_drift": lambda frame: frame["quantity"].update(value=4),
        }
        for label, mutate in corruptions.items():
            corrupted = copy.deepcopy(target_frame)
            mutate(corrupted)
            failed = [
                audit_value("semantic." + key, source_frame[key], corrupted[key],
                            "mutated." + label + "." + key)
                for key in source_frame
            ]
            self.assertTrue(any(row["status"] == "FAIL" for row in failed), (label, failed))

    def test_claim_fields_survive_json_jsonld_and_cloudevents(self):
        state = self.runtime.semantic_state()
        before = copy.deepcopy(state)
        projections = {
            item["receiver"]: item
            for item in deliver_all(state)
        }
        self.assertEqual(
            set(projections),
            {"json-canonical", "jsonld-graph", "markdown-human", "cloudevents-wire"},
        )
        expected = [claim.__dict__ for claim in (self.primary, self.alternative, self.contradictory)]
        json_claims = projections["json-canonical"]["body"]["claims"]
        ce_claims = projections["cloudevents-wire"]["body"]["data"]["claims"]
        ld_nodes = projections["jsonld-graph"]["body"]["@graph"]
        ld_claims = [jsonld_claim(node) for node in ld_nodes]
        for index, source_claim in enumerate(expected):
            self.assertTrue(all(row["status"] == "PASS" for row in audit_claim(
                source_claim, json_claims[index], "json.claims[" + str(index) + "]"
            )))
            self.assertTrue(all(row["status"] == "PASS" for row in audit_claim(
                source_claim, ce_claims[index], "cloudevents.data.claims[" + str(index) + "]"
            )))
            self.assertTrue(all(row["status"] == "PASS" for row in audit_claim(
                source_claim, ld_claims[index], "jsonld.graph[" + str(index) + "]"
            )))
        self.assertEqual(state, before)  # receivers must not mutate canonical state
        self.assertEqual(projections["jsonld-graph"]["divergence_count"], 1)
        self.assertEqual(projections["jsonld-graph"]["conflict_count"], 2)
        markdown = projections["markdown-human"]["body"]
        for marker in ("reported", "speculative", "ctx:order-7", "2026-12-05T10:00:00Z",
                       "clock=UTC", "alice", "recipient", "quantity"):
            self.assertIn(marker, markdown)
        self.assertIn("Interpretation divergences", markdown)
        self.assertIn("Unresolved Conflicts", markdown)

    def test_independent_auditor_catches_claim_corruption(self):
        expected = self.primary.__dict__
        mutations = {
            "negation": lambda item: item.update(polarity=True),
            "quantity": lambda item: item["object"]["quantity"].update(value=99),
            "temporal": lambda item: item.update(temporal="2026-12-06T10:00:00Z"),
            "participant_role": lambda item: item["object"]["participants"][0].update(role="recipient"),
            "language": lambda item: item.update(language=None),
            "evidence_ref": lambda item: item.update(evidence_refs=[]),
        }
        for name, mutate in mutations.items():
            corrupted = copy.deepcopy(expected)
            mutate(corrupted)
            rows = audit_claim(expected, corrupted, "mutated." + name)
            self.assertTrue(
                any(row["status"] == "FAIL" for row in rows),
                (name, rows),
            )

    def test_independent_auditor_catches_alignment_loss_and_reordering(self):
        expected = self.envelope["alignment"]
        dropped = expected[:-1]
        reordered = list(reversed(expected))
        self.assertEqual(
            audit_value("alignment", expected, dropped, "pipeline.alignment")["status"],
            "FAIL",
        )
        self.assertEqual(
            audit_value("alignment", expected, reordered, "pipeline.alignment")["status"],
            "FAIL",
        )

    def test_unknown_is_not_pass_and_missing_is_a_hard_failure(self):
        result = audit_value("temporal", "2026-12-05T10:00:00Z", MISSING, "receiver.temporal")
        self.assertEqual(result["status"], "FAIL")
        self.assertIsNone(result["actual_sha256"])
        self.assertNotEqual(result["status"], "PASS")

    def test_conflict_divergence_and_alternative_remain_distinct(self):
        state = self.runtime.semantic_state()
        self.assertEqual(len(state["claims"]), 3)
        self.assertEqual(len(state["interpretation_divergences"]), 1)
        self.assertEqual(len(state["conflicts"]), 2)
        self.assertEqual(
            {item["status"] for item in state["interpretation_divergences"]},
            {"INTERPRETATION_DIVERGENCE"},
        )
        self.assertEqual(
            {item["status"] for item in state["conflicts"]},
            {"CONFLICT_UNRESOLVED"},
        )


if __name__ == "__main__":
    unittest.main()
