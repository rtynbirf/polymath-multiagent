"""Уровни фильма «Два полюса»: переход решают критерии, а не чья-то воля."""

import importlib.util
import json
import sys
from pathlib import Path

ROPE = Path(__file__).resolve().parent.parent / "projects" / "two-poles-film" / "tools" / "rope"


def _load():
    sys.path.insert(0, str(ROPE))
    spec = importlib.util.spec_from_file_location("film_advance", ROPE / "advance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_level0_criteria_are_machine_checked() -> None:
    adv = _load()
    ev = adv.evaluate(0)
    for name, (status, _msg) in ev["results"].items():
        assert status in {"PASS", "FAIL", "NOT_CHECKED"}, name
        if name != "additive_only":  # ему нужен origin/main; в мелком клоне — NOT_CHECKED
            assert status == "PASS", f"{name}: {ev['results'][name]}"


def test_not_checked_never_opens_the_gate(tmp_path, monkeypatch) -> None:
    adv = _load()
    monkeypatch.setattr(adv, "PROJ", tmp_path)
    (tmp_path / "LEVELS.json").write_text(json.dumps(
        {"levels": [{"id": 1, "name": "x", "criteria": ["t1_retell_evidence"],
                     "on_pass": "advance"}]}), encoding="utf-8")
    (tmp_path / "STATE.json").write_text('{"level": 1, "history": []}', encoding="utf-8")
    ev = adv.evaluate()
    assert ev["results"]["t1_retell_evidence"][0] == "NOT_CHECKED"
    assert ev["passed"] is False


def test_fake_children_evidence_is_rejected(tmp_path, monkeypatch) -> None:
    adv = _load()
    monkeypatch.setattr(adv, "PROJ", tmp_path)
    (tmp_path / "evidence").mkdir()
    kids = [{"age": 6, "beats": ["rope_is_one"]}] * 5
    (tmp_path / "evidence" / "T1_retell.json").write_text(json.dumps({"children": kids}),
                                                          encoding="utf-8")
    assert adv.t1_retell_evidence()[0] == "FAIL"
