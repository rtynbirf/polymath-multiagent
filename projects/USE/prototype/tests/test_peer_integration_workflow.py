"""Guard the USE peer integration workflow against mixed peer snapshots."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ROOT / ".github" / "workflows" / "use-integration-tests.yml"


class PeerIntegrationWorkflowContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_discipline_path_is_declared_once_and_uses_pinned_checkout(self):
        lines = [
            line for line in self.workflow.splitlines()
            if line.lstrip().startswith("USE_DISCIPLINE_PATH:")
        ]
        self.assertEqual(len(lines), 1, "duplicate YAML env keys silently override one another")
        self.assertIn("github.workspace }}/disciplina-peer", lines[0])
        self.assertIn("git -C disciplina-peer fetch --depth 1 origin 2eb2a7a1ea57ff065f1371fe58130387ff12370e", self.workflow)

    def test_ruvson_catalogue_comes_from_the_pinned_canonical_checkout(self):
        self.assertIn(
            "USE_RUVSON_CATALOGUE_PATH: ${{ github.workspace }}/ruvson-peer/glavy/ruvson-lyrics/data/RUVSON_vse_smysly.json",
            self.workflow,
        )
        self.assertIn(
            "git -C ruvson-peer fetch --depth 1 origin d848e304890b01998585da0a293c9041bb4d0ea7",
            self.workflow,
        )
        self.assertNotIn("git clone --depth 1 https://github.com/rtynbirf/ruvson-lyrics.git", self.workflow)

    def test_unpinned_full_discipline_clone_is_not_used(self):
        self.assertNotIn(
            "git clone --depth 1 https://github.com/rtynbirf/disciplina-myshleniya.git disciplina-myshleniya",
            self.workflow,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
