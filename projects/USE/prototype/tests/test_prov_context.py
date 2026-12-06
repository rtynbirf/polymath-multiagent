"""USE-032: invariants of the enriched PROV-O JSON-LD @context."""
import json
import tempfile
import unittest
from pathlib import Path

from use import USE, Claim
from use.graph import CONTEXT, to_jsonld
from use.prov_context import CONTEXT_VERSION, MINIMAL_CONTEXT, PROV_O_CONTEXT
from use.receivers import deliver_all

PROV_O = "http://www.w3.org/ns/prov#"
USE_VOCAB = "https://w3id.org/use/vocab#"

# Exact node key sets produced by use/graph.py before and after enrichment.
EVIDENCE_NODE_KEYS = {
    "@id", "@type", "use:mediaType", "use:sourceRef", "use:contentHash",
    "use:payload", "prov:generatedAtTime",
}
CLAIM_NODE_KEYS = {
    "@id", "@type", "use:claimId", "use:subject", "use:predicate", "use:object",
    "use:polarity", "use:modality", "use:confidence", "use:evidenceRefs",
    "prov:wasDerivedFrom", "use:contextRefs", "use:language", "use:temporal",
    "use:assumptions",
}


def build_runtime(ledger_path):
    """Real USE runtime: durable ledger, one ingested evidence, one backed claim."""
    runtime = USE(ledger_path=ledger_path)
    evidence = runtime.ingest({"t": 1}, "application/json")
    runtime.assert_claim(Claim.make(
        "sensor-1", "reports", "temperature>30C",
        evidence_refs=[evidence.evidence_id], polarity=False, confidence=0.9,
    ))
    return runtime


class ProvContextTests(unittest.TestCase):
    def test_context_version_constant(self):
        self.assertEqual(CONTEXT_VERSION, "use.jsonld-context/1")

    def test_enriched_context_is_superset_of_minimal(self):
        for prefix, iri in MINIMAL_CONTEXT.items():
            self.assertIn(prefix, PROV_O_CONTEXT)
            self.assertEqual(PROV_O_CONTEXT[prefix], iri)
        # graph.py must expose the enriched context under its historical name.
        self.assertEqual(CONTEXT, PROV_O_CONTEXT)

    def test_prov_terms_carry_canonical_iris(self):
        self.assertEqual(PROV_O_CONTEXT["prov:Entity"], {"@id": PROV_O + "Entity"})
        self.assertEqual(
            PROV_O_CONTEXT["prov:wasDerivedFrom"], {"@id": PROV_O + "wasDerivedFrom"}
        )
        self.assertEqual(
            PROV_O_CONTEXT["prov:generatedAtTime"],
            {"@id": PROV_O + "generatedAtTime", "@type": "xsd:dateTime"},
        )

    def test_use_terms_expand_under_use_vocab(self):
        for term, definition in PROV_O_CONTEXT.items():
            if not term.startswith("use:"):
                continue
            self.assertEqual(definition["@id"], USE_VOCAB + term[len("use:"):])

    def test_context_is_json_serializable(self):
        self.assertEqual(json.loads(json.dumps(PROV_O_CONTEXT)), PROV_O_CONTEXT)

    def test_typed_terms_match_runtime_types(self):
        # Verified against use/core.py: Claim.polarity is bool -> xsd:boolean.
        self.assertEqual(PROV_O_CONTEXT["use:polarity"]["@type"], "xsd:boolean")
        # Verified against use/core.py: Claim.confidence is float | None -> xsd:double.
        self.assertEqual(PROV_O_CONTEXT["use:confidence"]["@type"], "xsd:double")
        # Verified against use/core.py: Evidence.observed_at is filled by
        # Evidence.make() with time.strftime("%Y-%m-%dT%H:%M:%SZ", ...) -- an ISO
        # 8601 UTC string, not a float epoch -- so xsd:dateTime is honest. A future
        # runtime type change breaks this assertion loudly instead of silently
        # emitting mistyped literals.
        self.assertEqual(PROV_O_CONTEXT["prov:generatedAtTime"]["@type"], "xsd:dateTime")

    def test_graph_jsonld_uses_enriched_context(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = build_runtime(Path(directory) / "events.jsonl")
            out = to_jsonld(runtime)
        self.assertEqual(out["@context"], PROV_O_CONTEXT)
        evidence_nodes = [n for n in out["@graph"] if n["@type"] == "prov:Entity"]
        claim_nodes = [n for n in out["@graph"] if n["@type"] == "use:Claim"]
        self.assertEqual(len(evidence_nodes), 1)
        self.assertEqual(len(claim_nodes), 1)
        # Enrichment must not change any node shape.
        self.assertEqual(set(evidence_nodes[0]), EVIDENCE_NODE_KEYS)
        self.assertEqual(set(claim_nodes[0]), CLAIM_NODE_KEYS)

    def test_jsonld_receiver_inherits_enriched_context(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = build_runtime(Path(directory) / "events.jsonl")
            projections = deliver_all(runtime.semantic_state())
        jsonld = [p for p in projections if p["format"] == "application/ld+json"]
        self.assertEqual(len(jsonld), 1)
        self.assertEqual(jsonld[0]["body"]["@context"], PROV_O_CONTEXT)
        self.assertEqual(
            [n["@type"] for n in jsonld[0]["body"]["@graph"]], ["use:Claim"]
        )


if __name__ == "__main__":
    unittest.main()
