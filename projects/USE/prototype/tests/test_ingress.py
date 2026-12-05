import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path

from use.ingress import BrowserResultIngress


class BrowserIngressTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.secret = b"x" * 32
        self.calls = []
        self.now = 1_800_000_000
        self.ingress = BrowserResultIngress(
            Path(self.tmp.name) / "ingress.sqlite3", self.secret,
            lambda value: self.calls.append(value) or {"output_evidence_id": "ev-derived"},
            clock=lambda: self.now,
        )
        self.envelope = {
            "schema": "use.translation.result/1", "request_id": "req-1",
            "source_evidence_id": "ev-source", "processor_id": "singulyar.browser-translator",
            "processor_version": "0.7.0", "status": "translated",
            "source_language": "en", "target_language": "es",
            "translated_text": "hola", "media_type": "text/plain",
            "alignment": [], "warnings": [], "quality": {},
        }
        self.body = json.dumps(self.envelope, separators=(",", ":")).encode()

    def tearDown(self):
        self.tmp.cleanup()

    def signed(self, body=None, timestamp=None, **extra):
        body = self.body if body is None else body
        ts = str(self.now if timestamp is None else timestamp)
        sig = hmac.new(self.secret, ts.encode() + b"\n" + body, hashlib.sha256).hexdigest()
        headers = {"X-USE-Timestamp": ts, "X-USE-Signature": "sha256=" + sig, **extra}
        return headers, body

    def test_accepts_and_persists_receipt(self):
        headers, body = self.signed()
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 202)
        self.assertEqual(response["receipt"]["output_evidence_id"], "ev-derived")
        self.assertEqual(len(self.calls), 1)

    def test_identical_retry_is_idempotent(self):
        headers, body = self.signed()
        self.ingress.handle("POST", "/v1/translation-results", headers, body)
        status, out_headers, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 200)
        self.assertEqual(out_headers["x-use-replayed"], "true")
        self.assertEqual(response["request_id"], "req-1")
        self.assertEqual(len(self.calls), 1)

    def test_reused_request_id_with_changed_payload_is_conflict(self):
        h1, b1 = self.signed()
        self.ingress.handle("POST", "/v1/translation-results", h1, b1)
        changed = dict(self.envelope, translated_text="bonjour")
        h2, b2 = self.signed(json.dumps(changed, separators=(",", ":")).encode())
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", h2, b2)
        self.assertEqual(status, 409)
        self.assertEqual(response["error"]["code"], "IDEMPOTENCY_CONFLICT")
        self.assertEqual(len(self.calls), 1)

    def test_bad_signature_rejected(self):
        headers, body = self.signed()
        headers["X-USE-Signature"] = "sha256=" + "0" * 64
        self.assertEqual(self.ingress.handle("POST", "/v1/translation-results", headers, body)[0], 401)

    def test_stale_timestamp_rejected(self):
        headers, body = self.signed(timestamp=self.now - 301)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "AUTH_TIMESTAMP_STALE")

    def test_oversized_body_rejected(self):
        small = BrowserResultIngress(Path(self.tmp.name) / "small.sqlite3", self.secret, lambda _: {})
        self.assertEqual(small.handle("POST", "/v1/translation-results", {}, b"x" * 1_048_577)[0], 413)

    def test_malformed_json_rejected(self):
        headers, body = self.signed(b"{")
        self.assertEqual(self.ingress.handle("POST", "/v1/translation-results", headers, body)[0], 400)

    def test_correlation_header_must_match(self):
        headers, body = self.signed(**{"Idempotency-Key": "other"})
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 409)
        self.assertEqual(response["error"]["code"], "CORRELATION_MISMATCH")

    def test_callback_failure_is_retryable(self):
        calls = []
        def fail_once(_):
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("downstream unavailable")
            return {"ok": True}
        failing = BrowserResultIngress(Path(self.tmp.name) / "retry.sqlite3", self.secret, fail_once, clock=lambda: self.now)
        headers, body = self.signed()
        first_status, _, first_response = failing.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(first_status, 503)
        self.assertEqual(first_response["error"]["code"], "DOWNSTREAM_UNAVAILABLE")
        status, _, _ = failing.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 202)
        self.assertEqual(len(calls), 2)

    def test_route_and_method_are_explicit(self):
        headers, body = self.signed()
        self.assertEqual(self.ingress.handle("GET", "/v1/translation-results", headers, body)[0], 404)

    def test_wsgi_returns_json_http_response(self):
        import io
        headers, body = self.signed()
        captured = {}
        environ = {
            "REQUEST_METHOD": "POST", "PATH_INFO": "/v1/translation-results",
            "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": "application/json",
            "wsgi.input": io.BytesIO(body),
            "HTTP_X_USE_TIMESTAMP": headers["X-USE-Timestamp"],
            "HTTP_X_USE_SIGNATURE": headers["X-USE-Signature"],
        }
        def start_response(status, response_headers):
            captured["status"] = status
            captured["headers"] = dict(response_headers)
        response = b"".join(self.ingress(environ, start_response))
        self.assertTrue(captured["status"].startswith("202"))
        self.assertEqual(json.loads(response)["request_id"], "req-1")
        self.assertEqual(captured["headers"]["Content-Type"], "application/json")

    def test_content_type_must_be_json(self):
        headers, body = self.signed(**{"Content-Type": "text/plain"})
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 415)
        self.assertEqual(response["error"]["code"], "CONTENT_TYPE_UNSUPPORTED")

    def test_non_ascii_timestamp_is_rejected_cleanly(self):
        headers, body = self.signed(timestamp="١٨٠٠٠٠٠٠٠٠")
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "AUTH_TIMESTAMP_INVALID")

    def test_requires_strong_secret(self):
        with self.assertRaises(ValueError):
            BrowserResultIngress(Path(self.tmp.name) / "bad.sqlite3", b"short", lambda _: {})


    def bearer(self, token, body=None):
        body = self.body if body is None else body
        return {"Authorization": "Bearer " + token, "Idempotency-Key": self.envelope["request_id"]}, body

    def test_scoped_capability_accepts_browser_result(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 202)
        self.assertEqual(response["request_id"], "req-1")
        self.assertEqual(len(self.calls), 1)

    def test_capability_is_bound_to_request_and_source(self):
        token = self.ingress.issue_capability("req-other", "ev-source")
        headers, body = self.bearer(token)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "CAPABILITY_INVALID")

    def test_capability_expires(self):
        token = self.ingress.issue_capability("req-1", "ev-source", ttl_seconds=5)
        self.now += 6
        headers, body = self.bearer(token)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "CAPABILITY_EXPIRED")

    def test_capability_replay_is_idempotent(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        self.assertEqual(self.ingress.handle("POST", "/v1/translation-results", headers, body)[0], 202)
        status, response_headers, _ = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 200)
        self.assertEqual(response_headers["x-use-replayed"], "true")
        self.assertEqual(len(self.calls), 1)

    def test_consumed_capability_cannot_authorize_changed_payload(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        self.ingress.handle("POST", "/v1/translation-results", headers, body)
        changed = dict(self.envelope, translated_text="changed")
        changed_body = json.dumps(changed, separators=(",", ":")).encode()
        headers, _ = self.bearer(token, changed_body)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, changed_body)
        self.assertEqual(status, 409)
        self.assertEqual(response["error"]["code"], "CAPABILITY_CONSUMED")

    def test_failed_downstream_does_not_consume_capability(self):
        calls = []
        def fail_once(_):
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("retry")
            return {"ok": True}
        ingress = BrowserResultIngress(Path(self.tmp.name) / "cap-retry.sqlite3", self.secret, fail_once, clock=lambda: self.now)
        token = ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        self.assertEqual(ingress.handle("POST", "/v1/translation-results", headers, body)[0], 503)
        self.assertEqual(ingress.handle("POST", "/v1/translation-results", headers, body)[0], 202)
        self.assertEqual(len(calls), 2)

    def test_capability_table_stores_only_token_hash(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        with self.ingress._connect() as db:
            rows = db.execute("SELECT token_sha256 FROM ingress_capabilities").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], hashlib.sha256(token.encode()).hexdigest())
        self.assertNotEqual(rows[0][0], token)


    def test_second_capability_is_consumed_by_replaying_existing_receipt(self):
        first = self.ingress.issue_capability("req-1", "ev-source")
        first_headers, body = self.bearer(first)
        self.assertEqual(self.ingress.handle("POST", "/v1/translation-results", first_headers, body)[0], 202)

        second = self.ingress.issue_capability("req-1", "ev-source")
        second_headers, _ = self.bearer(second)
        status, replay_headers, _ = self.ingress.handle("POST", "/v1/translation-results", second_headers, body)
        self.assertEqual(status, 200)
        self.assertEqual(replay_headers["x-use-replayed"], "true")

        changed = dict(self.envelope, translated_text="changed")
        changed_body = json.dumps(changed, separators=(",", ":")).encode()
        changed_headers, _ = self.bearer(second, changed_body)
        status, _, response = self.ingress.handle(
            "POST", "/v1/translation-results", changed_headers, changed_body
        )
        self.assertEqual(status, 409)
        self.assertEqual(response["error"]["code"], "CAPABILITY_CONSUMED")


