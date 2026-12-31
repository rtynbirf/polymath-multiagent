"""USE-054: durable human review-choice ingress.

Covers the hard rules of ``use/review_choice.py``:

- session-bound actor (fail-closed auth, client actor text rejected);
- registry binding with 64-hex SHA validation and stale-revision guard;
- BEGIN IMMEDIATE idempotency: exact replay, changed-payload conflict,
  no derived receipt rows for duplicates or conflicts;
- one terminal choice per revision, concurrent terminal conflict,
  auditable REOPEN with revision bump;
- EDIT text persisted to the CAS before commit (artifact + abort paths);
- write-ahead commit before return with PENDING_D_SYNC gateway failure,
  retry and CloudEvent export;
- durability/crash recovery across reconnects and schema/contract parity.
"""

import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from use.blobstore import ContentAddressedStore
from use.host import SignedSessionAuthenticator
from use.review_choice import (
    ALLOWED_ACTIONS,
    CHOICE_SCHEMA,
    TERMINAL_ACTIONS,
    ReviewChoice,
    ReviewChoiceError,
    ReviewDecisionIngress,
    ReviewPackageRegistry,
)
from use.transport import validate_cloudevent

SECRET = b"review-choice-ingress-test-secret-0123456789"


def review_package(subjects=("owner-1",), *, revision=1, review_id="review-choice-test"):
    return {
        "schema": "singulyar.review.request/1",
        "review_id": review_id,
        "review_revision": revision,
        "run_id": "run-review-choice-test",
        "source": {"evidence_id": "source-test", "sha256": "a" * 64},
        "candidates": [],
        "allowed_actions": ["DEFER"],
        "authorization": {
            "schema": "singulyar.review.authorization/1",
            "reviewer_subjects": list(subjects),
        },
    }


def package_sha(subjects=("owner-1",), *, revision=1, review_id="review-choice-test"):
    payload = review_package(subjects, revision=revision, review_id=review_id)
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


PACKAGE = package_sha()


class ExplodingStore:
    """CAS stand-in whose put() always fails, for CAS-before-commit tests."""

    def put(self, data, *, media_type="application/octet-stream", meta=None):
        raise OSError("cas unavailable")


def choice_envelope(**overrides):
    envelope = {
        "schema": CHOICE_SCHEMA,
        "package_sha256": PACKAGE,
        "revision": 1,
        "action": "APPROVE",
        "note": None,
    }
    envelope.update(overrides)
    return envelope


def encode(envelope):
    return json.dumps(envelope, separators=(",", ":")).encode()


