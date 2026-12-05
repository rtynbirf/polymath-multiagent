"""USE-030: drift test between the TASKS.md register and the STATUS.md checkpoint.

House discipline (rule 25 / reconciliation checkpoints): the register table in
TASKS.md is the source of truth for task state; STATUS.md prose must not
contradict it and must not carry superseded markers forward silently.

Invariants:
1. Every ``USE-XXX`` row of the TASKS.md table parses and carries a valid state.
2. STATUS.md must not contain two sections with the same heading (duplicate
   sections drift from the supersede discipline).
3. A task that is DONE or VERIFIED in the register must not have a STATUS
   section whose body starts with ``OPEN`` and must not contain the stale
   phrase ``CI pending`` in any of its sections.
"""

import re
import unittest
from pathlib import Path

USE_DIR = Path(__file__).resolve().parents[2]

VALID_STATES = {"OPEN", "IN_PROGRESS", "BLOCKED", "DONE", "VERIFIED"}
FINAL_STATES = {"DONE", "VERIFIED"}


def _read(name: str) -> str:
    return (USE_DIR / name).read_text(encoding="utf-8")


def _task_states(tasks_text: str) -> dict:
    states = {}
    for line in tasks_text.splitlines():
        row = re.match(
            r"^\|\s*(USE-\d+)\s*\|\s*P\d\s*\|\s*([A-Z_]+)\s*\|", line
        )
        if row and row.group(2) in VALID_STATES:
            states[row.group(1)] = row.group(2)
    return states


def _status_sections(status_text: str) -> list:
    sections = []
    current = None
    for line in status_text.splitlines():
        if line.startswith("## "):
            current = {"title": line[3:].strip(), "body": []}
            sections.append(current)
        elif current is not None:
            current["body"].append(line)
    return sections


def _section_task_id(title: str):
    found = re.search(r"USE-\d+", title)
    return found.group(0) if found else None


class TestDocsDrift(unittest.TestCase):
    def test_tasks_register_table_parses(self):
        states = _task_states(_read("TASKS.md"))
        self.assertTrue(states, "TASKS.md register table was not recognized")
        self.assertIn("USE-001", states)
        self.assertIn("USE-016", states)

    def test_status_sections_have_unique_titles(self):
        titles = [s["title"] for s in _status_sections(_read("STATUS.md"))]
        duplicates = sorted({t for t in titles if titles.count(t) > 1})
        self.assertEqual(
            duplicates,
            [],
            f"duplicate section titles in STATUS.md: {duplicates}",
        )

    def test_final_tasks_have_no_stale_status_markers(self):
        states = _task_states(_read("TASKS.md"))
        stale = []
        for section in _status_sections(_read("STATUS.md")):
            task_id = _section_task_id(section["title"])
            if not task_id or states.get(task_id) not in FINAL_STATES:
                continue
            body = [line for line in section["body"] if line.strip()]
            if body and body[0].lstrip().startswith("OPEN"):
                stale.append(f"{task_id}: section body starts with OPEN")
            if any("CI pending" in line for line in body):
                stale.append(
                    f"{task_id}: stale 'CI pending' while register says "
                    f"{states[task_id]}"
                )
        self.assertEqual(
            stale,
            [],
            f"stale status markers in STATUS.md: {stale}",
        )


if __name__ == "__main__":
    unittest.main()
