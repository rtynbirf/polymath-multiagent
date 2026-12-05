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
        sig = hmac.new(self.secret, ts.encode() + b"\\n" + body, hashlib.sha256).hexdigest()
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


if __name__ == "__main__":
    unittest.main()
