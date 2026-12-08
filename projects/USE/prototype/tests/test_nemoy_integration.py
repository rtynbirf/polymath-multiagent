"""USE-002 — real Nemoy witness integration tests.

Covers: chain integrity through the real upstream backend when importable,
byte-level compatibility of the pinned mirror, independent statement
verification, tamper detection, and USE replay equivalence.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from integrations import witness_ledger
from integrations.nemoy_svidetel import (
    append_snapshot,
    append_to_existing_ledger,
    append_to_nemoy,
    finding_record,
    resolve_backend,
)
from use import USE, Claim
from use.core import digest

UPSTREAM = witness_ledger.load_upstream()
UPSTREAM_CHECKER = None
if UPSTREAM is not None:
    try:  # IndependentChecker lives next to nemoy_witness.py in the real repo
        import importlib.util
        _repo = witness_ledger.find_upstream()
        _spec = importlib.util.spec_from_file_location(
            "use_upstream_branch_reconciliation", _repo / "branch_reconciliation.py"
        )
        UPSTREAM_CHECKER = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(UPSTREAM_CHECKER)
    except Exception as _exc:  # noqa: BLE001 — любой сбой загрузки апстрима = просто нет чекера
        UPSTREAM_CHECKER = None
        _UPSTREAM_LOAD_ERROR = f"{type(_exc).__name__}: {_exc}"


def build_runtime():
    u = USE()
    e1 = u.ingest({"sensor": "t1", "value": 42}, "application/json", source_ref="sensor://t1")
    e2 = u.ingest("raw text report", "text/plain", source_ref="operator://note")
    u.assert_claim(Claim.make("sensor_t1", "reads", 42, evidence_refs=[e1.evidence_id]))
    u.assert_claim(Claim.make("operator", "reports", "raw text report", evidence_refs=[e2.evidence_id]))
    return u


class MirrorChain(unittest.TestCase):
    def test_chain_integrity_two_appends(self):
        with tempfile.TemporaryDirectory() as d:
            led = witness_ledger.WitnessLedger(Path(d) / "w.jsonl")
            kind, rec1, (ok, _) = append_snapshot(
                build_runtime(), run_id="run-1", ledger_path=led.path, force_mirror=True
            )
            self.assertEqual(kind, "mirror")
            self.assertTrue(ok)
            self.assertEqual(rec1["seq"], 1)
            self.assertEqual(rec1["prev_hash"], witness_ledger.line_hash(witness_ledger.ANCHOR))
            _, rec2, _ = append_snapshot(
                build_runtime(), run_id="run-2", ledger_path=led.path, force_mirror=True
            )
            self.assertEqual(rec2["seq"], 2)
            self.assertEqual(
                rec2["prev_hash"],
                witness_ledger.line_hash(
                    json.dumps(rec1, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                ),
            )
            ok, n, msg = led.verify()
            self.assertTrue(ok)
            self.assertEqual(n, 2)
            self.assertIn("chain intact", msg)

    def test_empty_ledger_verdict_matches_upstream(self):
        with tempfile.TemporaryDirectory() as d:
            led = witness_ledger.WitnessLedger(Path(d) / "w.jsonl")
            self.assertEqual(led.verify(), (False, 0, "ledger empty"))

    def test_resolve_backend_raises_without_connection(self):
        # No env, no clone, no ledger_path -> must fail loudly, not silently.
        import os
        old = os.environ.pop("NEMOY_SVIDETEL_PATH", None)
        try:
            if witness_ledger.find_upstream() is None:
                with self.assertRaises(ValueError):
                    resolve_backend(None)
        finally:
            if old is not None:
                os.environ["NEMOY_SVIDETEL_PATH"] = old


class StatementVerification(unittest.TestCase):
    def test_statement_hash_recomputes_from_use_digest(self):
        u = build_runtime()
        ok, _ = u.ledger.verify()
        rec = finding_record(u.semantic_state(), "run-x", "2026-12-05T00:00:00Z", ledger_ok=ok)
        body = {
            "finding_id": "run-x",
            "result_type": "USE_SEMANTIC_SNAPSHOT",
            "participants": ["USE"],
            "gates": [[g["name"], g["status"]] for g in rec["gates"]],
        }
        self.assertEqual(digest(body), rec["detached_statement"]["statement_hash"])

    def test_receipt_and_gate_semantics(self):
        u = build_runtime()
        rec = finding_record(u.semantic_state(), "run-x", "2026-12-05T00:00:00Z", ledger_ok=True)
        self.assertEqual(rec["gates"][0]["status"], "PASS")
        self.assertTrue(rec["all_mandatory_passed"])
        ds = rec["detached_statement"]
        self.assertEqual(ds["receipt"]["does_not_claim"], "truth")
        self.assertEqual(ds["claim_count"], len(u.semantic_state()["claims"]))
        bad = finding_record(u.semantic_state(), "run-y", "2026-12-05T00:00:00Z", ledger_ok=False)
        self.assertEqual(bad["gates"][0]["status"], "FAIL")
        self.assertFalse(bad["all_mandatory_passed"])
        unk = finding_record(u.semantic_state(), "run-z", "2026-12-05T00:00:00Z")
        self.assertEqual(unk["gates"][0]["status"], "UNKNOWN")
        self.assertIsNone(unk["all_mandatory_passed"])

    def test_backward_contract_injected_append(self):
        got = []
        append_to_existing_ledger(
            {"claims": [], "evidence_count": 0, "conflicts": []},
            "r", "2026-12-05T00:00:00Z", got.append,
        )
        self.assertEqual(got[0]["finding_id"], "r")


@unittest.skipUnless(UPSTREAM is not None, "real rtynbirf/nemoy-svidetel clone not importable")
class UpstreamConnection(unittest.TestCase):
    """Repository-connected path: the REAL append/verify/checker code."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ledger_path = Path(self._tmp.name) / "WITNESS_LEDGER.jsonl"
        self._orig = UPSTREAM.LEDGER_PATH
        UPSTREAM.LEDGER_PATH = self.ledger_path  # same pattern as upstream's own tests

    def tearDown(self):
        UPSTREAM.LEDGER_PATH = self._orig
        self._tmp.cleanup()

    def test_real_append_then_real_verify(self):
        kind, rec, (ok, _) = append_snapshot(build_runtime(), run_id="real-1")
        self.assertEqual(kind, "upstream")
        self.assertTrue(ok)
        self.assertEqual(rec["seq"], 1)
        append_snapshot(build_runtime(), run_id="real-2")
        ok, n, msg = UPSTREAM.verify_ledger()
        self.assertTrue(ok, msg)
        self.assertEqual(n, 2)
        on_disk = [json.loads(l) for l in self.ledger_path.read_text().splitlines() if l.strip()]
        self.assertEqual([r["finding_id"] for r in on_disk], ["real-1", "real-2"])

    def test_real_tamper_detection(self):
        append_snapshot(build_runtime(), run_id="real-t1")
        append_snapshot(build_runtime(), run_id="real-t2")
        self.assertEqual(UPSTREAM.verify_ledger()[0], True)
        lines = self.ledger_path.read_text().splitlines()
        self.assertGreaterEqual(len(lines), 2)
        tampered = json.loads(lines[0])
        tampered["observation"]["evidence_count"] = 999  # silent field substitution
        lines[0] = json.dumps(tampered, ensure_ascii=False, sort_keys=False, separators=(",", ":"))
        self.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        ok, _row, msg = UPSTREAM.verify_ledger()
        self.assertFalse(ok)
        self.assertIn("prev_hash mismatch", msg)

    def test_independent_checker_verifies_use_statement(self):
        from branch_reconciliation import IndependentChecker  # loaded via nemoy_witness sys.path

        u = build_runtime()
        ok, _ = u.ledger.verify()
        rec = finding_record(u.semantic_state(), "ind-1", "2026-12-05T00:00:00Z", ledger_ok=ok)
        verdict = IndependentChecker().verify_statement(
            {"statement": {
                "finding_id": rec["finding_id"],
                "result_type": rec["result_type"],
                "participants": rec["participants"],
                "gates": rec["gates"],
                "statement_hash": rec["detached_statement"]["statement_hash"],
                "all_mandatory_passed": rec["all_mandatory_passed"],
            }, "receipt": rec["detached_statement"]["receipt"]}
        )
        self.assertTrue(verdict["valid_structure"], verdict)
        self.assertTrue(verdict["hash_ok"], verdict)
        self.assertTrue(verdict["receipt_present"], verdict)

    def test_mirror_is_byte_compatible_with_upstream(self):
        """Same records through mirror and upstream chains -> identical hashes."""
        led = witness_ledger.WitnessLedger(self.ledger_path.parent / "mirror.jsonl")
        payload = {"finding_id": "cmp-1", "result_type": "X", "participants": ["USE"]}
        m1 = led.append(dict(payload))
        u1 = UPSTREAM.append_to_ledger(dict(payload))
        self.assertEqual(m1["seq"], u1["seq"])
        self.assertEqual(m1["prev_hash"], u1["prev_hash"])
        m2 = led.append({"finding_id": "cmp-2"})
        u2 = UPSTREAM.append_to_ledger({"finding_id": "cmp-2"})
        self.assertEqual(m2["prev_hash"], u2["prev_hash"])


