import hashlib
import unittest

from use.semantic_audit import (
    AnnotationSet,
    Participant,
    Proposition,
    Quantity,
    SemanticAuditError,
    SpanRef,
    audit_annotations,
)


def make_annotation(text, artifact_id, annotator, *, coverage="COMPLETE", proposition_id="p1",
                    polarity=False, participants=None, quantities=None, modality="reported",
                    temporal="2026-12-05T10:00:00Z", event="transfer", relation="sent_to"):
    start, end = 0, len(text)
    span = SpanRef.from_text(artifact_id, text, start, end)
    proposition = Proposition(
        proposition_id=proposition_id,
        span=span,
        event=event,
        relation=relation,
        participants=participants if participants is not None else (
            Participant("person:alice", "sender"), Participant("person:bob", "recipient")
        ),
        polarity=polarity,
        modality=modality,
        quantities=quantities if quantities is not None else (Quantity("count", "3", "item"),),
        temporal=temporal,
    )
    return AnnotationSet(
        annotation_id="ann:" + artifact_id,
        annotation_ref="evidence:annotation:" + artifact_id,
        artifact_id=artifact_id,
        artifact_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        annotator_id=annotator,
        method="human-curated-fixture/1",
        coverage=coverage,
        propositions=(proposition,),
    )


