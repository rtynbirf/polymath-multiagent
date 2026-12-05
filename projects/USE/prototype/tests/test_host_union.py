"""USE-023 union tests: both host HTTP contracts + durable revocation glue.

Contracts under test:
- grok prototype (PR #31): host.session_endpoint.HostCapabilityApp with the
  /v1/session dev bootstrap and /v1/capability/issue|revoke|cleanup routes;
- zai-USE-host-endpoint (this branch): use.host.HostCapabilityEndpoint /
  make_host_app with POST /v1/capabilities;
- union glue: the prototype's revoke/cleanup now reach the durable ingress
  store, where a "revoked" capability is actually rejected afterwards.
"""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from host.session_endpoint import HostCapabilityApp, SessionStore
from host.session_endpoint import RateLimiter as SessionRateLimiter
from use import SignedSessionAuthenticator, make_host_app
from use.ingress import BrowserResultIngress

ORIGIN = "https://app.example"


def _accept(envelope):
    return {"ok": True, "request_id": envelope["request_id"]}


class FakeClock:
    def __init__(self, t=1_700_000_000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def call_app(app, method, path, body=None, headers=None, scheme="https"):
    payload = b"" if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "wsgi.url_scheme": scheme,
        "CONTENT_LENGTH": str(len(payload)),
        "wsgi.input": io.BytesIO(payload),
        "REMOTE_ADDR": "203.0.113.10",
    }
    for k, v in (headers or {}).items():
        environ["HTTP_" + k.upper().replace("-", "_")] = v
    status_headers = {}

    def start_response(status, headers_list):
        status_headers["status"] = status
        status_headers["headers"] = dict(headers_list)

    result = b"".join(app(environ, start_response))
    code = int(status_headers["status"].split()[0])
    data = json.loads(result.decode() or "null")
    return code, status_headers["headers"], data


class UnionContractTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.tmp = tempfile.TemporaryDirectory()
        db_path = Path(self.tmp.name) / "ingress.sqlite3"
        self.ingress = BrowserResultIngress(
            db_path, secret=b"u" * 32, accept_result=_accept, clock=self.clock,
            allowed_origins=[ORIGIN],
        )
        # grok prototype surface (PR #31)
        self.prototype = HostCapabilityApp(
            self.ingress,
            sessions=SessionStore(ttl_seconds=600, clock=self.clock),
            cors_allowlist=[ORIGIN],
            rate_limiter=SessionRateLimiter(max_events=50, window_seconds=60, clock=self.clock),
            require_https=True,
            default_ttl=120,
            clock=self.clock,
        )
        # hardened surface (USE-023)
        self.auth = SignedSessionAuthenticator(b"u" * 32, clock=self.clock, secure_cookies=False)
        self.hardened = make_host_app(
            self.ingress, self.auth, allowed_origins=[ORIGIN], clock=self.clock,
        )

    def tearDown(self):
        Path(self.tmp.name).unlink(missing_ok=True)

    def prototype_session_and_capability(self, request_id="r1", ttl=None):
        code, _, data = call_app(self.prototype, "POST", "/v1/session", {"user_id": "user-1"})
        self.assertEqual(code, 201)
        sid = data["session_id"]
        self._last_session_id = sid
        body = {"request_id": request_id, "source_evidence_id": "e1"}
        if ttl is not None:
            body["ttl_seconds"] = ttl
        code, _, data = call_app(
            self.prototype, "POST", "/v1/capability/issue", body,
            headers={"X-Session-Id": sid},
        )
        self.assertEqual(code, 200)
        return data["capability"]

    def test_prototype_revocation_is_now_durable(self):
        token = self.prototype_session_and_capability()
        code, _, data = call_app(
            self.prototype, "POST", "/v1/capability/revoke",
            {"token_sha256": hashlib.sha256(token.encode()).hexdigest()},
            headers={"X-Session-Id": self._last_session_id},
        )
        self.assertEqual(code, 200)
        self.assertEqual(data["revoked"], 1)
        self.assertEqual(data["ingress_revoked"], 1)
        # Before the union the row stayed valid and this POST was accepted.
        code, _, result = call_app(
            self.ingress, "POST", "/v1/translation-results",
            self._envelope("r1"),
            headers={"Authorization": "Bearer " + token, "Idempotency-Key": "r1"},
        )
        self.assertEqual(code, 401)
        self.assertEqual(result["error"]["code"], "CAPABILITY_REVOKED")

    def test_prototype_cleanup_purges_durable_rows(self):
        self.prototype_session_and_capability("r-exp", ttl=5)
        self.clock.advance(10)
        code, _, data = call_app(
            self.prototype, "POST", "/v1/capability/cleanup", {},
            headers={"X-Session-Id": self._last_session_id},
        )
        self.assertEqual(code, 200)
        self.assertGreaterEqual(data["expired_capabilities_removed"], 1)
        self.assertGreaterEqual(data["ingress_purged"], 1)
        with self.ingress._connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM ingress_capabilities").fetchone()[0], 0)

    def test_revoke_all_reaches_durable_store(self):
        token_a = self.prototype_session_and_capability("r-a")
        token_b = self.prototype_session_and_capability("r-b")
        code, _, data = call_app(
            self.prototype, "POST", "/v1/capability/revoke", {"all": True},
            headers={"X-Session-Id": self._last_session_id},
        )
        self.assertEqual(code, 200)
        self.assertEqual(data["revoked"], 2)
        self.assertEqual(data["ingress_revoked"], 2)
        for token, request_id in ((token_a, "r-a"), (token_b, "r-b")):
            code, _, result = call_app(
                self.ingress, "POST", "/v1/translation-results",
                self._envelope(request_id),
                headers={"Authorization": "Bearer " + token, "Idempotency-Key": request_id},
            )
            self.assertEqual(code, 401)
            self.assertEqual(result["error"]["code"], "CAPABILITY_REVOKED")

    def test_both_contracts_coexist_in_one_process(self):
        # grok prototype path: session header + /v1/capability/issue
        prototype_token = self.prototype_session_and_capability("r-proto")
        # hardened path: signed cookie + POST /v1/capabilities
        cookie, _ = self.auth.sign_session("alice", "sess-hardened", ttl_seconds=600)
        code, _, hardened = call_app(
            self.hardened, "POST", "/v1/capabilities",
            {"request_id": "r-hard", "source_evidence_id": "e1"},
            headers={"Cookie": cookie, "Content-Type": "application/json"},
        )
        self.assertEqual(code, 201)
        self.assertTrue(hardened["capability"])
        # Both tokens authenticate the same ingress route.
        for token, request_id in ((prototype_token, "r-proto"), (hardened["capability"], "r-hard")):
            code, _, result = call_app(
                self.ingress, "POST", "/v1/translation-results",
                self._envelope(request_id),
                headers={"Authorization": "Bearer " + token, "Idempotency-Key": request_id},
            )
            self.assertEqual(code, 202)
            self.assertEqual(result["status"], "accepted")

    def test_hardened_revocation_covers_prototype_issued_capability(self):
        token = self.prototype_session_and_capability("r-cross")
        self.assertTrue(self.ingress.revoke_capability(token))
        code, _, result = call_app(
            self.ingress, "POST", "/v1/translation-results",
            self._envelope("r-cross"),
            headers={"Authorization": "Bearer " + token, "Idempotency-Key": "r-cross"},
        )
        self.assertEqual(code, 401)
        self.assertEqual(result["error"]["code"], "CAPABILITY_REVOKED")

    def _envelope(self, request_id):
        return {
            "schema": "use.translation.result/1", "request_id": request_id,
            "source_evidence_id": "e1", "processor_id": "singulyar.browser-translator",
            "processor_version": "0.7.0", "status": "translated",
            "source_language": "en", "target_language": "es",
            "translated_text": "hola", "media_type": "text/plain",
            "alignment": [], "warnings": [], "quality": {},
        }


class HashRevocationApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clock = FakeClock()
        self.ingress = BrowserResultIngress(
            Path(self.tmp.name) / "i.sqlite3", secret=b"h" * 32,
            accept_result=_accept, clock=self.clock,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_revoke_by_hash_rejects_unknown_or_consumed_hashes(self):
        token = self.ingress.issue_capability("req-1", "ev-1")
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        self.assertTrue(self.ingress.revoke_capability_by_hash(token_hash))
        self.assertFalse(self.ingress.revoke_capability_by_hash(token_hash))
        self.assertFalse(self.ingress.revoke_capability_by_hash("f" * 64))
        with self.assertRaises(ValueError):
            self.ingress.revoke_capability_by_hash("")

    def test_hash_revoked_capability_is_rejected_on_use(self):
        token = self.ingress.issue_capability("req-1", "ev-1")
        self.ingress.revoke_capability_by_hash(hashlib.sha256(token.encode()).hexdigest())
        status, _, response = self.ingress.handle(
            "POST", "/v1/translation-results",
            {"Authorization": "Bearer " + token, "Idempotency-Key": "req-1"},
            json.dumps({
                "schema": "use.translation.result/1", "request_id": "req-1",
                "source_evidence_id": "ev-1", "processor_id": "p", "processor_version": "1",
                "status": "translated", "source_language": "en", "target_language": "es",
                "translated_text": "x", "media_type": "text/plain",
                "alignment": [], "warnings": [], "quality": {},
            }).encode(),
        )
        self.assertEqual(status, 401)
        self.assertEqual(response["error"]["code"], "CAPABILITY_REVOKED")


if __name__ == "__main__":
    unittest.main()
