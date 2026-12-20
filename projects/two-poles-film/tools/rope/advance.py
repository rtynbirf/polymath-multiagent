#!/usr/bin/env python3
"""Движок уровней: критерии решают, воли нет.

  advance.py            показать, какие критерии уровня выполнены
  advance.py --apply    при выполнении всех критериев записать узел и поднять уровень
Статус критерия: PASS / FAIL / NOT_CHECKED. Только PASS у всех критериев открывает переход.
Выход: 0 — уровень пройден, 1 — стоим.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import consistency as cons
import rope

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
ROOT = PROJ.parent.parent
DOCX = PROJ / "scenario" / "Два_полюса_упорядочивания_знаний_v1.1.docx"
ALLOWED = ("projects/two-poles-film/", ".github/workflows/film-advance.yml",
           "tests/test_film_levels.py", "MISTAKES.md",
           "dm/ledger.jsonl", "dm/state.json")  # dm/* — служебное состояние автоматики дома
BEATS = {"rope_is_one", "two_ends", "star_needs_both", "knot_after_try", "new_shelf"}


def chronology_honest():
    r = rope.check_html_or_csv(str(PROJ / "chronology" / "rope_knots.csv"))
    ok = r["rows"] >= 200 and r["placeholders"] == 0 and r["exact_repeats"] == 0
    return ("PASS" if ok else "FAIL"), json.dumps(r, ensure_ascii=False)


def rope_chain():
    log = HERE / "ROPE_LOG.jsonl"
    prev, bad = "", 0
    for line in log.read_text(encoding="utf-8").splitlines():
        k = json.loads(line)
        h = hashlib.sha256(prev.encode()).hexdigest()[:12]
        if not k.get("evidence", "").strip() or k.get("prev") != h:
            bad += 1
        prev = line
    return ("PASS" if bad == 0 else "FAIL"), f"узлов с изъяном: {bad}"


def mistakes_logged():
    text = (ROOT / "MISTAKES.md").read_text(encoding="utf-8")
    secs = re.split(r"^## \[M-(\d+)\]", text, flags=re.MULTILINE)
    mine = {int(secs[i]): secs[i + 1] for i in range(1, len(secs), 2) if "claude-film" in secs[i + 1]}
    ok = bool(mine) and all(all(f in b for f in ("Симптом", "Причина", "Исправление", "Урок"))
                            for b in mine.values())
    return ("PASS" if ok else "FAIL"), f"записей агента: {len(mine)}"


def _wrap(fn):
    def run():
        ok, msg = fn(DOCX)
        return ("PASS" if ok else "FAIL"), msg
    return run


def additive_only():
    """Правка только внутри зоны проекта; журнал косЯков — только дописывание."""
    git = ["git", "-c", "core.quotepath=false"]
    try:
        subprocess.run(["git", "rev-parse", "origin/main"], cwd=ROOT, check=True,
                       capture_output=True)
        names = subprocess.run(git + ["diff", "--name-only", "origin/main...HEAD"], cwd=ROOT,
                               check=True, capture_output=True, text=True).stdout.splitlines()
        old = subprocess.run(git + ["show", "origin/main:MISTAKES.md"], cwd=ROOT, check=True,
                             capture_output=True, text=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "NOT_CHECKED", "нет origin/main — проверить нечем"
    out = [n for n in names if not n.startswith(ALLOWED)]
    new = (ROOT / "MISTAKES.md").read_text(encoding="utf-8")
    kept = new.startswith(old)
    ok = not out and kept
    return ("PASS" if ok else "FAIL"), f"вне зоны: {len(out)}, журнал только дополнен: {kept}"


def t1_retell_evidence():
    f = PROJ / "evidence" / "T1_retell.json"
    if not f.is_file():
        return "NOT_CHECKED", "файла evidence/T1_retell.json ещё нет"
    kids = json.loads(f.read_text(encoding="utf-8")).get("children", [])
    ages = {k.get("age") for k in kids}
    valid = [k for k in kids if isinstance(k.get("age"), int) and 5 <= k["age"] <= 9]
    ratio = (sum(len(set(k.get("beats", [])) & BEATS) / len(BEATS) for k in valid) / len(valid)
             if valid else 0)
    ok = len(valid) >= 5 and len(ages & set(range(5, 10))) >= 3 and ratio >= 0.7
    return ("PASS" if ok else "FAIL"), f"детей: {len(valid)}, возрастов: {len(ages)}, доля: {ratio:.2f}"


CHECKS = {
    "chronology_honest": chronology_honest, "rope_chain": rope_chain,
    "mistakes_logged": mistakes_logged, "scenario_timing": _wrap(cons.timing),
    "no_pole_word_in_speech": _wrap(cons.no_pole_word), "setup_payoff": _wrap(cons.setup_payoff),
    "storyboard_covers_scenes": _wrap(cons.storyboard_covers), "additive_only": additive_only,
    "t1_retell_evidence": t1_retell_evidence,
}


def evaluate(level_id: int | None = None) -> dict:
    cfg = json.loads((PROJ / "LEVELS.json").read_text(encoding="utf-8"))
    state = json.loads((PROJ / "STATE.json").read_text(encoding="utf-8"))
    lvl = next(x for x in cfg["levels"] if x["id"] == (state["level"] if level_id is None
                                                       else level_id))
    res = {c: CHECKS[c]() for c in lvl["criteria"]}
    passed = bool(res) and all(v[0] == "PASS" for v in res.values())
    return {"level": lvl["id"], "name": lvl["name"], "results": res, "passed": passed,
            "on_pass": lvl["on_pass"]}


def apply(ev: dict) -> None:
    state_f = PROJ / "STATE.json"
    state = json.loads(state_f.read_text(encoding="utf-8"))
    nxt = ev["level"] + 1
    state["history"].append({"from": ev["level"], "to": nxt, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    state["level"] = nxt
    state_f.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    evidence = "; ".join(f"{c}={v[0]}" for c, v in ev["results"].items())
    log = HERE / "ROPE_LOG.jsonl"
    last = log.read_text(encoding="utf-8").splitlines()[-1]
    knot = {"t": state["history"][-1]["t"], "tried": f"Переход уровня {ev['level']} → {nxt}",
            "result": "все критерии выполнены, переход без чьего-либо решения", "evidence": evidence,
            "prev": hashlib.sha256(last.encode()).hexdigest()[:12]}
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(knot, ensure_ascii=False) + "\n")


def main() -> int:
    ev = evaluate()
    print(f"Уровень {ev['level']}: {ev['name']}")
    for c, (st, msg) in ev["results"].items():
        print(f"  {st:11} {c}: {msg}")
    print("ВСЕ КРИТЕРИИ ВЫПОЛНЕНЫ" if ev["passed"] else "СТОИМ: есть невыполненные критерии")
    if ev["passed"] and "--apply" in sys.argv:
        apply(ev)
        print(f"уровень поднят до {ev['level'] + 1}; on_pass={ev['on_pass']}")
    return 0 if ev["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
