from __future__ import annotations

import hashlib
import json
import unittest

from use.discipline import DisciplineGateway, DisciplineGatewayError


class FakeResponse:
    def __init__(self, value):
        self.raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return self.raw


class FakeDiscipline:
    def __init__(self):
        self.events = []
        self.calls = []
    def __call__(self, request, timeout=5.0):
        self.calls.append((request.method, request.full_url))
        path = request.full_url.split("8765", 1)[-1]
        if request.method == "GET" and path == "/api/events":
            return FakeResponse({"events": list(self.events)})
        body = json.loads(request.data.decode("utf-8"))
        if path == "/api/sources":
            raw = body["content"].encode("utf-8")
            payload = {
                "source_id": "SRC-001",
                "context": body["context"],
                "blob_sha256": hashlib.sha256(raw).hexdigest(),
            }
            kind = "SOURCE_CAPTURE"
        elif path == "/api/claims":
            payload = {"claim_id": "CLM-001", **body}
            kind = "CLAIM_CREATED"
        elif path == "/api/evidence":
            payload = {"evidence_id": "EVD-001", **body}
            kind = "EVIDENCE_LINKED"
        else:
            raise AssertionError(path)
        event = {"kind": kind, "payload": payload}
        self.events.append(event)
        return FakeResponse(event)


class DisciplineGatewayTests(unittest.TestCase):
    def setUp(self):
        self.peer = FakeDiscipline()
        self.gateway = DisciplineGateway(opener=self.peer)

    def test_capture_preserves_original_byte_hash_and_checks_utf8_snapshot(self):
        raw = "Привет".encode("windows-1251")
        link = self.gateway.capture_text(
            run_id="run-1",
            evidence_id="ev-1",
            source_bytes=raw,
            source_byte_sha256=hashlib.sha256(raw).hexdigest(),
            encoding="windows-1251",
        )
        self.assertEqual(link.source_byte_sha256, hashlib.sha256(raw).hexdigest())
        self.assertNotEqual(link.source_byte_sha256, link.discipline_source_blob_sha256)
        self.assertEqual(link.decoding, "windows-1251")
        self.assertEqual(len([e for e in self.peer.events if e["kind"] == "SOURCE_CAPTURE"]), 1)

    def test_retry_reuses_existing_source_capture(self):
        raw = "text".encode()
        kwargs = dict(
            run_id="run-1", evidence_id="ev-1", source_bytes=raw,
            source_byte_sha256=hashlib.sha256(raw).hexdigest(), encoding="utf-8",
        )
        first = self.gateway.capture_text(**kwargs)
        second = self.gateway.capture_text(**kwargs)
        self.assertEqual(first, second)
        self.assertEqual(len([e for e in self.peer.events if e["kind"] == "SOURCE_CAPTURE"]), 1)

    def test_invalid_encoding_does_not_create_d_snapshot(self):
        raw = b"\xff"
        with self.assertRaises(DisciplineGatewayError):
            self.gateway.capture_text(
                run_id="run-1", evidence_id="ev-1", source_bytes=raw,
                source_byte_sha256=hashlib.sha256(raw).hexdigest(), encoding="utf-8",
            )
        self.assertFalse(self.peer.events)

    def test_wrong_source_hash_is_rejected_before_network(self):
        with self.assertRaises(DisciplineGatewayError):
            self.gateway.capture_text(
                run_id="run-1", evidence_id="ev-1", source_bytes=b"text",
                source_byte_sha256="0" * 64, encoding="utf-8",
            )
        self.assertFalse(self.peer.calls)

    def test_claim_and_evidence_links_are_reused_on_retry(self):
        raw = b"source"
        link = self.gateway.capture_text(
            run_id="run-1", evidence_id="ev-1", source_bytes=raw,
            source_byte_sha256=hashlib.sha256(raw).hexdigest(), encoding="utf-8",
        )
        claim = self.gateway.create_position(
            link=link, statement="A test position", kind="hypothesis",
        )
        claim_again = self.gateway.create_position(
            link=link, statement="A test position", kind="hypothesis",
        )
        self.assertEqual(claim, claim_again)
        ev = dict(
            link=link, claim_id=claim["claim_id"], dependency_group="fixture-1",
            method="curated fixture",
        )
        first = self.gateway.link_evidence(**ev)
        second = self.gateway.link_evidence(**ev)
        self.assertEqual(first, second)
        self.assertEqual(len([e for e in self.peer.events if e["kind"] == "CLAIM_CREATED"]), 1)
        self.assertEqual(len([e for e in self.peer.events if e["kind"] == "EVIDENCE_LINKED"]), 1)


if __name__ == "__main__":
    unittest.main()