class SemanticAuditTests(unittest.TestCase):
    def setUp(self):
        self.source_text = "Alice did not send three items to Bob."
        self.target_text = "Alicia no envió tres artículos a Bob."
        self.source = make_annotation(self.source_text, "source", "annotator-A")
        self.target = make_annotation(self.target_text, "target", "annotator-B")

    def audit(self, source=None, target=None):
        return audit_annotations(self.source_text, source or self.source,
                                 self.target_text, target or self.target)

    def test_equal_annotated_propositions_pass_without_claiming_independence(self):
        report = self.audit()
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["schema"], "use.semantic-audit/1")
        self.assertEqual(report["independence"], "NOT_ESTABLISHED_BY_THIS_COMPARATOR")
        self.assertEqual(
            report["coverage_assurance"],
            "DECLARED_BY_ANNOTATOR_NOT_INDEPENDENTLY_VERIFIED",
        )
        self.assertEqual({row["status"] for row in report["findings"]}, {"PASS"})

    def test_negation_loss_is_a_fail(self):
        target = make_annotation(self.target_text, "target", "annotator-B", polarity=True)
        report = self.audit(target=target)
        self.assertEqual(report["status"], "FAIL")
        failed_dimensions = {
            row["dimension"]
            for row in report["findings"]
            if row["status"] == "FAIL"
        }
        self.assertIn("polarity", failed_dimensions)

    def test_participant_role_swap_is_a_fail(self):
        target = make_annotation(
            self.target_text, "target", "annotator-B",
            participants=(
                Participant("person:alice", "recipient"),
                Participant("person:bob", "sender"),
            ),
        )
        report = self.audit(target=target)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(
            any(
                row["dimension"] == "participants" and row["status"] == "FAIL"
                for row in report["findings"]
            )
        )

    def test_quantity_value_or_unit_drift_is_a_fail(self):
        target = make_annotation(self.target_text, "target", "annotator-B",
                                  quantities=(Quantity("count", "4", "item"),))
        self.assertEqual(self.audit(target=target)["status"], "FAIL")
        target = make_annotation(self.target_text, "target", "annotator-B",
                                  quantities=(Quantity("count", "3", "kilogram"),))
        self.assertEqual(self.audit(target=target)["status"], "FAIL")

    def test_modality_relation_and_time_are_compared(self):
        target = make_annotation(self.target_text, "target", "annotator-B", modality="possible")
        report = self.audit(target=target)
        self.assertTrue(
            any(
                row["dimension"] == "modality" and row["status"] == "FAIL"
                for row in report["findings"]
            )
        )
        target = make_annotation(
            self.target_text, "target", "annotator-B", relation="received_from"
        )
        self.assertTrue(
            any(
                row["dimension"] == "relation" and row["status"] == "FAIL"
                for row in self.audit(target=target)["findings"]
            )
        )
        target = make_annotation(
            self.target_text, "target", "annotator-B",
            temporal="2026-12-06T10:00:00Z",
        )
        self.assertTrue(
            any(
                row["dimension"] == "temporal" and row["status"] == "FAIL"
                for row in self.audit(target=target)["findings"]
            )
        )

    def test_missing_proposition_is_omission_only_with_complete_target_coverage(self):
        target = AnnotationSet(
            "ann:target", "evidence:annotation:target", "target",
            self.target.artifact_sha256, "annotator-B",
            "human-curated-fixture/1", "COMPLETE", (),
        )
        report = self.audit(target=target)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["findings"][0]["dimension"], "omission")
        partial = AnnotationSet(
            "ann:target", "evidence:annotation:target", "target",
            self.target.artifact_sha256, "annotator-B",
            "human-curated-fixture/1", "PARTIAL", (),
        )
        self.assertEqual(self.audit(target=partial)["status"], "UNKNOWN")

    def test_target_addition_requires_complete_source_coverage(self):
        extra = make_annotation(self.target_text, "target", "annotator-B", proposition_id="p2")
        target = AnnotationSet(
            "ann:target", "evidence:annotation:target", "target",
            extra.artifact_sha256, "annotator-B", "human-curated-fixture/1",
            "COMPLETE", (self.target.propositions[0], extra.propositions[0]),
        )
        report = self.audit(target=target)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(
            any(
                row["dimension"] == "addition" and row["status"] == "FAIL"
                for row in report["findings"]
            )
        )
        partial_source = make_annotation(
            self.source_text, "source", "annotator-A", coverage="PARTIAL"
        )
        self.assertEqual(self.audit(source=partial_source, target=target)["status"], "UNKNOWN")

    def test_partial_coverage_prevents_overall_pass(self):
        partial_source = make_annotation(
            self.source_text, "source", "annotator-A", coverage="PARTIAL"
        )
        report = self.audit(source=partial_source)
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertTrue(
            any(row["dimension"] == "coverage" and row["status"] == "UNKNOWN"
                for row in report["findings"])
        )

    def test_unspecified_dimension_is_unknown_not_pass(self):
        target = make_annotation(self.target_text, "target", "annotator-B", temporal=None)
        report = self.audit(target=target)
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertTrue(
            any(
                row["dimension"] == "temporal" and row["status"] == "UNKNOWN"
                for row in report["findings"]
            )
        )

    def test_artifact_or_span_mutation_is_rejected(self):
        wrong_sha = "0" * 64
        bad = AnnotationSet(
            self.target.annotation_id, "evidence:annotation:target",
            self.target.artifact_id, wrong_sha, self.target.annotator_id,
            self.target.method, self.target.coverage, self.target.propositions,
        )
        with self.assertRaises(SemanticAuditError):
            self.audit(target=bad)
        bad_span = SpanRef(
            "target", self.target.artifact_sha256, 0,
            len(self.target_text), "0" * 64,
        )
        p = self.target.propositions[0]
        bad_prop = Proposition(p.proposition_id, bad_span, p.event, p.relation, p.participants,
                               p.polarity, p.modality, p.quantities, p.temporal)
        bad_set = AnnotationSet(
            self.target.annotation_id, "evidence:annotation:target", "target",
            self.target.artifact_sha256, self.target.annotator_id,
            self.target.method, self.target.coverage, (bad_prop,),
        )
        with self.assertRaises(SemanticAuditError):
            self.audit(target=bad_set)

    def test_same_artifact_span_drift_is_unknown_not_silent_pass(self):
        text = "Alice sent three items to Bob."
        artifact_id = "shared-artifact"
        source_span = SpanRef.from_text(artifact_id, text, 0, len(text))
        target_span = SpanRef.from_text(artifact_id, text, 6, len(text))
        source_prop = Proposition(
            "shared-p1", source_span, event="transfer", relation="sent_to",
            participants=(Participant("person:alice", "sender"),
                          Participant("person:bob", "recipient")),
            polarity=True, modality="reported",
            quantities=(Quantity("count", "3", "item"),),
            temporal="2026-12-05T10:00:00Z",
        )
        target_prop = Proposition(
            "shared-p1", target_span, event="transfer", relation="sent_to",
            participants=source_prop.participants, polarity=True,
            modality="reported", quantities=source_prop.quantities,
            temporal=source_prop.temporal,
        )
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        source = AnnotationSet(
            "ann:shared-source", "evidence:shared-source", artifact_id, digest,
            "annotator-A", "fixture/1", "COMPLETE", (source_prop,),
        )
        target = AnnotationSet(
            "ann:shared-target", "evidence:shared-target", artifact_id, digest,
            "annotator-B", "fixture/1", "COMPLETE", (target_prop,),
        )
        report = audit_annotations(text, source, text, target)
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertTrue(any(
            row["dimension"] == "span_alignment" and row["status"] == "UNKNOWN"
            for row in report["findings"]
        ))

    def test_same_annotation_cannot_be_compared_with_itself(self):
        with self.assertRaises(SemanticAuditError):
            audit_annotations(self.source_text, self.source, self.target_text, self.source)

    def test_unicode_codepoint_spans_are_bound_to_exact_text(self):
        text = "Кот 🐈 не спит."
        span = SpanRef.from_text("unicode", text, 0, len(text))
        proposition = Proposition("unicode-p1", span, event="rest", relation="sleeps")
        annotation = AnnotationSet("ann:unicode", "evidence:unicode", "unicode",
                                   hashlib.sha256(text.encode("utf-8")).hexdigest(),
                                   "annotator", "unicode-fixture", "COMPLETE", (proposition,))
        annotation.validate(text)
        self.assertEqual(span.end, len(text))

    def test_no_propositions_is_unknown_even_if_both_coverage_flags_claim_complete(self):
        source = AnnotationSet(
            "ann:s", "evidence:annotation:s", "source",
            self.source.artifact_sha256, "annotator-A", "empty-fixture",
            "COMPLETE", (),
        )
        target = AnnotationSet(
            "ann:t", "evidence:annotation:t", "target",
            self.target.artifact_sha256, "annotator-B", "empty-fixture",
            "COMPLETE", (),
        )
        report = audit_annotations(self.source_text, source, self.target_text, target)
        self.assertEqual(report["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
