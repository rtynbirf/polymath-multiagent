from __future__ import annotations

import unittest

from use.human_choice_contract import HumanChoiceContractError, validate_human_choice


class HumanChoiceContractTests(unittest.TestCase):
    def setUp(self):
        self.package = {
            "review_id": "review-1",
            "review_revision": 3,
            "run_id": "run-64",
            "source": {"evidence_id": "source-1", "sha256": "a" * 64},
            "candidates": [{"candidate_id": "candidate-1", "sha256": "b" * 64}],
            "allowed_actions": ["ACCEPT_CANDIDATE", "EDIT_CANDIDATE", "REJECT_CANDIDATE",
                                "REQUEST_ALTERNATIVE", "MARK_AMBIGUOUS", "DEFER"],
        }
        self.event = {
            "schema": "singulyar.review.choice/1",
            "choice_id": "choice-1",
            "review_id": "review-1",
            "review_revision": 3,
            "run_id": "run-64",
            "source_evidence_id": "source-1",
            "source_sha256": "a" * 64,
            "action": "ACCEPT_CANDIDATE",
            "candidate_id": "candidate-1",
            "candidate_sha256": "b" * 64,
            "edited_text_evidence_id": None,
            "actor_ref": "person:pseudonymous-42",
            "context_refs": ["context:one"],
            "rationale": None,
            "idempotency_key": "idempotency-1",
            "occurred_at": "2026-12-08T10:00:00+00:00",
        }

    def validate(self, event=None):
        return validate_human_choice(event or self.event, self.package,
                                     authenticated_actor_ref="person:pseudonymous-42")

    def test_accepts_exact_package_bound_choice(self):
        self.assertEqual(self.validate()["choice_id"], "choice-1")

    def test_rejects_source_or_candidate_hash_substitution(self):
        for key in ("source_sha256", "candidate_sha256"):
            event = dict(self.event)
            event[key] = "c" * 64
            with self.subTest(key=key), self.assertRaises(HumanChoiceContractError):
                self.validate(event)

    def test_rejects_mismatched_review_run_revision_and_actor(self):
        for key, value in (("review_id", "other"), ("run_id", "other"),
                           ("review_revision", 2), ("actor_ref", "person:forged")):
            event = dict(self.event)
            event[key] = value
            with self.subTest(key=key), self.assertRaises(HumanChoiceContractError):
                self.validate(event)

    def test_rejects_naive_timestamp_and_missing_idempotency(self):
        event = dict(self.event)
        event["occurred_at"] = "2026-12-08T10:00:00"
        with self.assertRaises(HumanChoiceContractError):
            self.validate(event)
        event = dict(self.event)
        del event["idempotency_key"]
        with self.assertRaises(HumanChoiceContractError):
            self.validate(event)

    def test_edit_requires_separately_registered_evidence_reference(self):
        event = dict(self.event, action="EDIT_CANDIDATE")
        with self.assertRaises(HumanChoiceContractError):
            self.validate(event)
        event["edited_text_evidence_id"] = "evidence:edited-1"
        self.assertEqual(self.validate(event)["action"], "EDIT_CANDIDATE")


if __name__ == "__main__":
    unittest.main()