class IngressDeploymentHardeningTests(unittest.TestCase):
    """USE-021: CORS allowlist, revocation, purge, metrics and migration."""

    ORIGIN = "https://app.example"
    OTHER_ORIGIN = "https://evil.example"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.secret = b"y" * 32
        self.calls = []
        self.now = 1_800_000_000
        self.events = []
        self.ingress = BrowserResultIngress(
            Path(self.tmp.name) / "ingress.sqlite3", self.secret,
            lambda value: self.calls.append(value) or {"output_evidence_id": "ev-derived"},
            clock=lambda: self.now,
            allowed_origins=[self.ORIGIN],
            on_event=self.events.append,
        )
        self.envelope = {
            "schema": "use.translation.result/1", "request_id": "req-1",
            "source_evidence_id": "ev-source", "processor_id": "singulyar.browser-translator",
            "processor_version": "0.7.0", "status": "translated",
            "source_language": "en", "target_language": "es",
            "translated_text": "hola", "media_type": "text/plain",
            "alignment": [], "warnings": [], "quality": {},
        }
        self.body = json.dumps(self.envelope, separators=(",", ":")).encode()

    def tearDown(self):
        self.tmp.cleanup()

    def bearer(self, token, body=None):
        body = self.body if body is None else body
        return {"Authorization": "Bearer " + token, "Idempotency-Key": self.envelope["request_id"]}, body

    # --- CORS allowlist -------------------------------------------------

    def test_preflight_allowed_origin_returns_204_with_headers(self):
        status, headers, _ = self.ingress.handle(
            "OPTIONS", "/v1/translation-results", {"Origin": self.ORIGIN}, b""
        )
        self.assertEqual(status, 204)
        self.assertEqual(headers["access-control-allow-origin"], self.ORIGIN)
        self.assertIn("POST", headers["access-control-allow-methods"])
        self.assertIn("Authorization", headers["access-control-allow-headers"])
        self.assertIn("Idempotency-Key", headers["access-control-allow-headers"])
        self.assertEqual(headers["vary"], "Origin")

    def test_preflight_disallowed_origin_is_rejected(self):
        status, _, response = self.ingress.handle(
            "OPTIONS", "/v1/translation-results", {"Origin": self.OTHER_ORIGIN}, b""
        )
        self.assertEqual(status, 403)
        self.assertEqual(response["error"]["code"], "ORIGIN_NOT_ALLOWED")

    def test_preflight_without_origin_is_rejected(self):
        status, _, response = self.ingress.handle(
            "OPTIONS", "/v1/translation-results", {}, b""
        )
        self.assertEqual(status, 400)
        self.assertEqual(response["error"]["code"], "ORIGIN_REQUIRED")

    def test_post_with_allowed_origin_carries_cors_headers(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        headers["Origin"] = self.ORIGIN
        status, out_headers, _ = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 202)
        self.assertEqual(out_headers["access-control-allow-origin"], self.ORIGIN)
        self.assertEqual(out_headers["vary"], "Origin")

    def test_post_with_unknown_origin_is_rejected_even_with_valid_capability(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        headers["Origin"] = self.OTHER_ORIGIN
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 403)
        self.assertEqual(response["error"]["code"], "ORIGIN_NOT_ALLOWED")
        self.assertEqual(len(self.calls), 0)

    def signed_headers_body(self):
        import hmac as hmac_module
        ts = str(self.now)
        sig = hmac_module.new(self.secret, ts.encode() + b"\n" + self.body, hashlib.sha256).hexdigest()
        return {"X-USE-Timestamp": ts, "X-USE-Signature": "sha256=" + sig}, self.body

    def test_post_without_origin_has_no_cors_headers(self):
        headers, body = self.signed_headers_body()
        status, out_headers, _ = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 202)
        self.assertNotIn("access-control-allow-origin", out_headers)

    def test_wildcard_origin_is_rejected_at_construction(self):
        with self.assertRaises(ValueError):
            BrowserResultIngress(
                Path(self.tmp.name) / "wild.sqlite3", self.secret, lambda _: {},
                allowed_origins=["*"],
            )

    # --- revocation -----------------------------------------------------

    def test_revoked_capability_is_rejected(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        self.assertTrue(self.ingress.revoke_capability(token))
        headers, body = self.bearer(token)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "CAPABILITY_REVOKED")
        self.assertEqual(len(self.calls), 0)

    def test_revoking_consumed_capability_is_a_noop_and_replay_survives(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        self.assertEqual(self.ingress.handle("POST", "/v1/translation-results", headers, body)[0], 202)
        self.assertFalse(self.ingress.revoke_capability(token))
        status, replay_headers, _ = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 200)
        self.assertEqual(replay_headers["x-use-replayed"], "true")
        self.assertEqual(len(self.calls), 1)

    def test_revoke_request_revokes_every_capability_bound_to_request(self):
        first = self.ingress.issue_capability("req-1", "ev-source")
        second = self.ingress.issue_capability("req-1", "ev-source")
        self.assertEqual(self.ingress.revoke_request("req-1"), 2)
        for token in (first, second):
            headers, body = self.bearer(token)
            status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
            self.assertEqual(status, 401)
            self.assertEqual(response["error"]["code"], "CAPABILITY_REVOKED")

    def test_revoke_session_only_affects_its_own_capabilities(self):
        mine = self.ingress.issue_capability("req-1", "ev-source", issued_by_session="sess-1")
        other = self.ingress.issue_capability("req-1", "ev-source", issued_by_session="sess-2")
        plain = self.ingress.issue_capability("req-1", "ev-source")
        self.assertEqual(self.ingress.revoke_session("sess-1"), 1)
        headers, body = self.bearer(mine)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "CAPABILITY_REVOKED")
        self.assertEqual(self.ingress.handle(
            "POST", "/v1/translation-results", *self.bearer(plain))[0], 202)
        status, replay_headers, _ = self.ingress.handle(
            "POST", "/v1/translation-results", *self.bearer(other))
        self.assertEqual(status, 200)
        self.assertEqual(replay_headers["x-use-replayed"], "true")

    # --- purge and summary ----------------------------------------------

    def test_purge_removes_expired_rows_and_keeps_live_ones(self):
        token = self.ingress.issue_capability("req-1", "ev-source", ttl_seconds=5)
        self.ingress.issue_capability("req-2", "ev-source")
        self.now += 6
        purged = self.ingress.purge_expired_capabilities()
        self.assertEqual(purged, 1)
        status, _, response = self.ingress.handle("POST", "/v1/translation-results", *self.bearer(token))
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "CAPABILITY_INVALID")
        with self.ingress._connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM ingress_capabilities").fetchone()[0], 1)
        with self.ingress._connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM ingress_receipts").fetchone()[0], 0)

    def test_issue_capability_auto_purges_expired_rows(self):
        self.ingress.issue_capability("req-1", "ev-source", ttl_seconds=5)
        self.now += 6
        self.ingress.issue_capability("req-2", "ev-source")
        with self.ingress._connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM ingress_capabilities").fetchone()[0], 1)

    def test_capabilities_summary_counts_lifecycle_states(self):
        consumed = self.ingress.issue_capability("req-1", "ev-source")
        self.ingress.handle("POST", "/v1/translation-results", *self.bearer(consumed))
        revoked = self.ingress.issue_capability("req-2", "ev-source")
        self.ingress.revoke_capability(revoked)
        self.ingress.issue_capability("req-3", "ev-source")
        summary = self.ingress.capabilities_summary()
        self.assertEqual(summary, {"total": 3, "revoked": 1, "consumed": 1, "active": 1})

    # --- metrics and events ----------------------------------------------

    def test_metrics_counters_track_full_lifecycle(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        headers, body = self.bearer(token)
        self.ingress.handle("POST", "/v1/translation-results", headers, body)
        self.ingress.handle("POST", "/v1/translation-results", headers, body)
        bad = BrowserResultIngress(
            Path(self.tmp.name) / "bad.sqlite3", self.secret, lambda _: {},
            clock=lambda: self.now,
        )
        bad.handle("POST", "/v1/translation-results", {}, b"{}")
        counters = self.ingress.metrics.snapshot()
        self.assertEqual(counters["capability_issued"], 1)
        self.assertEqual(counters["result_accepted"], 1)
        self.assertEqual(counters["result_replayed"], 1)
        self.assertEqual(bad.metrics.snapshot()["request_rejected"], 1)

    def test_event_hook_receives_json_line_events_without_token(self):
        token = self.ingress.issue_capability("req-1", "ev-source")
        self.ingress.handle("POST", "/v1/translation-results", *self.bearer(token))
        self.ingress.revoke_capability(self.ingress.issue_capability("req-2", "ev-source"))
        kinds = [event["event"] for event in self.events]
        self.assertIn("capability.issued", kinds)
        self.assertIn("result.accepted", kinds)
        self.assertIn("capability.revoked", kinds)
        rendered = json.dumps(self.events)
        self.assertNotIn(token, rendered)
        for event in self.events:
            self.assertIsInstance(event["ts"], int)

    def test_failing_event_hook_does_not_break_ingress(self):
        def broken_hook(_event):
            raise RuntimeError("monitoring stack down")
        failing = BrowserResultIngress(
            Path(self.tmp.name) / "hook.sqlite3", self.secret,
            lambda _: {"ok": True}, clock=lambda: self.now, on_event=broken_hook,
        )
        token = failing.issue_capability("req-1", "ev-source")
        status, _, _ = failing.handle("POST", "/v1/translation-results", *self.bearer(token))
        self.assertEqual(status, 202)
        # Both the issuance and the acceptance events failed; neither broke transport.
        self.assertEqual(failing.metrics.snapshot()["monitoring_hook_failed"], 2)

    # --- schema migration --------------------------------------------------

    def test_migration_adds_revocation_columns_and_keeps_rows(self):
        import sqlite3
        db_path = Path(self.tmp.name) / "legacy.sqlite3"
        legacy = sqlite3.connect(db_path)
        legacy.execute(
            "CREATE TABLE ingress_capabilities (token_sha256 TEXT PRIMARY KEY, request_id TEXT NOT NULL, "
            "source_evidence_id TEXT NOT NULL, expires_at REAL NOT NULL, consumed_payload_sha256 TEXT)"
        )
        legacy.commit()
        legacy.close()
        migrated = BrowserResultIngress(db_path, self.secret, lambda _: {"ok": True}, clock=lambda: self.now)
        columns = {row[1] for row in sqlite3.connect(db_path).execute("PRAGMA table_info(ingress_capabilities)")}
        self.assertIn("revoked_at", columns)
        self.assertIn("issued_by_session", columns)
        token = migrated.issue_capability("req-1", "ev-source", issued_by_session="sess-1")
        status, _, _ = migrated.handle("POST", "/v1/translation-results", *self.bearer(token))
        self.assertEqual(status, 202)

    def test_routes_are_configurable(self):
        custom = BrowserResultIngress(
            Path(self.tmp.name) / "route.sqlite3", self.secret, lambda _: {"ok": True},
            clock=lambda: self.now, route="/v1/custom-results",
        )
        self.assertEqual(custom.handle("POST", "/v1/translation-results", {}, b"{}")[0], 404)
        token = custom.issue_capability("req-1", "ev-source")
        status, _, _ = custom.handle(
            "POST", "/v1/custom-results",
            {"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"}, self.body,
        )
        self.assertEqual(status, 202)


if __name__ == "__main__":
    unittest.main()
