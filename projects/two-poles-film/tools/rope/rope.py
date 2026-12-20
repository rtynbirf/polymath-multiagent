#!/usr/bin/env python3
"""ROPE — верёвка-журнал. Узел принимается только за удавшуюся пробу.

  rope.py check <файл>      найти набивку: заглушки, повторы, размноженные шаблоны
  rope.py knot  "проба" "результат" "доказательство"   дописать узел в ROPE_LOG.jsonl
  rope.py verify            проверить, что в журнале нет узлов без доказательства
"""
import collections
import csv
import hashlib
import json
import re
import sys
import time
from pathlib import Path

PH = re.compile(r"^(Теорема|Правило|Аксиома|Гипотеза|Проблема|Задача|Глава|Формула|Метод|Постулат"
                r"|Предложение|Таблица|Класс|Тип|Item|TODO)\s*[\dIVX.]+(\s*\(.*\))?$")
LOG = Path("ROPE_LOG.jsonl")


def norm(s):
    return re.sub(r"«[^»]*»", "«X»", re.sub(r"\s+", " ", s.strip().lower()))


def verdict(total, fake, uniq_ratio):
    if fake == 0 and uniq_ratio > 0.6:
        return "ЧЕСТНО"
    return "НАБИВКА" if uniq_ratio < 0.2 or fake / total > 0.2 else "ЕСТЬ НАБИВКА"


def check_html_or_csv(path):
    t = Path(path).read_text(encoding="utf-8")
    if str(path).endswith(".csv"):
        rows = [r[3] for r in list(csv.reader(t.splitlines()))[1:]]
    else:
        rows = [re.sub("<[^>]+>", "", x) for x in re.findall(r'<td class="result">(.*?)</td>', t,
                                                              re.DOTALL)]
    fake = sum(1 for r in rows if PH.match(r.strip()))
    c = collections.Counter(rows)
    dup = sum(v - 1 for v in c.values())
    return {"rows": len(rows), "placeholders": fake, "exact_repeats": dup,
            "unique_ratio": round(len(c) / len(rows), 3)}


def check_catalog(path):
    j = json.loads(Path(path).read_text(encoding="utf-8"))
    items = j["algorithms"] if isinstance(j, dict) else j
    tm = collections.Counter(tuple(norm(s["action"]) for s in a["steps"]) for a in items)
    return {"items": len(items), "step_templates": len(tm),
            "biggest_template": tm.most_common(1)[0][1],
            "unique_ratio": round(len(tm) / len(items), 3)}


def _chain(prev):
    return hashlib.sha256(prev.encode()).hexdigest()[:12]


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
    elif a[0] == "check":
        p = a[1]
        r = check_catalog(p) if p.endswith(".json") else check_html_or_csv(p)
        total = r.get("rows", r.get("items"))
        r["verdict"] = verdict(total, r.get("placeholders", 0), r["unique_ratio"])
        print(json.dumps(r, ensure_ascii=False))
    elif a[0] == "knot":
        if len(a) < 4 or not a[3].strip():
            sys.exit("узел без доказательства не завязывается")
        prev = LOG.read_text(encoding="utf-8").splitlines()[-1] if LOG.exists() else ""
        k = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tried": a[1],
             "result": a[2], "evidence": a[3], "prev": _chain(prev)}
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(k, ensure_ascii=False) + "\n")
    elif a[0] == "verify":
        bad, prev = 0, ""
        for i, line in enumerate(LOG.read_text(encoding="utf-8").splitlines(), 1):
            k = json.loads(line)
            if not (k.get("evidence", "").strip() and k["prev"] == _chain(prev)):
                bad += 1
                print("узел", i, "не держится")
            prev = line
        print("держатся все" if not bad else f"не держится: {bad}")


if __name__ == "__main__":
    main()
