from __future__ import annotations

import unittest
from urllib.request import Request

from scripts.singulyar_live_acceptance import (
    ProbeError,
    _NoRedirectHandler,
    _origin,
)


class SingulyarLiveAcceptanceTests(unittest.TestCase):
    def test_only_absolute_https_origins_are_accepted(self):
        self.assertEqual(_origin("https://singulyar.example/", "TEST"), "https://singulyar.example")
        for value in (
            "http://singulyar.example",
            "singulyar.example",
            "https://user:secret@singulyar.example",
            "https://singulyar.example/path?token=secret",
        ):
            with self.subTest(value=value), self.assertRaises(ProbeError):
                _origin(value, "TEST")

    def test_live_probe_never_redirects_bearer_request(self):
        handler = _NoRedirectHandler()
        request = Request("https://singulyar.example/api/me")
        redirected = handler.redirect_request(
            request, None, 302, "Found", {}, "https://attacker.example/collect"
        )
        self.assertIsNone(redirected)


if __name__ == "__main__":
    unittest.main()
