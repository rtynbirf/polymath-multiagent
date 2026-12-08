from __future__ import annotations

import importlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class ReviewServiceEntrypointTests(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("USE_DISCIPLINE_PATH") and os.environ.get("USE_NEMOY_PATH"),
        "real Discipline and Nemoy peer checkouts are required",
    )
    def test_environment_factory_loads_real_peers_and_exposes_health(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = {
                "USE_DISCIPLINE_PATH": os.environ["USE_DISCIPLINE_PATH"],
                "USE_NEMOY_PATH": os.environ["USE_NEMOY_PATH"],
                "USE_DISCIPLINE_DB": str(root / "discipline.sqlite"),
                "USE_NEMOY_LEDGER": str(root / "WITNESS_LEDGER.jsonl"),
                "USE_REVIEW_DB": str(root / "review.sqlite"),
                "SINGULYAR_BASE_URL": "https://singulyar.example",
            }
            with patch.dict(os.environ, env, clear=False):
                module = importlib.import_module("use.review_service")
                application = module.build_from_environment()

            captured = {}
            def start_response(status, headers):
                captured["status"] = status
                captured["headers"] = dict(headers)

            body = b"".join(application({
                "REQUEST_METHOD": "GET",
                "PATH_INFO": "/healthz",
            }, start_response))
            payload = json.loads(body)
            self.assertEqual(captured["status"], "200 OK")
            self.assertEqual(payload["status"], "ready")
            self.assertTrue(payload["discipline_event_store"]["ok"])

            denied = {}
            def denied_start(status, headers):
                denied["status"] = status
            raw = b"".join(application({
                "REQUEST_METHOD": "GET",
                "PATH_INFO": "/v1/review-decisions/" + "a" * 64,
                "CONTENT_LENGTH": "0",
                "wsgi.input": io.BytesIO(b""),
            }, denied_start))
            self.assertTrue(denied["status"].startswith("401"))
            self.assertIn(b"AUTH_REQUIRED", raw)

            application.discipline_store.close()


if __name__ == "__main__":
    unittest.main()
