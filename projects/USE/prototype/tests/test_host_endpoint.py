"""USE-021 tests: host capability endpoint, session auth, rate limits, TLS, CORS, monitoring."""
import io
import json
import tempfile
import unittest
from pathlib import Path

from use.host import (
    HostCapabilityEndpoint,
    RateLimiter,
    SignedSessionAuthenticator,
    make_host_app,
)
from use.ingress import BrowserResultIngress

ORIGIN = "https://app.example"
OTHER_ORIGIN = "https://evil.example"

ENVELOPE = {
    "schema": "use.translation.result/1", "request_id": "req-1",
    "source_evidence_id": "ev-source", "processor_id": "singulyar.browser-translator",
    "processor_version": "0.7.0", "status": "translated",
    "source_language": "en", "target_language": "es",
    "translated_text": "hola", "media_type": "text/plain",
    "alignment": [], "warnings": [], "quality": {},
}


def envelope_body(request_id="req-1", **overrides):
    return json.dumps(dict(ENVELOPE, request_id=request_id, **overrides), separators=(",", ":")).encode()


def wsgi_call(app, method, path, headers=None, body=b"", scheme="https", client_addr="127.0.0.1", **extra):
    environ = {
        "REQUEST_METHOD": method, "PATH_INFO": path,
        "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body),
        "wsgi.url_scheme": scheme, "REMOTE_ADDR": client_addr,
    }
    for key, value in (headers or {}).items():
        environ["HTTP_" + key.upper().replace("-", "_")] = value
    environ.update(extra)
    captured = {}

    def start_response(status, response_headers):
        captured["status"] = status
        captured["headers"] = dict(response_headers)

    payload = b"".join(app(environ, start_response))
    return int(captured["status"].split(" ", 1)[0]), captured["headers"], json.loads(payload) if payload else {}


class SignedSessionAuthenticatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = 1_800_000_000
        self.auth = SignedSessionAuthenticator(
            b"s" * 32, clock=lambda: self.now, secure_cookies=False
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_sign_and_authenticate_roundtrip(self):
        cookie, _session = self.auth.sign_session("alice", "sess-42", ttl_seconds=600)
        claims = self.auth.authenticate({"cookie": cookie})
        self.assertEqual(claims["session_id"], "sess-42")
        self.assertEqual(claims["user_id"], "alice")
        self.assertEqual(claims["expires_at"], self.now + 600)

    def test_generated_session_id_when_not_given(self):
        cookie, session = self.auth.sign_session("bob")
        self.assertTrue(session["session_id"])
        claims = self.auth.authenticate({"cookie": cookie})
        self.assertEqual(claims["session_id"], session["session_id"])

    def test_tampered_signature_is_rejected(self):
        cookie, _ = self.auth.sign_session("alice", "sess-42")
        value, _, signature = cookie.partition(";")[0].strip().partition("=")[2].rpartition(".")
        forged = value + "." + ("0" * len(signature))
        with self.assertRaises(Exception) as caught:
            self.auth.authenticate({"cookie": self.auth.cookie_name + "=" + forged})
        self.assertEqual(caught.exception.code, "SESSION_INVALID")

    def test_expired_session_is_rejected(self):
        cookie, _ = self.auth.sign_session("alice", ttl_seconds=10)
        self.now += 11
        with self.assertRaises(Exception) as caught:
            self.auth.authenticate({"cookie": cookie})
        self.assertEqual(caught.exception.code, "SESSION_EXPIRED")

    def test_missing_cookie_is_rejected(self):
        with self.assertRaises(Exception) as caught:
            self.auth.authenticate({"cookie": "other=1"})
        self.assertEqual(caught.exception.code, "SESSION_MISSING")

    def test_secure_cookie_attribute_by_default(self):
        secure = SignedSessionAuthenticator(b"s" * 32, clock=lambda: self.now)
        cookie, _ = secure.sign_session("alice")
        self.assertIn("Secure", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)

    def test_wrong_cookie_name_is_missing(self):
        custom = SignedSessionAuthenticator(b"s" * 32, cookie_name="other_session", clock=lambda: self.now)
        cookie, _ = self.auth.sign_session("alice")
        with self.assertRaises(Exception) as caught:
            custom.authenticate({"cookie": cookie})
        self.assertEqual(caught.exception.code, "SESSION_MISSING")

    def test_weak_secret_is_rejected(self):
        with self.assertRaises(ValueError):
            SignedSessionAuthenticator(b"short")


class RateLimiterTests(unittest.TestCase):
    def setUp(self):
        self.now = 5_000_000

    def limiter(self, max_events, window_seconds):
        return RateLimiter(max_events, window_seconds, clock=lambda: self.now)

    def test_allows_up_to_limit_then_blocks_with_retry_after(self):
        limiter = self.limiter(2, 60)
        self.assertEqual(limiter.check("k"), (True, 0))
        self.assertEqual(limiter.check("k"), (True, 0))
        allowed, retry_after = limiter.check("k")
        self.assertFalse(allowed)
        self.assertGreaterEqual(retry_after, 1)

    def test_window_reset_restores_capacity(self):
        limiter = self.limiter(1, 60)
        self.assertEqual(limiter.check("k"), (True, 0))
        self.assertEqual(limiter.check("k")[0], False)
        self.now += 61
        self.assertEqual(limiter.check("k"), (True, 0))

    def test_keys_are_isolated(self):
        limiter = self.limiter(1, 60)
        self.assertEqual(limiter.check("a"), (True, 0))
        self.assertEqual(limiter.check("b"), (True, 0))

    def test_reset_clears_key_or_table(self):
        limiter = self.limiter(1, 60)
        limiter.check("a")
        limiter.check("b")
        limiter.reset("a")
        self.assertEqual(limiter.check("a"), (True, 0))
        limiter.reset()
        self.assertEqual(limiter.check("b"), (True, 0))

    def test_invalid_configuration_rejected(self):
        with self.assertRaises(ValueError):
            RateLimiter(0, 60)
        with self.assertRaises(ValueError):
            RateLimiter(5, 0)


class HostCapabilityEndpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.secret = b"h" * 32
        self.now = 1_900_000_000
        self.calls = []
        self.events = []
        clock = lambda: self.now
        self.clock = clock
        self.ingress = BrowserResultIngress(
            Path(self.tmp.name) / "ingress.sqlite3", self.secret,
            lambda value: self.calls.append(value) or {"output_evidence_id": "ev-derived"},
            clock=clock, allowed_origins=[ORIGIN], on_event=self.events.append,
        )
        self.auth = SignedSessionAuthenticator(self.secret, clock=clock, secure_cookies=False)
        self.rate_limiter = RateLimiter(100, 60, clock=clock)
        self.endpoint = HostCapabilityEndpoint(
            self.ingress, self.auth,
            allowed_origins=[ORIGIN], rate_limiter=self.rate_limiter,
            clock=clock, on_event=self.events.append,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def session_cookie(self, session_id="sess-1", user="alice", ttl=3600):
        cookie, session = self.auth.sign_session(user, session_id, ttl_seconds=ttl)
        return cookie, session

    def issue(self, body=None, session_id="sess-1", headers=None, scheme="https", client_addr="10.0.0.5", ttl=None):
        cookie, session = self.session_cookie(session_id)
        request = json.dumps(
            {"request_id": "req-1", "source_evidence_id": "ev-source",
             **({"ttl_seconds": ttl} if ttl is not None else {})},
            separators=(",", ":"),
        ).encode() if body is None else body
        request_headers = {"Cookie": cookie, "Content-Type": "application/json", **(headers or {})}
        return self.endpoint.handle(
            "POST", "/v1/capabilities", request_headers, request,
            scheme=scheme, client_addr=client_addr,
        ), session

    # --- happy path ------------------------------------------------------

    def test_issues_short_lived_capability_for_authenticated_session(self):
        (status, response_headers, response), _session = self.issue()
        self.assertEqual(status, 201)
        self.assertEqual(response["status"], "issued")
        self.assertTrue(response["capability"])
        self.assertEqual(response["request_id"], "req-1")
        self.assertEqual(response["ttl_seconds"], 120)
        self.assertEqual(response["expires_at"], self.now + 120)
        self.assertTrue(response["one_use"])
        self.assertEqual(response["transport"]["authorization"], "bearer")
        self.assertEqual(response_headers["cache-control"], "no-store")
        self.assertEqual(len(self.calls), 0)

    def test_issued_capability_is_immediately_usable_on_ingress(self):
        (status, _, response), _ = self.issue()
        self.assertEqual(status, 201)
        result_headers = {
            "Authorization": "Bearer " + response["capability"],
            "Idempotency-Key": "req-1",
        }
        result_status, _, result = self.ingress.handle(
            "POST", "/v1/translation-results", result_headers, envelope_body()
        )
        self.assertEqual(result_status, 202)
        self.assertEqual(result["receipt"]["output_evidence_id"], "ev-derived")
        self.assertEqual(len(self.calls), 1)

    def test_ttl_override_is_respected_and_bounded(self):
        (status, _, response), _ = self.issue(ttl=30)
        self.assertEqual(status, 201)
        self.assertEqual(response["ttl_seconds"], 30)
        (status, _, response), _ = self.issue(ttl=0)
        self.assertEqual(status, 422)
        self.assertEqual(response["error"]["code"], "FIELD_INVALID")
        (status, _, response), _ = self.issue(ttl=301)
        self.assertEqual(status, 422)
        (status, _, response), _ = self.issue(ttl=True)
        self.assertEqual(status, 422)
        (status, _, response), _ = self.issue(ttl="120")
        self.assertEqual(status, 422)

    # --- session authentication -------------------------------------------

    def test_missing_session_is_rejected(self):
        (status, _, response), _ = self.issue(headers={"Cookie": ""})
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "SESSION_MISSING")

    def test_invalid_session_signature_is_rejected(self):
        cookie, _ = self.session_cookie()
        value, _, signature = cookie.rpartition("=")[2].rpartition(".")
        forged = self.auth.cookie_name + "=" + value + "." + ("f" * len(signature))
        (status, _, response), _ = self.issue(headers={"Cookie": forged})
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "SESSION_INVALID")

    def test_expired_session_is_rejected_at_the_endpoint(self):
        cookie, _ = self.auth.sign_session("alice", "sess-1", ttl_seconds=10)
        self.now += 11
        (status, _, response), _ = self.issue(headers={"Cookie": cookie})
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "SESSION_EXPIRED")

    # --- TLS policy --------------------------------------------------------

    def test_plain_http_from_external_client_requires_tls(self):
        (status, _, response), _ = self.issue(scheme="http", client_addr="203.0.113.9")
        self.assertEqual(status, 403)
        self.assertEqual(response["error"]["code"], "TLS_REQUIRED")

    def test_plain_http_from_loopback_is_allowed(self):
        for addr in ("127.0.0.1", "::1", "localhost"):
            (status, _, _), _ = self.issue(scheme="http", client_addr=addr)
            self.assertEqual(status, 201)

    def test_tls_requirement_can_be_disabled_for_embedded_deployments(self):
        endpoint = HostCapabilityEndpoint(
            self.ingress, self.auth, allowed_origins=[ORIGIN], require_tls=False, clock=self.clock
        )
        cookie, _ = self.session_cookie()
        status, _, _ = endpoint.handle(
            "POST", "/v1/capabilities",
            {"Cookie": cookie, "Content-Type": "application/json"},
            json.dumps({"request_id": "req-1", "source_evidence_id": "ev-source"}).encode(),
            scheme="http", client_addr="203.0.113.9",
        )
        self.assertEqual(status, 201)

    # --- rate limiting -------------------------------------------------------

    def test_rate_limit_blocks_flooding_session_and_reports_code(self):
        limiter = RateLimiter(2, 60, clock=self.clock)
        endpoint = HostCapabilityEndpoint(
            self.ingress, self.auth, allowed_origins=[ORIGIN], rate_limiter=limiter, clock=self.clock
        )
        cookie, _ = self.session_cookie()
        body = json.dumps({"request_id": "req-1", "source_evidence_id": "ev-source"}).encode()
        request = lambda: endpoint.handle(
            "POST", "/v1/capabilities",
            {"Cookie": cookie, "Content-Type": "application/json"}, body,
            scheme="https", client_addr="10.0.0.5",
        )
        self.assertEqual(request()[0], 201)
        self.assertEqual(request()[0], 201)
        status, _headers, response = request()
        self.assertEqual(status, 429)
        self.assertEqual(response["error"]["code"], "RATE_LIMITED")
        other_cookie, _ = self.session_cookie("sess-2")
        status, _, _ = endpoint.handle(
            "POST", "/v1/capabilities",
            {"Cookie": other_cookie, "Content-Type": "application/json"}, body,
            scheme="https", client_addr="10.0.0.6",
        )
        self.assertEqual(status, 201)
        self.now += 61
        self.assertEqual(request()[0], 201)

    # --- CORS -----------------------------------------------------------------

    def test_preflight_carries_credentials_for_session_cookie(self):
        status, headers, _ = self.endpoint.handle(
            "OPTIONS", "/v1/capabilities", {"Origin": ORIGIN}, b""
        )
        self.assertEqual(status, 204)
        self.assertEqual(headers["access-control-allow-origin"], ORIGIN)
        self.assertEqual(headers["access-control-allow-credentials"], "true")
        self.assertIn("POST", headers["access-control-allow-methods"])

    def test_post_with_allowed_origin_gets_credentialed_cors_headers(self):
        (status, headers, _), _ = self.issue(headers={"Origin": ORIGIN})
        self.assertEqual(status, 201)
        self.assertEqual(headers["access-control-allow-origin"], ORIGIN)
        self.assertEqual(headers["access-control-allow-credentials"], "true")

    def test_post_with_disallowed_origin_never_issues(self):
        (status, _, response), _ = self.issue(headers={"Origin": OTHER_ORIGIN})
        self.assertEqual(status, 403)
        self.assertEqual(response["error"]["code"], "ORIGIN_NOT_ALLOWED")
        self.assertEqual(len(self.calls), 0)

    # --- body validation ---------------------------------------------------------

    def test_body_validation_errors_are_explicit(self):
        cookie, _ = self.session_cookie()
        request = lambda body, path="/v1/capabilities", method="POST": self.endpoint.handle(
            method, path, {"Cookie": cookie, "Content-Type": "application/json"}, body,
            scheme="https", client_addr="10.0.0.5",
        )
        self.assertEqual(request(b"not json")[0], 400)
        self.assertEqual(request(b"[1,2]")[0], 422)
        self.assertEqual(request(json.dumps({"request_id": "req-1"}).encode())[0], 422)
        status, _, response = request(json.dumps({"request_id": "req-1", "source_evidence_id": 5}).encode())
        self.assertEqual(status, 422)
        self.assertEqual(response["error"]["code"], "MISSING_FIELDS")
        self.assertEqual(request(b"x" * 16385)[0], 413)
        self.assertEqual(request(b"{}", path="/v1/other")[0], 404)
        self.assertEqual(request(b"{}", method="GET")[0], 404)

    def test_unknown_source_evidence_is_refused_when_verifier_is_configured(self):
        endpoint = HostCapabilityEndpoint(
            self.ingress, self.auth, allowed_origins=[ORIGIN],
            verify_source=lambda evidence_id: evidence_id == "ev-source", clock=self.clock,
        )
        cookie, _ = self.session_cookie()
        good = json.dumps({"request_id": "req-1", "source_evidence_id": "ev-source"}).encode()
        bad = json.dumps({"request_id": "req-1", "source_evidence_id": "ev-unknown"}).encode()
        self.assertEqual(endpoint.handle(
            "POST", "/v1/capabilities",
            {"Cookie": cookie, "Content-Type": "application/json"}, bad,
            scheme="https", client_addr="10.0.0.5",
        )[0], 403)
        status, _, response = endpoint.handle(
            "POST", "/v1/capabilities",
            {"Cookie": cookie, "Content-Type": "application/json"}, good,
            scheme="https", client_addr="10.0.0.5",
        )
        self.assertEqual(status, 201)
        self.assertEqual(response["capability"], response["capability"])

    # --- revocation lifecycle ------------------------------------------------------

    def test_session_logout_revokes_its_issued_capabilities(self):
        (status, _, response), session = self.issue()
        self.assertEqual(status, 201)
        token = response["capability"]
        self.assertEqual(self.ingress.revoke_session(session["session_id"]), 1)
        result_status, _, result = self.ingress.handle(
            "POST", "/v1/translation-results",
            {"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"},
            envelope_body(),
        )
        self.assertEqual(result_status, 401)
        self.assertEqual(result["error"]["code"], "CAPABILITY_REVOKED")

    def test_consumed_capability_survives_logout_for_receipt_replay(self):
        (status, _, response), session = self.issue()
        token = response["capability"]
        headers = {"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"}
        self.assertEqual(self.ingress.handle(
            "POST", "/v1/translation-results", headers, envelope_body())[0], 202)
        self.ingress.revoke_session(session["session_id"])
        status, replay_headers, _ = self.ingress.handle(
            "POST", "/v1/translation-results", headers, envelope_body()
        )
        self.assertEqual(status, 200)
        self.assertEqual(replay_headers["x-use-replayed"], "true")

    # --- monitoring -----------------------------------------------------------------

    def test_metrics_and_events_track_issuance_and_rejections(self):
        self.issue()
        self.issue(headers={"Cookie": ""})
        counters = self.endpoint.metrics.snapshot()
        self.assertEqual(counters["capability_issued"], 1)
        self.assertEqual(counters["request_rejected"], 1)
        kinds = [event["event"] for event in self.events]
        self.assertIn("capability.issued", kinds)
        self.assertIn("request.rejected", kinds)

    def test_events_never_contain_the_capability_token(self):
        (_status, _, response), _ = self.issue()
        token = response["capability"]
        self.assertTrue(token)
        rendered = json.dumps(self.events)
        self.assertNotIn(token, rendered)

    def test_wsgi_env_is_supported_with_forwarded_proto_trust(self):
        cookie, _ = self.session_cookie()
        body = json.dumps({"request_id": "req-1", "source_evidence_id": "ev-source"}).encode()
        status, _, _ = wsgi_call(
            self.endpoint, "POST", "/v1/capabilities",
            headers={"Cookie": cookie, "Content-Type": "application/json"},
            body=body, scheme="http", client_addr="203.0.113.9",
        )
        self.assertEqual(status, 403)
        status, _, _ = wsgi_call(
            self.endpoint, "POST", "/v1/capabilities",
            headers={"Cookie": cookie, "Content-Type": "application/json",
                     "X-Forwarded-Proto": "https"},
            body=body, scheme="http", client_addr="203.0.113.9",
            HTTP_X_FORWARDED_PROTO="https",
        )
        self.assertEqual(status, 403)  # proxy header ignored unless trusted
        self.endpoint.trusted_proxy_headers = True
        status, _, _ = wsgi_call(
            self.endpoint, "POST", "/v1/capabilities",
            headers={"Cookie": cookie, "Content-Type": "application/json"},
            body=body, scheme="http", client_addr="203.0.113.9",
            HTTP_X_FORWARDED_PROTO="https",
        )
        self.assertEqual(status, 201)

    def test_configuration_validation(self):
        with self.assertRaises(TypeError):
            HostCapabilityEndpoint("not-ingress", self.auth)
        with self.assertRaises(TypeError):
            HostCapabilityEndpoint(self.ingress, "not-auth")
        with self.assertRaises(ValueError):
            HostCapabilityEndpoint(self.ingress, self.auth, default_ttl_seconds=0)
        with self.assertRaises(ValueError):
            HostCapabilityEndpoint(self.ingress, self.auth, allowed_origins=["*"])
        with self.assertRaises(ValueError):
            HostCapabilityEndpoint(self.ingress, self.auth, max_body_bytes=0)


class HostApplicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.secret = b"a" * 32
        self.now = 2_000_000_000
        self.calls = []
        self.events = []
        clock = lambda: self.now
        self.clock = clock
        self.ingress = BrowserResultIngress(
            Path(self.tmp.name) / "ingress.sqlite3", self.secret,
            lambda value: self.calls.append(value) or {"output_evidence_id": "ev-derived"},
            clock=clock, allowed_origins=[ORIGIN], on_event=self.events.append,
        )
        self.auth = SignedSessionAuthenticator(self.secret, clock=clock, secure_cookies=False)
        self.capability_limiter = RateLimiter(50, 60, clock=clock)
        self.results_limiter = RateLimiter(3, 60, clock=clock)
        self.app = make_host_app(
            self.ingress, self.auth,
            allowed_origins=[ORIGIN],
            capability_rate_limiter=self.capability_limiter,
            results_rate_limiter=self.results_limiter,
            on_event=self.events.append,
            clock=clock,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def login(self, session_id="sess-1"):
        cookie, _session = self.auth.sign_session("alice", session_id, ttl_seconds=3600)
        return {"Cookie": cookie, "Content-Type": "application/json"}

    def capability_request_body(self, **fields):
        return json.dumps({"request_id": "req-1", "source_evidence_id": "ev-source", **fields}).encode()

    def test_full_browser_flow_over_one_wsgi_app(self):
        status, _headers, response = wsgi_call(
            self.app, "POST", "/v1/capabilities",
            headers=self.login(), body=self.capability_request_body(),
            client_addr="10.0.0.9",
        )
        self.assertEqual(status, 201)
        token = response["capability"]
        self.assertTrue(token)
        result_status, _result_headers, result = wsgi_call(
            self.app, "POST", "/v1/translation-results",
            headers={"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"},
            body=envelope_body(), client_addr="203.0.113.20",
        )
        self.assertEqual(result_status, 202)
        self.assertEqual(result["receipt"]["output_evidence_id"], "ev-derived")
        self.assertEqual(len(self.calls), 1)
        # Identical browser retry replays the durable receipt through the same app.
        retry_status, retry_headers, _ = wsgi_call(
            self.app, "POST", "/v1/translation-results",
            headers={"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"},
            body=envelope_body(), client_addr="203.0.113.20",
        )
        self.assertEqual(retry_status, 200)
        self.assertEqual(retry_headers["X-Use-Replayed"], "true")

    def test_unknown_path_is_routed_to_ingress_404(self):
        status, _, response = wsgi_call(self.app, "POST", "/v1/nothing", body=b"{}")
        self.assertEqual(status, 404)
        self.assertEqual(response["error"]["code"], "NOT_FOUND")

    def test_per_client_ingress_rate_limit_returns_429(self):
        cookie_headers = self.login()
        status, _, response = wsgi_call(
            self.app, "POST", "/v1/capabilities",
            headers=cookie_headers, body=self.capability_request_body(),
        )
        self.assertEqual(status, 201)
        token = response["capability"]
        post = lambda: wsgi_call(
            self.app, "POST", "/v1/translation-results",
            headers={"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"},
            body=envelope_body(), client_addr="198.51.100.7",
        )
        # First post consumes; identical retries are free replays of the receipt.
        self.assertEqual(post()[0], 202)
        self.assertEqual(post()[0], 200)
        self.assertEqual(post()[0], 200)
        status, headers, response = post()
        self.assertEqual(status, 429)
        self.assertEqual(response["error"]["code"], "RATE_LIMITED")
        self.assertGreaterEqual(int(headers["Retry-After"]), 1)
        # A different client address keeps its own window.
        other_status, _, _ = wsgi_call(
            self.app, "POST", "/v1/translation-results",
            headers={"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"},
            body=envelope_body(), client_addr="198.51.100.8",
        )
        self.assertEqual(other_status, 200)

    def test_monitoring_snapshot_is_json_safe_and_complete(self):
        status, _, response = wsgi_call(
            self.app, "POST", "/v1/capabilities",
            headers=self.login("sess-7"), body=self.capability_request_body(),
        )
        self.assertEqual(status, 201)
        wsgi_call(
            self.app, "POST", "/v1/translation-results",
            headers={"Authorization": "Bearer " + response["capability"], "Idempotency-Key": "req-1"},
            body=envelope_body(),
        )
        snapshot = self.app.monitoring()
        self.assertEqual(set(snapshot), {"ingress_metrics", "host_metrics", "app_metrics", "capabilities"})
        self.assertEqual(snapshot["capabilities"]["total"], 1)
        self.assertEqual(snapshot["host_metrics"]["capability_issued"], 1)
        self.assertEqual(snapshot["ingress_metrics"]["result_accepted"], 1)
        json.dumps(snapshot)  # must stay JSON-serializable for monitoring pipelines
        rendered = json.dumps(self.events)
        self.assertNotIn(response["capability"], rendered)

    def test_preflight_reaches_both_routes(self):
        status, headers, _ = wsgi_call(self.app, "OPTIONS", "/v1/capabilities", headers={"Origin": ORIGIN})
        self.assertEqual(status, 204)
        self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")
        status, headers, _ = wsgi_call(self.app, "OPTIONS", "/v1/translation-results", headers={"Origin": ORIGIN})
        self.assertEqual(status, 204)
        self.assertNotIn("Access-Control-Allow-Credentials", headers)


if __name__ == "__main__":
    unittest.main()
