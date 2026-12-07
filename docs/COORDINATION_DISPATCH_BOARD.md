# Координационный диспетчерский контур экосистемы rtynbirf

**Статус:** начальная диспетчерская ведомость создана; выполнение по репозиториям подтверждается только ответами исполнителей, PR, SHA и CI.  
**Дата среза:** 2026-12-07  
**Координаторский issue:** https://github.com/rtynbirf/polymath-multiagent/issues/73  
**Закон завершённого результата:** https://github.com/rtynbirf/.github/blob/main/REPOSITORY_LAW.md

## Назначение

Это не новый старт проектов. Ведомость связывает уже созданные repo-specific issues и существующие PR, фиксирует межрепозиторные зависимости и задаёт единый формат приёма результатов. Ни наличие issue, ни назначение задачи не означает, что агент запущен или задача выполнена.

## Состояния

| Статус | Условие |
|---|---|
| NOT_TRIAGED | Текущее состояние репозитория ещё не прочитано |
| TRIAGED | Проверены README/AGENTS/roadmap, последние commits, issues/PR, CI; зафиксирован baseline SHA |
| IN_PROGRESS | Есть исполнительский отчёт и конкретная ветка/PR/коммит |
| REVIEW | Есть PR; требуется независимая проверка |
| BLOCKED | Указан точный блокер, доказательство и безопасный следующий шаг |
| DONE | Инкремент смёржен/выпущен по принятому процессу; актуальные CI и runtime/deployed SHA проверены |

Не переводить задачу в DONE по словам «готово», по созданию issue/PR или одному зелёному unit-тесту.

## Протокол диспетчеризации

1. **Приём:** агент открывает repo-specific issue, читает текущие инструкции и историю. Сначала фиксирует baseline SHA и существующие PR/ветки.
2. **Триаж:** формирует DONE / IN PROGRESS / BLOCKED / NOT STARTED; выявляет уже реализованные компоненты и не дублирует их.
3. **Назначение:** один ответственный владелец на каждый изменяемый межрепозиторный контракт. Несколько исполнителей допустимы на независимых направлениях.
4. **Исполнение:** продолжать существующую ветку/PR, если она уже содержит работу. Иначе — отдельная feature-ветка. Каждый инкремент мал и проверяем.
5. **Сдача:** комментарий в issue по шаблону ниже; PR связан с issue; CI запускается на head SHA.
6. **Приёмка:** независимый reviewer проверяет diff, tests, security, backwards compatibility и интеграционный сценарий. Координатор проверяет зависимости и конфликтующие изменения.
7. **Интеграция:** сливать только через защищённые правила репозитория; после merge проверить main SHA, release/deployed SHA и runtime.
8. **Обратная связь:** закрытая зависимость обновляет зависимые issues; регрессия возвращает задачу в IN_PROGRESS.

## Шаблон отчёта исполнителя (обязателен в каждом repo issue)

```text
BASELINE
- repository:
- baseline_sha:
- existing_prs/branches:
- existing_implementation_reused:

TRIAGE
- DONE:
- IN_PROGRESS:
- BLOCKED:
- NOT_STARTED:
- duplicate_work_avoided:

DELIVERY
- issue:
- branch/pr:
- commit_sha:
- changed_paths:
- tests_and_ci_run_ids:
- security/accessibility/performance checks:
- runtime_or_deployed_url_and_sha:

INTEGRATION
- contracts_changed (versioned):
- upstream_dependencies:
- downstream_dependents:
- migration/compatibility:
- blockers_and_evidence:
- next_increment:
```

## Межрепозиторные зависимости — стартовая карта

Это направления проверки зависимостей, не заявление о том, что все соединения уже работают.

| Контур | Репозитории / артефакты | Связь и критерий |
|---|---|---|
| Семантическое ядро | polymath-multiagent, disciplina-myshleniya, ruvson, ruvson-lyrics, edinyy-svod | USE соединяет существующий Thinking Engine, проверенные RUVSON-материалы и человеческий governance; не создаёт дублирующую онтологию |
| Исполнительная оркестрация | polymath-multiagent, polymat-hive, cell-swarm, task-graph-propagator, polymath-os, polymath-core | единый run/task identity, роли, lease/heartbeat, retry/quarantine, синтез и provenance; подтвердить фактические интерфейсы до интеграции |
| Доказательства и управление | repo-doctrine, github-doctrine, github-runbook, invariant-manifest, release-vault, assembly-protocol, nemoy-svidetel | правила, audit trail, CI/release evidence и handoff; не дублировать законы |
| Знания и поиск | polymath-atlas, polymath-atlas-v107, polymath-tools-atlas, polymath-stckg-core, global-practice-atlas, kb, index, commons, meta-layer-kit | provenance, схема, версии, индексы, поиск и ссылки; проверить совместимость схем |
| Язык и семантический корпус | language-through-the-ages, yazyk-skvoz-epohi, linguistic-code, lex-naturae, lex-domus, ruvson | исходники, классификации и связи; сохранять происхождение и единицу аннотации |
| Платформа и runtime | cell65-host, cell-rs, lfs-core, fond-host, neutral-browser, runtime-protocol, os-forge, phoenix-engine, web-evolution-1991-2026 | хостинг, исполнение, безопасность, доставка, runtime и наблюдаемость |
| СИНГУЛЯР | singulyar, singulyar-llm, singulyar-a0-audit, rtynbirf.github.io | UX, 19 ЧЕЛОВЕК → 21 ОБЩЕНИЕ → 22 СВЯЗЬ, API, аудит и production deployment |

