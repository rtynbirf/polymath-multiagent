"""Проверки согласованности сценария: читает docx как zip, без зависимостей."""
from __future__ import annotations

import re
import zipfile
from itertools import pairwise
from pathlib import Path

SPEECH = ("ПАМЯТЬ", "ДЕЛО", "ЛЮМА", "ГОЛОС ДОМА")


def _paragraphs(docx: Path) -> list[str]:
    xml = zipfile.ZipFile(docx).read("word/document.xml").decode("utf-8")
    out = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.DOTALL):
        out.append("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)).strip())
    return [x for x in out if x]


def _sec(t: str) -> int:
    m, s = t.split(":")
    return int(m) * 60 + int(s)


def scenes(docx: Path) -> list[dict]:
    """Сцены сценария: заголовок, интервал, реплики и ремарки."""
    paras = _paragraphs(docx)
    rx = re.compile(r"^(ПРОЛОГ|СЦЕНА \d+)\. .+\((\d+:\d\d)[–-](\d+:\d\d)\)$")
    heads = [(i, rx.match(p)) for i, p in enumerate(paras)]
    heads = [(i, m) for i, m in heads if m and "Хроник" not in paras[i][:0]]
    # заголовки встречаются и в оглавлении: берём последние вхождения подряд
    seen: dict[str, tuple[int, re.Match]] = {}
    for i, m in heads:
        seen[m.group(1) + paras[i]] = (i, m)
    ordered = sorted(seen.values(), key=lambda x: x[0])
    body_start = max(i for i, m in ordered if m.group(1) == "ПРОЛОГ")
    ordered = [(i, m) for i, m in ordered if i >= body_start]
    res = []
    for k, (i, m) in enumerate(ordered):
        end = ordered[k + 1][0] if k + 1 < len(ordered) else len(paras)
        for j in range(i + 1, end):
            if paras[j].startswith("7. "):
                end = j
                break
        res.append({"name": m.group(1), "start": _sec(m.group(2)), "end": _sec(m.group(3)),
                    "text": paras[i + 1:end]})
    return res


def timing(docx: Path) -> tuple[bool, str]:
    sc = scenes(docx)
    ok = bool(sc) and sc[0]["start"] == 0 and all(
        a["end"] == b["start"] for a, b in pairwise(sc)) and sc[-1]["end"] == 630
    return ok, f"{len(sc)} сцен; интервалы {'непрерывны, 0:00–10:30' if ok else 'разорваны'}"


def no_pole_word(docx: Path) -> tuple[bool, str]:
    bad = [ln[:50] for s in scenes(docx) for ln in s["text"]
           if ln.startswith(tuple(w + ":" for w in SPEECH)) and "полюс" in ln.lower()]
    return not bad, "слово «полюс» только в названии" if not bad else f"в речи: {bad[0]}"


def setup_payoff(docx: Path) -> tuple[bool, str]:
    sc = {s["name"]: " ".join(s["text"]).lower() for s in scenes(docx)}
    pairs = [("верёвк", "СЦЕНА 1", "СЦЕНА 7"), ("настоящую пилу", "СЦЕНА 2", "СЦЕНА 10"),
             ("чертеж", "СЦЕНА 2", "СЦЕНА 7"), ("чёрточк", "СЦЕНА 4", "СЦЕНА 6")]
    miss = [f"{w}: {a}→{b}" for w, a, b in pairs
            if w not in sc.get(a, "") or w not in sc.get(b, "")]
    return not miss, "посев и жатва на месте" if not miss else "нет: " + "; ".join(miss)


def storyboard_covers(docx: Path) -> tuple[bool, str]:
    paras = _paragraphs(docx)
    frames = []
    for i, p in enumerate(paras):
        if re.fullmatch(r"\d+", p) and i + 1 < len(paras):
            m = re.fullmatch(r"(\d+:\d\d)[–-](\d+:\d\d)", paras[i + 1])
            if m:
                frames.append((_sec(m.group(1)), _sec(m.group(2))))
    sc = scenes(docx)
    bare = [s["name"] for s in sc if not any(a < s["end"] and b > s["start"] for a, b in frames)]
    return not bare, "в каждой сцене есть кадр" if not bare else "без кадра: " + ", ".join(bare)
