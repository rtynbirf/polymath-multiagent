<!--ФОРЖ:МУЗА:НАЧАЛО-->
<div align="center">
  <img src="https://cdn.jsdelivr.net/gh/rtynbirf/polymath-multiagent@main/repo-muse.svg" width="100%" alt="Муза polymath-multiagent: мастерская ЛИСИЦКИЙ · КЛИН, кузня ПОЛИМАТ, раунд 12 · REVE=РЕВО" />
  <br/>
  <img src="https://cdn.jsdelivr.net/gh/rtynbirf/polymath-multiagent@main/forge-divider.svg" width="62%" alt="делитель мастерской ЛИСИЦКИЙ · КЛИН" />
</div>
<!--ФОРЖ:МУЗА:КОНЕЦ-->

<!--ФОРЖ:ПАСПОРТ:НАЧАЛО-->
<div align="center">
  <img src="revo-page.svg" width="100%" alt="РЕВО-паспорт страницы polymath-multiagent №44 в каноне ORNAMENTAL MYTHO-REALISM: орнаментальная решётка, медальон-миф, строение файлов, лексикон — по фактическому контенту" />
</div>

| ФАЙЛОВ | ПАПОК | КОММИТОВ | ОБНОВЛЕНО | РЕЛИЗОВ |
|---:|---:|---:|---|---:|
| 76 | 12 | 90 | 2026-11-30 | 1 |
<!--ФОРЖ:ПАСПОРТ:КОНЕЦ-->

# polymath-multiagent

<div align="center">

<a href="https://github.com/rtynbirf/polymath-multiagent"><img src="banner.png" width="100%" alt="polymath-multiagent — штандарт мастерской в каноне ORNAMENTAL MYTHO-REALISM"></a>

</div>





# polymath-multiagent

<div align="center">

<a href="https://github.com/rtynbirf/polymath-multiagent"><img src="banner.png" width="100%" alt="polymath-multiagent — штандарт мастерской в каноне ORNAMENTAL MYTHO-REALISM"></a>

</div>





# 🧠 POLYMATH = MULTIAGENT

<p align="center"><img src="https://cdn.jsdelivr.net/gh/rtynbirf/polymath-multiagent@main/.github/social-preview.png" alt="polymath-multiagent" width="100%"></p>