class HumanChoiceNemoyIdempotency(unittest.TestCase):
    def test_exact_choice_replay_reuses_existing_witness_and_changed_choice_conflicts(self):
        class Peer:
            def __init__(self): self.records = []
            def read_ledger(self): return list(self.records)
            def append_to_ledger(self, record):
                saved = dict(record)
                self.records.append(saved)
                return saved
            def verify_ledger(self): return True, len(self.records), "chain intact"
        class Checker:
            def verify_statement(self, statement):
                return {"valid_structure": True, "hash_ok": True}
        peer = Peer()
        semantic = {
            "ledger_head": "a" * 64, "claims": [], "evidence_count": 0, "conflicts": [],
            "choice_id": "choice-unique", "decision_sha256": "b" * 64,
            "discipline_event_id": "discipline-event-1",
        }
        first = append_to_nemoy(semantic, "choice-unique", "2026-12-08T10:00:00Z",
                                nemoy_module=peer, checker=Checker())
        second = append_to_nemoy(semantic, "choice-unique", "2026-12-08T10:05:00Z",
                                 nemoy_module=peer, checker=Checker())
        self.assertEqual(len(peer.records), 1)
        self.assertEqual(first["record"]["finding_id"], second["record"]["finding_id"])
        changed = {**semantic, "decision_sha256": "c" * 64}
        with self.assertRaisesRegex(RuntimeError, "different decision content"):
            append_to_nemoy(changed, "choice-unique", "2026-12-08T10:10:00Z",
                            nemoy_module=peer, checker=Checker())


class ReplayEquivalence(unittest.TestCase):
    def test_replay_reproduces_semantic_state(self):
        u = build_runtime()
        v = USE.replay(u.export_events())
        self.assertEqual(v.semantic_state(), u.semantic_state())

    def test_replay_after_revision(self):
        u = build_runtime()
        old = next(iter(u.claims.values()))
        e = u.evidence[next(iter(u.evidence))]
        u.revise_claim(old.claim_id, Claim.make(old.subject, old.predicate, "revised", evidence_refs=[e.evidence_id]), "correction")
        v = USE.replay(u.export_events())
        self.assertEqual(v.semantic_state(), u.semantic_state())
        self.assertIn(old.claim_id, v.superseded)
        self.assertEqual(len(v.claims) - len(v.superseded), 2)


if __name__ == "__main__":
    unittest.main()
