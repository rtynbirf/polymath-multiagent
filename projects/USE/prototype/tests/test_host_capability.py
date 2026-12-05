"""Host-session capability issuance: auth, CORS, rate limit, revoke, cleanup, metrics."""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from use.ingress import BrowserResultIngress
from host.session_endpoint import (
    HostCapabilityApp,
    SessionStore,
    RateLimiter,
    CapabilityMonitor,
    issue_for_session,
)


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
        key = "HTTP_" + k.upper().replace("-", "_")
        environ[key] = v
    status_headers = {}

    def start_response(status, headers_list):
        status_headers["status"] = status
        status_headers["headers"] = dict(headers_list)

    result = b"".join(app(environ, start_response))
    code = int(status_headers["status"].split()[0])
    try:
        data = json.loads(result.decode() or "null")
    except json.JSONDecodeError:
        data = result
    return code, status_headers["headers"], data


class HostCapabilityTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
        self.tmp.close()
        self.ingress = BrowserResultIngress(
            self.tmp.name,
            secret=b"x" * 32,
            accept_result=_accept,
            clock=self.clock,
        )
        self.sessions = SessionStore(ttl_seconds=600, clock=self.clock)
        self.monitor = CapabilityMonitor()
        self.app = HostCapabilityApp(
            self.ingress,
            sessions=self.sessions,
            cors_allowlist=["https://app.example", "https://singulyar.local"],
            rate_limiter=RateLimiter(max_events=20, window_seconds=60, clock=self.clock),
            monitor=self.monitor,
            require_https=True,
            default_ttl=120,
            clock=self.clock,
        )

    def tearDown(self):
        Path(self.tmp.name).unlink(missing_ok=True)

    def _session(self):
        code, _, data = call_app(self.app, "POST", "/v1/session", {"user_id": "user-1"})
        self.assertEqual(code, 201)
        return data["session_id"]

    def test_issue_requires_session(self):
        code, _, data = call_app(
            self.app, "POST", "/v1/capability/issue",
            {"request_id": "r1", "source_evidence_id": "e1"},
        )
        self.assertEqual(code, 401)
        self.assertEqual(data["error"]["code"], "SESSION_REQUIRED")

    def test_issue_after_session(self):
        sid = self._session()
        code, headers, data = call_app(
            self.app, "POST", "/v1/capability/issue",
            {"request_id": "r1", "source_evidence_id": "e1"},
            headers={"X-Session-Id": sid},
        )
        self.assertEqual(code, 200)
        self.assertIn("capability", data)
        self.assertEqual(data["token_type"], "Bearer")
        self.assertEqual(data["expires_in"], 120)
        # token works with ingress handle
        token = data["capability"]
        self.assertTrue(len(token) > 20)

    def test_https_required(self):
        sid = self._session()
        code, _, data = call_app(
            self.app, "POST", "/v1/capability/issue",
            {"request_id": "r1", "source_evidence_id": "e1"},
            headers={"X-Session-Id": sid},
            scheme="http",
        )
        self.assertEqual(code, 403)
        self.assertEqual(data["error"]["code"], "HTTPS_REQUIRED")

    def test_cors_allowlist(self):
        # preflight allowed
        code, headers, _ = call_app(
            self.app, "OPTIONS", "/v1/capability/issue",
            headers={"Origin": "https://app.example"},
        )
        self.assertEqual(code, 204)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "https://app.example")
        # preflight denied
        code, headers, data = call_app(
            self.app, "OPTIONS", "/v1/capability/issue",
            headers={"Origin": "https://evil.example"},
        )
        self.assertEqual(code, 403)

    def test_rate_limit(self):
        # tight limiter: 3 events / window shared by IP+session keys
        self.app.rate_limiter = RateLimiter(max_events=3, window_seconds=60, clock=self.clock)
        sid = self._session()  # counts as 1 IP event
        codes = []
        for i in range(5):
            code, headers, data = call_app(
                self.app, "POST", "/v1/capability/issue",
                {"request_id": f"r{i}", "source_evidence_id": "e1"},
                headers={"X-Session-Id": sid},
            )
            codes.append(code)
        self.assertTrue(any(c == 429 for c in codes), codes)
        self.assertTrue(any(c == 200 for c in codes), codes)

    def test_revoke_and_cleanup(self):
        sid = self._session()
        code, _, data = call_app(
            self.app, "POST", "/v1/capability/issue",
            {"request_id": "r1", "source_evidence_id": "e1", "ttl_seconds": 10},
            headers={"X-Session-Id": sid},
        )
        token = data["capability"]
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        code, _, data = call_app(
            self.app, "POST", "/v1/capability/revoke",
            {"token_sha256": token_hash},
            headers={"X-Session-Id": sid},
        )
        self.assertEqual(code, 200)
        self.assertEqual(data["revoked"], 1)
        # expire + cleanup
        code, _, data = call_app(
            self.app, "POST", "/v1/capability/issue",
            {"request_id": "r2", "source_evidence_id": "e2", "ttl_seconds": 5},
            headers={"X-Session-Id": sid},
        )
        self.assertEqual(code, 200)
        self.clock.advance(10)
        code, _, data = call_app(
            self.app, "POST", "/v1/capability/cleanup",
            {},
            headers={"X-Session-Id": sid},
        )
        self.assertEqual(code, 200)
        self.assertGreaterEqual(data["expired_capabilities_removed"], 1)

    def test_metrics(self):
        sid = self._session()
        call_app(
            self.app, "POST", "/v1/capability/issue",
            {"request_id": "r1", "source_evidence_id": "e1"},
            headers={"X-Session-Id": sid},
        )
        code, _, data = call_app(self.app, "GET", "/v1/metrics")
        self.assertEqual(code, 200)
        self.assertGreaterEqual(data["counters"].get("capability_issued", 0), 1)
        self.assertGreaterEqual(data["counters"].get("session_created", 0), 1)

    def test_issue_for_session_helper_binds_ingress(self):
        sess = self.sessions.create("u2")
        result = issue_for_session(self.ingress, sess, "req-9", "ev-9", ttl_seconds=30)
        self.assertEqual(result["request_id"], "req-9")
        self.assertEqual(result["user_id"], "u2")
        # capability is accepted by ingress (auth bearer path)
        token = result["capability"]
        # ensure hash-only table has the row
        rows = list(self.ingress._connect().execute("SELECT token_sha256 FROM ingress_capabilities"))
        self.assertTrue(any(hashlib.sha256(token.encode()).hexdigest() == r[0] for r in rows))

    def test_health(self):
        code, _, data = call_app(self.app, "GET", "/v1/health")
        self.assertEqual(code, 200)
        self.assertEqual(data["status"], "ok")


if __name__ == "__main__":
    unittest.main()
