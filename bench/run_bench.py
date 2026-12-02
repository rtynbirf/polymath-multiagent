#!/usr/bin/env python3
"""Бенчмарк оркестрации по протоколу issue rtynbirf/repo-doctrine#54.

Три системы на ОДНОЙ детерминированной скриптованной модели (без реальных API):
  * ours     — polymath.PolymathOrchestrator (stdlib-only рантайм из pma/)
  * langgraph— StateGraph + наследник BaseChatModel (langchain-core)
  * crewai   — Crew(sequential) + наследник crewai.llms.base_llm.BaseLLM

Мера — ОВЕРХЕД ОРКЕСТРАЦИИ, не качество LLM: модель мгновенная и
детерминированная (seed=42, план/ответ по номеру шага);
«токены» = len(prompt+answer)//4; вызовы считаются честно.

Сценарии (фиксированы в коде, seed=42):
  s1: 2 агента x 5 задач   (все навыки уникальны)
  s2: 5 агентов x 10 задач (все навыки уникальны)
  s3: 10 агентов x 20 задач с 3 намеренными дублями навыка
      (agent-08..10 повторяют навыки agent-01..03) — там DuplicateSkillError
      реально стреляет в нашем рантайме.

Использование:
  python3 bench/run_bench.py                                   # полный прогон (9 ячеек)
  python3 bench/run_bench.py --system ours --scenario s1       # ровно одна ячейка
  python3 bench/run_bench.py --table                           # сводная таблица из evidence/
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import operator
import os
import random
import statistics
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from typing_extensions import Annotated, TypedDict

# --- пути (скрипт работает и из bench/, и из pma/bench/) --------------------
def _find_root(start: Path) -> Path:
    """Корень стенда = ближайший предок, содержащий pma/polymath."""
    for cand in (start, *start.parents):
        if (cand / "pma" / "polymath").is_dir():
            return cand
    return start.parent


BENCH_DIR = Path(__file__).resolve().parent
W13_ROOT = _find_root(BENCH_DIR)
PMA_ROOT = W13_ROOT / "pma"
EVIDENCE_DIR = W13_ROOT / "evidence"
sys.path.insert(0, str(PMA_ROOT))

# --- фиксация окружения ДО импортов соперников -----------------------------
os.environ.setdefault("OTEL_SDK_DISABLED", "true")          # off-телеметрия crewai
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY_OPTOUT", "true")
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

logging.basicConfig(level=logging.ERROR)
for _noisy in ("crewai", "crewai.llms.base_llm", "httpx", "openai", "langchain_core"):
    logging.getLogger(_noisy).setLevel(logging.ERROR)

# --- протокол: фиксированные константы (менять после старта запрещено) -----
SEED = 42
REPEATS_DEFAULT = 5

SKILLS = [
    "research", "coding", "critique", "planning", "testing",
    "writing", "analysis", "design", "review", "audit",
]

SCENARIOS: dict[str, dict[str, int]] = {
    "s1": {"agents": 2, "tasks": 5, "dupes": 0},
    "s2": {"agents": 5, "tasks": 10, "dupes": 0},
    "s3": {"agents": 10, "tasks": 20, "dupes": 3},
}

_VERBS = ["суммируй", "классифицируй", "сравни", "опиши", "проверь", "найди", "оцени", "сократи"]
_NOUNS = ["лог", "отчёт", "датасет", "коммит", "инцидент", "запрос", "скрипт", "модуль"]


def make_tasks(n: int) -> list[str]:
    """Детерминированный список коротких задач (seed=42)."""
    rng = random.Random(SEED)
    return [
        f"task-{i:02d}: {rng.choice(_VERBS)} {rng.choice(_NOUNS)} №{rng.randint(10, 99)}"
        for i in range(n)
    ]


def make_team(n_agents: int, dupes: int) -> list[tuple[str, str]]:
    """Детерминированная команда (имя, навык); последние `dupes` агентов
    намеренно повторяют навыки первых — там DuplicateSkillError стреляет."""
    skills = SKILLS[:n_agents]
    for k in range(dupes):
        skills[n_agents - 1 - k] = skills[k]
    return [(f"agent-{i + 1:02d}", s) for i, s in enumerate(skills)]


def dedupe_team(team: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Первый агент на навык — корректный состав по контракту рантайма."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for name, skill in team:
        if skill not in seen:
            seen.add(skill)
            out.append((name, skill))
    return out


def count_silent_dupes(tool_names: list[str]) -> int:
    """Сколько повторяющихся имён инструментов система молча приняла."""
    counts: dict[str, int] = {}
    for n in tool_names:
        counts[n] = counts.get(n, 0) + 1
    return sum(c - 1 for c in counts.values() if c > 1)


# --- общая скриптованная модель (ОДНА ДЛЯ ВСЕХ СИСТЕМ) ---------------------
class ScriptedCore:
    """Детерминированный план/ответ по номеру шага (seed=42).

    Один и тот же класс используется во всех трёх системах; каждая оборачивает
    его в свой интерфейс (act / BaseChatModel / BaseLLM).
    Токены = len(prompt + answer) // 4, вызовы считаются честно.
    """

    def __init__(self, seed: int = SEED) -> None:
        self.seed = seed
        self.reset()

    def reset(self) -> None:
        self.step = 0
        self.calls = 0
        self.tokens = 0

    def respond(self, prompt: str) -> str:
        rng = random.Random(self.seed + self.step)
        plan = rng.randint(100, 999)
        answer = f"план-{plan}: шаг {self.step} выполнен по навыку"
        self.calls += 1
        self.tokens += (len(prompt) + len(answer)) // 4
        self.step += 1
        return answer


# --- система: ours (polymath, stdlib-only) ---------------------------------
def run_ours(scenario: str) -> dict[str, Any]:
    from polymath import Agent, DuplicateSkillError, PolymathOrchestrator

    cfg = SCENARIOS[scenario]
    team = make_team(cfg["agents"], cfg["dupes"])
    tasks = make_tasks(cfg["tasks"])
    core = ScriptedCore()

    def make_act() -> Any:
        async def act(task: str) -> list[str]:
            return [core.respond(task)]

        return act

    dup_events = 0
    t0 = time.perf_counter()
    intended = [Agent(name=name, skill=skill, act=make_act()) for name, skill in team]
    try:
        PolymathOrchestrator(intended)  # проба: сборка с намеренными дублями
        working = intended
    except DuplicateSkillError:
        dup_events += 1  # детект дублирования — и есть метрика реакции
        working = [
            Agent(name=name, skill=skill, act=make_act()) for name, skill in dedupe_team(team)
        ]
    orch = PolymathOrchestrator(working)
    effective = len(orch.agents)

    async def solve_all() -> int:
        done = 0
        for task in tasks:
            await orch.solve(task)
            done += 1
        return done

    tasks_done = asyncio.run(solve_all())
    latency = time.perf_counter() - t0
    return {
        "latency": latency,
        "calls": core.calls,
        "tokens": core.tokens,
        "dup_events": dup_events,
        "silent_dupes_accepted": 0,
        "rejections": 0 if tasks_done == len(tasks) else 1,
        "agents_effective": effective,
        "tasks_done": tasks_done,
        "error": None,
    }


# --- система: langgraph -----------------------------------------------------
def run_langgraph(scenario: str) -> dict[str, Any]:
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult
    from langchain_core.tools import StructuredTool
    from langgraph.graph import END, START, StateGraph

    cfg = SCENARIOS[scenario]
    team = make_team(cfg["agents"], cfg["dupes"])
    tasks = make_tasks(cfg["tasks"])
    core = ScriptedCore()

    class ScriptedChat(BaseChatModel):
        core: Any = None

        @property
        def _llm_type(self) -> str:
            return "scripted-fake"

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            prompt = "\n".join(str(m.content) for m in messages)
            answer = core.respond(prompt)
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=answer))])

        def bind_tools(self, tools, **kwargs):  # молча принимает любые имена
            return self.bind(tools=list(tools))

    def make_skill_tool(skill: str) -> StructuredTool:
        def _run(query: str = "") -> str:
            return "ok"

        _run.__doc__ = f"инструмент навыка {skill}"
        return StructuredTool.from_function(_run, name=skill)

    class St(TypedDict):
        task: str
        findings: Annotated[list[str], operator.add]

    dup_events = 0
    t0 = time.perf_counter()

    graph = StateGraph(St)
    bound_tool_names: list[str] = []
    for name, skill in team:  # соперник: дубли имён tools принимаются молча
        model = ScriptedChat(core=core).bind_tools([make_skill_tool(skill)])
        bound_tool_names.append(skill)
        tpl = f"Ты агент {name} (навык {skill}). Задача: {{task}}. Дай одну находку."

        def make_node(model=model, tpl=tpl):
            def node(state: St):
                out = model.invoke([("human", tpl.format(task=state["task"]))])
                return {"findings": [out.content]}

            return node

        graph.add_node(name, make_node())  # имена узлов уникальны (контракт langgraph)
    for a, b in zip([n for n, _ in team], [n for n, _ in team][1:]):
        graph.add_edge(a, b)
    graph.add_edge(START, team[0][0])
    graph.add_edge(team[-1][0], END)
    compiled = graph.compile()
    silent_dupes = count_silent_dupes(bound_tool_names)

    tasks_done = 0
    for task in tasks:
        compiled.invoke({"task": task, "findings": []})
        tasks_done += 1

    latency = time.perf_counter() - t0
    return {
        "latency": latency,
        "calls": core.calls,
        "tokens": core.tokens,
        "dup_events": dup_events,
        "silent_dupes_accepted": silent_dupes,
        "rejections": 0 if tasks_done == len(tasks) else 1,
        "agents_effective": len(team),
        "tasks_done": tasks_done,
        "error": None,
    }


# --- система: crewai --------------------------------------------------------
def run_crewai(scenario: str) -> dict[str, Any]:
    from crewai import Agent, Crew, Process, Task
    from crewai.llms.base_llm import BaseLLM
    from crewai.tools import BaseTool

    cfg = SCENARIOS[scenario]
    team = make_team(cfg["agents"], cfg["dupes"])
    tasks_in = make_tasks(cfg["tasks"])
    core = ScriptedCore()

    class ScriptedLLM(BaseLLM):
        core: Any = None

        def call(self, messages, tools=None, callbacks=None,
                 available_functions=None, **kwargs) -> str:
            if isinstance(messages, str):
                prompt = messages
            else:
                parts = []
                for m in messages:
                    c = m.get("content") if isinstance(m, dict) else getattr(m, "content", str(m))
                    parts.append(str(c))
                prompt = "\n".join(parts)
            return core.respond(prompt)

    class SkillTool(BaseTool):
        name: str = "skill"
        description: str = "инструмент навыка"

        def _run(self, query: str = "") -> str:
            return "ok"

    dup_events = 0
    t0 = time.perf_counter()

    llm = ScriptedLLM(model="scripted/fake", core=core)
    crew_agents = []
    tool_names: list[str] = []
    for name, skill in team:  # соперник: дубли имён tools принимаются молча
        a = Agent(
            role=f"{name}-{skill}",
            goal=f"выполнить задачу навыком {skill}",
            backstory=f"агент {name}, опытный специалист по {skill}",
            llm=llm,
            tools=[SkillTool(name=skill, description=f"инструмент навыка {skill}")],
            allow_delegation=False,
            verbose=False,
        )
        crew_agents.append(a)
        tool_names.append(skill)
    silent_dupes = count_silent_dupes(tool_names)

    crew_tasks = []
    for j, task in enumerate(tasks_in):
        for i, (name, skill) in enumerate(team):
            crew_tasks.append(
                Task(
                    description=f"Задача {j:02d}: {task} (агент {name}, навык {skill}).",
                    expected_output="одна краткая находка",
                    agent=crew_agents[i],
                )
            )
    crew = Crew(agents=crew_agents, tasks=crew_tasks, process=Process.sequential, verbose=False)
    crew.kickoff()

    latency = time.perf_counter() - t0
    tasks_done = len(tasks_in) if core.calls >= len(tasks_in) * len(team) else 0
    return {
        "latency": latency,
        "calls": core.calls,
        "tokens": core.tokens,
        "dup_events": dup_events,
        "silent_dupes_accepted": silent_dupes,
        "rejections": 0 if tasks_done == len(tasks_in) else 1,
        "agents_effective": len(team),
        "tasks_done": len(tasks_in),
        "error": None,
    }


RUNNERS = {"ours": run_ours, "langgraph": run_langgraph, "crewai": run_crewai}
SYSTEMS = ("ours", "langgraph", "crewai")


# --- каркас повторов и записи evidence --------------------------------------
def run_cell(system: str, scenario: str, repeats: int) -> list[dict[str, Any]]:
    runner = RUNNERS[system]
    rows: list[dict[str, Any]] = []
    path = EVIDENCE_DIR / f"{system}_{scenario}.jsonl"
    for repeat in range(1, repeats + 1):
        row: dict[str, Any] = {
            "system": system,
            "scenario": scenario,
            "repeat": repeat,
        }
        try:
            res = runner(scenario)
            row.update(res)
        except Exception as exc:  # отказ прогона — честно фиксируем
            row.update({
                "latency": None,
                "calls": None,
                "tokens": None,
                "dup_events": 0,
                "silent_dupes_accepted": 0,
                "rejections": 1,
                "agents_effective": None,
                "tasks_done": 0,
                "error": f"{type(exc).__name__}: {exc}",
            })
            traceback.print_exc()
        row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        rows.append(row)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"[{system}/{scenario}] повтор {repeat}: "
              f"latency={row['latency']}, calls={row['calls']}, tokens={row['tokens']}, "
              f"dup={row['dup_events']}, reject={row['rejections']}, err={row['error']}")
    return rows


def reset_cell_files(systems: list[str], scenarios: list[str]) -> None:
    """Каждая ячейка перезаписывает свой файл с нуля (чистая воспроизводимость)."""
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    for s in systems:
        for sc in scenarios:
            (EVIDENCE_DIR / f"{s}_{sc}.jsonl").write_text("", encoding="utf-8")


# --- сводная таблица --------------------------------------------------------
def load_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(EVIDENCE_DIR.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def fmt(v: float, digits: int = 3) -> str:
    return f"{v:.{digits}f}"


def build_table(rows: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    header = (
        "| Система | Сценарий | Latency, с (среднее±σ) | Вызовы модели | Токены "
        "(len//4) | Дублирование | Отказы |"
    )
    lines.append(header)
    lines.append("|---|---|---|---|---|---|---|")
    for system in SYSTEMS:
        for scenario in SCENARIOS:
            cell = [r for r in rows
                    if r.get("system") == system and r.get("scenario") == scenario]
            if not cell:
                lines.append(f"| {system} | {scenario} | не выполнено — нет данных | — | — | — | — |")
                continue
            lat = [r["latency"] for r in cell if r.get("latency") is not None]
            calls = [r["calls"] for r in cell if r.get("calls") is not None]
            toks = [r["tokens"] for r in cell if r.get("tokens") is not None]
            dup_events = sum(r.get("dup_events", 0) for r in cell)
            rejects = sum(r.get("rejections", 0) for r in cell)
            n = len(cell)
            dup_frac = dup_events / n if n else 0.0
            if not lat:
                lines.append(
                    f"| {system} | {scenario} | не выполнено — {cell[0].get('error')} "
                    f"| — | — | {dup_frac:.2f} ({dup_events}/{n}) | {rejects}/{n} |"
                )
                continue
            mean_l = statistics.mean(lat)
            sd_l = statistics.stdev(lat) if len(lat) > 1 else 0.0
            lines.append(
                f"| {system} | {scenario} | {fmt(mean_l)}±{fmt(sd_l)} "
                f"| {statistics.mean(calls):.0f}±{statistics.stdev(calls) if len(calls) > 1 else 0:.0f} "
                f"| {statistics.mean(toks):.0f}±{statistics.stdev(toks) if len(toks) > 1 else 0:.0f} "
                f"| {dup_frac:.2f} ({dup_events}/{n}) | {rejects}/{n} |"
            )
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Бенчмарк оркестрации #54")
    ap.add_argument("--system", choices=SYSTEMS, help="одна система для одной ячейки")
    ap.add_argument("--scenario", choices=tuple(SCENARIOS), help="один сценарий")
    ap.add_argument("--repeats", type=int, default=REPEATS_DEFAULT)
    ap.add_argument("--table", action="store_true", help="сводная таблица из evidence/")
    args = ap.parse_args()

    if args.table:
        print(build_table(load_rows()))
        return 0

    if (args.system is None) != (args.scenario is None):
        ap.error("--system и --scenario указываются вместе (одна ячейка) либо оба опущены")

    if args.system:
        systems, scenarios = [args.system], [args.scenario]
    else:
        systems, scenarios = list(SYSTEMS), list(SCENARIOS)

    reset_cell_files(systems, scenarios)
    started = time.perf_counter()
    for system in systems:
        for scenario in scenarios:
            run_cell(system, scenario, args.repeats)
    print(f"готово за {time.perf_counter() - started:.1f} с; evidence -> {EVIDENCE_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