## Приоритетная интеграционная последовательность (выполнять параллельно)

- **Track A — координация:** реестр исполнителей/состояний, report contract, дедупликация задач, issue ↔ PR ↔ SHA связность.
- **Track B — СИНГУЛЯР:** продолжить текущий редизайн и существующие PR; доказать сквозной сценарий 19→21→22.
- **Track C — semantic core:** продолжить USE-050 (D↔U), USE-051 (R↔U/D), USE-052 (общий run lifecycle), сверяя текущую архитектуру и фактическую реализацию.
- **Track D — multiagent runtime:** интегрировать уже существующие orchestrator/PID1/automaton механизмы с task graph и живыми исполнителями; не подменять реальные remote agents демонстрационными агентами.
- **Track E — governance/release:** закон завершённого результата, protected PR flow, проверяемая публикация.
- **Track F — independent QA:** независимые контрпримеры, security, compatibility, accessibility, performance, runtime и регрессии.

## Уже существующая работа в этом репозитории — не дублировать

- Issue #35: независимый аудит сохранения семантики.
- Issues #44–48: TMX, TBX, ICU, translation adapters, COMET/MetricX — параллельные дополнительные компоненты.
- Issue #49: главный мандат Semantic Core.
- Issues #70/#71: два открытых PR по PRODUCT-COMPLETION-LAW — проверить пересечение diff и объединить/закрыть дубликат корректным способом; не создавать третий.
- Issue #72: repo-specific продолжение текущей работы.
- Issue #73: центральная координация 89 репозиториев.

## Первые действия координатора

1. Разобрать дубли PR #70 и #71 по точным diff и CI; оставить один непротиворечивый путь.
2. Получить первые baseline SHA и статусы по приоритетным репозиториям: singulyar, disciplina-myshleniya, polymat-hive, cell-swarm, task-graph-propagator, repo-doctrine, polymath-atlas, rtynbirf.github.io.
3. Сверить контракты между этими проектами и добавить конкретные ссылки/версии в таблицу зависимостей.
4. Не объявлять исполнителей активными, пока не зафиксированы assignee/branch/heartbeat или фактический commit.
5. Публиковать регулярный статус только на основании обновлённых issue/PR/CI/runtime evidence.

## Граница автоматизации

GitHub Issues сами по себе не запускают coding agents. Для автоматического запуска нужны реальные доступные исполнители (GitHub Actions/self-hosted runner/agent service), credentials с минимальными правами и безопасная модель подтверждения действий. Пока такой исполнитель не подключён и не проверен, эта ведомость обеспечивает ручную/внешнюю диспетчеризацию и приёмку, но не изображает автономное выполнение.


## Координаторский аудит 2026-12-07 (проверено по GitHub)

### Состояние этого репозитория
- README и AGENTS.md прочитаны; целевой документ — `projects/USE/SEMANTIC_CORE_ARCHITECTURE.md`, миссия — `projects/USE/SEMANTIC_CORE_MISSION.md`, обязательный закон исследования — `projects/USE/LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md`.
- Уже существующие исполняемые части: `polymath/cli.py`, `PolymathOrchestrator`, PID1, Automaton, supervisor, MCP и dashboard. Не создавать параллельный оркестратор, пока не проведён аудит их текущих интерфейсов.
- CI workflow `.github/workflows/ci.yml` запускает ruff и pytest на Python 3.10–3.13.
- Ветка документации: `coordination/live-dispatch-board-2026-12-07`; PR #74: https://github.com/rtynbirf/polymath-multiagent/pull/74; head на момент проверки: `a92ef1aec716fe344f14828d3b38edf09e8ba39f`.
- У PR #74 `mergeable=true`; по pull_request event для указанного head в момент запроса workflow runs не возвращены. Отдельно обнаружен push run #47781498848 для USE integration tests со статусом FAILURE; jobs endpoint вернул пустой список, поэтому причина не установлена. Не выдавать его за успешную проверку и не приписывать автоматически PR #74.

### Блокер: конкурирующие append-only ветви #70 и #71

Оба PR изменяют `AGENTS.md`, `dm/ledger.jsonl`, `dm/state.json` от одного base SHA `1e3d9607788c6ccf52f94afc43f0327795e1af9b`. В обоих ledger patches добавляется событие `n=293` с одинаковым `prev=cec79183baa05096067eeab89aede2c4d4d7e0fe3ca49ed9d04b8b3e0f185244`, но с разными payload/hash/timestamp. Это не обычный текстовый конфликт: две независимые ветви append-only genealogy расходятся от одного предшественника. PR #70 содержит короткий вариант закона; PR #71 — развёрнутый. Нельзя сливать оба как есть и нельзя вручную перезаписывать ledger/state. Сначала сохранить один канонический текст AGENTS.md, затем штатным механизмом genealogy переиграть/пересоздать события последовательно, проверить цепочку и state verifier. До этого оба PR — BLOCKED для merge.

PR #74 также получил автоматически добавленную запись в `dm/ledger.jsonl`/ `dm/state.json` после обновления ветки. Перед merge проверить genealogy и синхронизировать её с main штатным механизмом, не удаляя append-only свидетельства.

### Статус исполнения экосистемы

89 repo-specific issues и центральный issue #73 существуют. Это зарегистрированные поручения, не подтверждение запущенных агентов. Для каждого репозитория пока не зафиксированы assignee/heartbeat/branch/commit в едином реестре. До появления таких доказательств состояние исполнителей — `NOT_CONFIRMED`, а не `IN_PROGRESS`.