class ReviewHarness(unittest.TestCase):
    """Shared fixture: registry + ingress + signed host session helper."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.database = self.root / "review.sqlite3"
        self.cas = ContentAddressedStore(self.root / "cas")
        self.now = 1_900_000_000
        self.gateway_calls = []
        self.gateway_result = {"discipline_ref": "d:claim-1"}
        self.gateway = None
        self.authenticator = SignedSessionAuthenticator(SECRET, clock=lambda: self.now)
        self.cookie, _ = self.authenticator.sign_session("owner-1")
        self.registry = ReviewPackageRegistry(self.database)
        self.build_ingress()
        self.registry.register_package(review_package())

    def build_ingress(self, *, authenticator=None, **overrides):
        kwargs = {"cas": self.cas, "discipline_gateway": self.gateway, "clock": lambda: self.now}
        kwargs.update(overrides)
        self.ingress = ReviewDecisionIngress(
            self.database, self.authenticator if authenticator is None else authenticator,
            self.registry, **kwargs,
        )
        return self.ingress

    def enable_gateway(self, *, fail=False, result=None):
        self.gateway_calls = []
        self.gateway_fail = fail
        if result is not None:
            self.gateway_result = result
        self.gateway = self._gateway
        self.ingress.discipline_gateway = self._gateway

    def _gateway(self, receipt):
        self.gateway_calls.append(receipt)
        if getattr(self, "gateway_fail", False):
            raise RuntimeError("discipline gateway unavailable")
        return self.gateway_result

    def headers(self, cookie=None, **extra):
        return {"Cookie": self.cookie if cookie is None else cookie, **extra}

    def submit(self, envelope=None, *, headers=None, edited_text=None, body=None):
        envelope = choice_envelope() if envelope is None else envelope
        body = encode(envelope) if body is None else body
        return self.ingress.submit(
            self.headers() if headers is None else headers, body, edited_text=edited_text
        )

    def receipt_rows(self):
        db = self.ingress._connect()
        try:
            return db.execute("SELECT identity_sha256,payload_sha256 FROM review_receipts").fetchall()
        finally:
            db.close()

    def assert_review_error(self, callable_, status, code):
        with self.assertRaises(ReviewChoiceError) as caught:
            callable_()
        self.assertEqual(caught.exception.status, status, caught.exception.message)
        self.assertEqual(caught.exception.code, code, caught.exception.message)
        return caught.exception


class ReviewChoiceModelTests(ReviewHarness):
    def test_from_dict_validates_and_binds_actor(self):
        choice = ReviewChoice.from_dict(choice_envelope(note="human context"), actor="human:owner-1")
        self.assertEqual(choice.action, "APPROVE")
        self.assertEqual(choice.actor, "human:owner-1")
        self.assertEqual(choice.note, "human context")
        self.assertEqual(choice.wire_dict(), choice_envelope(note="human context"))
        self.assertTrue(choice.is_terminal())

    def test_from_dict_rejects_unknown_action(self):
        self.assert_review_error(
            lambda: ReviewChoice.from_dict(choice_envelope(action="MAYBE"), actor="human:owner-1"),
            422, "ACTION_UNSUPPORTED",
        )
        self.assert_review_error(
            lambda: ReviewChoice.from_dict(choice_envelope(package_sha256="AB" * 32), actor="human:owner-1"),
            422, "PACKAGE_SHA_INVALID",
        )

    def test_wire_dict_omits_actor_and_edited_text(self):
        choice = ReviewChoice.from_dict(choice_envelope(), actor="human:owner-1")
        self.assertEqual(
            set(choice.wire_dict()), {"schema", "package_sha256", "revision", "action", "note"}
        )
        self.assertNotIn("actor", choice.wire_dict())
        self.assertNotIn("edited_text", choice.wire_dict())
        # Client actor text is rejected before any state is touched.
        self.assert_review_error(
            lambda: ReviewChoice.from_dict(choice_envelope(actor="human:impersonator"), actor="human:owner-1"),
            422, "UNKNOWN_FIELD",
        )
        self.assert_review_error(
            lambda: ReviewChoice.from_dict(choice_envelope(edited_text="smuggled"), actor="human:owner-1"),
            422, "UNKNOWN_FIELD",
        )

    def test_identity_is_canonical_and_choice_frozen(self):
        plain = ReviewChoice.from_dict(choice_envelope(), actor="human:owner-1")
        noted = ReviewChoice.from_dict(choice_envelope(note="same decision, more words"), actor="human:owner-1")
        # Free-text note is excluded from identity, included in the payload hash.
        self.assertEqual(plain.identity_dict(), noted.identity_dict())
        self.assertNotEqual(plain.wire_dict(), noted.wire_dict())
        with self.assertRaises(dataclasses.FrozenInstanceError):
            plain.action = "REJECT"  # frozen dataclass mutation guard


class RegistryBindingTests(ReviewHarness):
    def test_registry_rejects_non_hex_sha(self):
        for bad in ("AB" * 32, "ab" * 31, "zz" * 32, "ab" * 33, 12345):
            self.assert_review_error(lambda bad=bad: self.registry.validate_sha256(bad), 422, "PACKAGE_SHA_INVALID")
            self.assert_review_error(
                lambda bad=bad: self.registry.register(bad if isinstance(bad, str) else "x" * 64),
                422, "PACKAGE_SHA_INVALID",
            )

    def test_authorization_fails_closed_for_wrong_subject_missing_policy_and_expiry(self):
        self.assert_review_error(
            lambda: self.registry.authorize(PACKAGE, "owner-2", now=self.now),
            404, "REVIEW_NOT_FOUND",
        )
        unscoped = review_package(review_id="review-without-audience")
        del unscoped["authorization"]
        with self.assertRaises(ReviewChoiceError) as missing_policy:
            self.registry.register_package(unscoped)
        self.assertEqual(missing_policy.exception.code, "AUTHORIZATION_REQUIRED")
        legacy_sha = "d" * 64
        self.registry.register(legacy_sha)
        self.assert_review_error(
            lambda: self.registry.authorize(legacy_sha, "owner-1", now=self.now),
            404, "REVIEW_NOT_FOUND",
        )
        expired = review_package(review_id="review-expired")
        expired["expires_at"] = "2026-12-18T00:00:00Z"
        expired_sha = self.registry.register_package(expired)["package_sha256"]
        self.assert_review_error(
            lambda: self.registry.authorize(expired_sha, "owner-1", now=self.now),
            404, "REVIEW_NOT_FOUND",
        )
        self.assertEqual(
            self.registry.authorize(PACKAGE, "owner-1", now=self.now)["review_id"],
            "review-choice-test",
        )

    def test_choice_for_unknown_package_is_rejected(self):
        self.assert_review_error(
            lambda: self.submit(choice_envelope(package_sha256="cd" * 32)),
            404, "REVIEW_NOT_FOUND",
        )
        self.assertEqual(self.receipt_rows(), [])
        self.assertEqual(self.registry.state("cd" * 32), None)


class AuthenticationTests(ReviewHarness):
    def test_missing_session_fails_closed(self):
        self.assert_review_error(
            lambda: self.ingress.submit({"Cookie": ""}, encode(choice_envelope())),
            401, "SESSION_MISSING",
        )
        self.assertEqual(self.receipt_rows(), [])
        # No authenticator configured at all: fail closed with 503.
        no_auth = ReviewDecisionIngress(
            self.database, None, self.registry, cas=self.cas, clock=lambda: self.now
        )
        with self.assertRaises(ReviewChoiceError) as caught:
            no_auth.submit(self.headers(), encode(choice_envelope()))
        self.assertEqual((caught.exception.status, caught.exception.code), (503, "AUTH_UNAVAILABLE"))

    def test_legacy_receipt_replay_is_scoped_to_authorized_reviewer(self):
        _, _, accepted = self.submit()
        other_cookie, _ = self.authenticator.sign_session("owner-2")
        self.assert_review_error(
            lambda: self.ingress.replay(
                self.headers(cookie=other_cookie),
                encode(choice_envelope()),
            ),
            404, "REVIEW_NOT_FOUND",
        )
        self.assertEqual(len(self.receipt_rows()), 1)
        self.assertEqual(
            self.ingress.stored_choice(PACKAGE)["choice_id"],
            accepted["receipt"]["choice_id"],
        )

    def test_tampered_session_rejected(self):
        encoded, _, signature = self.cookie.rpartition(".")
        forged = encoded + "." + ("0" if signature[0] != "0" else "1") + signature[1:]
        self.assert_review_error(
            lambda: self.submit(headers=self.headers(cookie=forged)),
            401, "SESSION_INVALID",
        )
        other = SignedSessionAuthenticator(b"different-secret-" + b"0" * 20, clock=lambda: self.now)
        cookie2, _ = other.sign_session("owner-1")
        self.assert_review_error(
            lambda: self.submit(headers=self.headers(cookie=cookie2)),
            401, "SESSION_INVALID",
        )
        self.assertEqual(self.receipt_rows(), [])

    def test_client_actor_text_rejected(self):
        self.assert_review_error(
            lambda: self.submit(choice_envelope(actor="human:impersonator")),
            422, "UNKNOWN_FIELD",
        )
        self.assertEqual(self.receipt_rows(), [])

    def test_actor_bound_from_authenticated_session(self):
        _, _, payload = self.submit()
        self.assertEqual(payload["actor"], "human:owner-1")
        self.assertEqual(payload["receipt"]["actor"], "human:owner-1")
        cookie2, _ = self.authenticator.sign_session("owner-8")
        package2 = package_sha(("owner-8",), review_id="review-choice-owner-8")
        self.registry.register_package(review_package(("owner-8",), review_id="review-choice-owner-8"))
        _, _, second = self.submit(choice_envelope(package_sha256=package2), headers=self.headers(cookie=cookie2))
        self.assertEqual(second["receipt"]["actor"], "human:owner-8")


class IdempotencyTests(ReviewHarness):
    def test_submit_persists_durable_receipt(self):
        status, headers, payload = self.submit()
        self.assertEqual(status, 202)
        self.assertEqual(headers["x-review-replayed"], "false")
        receipt = payload["receipt"]
        self.assertEqual(receipt["action"], "APPROVE")
        self.assertEqual(receipt["package_sha256"], PACKAGE)
        self.assertEqual(receipt["d_sync_status"], "NOT_CONFIGURED")
        self.assertEqual(receipt["authorization_policy"], "singulyar.review.authorization/1")
        self.assertEqual(receipt["authorization_subject"], "owner-1")
        self.assertIsNone(receipt["edited_text_sha256"])
        self.assertEqual(self.registry.state(PACKAGE), {"package_sha256": PACKAGE, "revision": 1, "status": "closed"})
        self.assertEqual(len(self.receipt_rows()), 1)

    def test_exact_replay_returns_stored_receipt(self):
        _, _, first = self.submit()
        status, headers, second = self.submit()
        self.assertEqual(status, 200)
        self.assertEqual(headers["x-review-replayed"], "true")
        self.assertEqual(second["receipt"]["choice_id"], first["receipt"]["choice_id"])
        self.assertEqual(len(self.receipt_rows()), 1)

    def test_changed_payload_conflicts(self):
        _, _, first = self.submit()
        self.assert_review_error(
            lambda: self.submit(choice_envelope(note="changed mind text")),
            409, "IDEMPOTENCY_CONFLICT",
        )
        rows = self.receipt_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], hashlib.sha256(encode(choice_envelope())).hexdigest())
        self.assertEqual(first["receipt"]["payload_sha256"], rows[0][1])

    def test_duplicate_and_conflict_persist_no_derived_rows(self):
        self.submit()
        self.submit()  # exact replay
        self.assert_review_error(
            lambda: self.submit(choice_envelope(note="different bytes")), 409, "IDEMPOTENCY_CONFLICT"
        )
        self.submit()  # replay again after the conflict
        self.assertEqual(len(self.receipt_rows()), 1)

    def test_oversized_payload_rejected(self):
        self.build_ingress(max_body_bytes=64)
        self.assert_review_error(
            lambda: self.submit(choice_envelope(note="x" * 200)), 413, "BODY_TOO_LARGE"
        )
        self.assertEqual(self.receipt_rows(), [])


class TerminalAndReopenTests(ReviewHarness):
    def test_stale_revision_rejected(self):
        self.assert_review_error(
            lambda: self.submit(choice_envelope(revision=2)), 409, "STALE_REVISION"
        )
        self.assertEqual(self.receipt_rows(), [])
        status, _, payload = self.submit(choice_envelope(revision=1))
        self.assertEqual(status, 202)
        self.assertEqual(payload["receipt"]["revision"], 1)

    def test_concurrent_terminal_conflict(self):
        _, _, first = self.submit(choice_envelope(action="APPROVE"))
        for action in ("REJECT", "EDIT"):
            self.assert_review_error(
                lambda action=action: self.submit(choice_envelope(action=action, note=None)),
                409, "TERMINAL_CONFLICT",
            )
        rows = self.receipt_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(first["receipt"]["choice_id"], self.ingress.stored_choice(PACKAGE)["choice_id"])
        self.assertEqual(self.registry.state(PACKAGE)["status"], "closed")

    def test_reopen_after_terminal(self):
        self.submit(choice_envelope(action="APPROVE"))
        status, _, payload = self.submit(choice_envelope(action="REOPEN", revision=1, note="new facts appeared"))
        self.assertEqual(status, 202)
        self.assertEqual(payload["receipt"]["action"], "REOPEN")
        self.assertEqual(self.registry.state(PACKAGE)["status"], "open")
        self.assertEqual(self.registry.state(PACKAGE)["revision"], 2)
        # The bumped revision makes the old one stale for new choices.
        self.assert_review_error(
            lambda: self.submit(choice_envelope(action="COMMENT", revision=1)), 409, "STALE_REVISION"
        )
        edited = b"revised receiver-readable text"
        _, _, follow = self.submit(
            choice_envelope(action="EDIT", revision=2), edited_text=edited
        )
        self.assertEqual(follow["receipt"]["revision"], 2)
        self.assertEqual(self.registry.state(PACKAGE)["status"], "closed")

    def test_reopen_while_open_rejected(self):
        self.assert_review_error(
            lambda: self.submit(choice_envelope(action="REOPEN")), 409, "REOPEN_NOT_ALLOWED"
        )
        self.assertEqual(self.receipt_rows(), [])
        self.assertEqual(self.registry.state(PACKAGE)["status"], "open")


class EditedTextCasTests(ReviewHarness):
    def test_edit_persists_cas_artifact(self):
        text = b"receiver-readable edited text"
        _, _, payload = self.submit(choice_envelope(action="EDIT"), edited_text=text)
        digest = payload["receipt"]["edited_text_sha256"]
        self.assertEqual(digest, hashlib.sha256(text).hexdigest())
        self.assertEqual(self.cas.get("sha256:" + digest), text)
        self.assertEqual(self.registry.state(PACKAGE)["status"], "closed")

    def test_edit_requires_text(self):
        self.assert_review_error(
            lambda: self.submit(choice_envelope(action="EDIT")), 422, "EDIT_TEXT_REQUIRED"
        )
        self.assertEqual(self.receipt_rows(), [])
        self.assertEqual(self.registry.state(PACKAGE)["status"], "open")
        self.assert_review_error(
            lambda: self.submit(choice_envelope(action="APPROVE"), edited_text=b"stray"),
            422, "EDIT_TEXT_UNEXPECTED",
        )

    def test_cas_failure_leaves_no_receipt(self):
        self.build_ingress(cas=ExplodingStore())
        self.assert_review_error(
            lambda: self.submit(choice_envelope(action="EDIT"), edited_text=b"never stored"),
            503, "EDIT_TEXT_STORE_FAILED",
        )
        self.assertEqual(self.receipt_rows(), [])
        self.assertEqual(self.registry.state(PACKAGE)["status"], "open")
        self.build_ingress(cas=None)
        self.assert_review_error(
            lambda: self.submit(choice_envelope(action="EDIT"), edited_text=b"x"),
            503, "EDIT_TEXT_STORE_UNAVAILABLE",
        )
        self.assertEqual(self.receipt_rows(), [])


class DisciplineSyncTests(ReviewHarness):
    def test_forward_success_records_reference(self):
        self.enable_gateway(result={"discipline_ref": "d:claim-42"})
        _, _, payload = self.submit()
        self.assertEqual(payload["d_sync_status"], "SYNCED")
        self.assertEqual(payload["receipt"]["discipline_ref"], "d:claim-42")
        self.assertEqual(self.gateway_calls[0]["choice_id"], payload["receipt"]["choice_id"])
        self.assertEqual(self.ingress.stored_choice(PACKAGE)["d_sync_status"], "SYNCED")
        self.assertEqual(self.ingress.pending_d_sync(), [])

    def test_gateway_failure_keeps_receipt_with_pending_d_sync(self):
        self.enable_gateway(fail=True)
        status, _, payload = self.submit()
        # Write-ahead commit before return: the decision is durable anyway.
        self.assertEqual(status, 202)
        self.assertEqual(payload["d_sync_status"], "PENDING_D_SYNC")
        self.assertEqual(len(self.gateway_calls), 1)
        self.assertEqual(len(self.ingress.pending_d_sync()), 1)
        self.assertEqual(self.registry.state(PACKAGE)["status"], "closed")

    def test_retry_pending_d_sync_forwards_again(self):
        self.enable_gateway(fail=True)
        _, _, failed = self.submit()
        self.assertEqual(len(self.gateway_calls), 1)
        self.gateway_fail = False
        summary = self.ingress.retry_pending_d_sync()
        self.assertEqual(summary, {"attempted": 1, "synced": 1, "still_pending": 0})
        self.assertEqual(len(self.gateway_calls), 2)
        self.assertEqual(self.ingress.pending_d_sync(), [])
        stored = self.ingress.stored_choice(PACKAGE)
        self.assertEqual(stored["choice_id"], failed["receipt"]["choice_id"])
        self.assertEqual(stored["discipline_ref"], "d:claim-1")
        self.assertEqual(self.ingress.retry_pending_d_sync()["attempted"], 0)

    def test_pending_d_sync_lists_stuck_receipts(self):
        package2 = package_sha(("owner-1",), review_id="review-choice-pending-2")
        self.registry.register_package(
            review_package(("owner-1",), review_id="review-choice-pending-2")
        )
        self.enable_gateway(fail=True)
        _, _, first = self.submit()
        _, _, second = self.submit(choice_envelope(package_sha256=package2))
        pending = self.ingress.pending_d_sync()
        self.assertEqual(
            [item["choice_id"] for item in pending],
            [first["receipt"]["choice_id"], second["receipt"]["choice_id"]],
        )

    def test_defer_requires_configured_gateway(self):
        self.assert_review_error(
            lambda: self.submit(choice_envelope(action="DEFER")), 422, "DEFER_NOT_CONFIGURED"
        )
        self.assertEqual(self.receipt_rows(), [])
        self.assertEqual(self.registry.state(PACKAGE)["status"], "open")
        self.enable_gateway()
        _, _, payload = self.submit(choice_envelope(action="DEFER"))
        self.assertEqual(payload["d_sync_status"], "SYNCED")
        self.assertEqual(payload["receipt"]["action"], "DEFER")

    def test_to_cloudevent_carries_receipt(self):
        self.submit()
        stored = self.ingress.stored_choice(PACKAGE)
        event = self.ingress.to_cloudevent(stored)
        self.assertEqual(event["specversion"], "1.0")
        self.assertEqual(event["type"], "use.review.decision")
        self.assertEqual(event["subject"], stored["choice_id"])
        self.assertEqual(event["data"]["schema"], CHOICE_SCHEMA)
        self.assertEqual(event["data"]["receipt"]["action"], "APPROVE")
        self.assertEqual(validate_cloudevent(event), [])
        self.assert_review_error(
            lambda: self.ingress.to_cloudevent({"note": "no choice_id here"}), 422, "RECEIPT_INVALID"
        )


class DurabilityTests(ReviewHarness):
    def test_receipt_survives_reconnect(self):
        _, _, payload = self.submit()
        body = encode(choice_envelope())
        rebuilt = self.build_ingress()
        status, headers, replayed = rebuilt.replay(self.headers(), body)
        self.assertEqual(status, 200)
        self.assertEqual(headers["x-review-replayed"], "true")
        self.assertEqual(replayed["receipt"]["choice_id"], payload["receipt"]["choice_id"])
        self.assertEqual(rebuilt.stored_choice(PACKAGE)["action"], "APPROVE")
        self.assertEqual(self.registry.state(PACKAGE)["status"], "closed")

    def test_crash_recovery_replays_and_retries_d_sync(self):
        self.enable_gateway(fail=True)
        text = b"edited before the simulated crash"
        _, _, accepted = self.submit(choice_envelope(action="EDIT"), edited_text=text)
        self.assertEqual(accepted["d_sync_status"], "PENDING_D_SYNC")
        digest = accepted["receipt"]["edited_text_sha256"]
        # Simulated crash: a fresh process reopens the same database.
        rebuilt = self.build_ingress()
        self.gateway_fail = False
        rebuilt.discipline_gateway = self._gateway
        status, _, replayed = rebuilt.replay(self.headers(), encode(choice_envelope(action="EDIT")))
        self.assertEqual(status, 200)
        self.assertEqual(replayed["receipt"]["choice_id"], accepted["receipt"]["choice_id"])
        # The CAS-before-commit artifact survived the crash.
        self.assertEqual(rebuilt.cas.get("sha256:" + digest), text)
        self.assertEqual(len(rebuilt.pending_d_sync()), 1)
        self.assertEqual(rebuilt.retry_pending_d_sync()["synced"], 1)
        self.assertEqual(rebuilt.pending_d_sync(), [])
        self.assertEqual(rebuilt.stored_choice(PACKAGE)["d_sync_status"], "SYNCED")


class SchemaContractTests(unittest.TestCase):
    def test_schema_matches_module_contract(self):
        path = Path(__file__).resolve().parents[1] / "schemas" / "singulyar-review-choice.schema.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["schema"]["const"], CHOICE_SCHEMA)
        self.assertEqual(schema["properties"]["action"]["enum"], list(ALLOWED_ACTIONS))
        self.assertEqual(len(schema["properties"]["action"]["enum"]), 7)
        self.assertEqual(schema["required"], ["schema", "package_sha256", "revision", "action"])
        self.assertFalse(schema["additionalProperties"])
        self.assertNotIn("edited_text", schema["properties"])
        self.assertNotIn("actor", schema["properties"])
        self.assertEqual(schema["properties"]["package_sha256"]["pattern"], "^[0-9a-f]{64}$")
        self.assertEqual(
            {name for name in TERMINAL_ACTIONS},
            {"APPROVE", "REJECT", "EDIT"},
        )


if __name__ == "__main__":
    unittest.main()
