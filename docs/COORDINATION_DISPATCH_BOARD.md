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