[![CI](https://github.com/rtynbirf/polymath-multiagent/actions/workflows/ci.yml/badge.svg)](https://github.com/rtynbirf/polymath-multiagent/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)](https://www.python.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-261230)](https://github.com/astral-sh/ruff)
![MCP](https://img.shields.io/badge/MCP-server--ready-2d00f7)
![Dashboard](https://img.shields.io/badge/dashboard-SSE--live-D9A441)
![Мотто](https://img.shields.io/badge/одно_другое_не_исключает-⚡-red)

> **Одно другое не исключает.**
> *Skills complement — never exclude.*

## 🎯 Главная цель USE — единое устройство семантического ядра

**СЕМАНТИЧЕСКОЕ ЯДРО = СМЫСЛ = ДИСЦИПЛИНА МЫШЛЕНИЯ = КУЛЬТУРА = ЧЕЛОВЕК.**

Иерархия проекта:
1. **Смысловое ядро** — человеческий смысл, культура и дисциплина мышления.
2. **Дисциплина мышления** — существующее исполняемое основание: PID0=БЫТИЕ, PID1=СОЗНАНИЕ, БЫТИЕ→СОЗНАНИЕ; PID1=ЧЕЛОВЕК=ОПЫТ=ХОЗЯИН.
3. **USE** — исполнительный механизм интеграции, преобразования и обмена, который соединяет это основание с реальными текстовыми процессорами и приёмниками.
4. **Текст и языки** — формы выражения и свидетельства; ни один язык не является основой.
5. **TMX, TBX, XLIFF, ICU/Unicode, переводчики, COMET/MetricX и другие средства** — взаимодополняющие компоненты одного устройства.

Первичная задача — соединить уже существующую [«Дисциплину мышления»](https://github.com/rtynbirf/disciplina-myshleniya) с USE, подключить проверенный семантический материал [RUVSON](https://github.com/rtynbirf/ruvson/tree/main/glavy/ruvson-lyrics) и собрать единый сквозной механизм. Реальные покрытия и границы данных проверяются, ничего не предполагается заранее.

- [Каноническая миссия и приоритеты](projects/USE/SEMANTIC_CORE_MISSION.md)
- [Закон наличия и незамыкания на себя](projects/USE/LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md) — не искать повторно существующее и не подтверждать себя собой
- [Coverage Manifest schema](projects/USE/schemas/presence-coverage-manifest.schema.json) — проверяемые границы заявления NOT_FOUND_WITHIN_SCOPE
- [Дисциплина мышления — исходный исполняемый механизм](https://github.com/rtynbirf/disciplina-myshleniya)
- [RUVSON — тексты и существующие смысловые материалы](https://github.com/rtynbirf/ruvson/tree/main/glavy/ruvson-lyrics)
- [Канонический свод](https://github.com/rtynbirf/edinyy-svod/blob/main/КОНСТИТУЦИЯ_ХОЗЯИНА_4.3.md)
- [Главная задача P0 — Issue #49](https://github.com/rtynbirf/polymath-multiagent/issues/49)
- [Реестр задач USE](projects/USE/TASKS.md)

**polymath-multiagent** — микро-оркестратор параллельных ИИ-агентов, в котором философия
зашита прямо в код: агенты с разными навыками работают **одновременно**, дополняют
друг друга и физически не могут дублировать навыки друг друга. Пока другие фреймворки
строят иерархии и очереди — Полимат выпускает всех на поле сразу.

---

## ⚡ Почему такого нет ни у кого

1. **Контракт уникальных навыков.** Попытка собрать команду из двух агентов с одним
   и тем же навыком падает с `DuplicateSkillError` ещё до старта. Мотто проекта —
   не лозунг, а проверяемый инвариант (см. тесты).
2. **Параллельность по умолчанию.** Все агенты стартуют строго одновременно через
   `asyncio.gather`: общее время ≈ времени самого медленного агента, а не сумме
   времён. В демо: **0.70s вместо 1.90s** при 4 агентах.
3. **Синтез, а не свалка.** Находки агентов дедуплицируются с сохранением порядка
   первых вхождений — результат читается как единый документ, а не как лог чата.

## 🗺️ Архитектура

```mermaid
flowchart LR
    T(["Задача"]) --> O["PolymathOrchestrator"]
    O -->|"asyncio.gather"| A1["Скаут · research"]
    O --> A2["Зодчий · architecture"]
    O --> A3["Кузнец · coding"]
    O --> A4["Софист · critique"]
    A1 --> S["Synthesis<br/>дедупликация + порядок"]
    A2 --> S
    A3 --> S
    A4 --> S
```

## 🚀 Быстрый старт

```bash
git clone https://github.com/rtynbirf/polymath-multiagent.git
cd polymath-multiagent
python -m pip install -e ".[dev]"
polymath demo        # живая демонстрация параллельной оркестрации
```

Требуется Python **3.10+**. Ноль внешних зависимостей в рантайме — только стандартная библиотека.

## 🎬 Живое демо (`polymath demo`)

```text
Мотто: Одно другое не исключает.
------------------------------------------------------------
[Скаут] (research, 0.30s)
  + Разведка: собран контекст по «построить уникальный проект»
  + Разведка: мировые аналоги найдены и проанализированы
[Зодчий] (architecture, 0.50s)
  + Архитектура: схема из 3 модулей для «построить уникальный проект» готова
[Кузнец] (coding, 0.70s)
  + Код: каркас «построить уникальный проект» собран
  + Код: тесты написаны и зелёные
[Софист] (critique, 0.40s)
  + Критика: риски под контролем
  + Критика: «построить уникальный проект» жизнеспособен
------------------------------------------------------------
Задача: построить уникальный проект
Агентов: 4 | Уникальных навыков: 4
Время (параллельно): 0.70s вместо 1.90s (экономия 1.20s)
```

## 🔒 Контракт уникальных навыков

```python
from polymath import Agent, DuplicateSkillError, PolymathOrchestrator

try:
    PolymathOrchestrator([Agent("Альфа", "research", act=...),
                          Agent("Бета", "research", act=...)])
except DuplicateSkillError as e:
    print(e)  # Навыки должны дополнять друг друга... Повторяются: research
```

Свой агент — это три поля: имя, навык и асинхронная функция `act(task) -> list[str]`.
Никаких базовых классов, никаких конфигов на 200 строк.

## ✅ Тесты и CI

```bash
pytest -q      # 198 тестов: контракт навыков, параллельность, синтез, MCP, SSE,
               # надзор, ПИД1, теория конечных автоматов, закон дома, ОПЕ, CI-ритуал
ruff check .   # чистота кода
```

GitHub Actions гоняет матрицу Python 3.10 → 3.13 на каждый push.

## 🔌 MCP-сервер · v0.2

Полимат теперь — **инструмент для любых LLM-хостов**: Claude Desktop, IDE-агенты и любой
MCP-клиент оркестрируют экипаж, не устанавливая ничего сверх протокола.

```bash
pip install "polymath-multiagent[mcp]"
```

Конфигурация MCP-хоста:

```json
{
  "mcpServers": {
    "polymath": { "command": "polymath", "args": ["mcp"] }
  }
}
```

| Инструмент / ресурс | Что даёт |
|---|---|
| `polymath_info` | паспорт: версия, мотто, состав экипажа |
| `orchestrate(task)` | параллельный прогон 4 агентов + измеренный выигрыш времени |
| `polymath://motto` | мотто проекта одной строкой |
| `polymath://skills` | уникальные навыки экипажа |

Проверка без внешних хостов: `fastmcp.Client` подключается к серверу прямо в памяти —
этими тестами CI и живёт (`tests/test_mcp_server.py`).

## 📊 Живой дашборд оркестрации

```bash
polymath dashboard --port 8765   # открыть http://127.0.0.1:8765
```

Экипаж живёт в фоне бесконечными циклами оркестрации; события агент-за-агентом летят
в браузер по **Server-Sent Events**. Ноль зависимостей — чистый stdlib:
`http.server` + `asyncio` + одна шина событий.

- 🔴 карточка агента пульсирует, пока он работает, и зеленеет, когда закончил
- 🚨 в нечётных циклах экипаж ведёт ПИД1: упавший агент рестартует на глазах, а карантин горит **красным** — карточка, панель вердикта и журнал
- 🤖 каждый нечётный цикл закрывается вердиктом автомата: слово из N символов принято → «доверие»
- 💰 панель «СИНТЕЗ» считает экономию времени от параллельности в реальном времени
- 📜 журнал событий внизу — каждый цикл, каждый агент, каждый шаг δ

![Живой дашборд: 4 агента параллельно, синтез за 0.7s вместо 1.9s](docs/dashboard.png)

## 👀 Надзиратель · ритуал стал агентом

Философия проверяется не только тестами, но и живым агентом. Надзиратель (навык
`supervision`, уникален по контракту) после каждого прогона проверяет три гарантии
оркестратора: контракт навыков, параллельность и чистоту синтеза. Нарушение
любого инварианта поднимает `AuditViolation`.

Вердикт декларирует собственную неполноту (`polymath.LIMITS`): по второй теореме
Гёделя система не доказывает свою полноту изнутри — Надзиратель делит инструменты
с поднадзорным кодом, поэтому финальный надзор остаётся вне системы (Хозяин,
внешние тесты, независимая реализация).

```bash
polymath audit   # демо-прогон + вердикт Надзирателя
```

```python
from polymath import audit, supervisor_agent

verdicts = audit(synthesis)          # ["Контракт: 4 навыков уникальны", ...]
crew = demo_agents() + [supervisor_agent()]   # 5-й агент: навык supervision
```

## 🧬 ПИД1 · init(8) экипажа — LFS-дух, OTP-надзор

Выведено из практик гуру и доведено до своего: Erlang/OTP (`one_for_one` —
падение ребёнка не трогает остальных), systemd (`RestartSec` + экспоненциальный
backoff с потолком), Unix init (ПИД1 не умирает, зомби переполучаются), «let it
crash», Linux From Scratch (stdlib-only). Своё: **карантин** вместо смерти
надзора, **реестр попыток** (`attempts == completions + restarts` — зомби
невозможны), **вердикт с гёделевыми пределами** и эмпатия в тоне.

```bash
polymath pid1   # живая самозаживающая оркестрация: Кузнец бракует 2 удара — ПИД1 учит
```

```python
from polymath import ChildSpec, PolymathPid1

pid1 = PolymathPid1(crew_specs, on_event=print)   # события — в шину/браузер
synthesis = await pid1.run("мандат")               # ПИД1 сам не умирает
```

Для внешних/сетевых исполнителей задаётся конечный предел попытки в самом
`ChildSpec`; при превышении ПИД1 отменяет и дожидается завершения корутины,
затем применяет существующие restart/backoff/quarantine правила:

```python
ChildSpec(agent=remote_agent, timeout_seconds=30.0, max_restarts=2)
```

`timeout_seconds=None` сохраняет прежнее неограниченное ожидание. Отмена
кооперативная: действие агента должно корректно завершаться при
`asyncio.CancelledError` и освобождать свои ресурсы в `finally`.

Эмерджентность: экипаж, который не может умереть и не может дублировать навыки.

## 🤖 Автомат · теория конечных автоматов — агент, который всё делает сам

Надзор стал автоматом — в математическом смысле: конечный детерминированный
автомат (Q, Σ, δ, q0, F), где жизнь экипажа ПИД1 — слово над алфавитом событий.
Слово, не принятое автоматом, — нарушение теории, а не «странность в логах».

```mermaid
stateDiagram-v2
    [*] --> ожидание
    ожидание --> работа: pid1_started
    работа --> работа: раунд / ребёнок-вверх
    работа --> лечение: ребёнок-вниз
    лечение --> карантин: бюджет падений исчерпан
    карантин --> работа: новый раунд (экипаж живёт без бракодела)
    работа --> доверие: pid1_verdict ✓ (допуск)
    работа --> опыт: pid1_degraded ✓ (допуск)
```

Автомат рождается проверенным и **обучен всему через экзамены**:

- `verify` — детерминизм, полнота δ, достижимость, допуск, единственность вердикта;
- `minimize` — минимизация Мура: 7 → 5 состояний, поведение доказано неизменным;
- `equivalent` — теорема о ядре: **ПИД1 ≡ OTP one_for_one** на общих символах
  (обход произведения автоматов), а три отступления от гуру — карантин,
  вердикт, деградация — доказаны антитеоремой на полном алфавите
  (построчно см. [docs/OTP.md](docs/OTP.md));
- `drive` — автономный цикл: экипаж, ПИД1, автомат, Надзиратель — **ноль
  Хозяина в контуре**; отклонённое слово не убивает машину — она просит
  новый мандат (эмпатия).

```bash
polymath automat   # живой прогон: δ-шаги, слово, реестр попыток, вердикт
```

```python
from polymath import AutomatonPid1, automaton_agent
from polymath.crews import pid1_demo_specs

pid1 = AutomatonPid1(pid1_demo_specs(), on_event=print)  # каждое событие — символ Σ
report = await pid1.drive("мандат")   # слово принято → «доверие», аудит Надзирателя
crew = demo_agents() + [supervisor_agent(), automaton_agent()]  # навык automata уникален
```

Эмерджентность: агент, который сам ведёт экипаж, сам доказывает корректность
своего поведения и сам называет, где сознательно отошёл от гуру.

## 🏠 Закон дома · поработал → сделал → убрал за собой

Обязательный алгоритм действий — не заповедь на стене, а конечный автомат
(`polymath/ritual.py`): ΠΣ = {работа_начата, работа_сделана, за_собой_убрано},
δ доопределена до тупика «грязь», принимается только чистый дом.

```mermaid
stateDiagram-v2
    [*] --> покой
    покой --> работа: работа_начата
    работа --> сделано: работа_сделана
    сделано --> дом_чист: за_собой_убрано ✓ (допуск)
    работа --> дом_чист: за_собой_убрано (закрыл незавершённое)
    дом_чист --> работа: новый день
    сделано --> грязь: работа_начата / работа_сделана (без уборки — тупик навсегда)
```

Три структурных закона, проверяемых перебором всех слов (`house_exam`):

- **НИКАКИХ нотификаций**: в алфавите нет символа «уведомить хозяина» — дом
  закрывает и решает всё сам; это структура Σ, а не обещание;
- **принимаются только слова, кончающиеся уборкой**: «сделал и не убрал»
  отвергается навсегда (6 из 120 слов до 4 символов — чистые);
- **ритуал обязателен при любом исходе**: Автомат ПИД1 закрывает дом через
  `finally` — и при вердикте, и при карантине.

Обучение без правки на глазок: `AutomatonPid1.learn(table)` принимает новую
таблицу только через экзамены теории (`verify`) и эквивалентность поведения
(Хопкрофт–Уллман) — «обучение меняет реализацию, не поведение».

```bash
polymath dom   # Домовой осматривает дом: перебор, законы, чистота
```

```python
from polymath import HouseRitual, house_law_agent
from polymath.ritual import WORK_BEGUN, WORK_DONE

ritual = HouseRitual()
ritual.step(WORK_BEGUN)  # поработал
ritual.step(WORK_DONE)   # сделал
ritual.close()           # убрал за собой → «дом чист» (идемпотентно)
crew = demo_agents() + [house_law_agent()]  # навык ritual уникален
```

Эмерджентность: закон, который нельзя нарушить, потому что он — таблица
переходов, а не инструкция.

## 🌌 ОПЕ · среда открытого порождения возможностей (OPE-0)

Исследование Хозяина «Человек ≡ ⟨S,E,Uq,Uv⟩» стало машиной: модель — DFA,
явление — слово, невыразимость — символ вне Σ, пространство возможностей Ω —
измеримо перебором (`polymath/ope.py`, карта «исследование → код» — в
[docs/OPE.md](docs/OPE.md)).

```mermaid
stateDiagram-v2
    [*] --> неизвестно: гипотеза_сформулирована
    неизвестно --> опровергнуто: предела нет (честный ноль)
    неизвестно --> проверяемо: предел найден
    проверяемо --> частично_проверено: новизна доказана
    частично_проверено --> воспроизведено: протокол совпал дважды ✓
    проверяемо --> опровергнуто: закон Φ2 против потери старых слов
    воспроизведено --> неизвестно: новая гипотеза (новый цикл)
```

Живой эксперимент OPE-0 (детерминированный, без LLM):

- **вариация**: слово внутри Ω(M0) → гипотеза новизны честно `FALSIFIED`;
- **невыразимость**: «ребёнок вырос» = `pid1_child_promoted` вне Σ → мутация:
  +символ, +состояние «рост»;
- **экзамены**: verify + **теорема о монотонности** L(M0) ⊆ L(M1) (обход
  произведения) + **строгая новизна** L(M0) ≠ L(M1) → `REPRODUCED`;
- **эмерджентность измерена**: Ω(4) 33 → 50 слов (+17, все с «ростом»);
- **зубы Φ2**: немонотонная мутация → `FALSIFIED` — новый закон метамодели
  работает; самовольный вердикт генератора → `BLOCKED` (полномочия разделены);
- **откат**: `rollback()` возвращает M0, история не уничтожается;
  `record.identity is None` — Хозяин не моделируется (запрет №1).

```bash
polymath ope   # Генезис: предел → мутация → теоремы → Φ2 → дом чист
```

```python
from polymath import OPE, ope_agent

ope = OPE()
record = ope.discover(("pid1_started", "pid1_child_promoted", "pid1_verdict"))
print(record.verdict, ope.model.version, ope.theory_version)
# REPRODUCED M0-ПИД1+pid1_child_promoted Φ2

crew = demo_agents() + [
    supervisor_agent(),
    automaton_agent(),
    house_law_agent(),
    ope_agent(),   # 8 навыков — ноль дублей, совместимость без унификации
]
```

Эмерджентность: среда, которая сама находит свой предел, сама предлагает
мутацию метамодели и сама называет, где наука кончается и начинается гипотеза
(`LIMITS_OPE`).

## 📜 Канон агентов · журнал косЯков

Ошибки в этом доме не замалчиваются — они становятся структурой. Каждая
ошибка агента вписывается в [MISTAKES.md](MISTAKES.md): симптом, причина,
исправление и урок-правило, чтобы впредь не было. Каждый агент, прежде чем
трогать код, первым делом читает журнал целиком; после работы — дописывает
свои косЯки по формату. Канон для всех агентов закреплён в
[AGENTS.md](AGENTS.md), а держится он не на честном слове: тест
`tests/test_canon.py` проверяет формат записей, непрерывность нумерации
и порядок чтения — выбросить запись или промолчать нельзя навсегда.

## 🗺️ Дорожная карта

| Фаза | Что будет |
|------|-----------|
| v0.2 | ✅ **MCP-сервер** — Полимат как инструменты для любых LLM-хостов |
| v0.3 | ✅ **Живой дашборд** — SSE-оркестрация в браузере, stdlib-only |
| v0.4 | ✅ **Надзор стал жизнью** — ПИД1 (init × OTP × systemd), Автомат на теории конечных автоматов (минимизация Мура, теорема о ядре с OTP, автономный `drive` без Хозяина) и Закон дома: поработал → сделал → убрал за собой |
| v0.5 | ✅ **ОПЕ (OPE-0)** — среда открытого порождения возможностей: вариация/инновация/трансформация, теорема о монотонности L(M0) ⊆ L(M1), рост Ω, лестница вердиктов, зубы Φ2 |
| v0.6 | Распределённый режим: агенты в разных процессах/на разных машинах |
| v0.7 | Опциональные LLM-провайдеры внутри агентов |

## 🇬🇧 English in one paragraph

**polymath-multiagent** is a zero-dependency micro-orchestrator for parallel AI agents.
Its philosophy is enforced in code: agents with unique skills run **simultaneously**
(`asyncio.gather`), duplicate skills are rejected at construction time with
`DuplicateSkillError`, and findings are merged into a deduplicated, order-preserving
`Synthesis`. v0.4 adds a PID1 layer (`init(8)` × OTP `one_for_one` × systemd backoff)
formalized as a **finite-state automaton**: the crew's life is a word over the event
alphabet, runs must be accepted by the DFA (Moore minimization, Hopcroft–Ullman
product equivalence proves the OTP-core theorem), and `polymath automat` drives the
whole crew autonomously — no human in the loop. The **House Law** (`polymath dom`)
makes cleanup a DFA too: the alphabet has no notify-the-master symbol, and every
run — success or quarantine — ends cleaned up via `finally`. v0.5 adds the
**Open Possibility Environment** (OPE-0): the model is a DFA, a phenomenon is a
word, inexpressibility is a symbol outside Σ; mutations are admitted only through
theory exams — structure verify, the monotonicity theorem L(M0) ⊆ L(M1) via product
traversal, strict novelty L(M0) ≠ L(M1), double protocol reproduction — with a
verdict-ladder DFA (self-approved verdicts are BLOCKED). Ω growth is measured,
not declared: 33 → 50 words. Install with `pip install -e ".[dev]"`, run
`polymath demo`, and watch four agents finish in the time of the slowest one.

## 🧠 UNIVERSAL = МОЗГ ВНУТРИ РОЯ (0.6.0, слияние ADR-0007)

С версии 0.6.0 здесь живёт **ЦУА** — Universal Agent, поглощённый из
репозитория `universal-agent` (ADR/0007): один целостный мозг на одной LLM
(OpenAI-совместимый рантайм), четыре контура памяти на SQLite+FTS5,
руки-инструменты (файлы workspace, исполнение Python в песочнице RLIMIT
с опциональным docker `--network none --read-only --cap-drop ALL`,
веб-поиск без ключей), внутренний цикл воли АНАЛИЗ → ПЛАН → ДЕЙСТВИЕ →
РЕФЛЕКСИЯ и автономный демон очереди задач. Только стандартная библиотека.

Мост `polymath.universal_bridge` превращает мозг в обычного агента роя
с уникальным навыком `universal-solve`: ЦУА решает задачу целиком
(до финиша или честного PARTIAL), оркестратор гоняет его параллельно со
скаутами и синтезирует находки. Дубликат навыка исключён контрактом —
второй ЦУА в рое собрать нельзя, как и положено: дублей не плодим.

Запуск мозга напрямую:

```bash
python -m universal.brain task --task "Изучи каталог ./workspace и составь README.md"
python -m universal.brain daemon          # демон воли: echo "задача" >> task_queue.txt
python universal/healthcheck.py           # сверка A2A-карточки с живым поведением
```

## 📄 Лицензия

[MIT](LICENSE) — **rtynbirf · Полимат-Универсум** · 2026

<!--ФОРЖ:ПОДВАЛ-->
---

<div align="center">
  <sub>◆ картина и штандарт — ручная ковка <a href="https://github.com/rtynbirf">КУЗНИ ПОЛИМАТ</a> · ЧЕЛОВЕК=АККАУНТ=PID1 ◆</sub>
</div>


---

## 🧩 USE — Universal Semantic Exchange (shared project)

The multi-agent crew also contributes to **USE**: an open, persistent integration project for receiving arbitrary source information, preserving and reconstructing its content, and delivering it to arbitrary receivers. This is not a language-pair translator. Any agent/session can resume from the durable project handoff:

- [Agent contribution contract](projects/USE/AGENTS.md) — mandatory instructions for every agent; continue from the checkpoint, do not restart.
- [Current project status](projects/USE/STATUS.md) — verified/partial/unverified state and exact next steps.
- [Shared task register](projects/USE/TASKS.md) — complementary parallel work packages and acceptance criteria.
- [Unified semantic-core architecture](projects/USE/SEMANTIC_CORE_ARCHITECTURE.md) — actual nodes, interfaces, data ownership, execution flow, contracts, gaps, and P0 assembly plan.

**Rule:** polymath = multiagent. The current assistant contributes as a polymath too; any other capable agent may join, claim an unblocked task, inspect the evidence, implement, test, and update the handoff. The project state lives in versioned files and reproducible tests, not in one chat or one agent's memory.
