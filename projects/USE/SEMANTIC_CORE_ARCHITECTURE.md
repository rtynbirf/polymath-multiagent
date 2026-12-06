# ЕДИНАЯ АРХИТЕКТУРА СЕМАНТИЧЕСКОГО ЯДРА
**Статус:** целевая архитектура сборки · **P0** · версия 0.1 · 2026-12-05

> **СЕМАНТИЧЕСКОЕ ЯДРО = СМЫСЛ = ДИСЦИПЛИНА МЫШЛЕНИЯ = КУЛЬТУРА = ЧЕЛОВЕК.**
>
> Существующая «Дисциплина мышления» — человеческое и операционное основание. USE — исполнительный механизм, который сводит существующие компоненты в одно работающее устройство. Текст и языки — носители выражения, а не само ядро.

Этот документ фиксирует не перечень задач, а **единый системный объект: узлы, связи, контракты данных, поток исполнения, владельцев состояния, границы и порядок сборки**. Это архитектура композиции существующих механизмов, а не проект ещё одного монолита.

---

## 1. Архитектурное решение

Собирается **одно логическое устройство Semantic Core Device**. Его тонкий исполнительный координатор USE принимает письменное содержание, сохраняет исходник в CAS и журнале USE, запускает подключённые текстовые процессоры, передаёт свидетельства и смысловые позиции в уже существующую «Дисциплину мышления», использует проверенные смысловые материалы RUVSON как корпусные опоры, подключает независимые оценщики, сохраняет альтернативы и противоречия, предлагает результат человеку и доставляет выбранное выражение приёмнику.

Каждый специализированный механизм остаётся владельцем своей функции и собственного проверяемого состояния. Координатор **не становится новой онтологией, новой базой истины или центральным монолитом**: он связывает существующие узлы стабильными идентификаторами, контрактами и надёжным обменом.

## 2. Что соединяем: фактические узлы

| Узел | Реальная существующая реализация | Что уже делает | Ответственность в общем устройстве |
|---|---|---|---|
| **D — Дисциплина мышления** | rtynbirf/disciplina-myshleniya/thinking_engine/ | ThinkingModel, EventStore, DeviceLayer, DeviceAutomaton; утверждения, источники, свидетельства, ветви, противоречия, гипотезы, версии тестов, наблюдения, скалярные измерения, контекст, аудит изоляции, PID0/PID1 | Человеческое и операционное основание смысловой работы; удержание контекста, происхождения, различий, проверок и человеческого выбора |
| **U — USE Runtime** | projects/USE/prototype/use/ | USE, Claim, Evidence, hash-chained Ledger, ContentAddressedStore, источники, преобразования, результаты, конфликты, расхождения интерпретаций, приёмники | Исполнительный контур: приём, сохранение исходников/производных, запуск процессоров, обмен, адресация свидетельств и доставка |
| **P — Processor Pipeline** | use/processors.py, use/singulyar.py, use/ingress.py | Контракт Processor → ProcessingResult → ProcessingReceipt, TransformationPipeline, браузерный ingress, проверка результата Singulyar | Текстовые преобразования как сменные процессоры с обязательными версией, хешами, alignment, warnings и quality metadata |
| **R — RUVSON Corpus** | ruvson/glavy/ruvson-lyrics/ | Исходные LRC-тексты, RUVSON_vse_smysly.json, генетические модели, пять файлов песенных сверок, OPE-1 relation packages, корпусный probe | Уже существующий курированный семантический корпус и тестовые свидетельства; read-only источник ссылок и эталонных материалов |
| **N — Nemoy Svidetel** | integrations/nemoy_svidetel.py и peer checkout | Снимки состояния USE, цепочка свидетеля, независимая проверка целостности | Внешняя генеалогия/свидетельство происхождения выполнения; не источник истины и не арбитр человеческого смысла |
| **A — Независимые оценщики** | Подключаемые адаптеры; COMET/MetricX и другие | Оценки преобразований по собственным методам и версиям | Независимые свидетельства о качестве конкретного преобразования; не абсолютный вердикт |
| **T — Текстовые ресурсы** | TMX, TBX, XLIFF, ICU/Unicode/CLDR и существующие реализации | Память переводов, терминология, обмен сегментами и inline-кодами, письменности и свойства текста | Взаимодополняющие ресурсы/процессоры; не подменяют D и не становятся новым ядром |
| **H — Человек / хозяин** | Не программный модуль | Задаёт цель и контекст, выбирает ветвь, оценивает значимость, принимает или отвергает варианты | Владелец опыта и окончательного выбора; система не принимает решение вместо него |

### 2.1. Подтверждённые интерфейсы существующих узлов

**D — Discipline of Thinking.** Реальный локальный HTTP API в thinking_engine/server.py:

- GET /api/state, /api/audit, /api/device, /api/automaton, /api/automaton/law, /api/events, /api/verify, /api/scalar-metrics;
- POST /api/forks, /api/claims, /api/sources, /api/evidence, /api/contradictions, /api/sampling-plans, /api/scalar-measurements, /api/hypotheses, /api/hypotheses/revise, /api/tests, /api/observations, /api/device/*.

ThinkingModel реально предоставляет create_fork, create_claim, capture_source, link_evidence, record_contradiction, audit, create_hypothesis, revise_hypothesis, create_test, record_observation. EventStore хранит append-only события и blob-снимки, проверяет SHA-256 цепочку и содержимое blob. DeviceAutomaton проверяет допустимость действий согласно существующему закону автомата.

**Текущая граница D:** сервер по умолчанию слушает loopback и отвергает удалённый Host/Origin. Встроенной production-аутентификации для внешнего доступа в этом прототипе нет. В первой интеграции D должен быть локальным sidecar/peer service или вызываться in-process в доверенном процессе. Не выставлять этот прототип в сеть как готовый production API.

**U — USE Runtime.** Реальные интерфейсы:
- TextSourceAdapter.ingest() сохраняет исходные байты в CAS и регистрирует Evidence в USE;
- USE.ingest_blob() регистрирует ссылку urn:sha256:<digest> без копирования тела в ledger;
- TransformationPipeline.transform() читает исходник из CAS, вызывает Processor.process() и записывает transformation.started, transformation.completed либо transformation.failed;
- ProcessingResult несёт payload, media_type, language, alignment, warnings, quality;
- ProcessingReceipt связывает source/output evidence, transformation ID, processor ID/version и оба content hash;
- BrowserResultIngress проверяет scoped capability/HMAC, размер, JSON envelope, идемпотентность и вызывает make_singulyar_acceptor();
- приёмники JSON, JSON-LD, Markdown и CloudEvents строятся из semantic_state;
- FileOutboxTransport обеспечивает durable at-least-once доставку со стабильными event ID и ключом идемпотентности.

**R — RUVSON.** Фактические артефакты:
- data/lyrics/*.lrc — письменные тексты;
- data/RUVSON_vse_smysly.json — каталог смысловых единиц со структурой class/group/unit, полями id, essence, meaning, songs, axes;
- каталог прямо декларирует: в нём нет строк авторских текстов; смысловые единицы связаны с песнями по номерам, а не по каждой строке;
- сверка/*.json и .md — пять существующих песенных досье сверки;
- data/ope1_bridge_v011/ — relation-candidate пакеты, хеш-генеалогия и quote checks. Пакеты с verifier_verdict=UNKNOWN или UNVERIFIED остаются кандидатами/неизвестными и не превращаются в доказанные отношения;
- corpus_bridge_probe_v013.py сам объявляет направление связи UNDETERMINED; это read-only якорный probe, не доказательство направленной смысловой связи.

**Важно для инвентаризации RUVSON:** разные артефакты дают разные единицы счёта (файлы текстов, караоке-оси, уникальные песни, записи смыслового каталога). До адаптера нужен машинный отчёт, согласующий эти реестры. Нельзя объявлять количество построчных эталонов по числу песен или смысловых единиц.

---

## 3. Единая топология устройства

~~~mermaid
flowchart TB
    H["H — Человек / Хозяин<br/>цель · контекст · выбор"]
    U["U — USE Composition Runtime<br/>один run_id · оркестрация · связь узлов"]
    SRC["Source Gateway<br/>TextSourceAdapter · входной текст"]
    CAS["USE CAS + USE append-only Ledger<br/>оригинал · производные · хеши · история"]
    PROC["Processor Registry<br/>Translation · XLIFF · TMX · TBX · ICU"]
    SEM["Meaning Candidate Mapper<br/>позиции · связи · альтернативы"]
    D["D — Discipline of Thinking Gateway<br/>ThinkingModel / DeviceLayer / Automaton"]
    R["R — RUVSON Corpus Adapter<br/>read-only тексты · смысловой каталог · досье · OPE"]
    E["A — Independent Evaluators<br/>COMET · MetricX · другие · human review"]
    N["N — Nemoy Witness<br/>снимок · генеалогия · integrity-проверка"]
    OUT["Receiver Registry + Outbox<br/>JSON · JSON-LD · Markdown · CloudEvents · текст"]
    RCV["Приёмник<br/>письменное выражение в выбранном языке"]

    H --> U
    U --> SRC --> CAS
    CAS --> PROC --> CAS
    CAS --> SEM
    R --> SEM
    SEM <--> D
    SEM --> E
    CAS --> E
    D --> E
    E --> D
    E --> H
    H --> OUT
    CAS --> OUT
    D --> OUT
    OUT --> RCV
    U --> N
    CAS --> N
    D --> N
~~~

**Как читать топологию:**

- USE — композиционный центр исполнения, но не центральная онтология и не владелец всей истины.
- D сохраняет человеческую дисциплину работы с утверждениями и выбором; U сохраняет технический жизненный цикл исходников/преобразований/доставки.
- RUVSON подключается как курированный источник реальных смысловых материалов, не переписывается и не превращается в универсальную онтологию.
- Оценщики дают независимые измерения, а не единую кнопку «смысл сохранён».
- Nemoy фиксирует генеалогию и целостность свидетельства, но не утверждает истинность содержания.
- Самоаудит обязателен, но самоописание не считается внешней независимой проверкой и не маркируется как независимая верификация (закон наличия, `LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md`).
- Человек остаётся хозяином цели, ветвления и окончательного выбора.

---

## 4. Поток исполнения одного запуска

Каждая операция имеет один run_id. Межсистемные связи хранят внешние ID и SHA-256, а не копируют чужие модели в одну новую таблицу.

~~~mermaid
sequenceDiagram
    actor Human as Человек
    participant U as USE Coordinator
    participant CAS as USE CAS + Ledger
    participant D as Discipline Gateway
    participant R as RUVSON Adapter
    participant P as Text Processors
    participant E as Independent Evaluators
    participant N as Nemoy Witness
    participant V as Receiver

    Human->>U: run request + target language + context
    U->>CAS: ingest exact source bytes
    CAS-->>U: source_evidence_id + sha256 + blob URI
    U->>D: capture same text + context + USE external reference
    D-->>U: discipline_source_id + source blob SHA
    U->>U: compare SHA / record cross-system link

    U->>R: resolve corpus references by source ID / known anchors
    R-->>U: reference IDs + granularity + provenance + verification state

    loop each selected transformation
        U->>P: source bytes + processor config + target language
        P-->>U: output bytes + alignment + warnings + quality
        U->>CAS: persist derived bytes and receipt
        CAS-->>U: derived_evidence_id + output SHA
    end

    U->>U: build meaning/interpretation candidates with evidence links
    U->>D: register human-governed claims/positions and evidence links
    D-->>U: discipline_claim_ids + branch IDs + event hashes

    U->>E: source + derived text + candidate claims + references
    E-->>U: per-dimension measurements / counterexamples / UNKNOWN
    U->>D: create version-pinned tests and observations
    D-->>U: test hashes + observation IDs + updated audit state

    U->>Human: alternatives + conflict/divergence + evidence + uncertainty
    Human->>U: choose / revise / request another transformation
    U->>V: selected receiver-readable written result
    U->>N: append run snapshot and cross-ledger heads
    N-->>U: witness receipt + integrity result (not truth attestation)
~~~

### 4.1. Пошаговая семантика

1. **Запрос:** человек задаёт цель, приёмника/предпочитаемый язык, контекст и ограничения. Язык источника может быть задан или определяться отдельным существующим компонентом; неизвестный язык остаётся UNKNOWN.
2. **Исходник:** USE сохраняет точные байты текста в CAS, создаёт Evidence, фиксирует source_evidence_id, SHA-256, encoding/media type и исходный контекст. Нормализация не перезаписывает оригинал.
3. **Свидетельство в D:** через DisciplineGateway исходник фиксируется в ThinkingModel.capture_source() с context.integration_ref = {system:"USE", run_id, evidence_id, source_byte_sha256, decoding}. Текущий D API принимает строку и сохраняет её как UTF-8 (`capture_source()` делает `content.encode("utf-8")`), поэтому точный SHA D blob обязан совпадать с SHA канонического UTF-8 представления переданной строки. Если USE получил исходник в другой объявленной кодировке, оригинальные байты остаются неизменными в USE CAS, декодирование выполняется отдельной явно описанной операцией, а D хранит UTF-8 текстовое представление с ссылкой на исходный byte SHA, `encoding`, `decoder_id/version` и `decoded_text_sha256`. При неизвестной/невалидной кодировке D snapshot не создаётся автоматически: исходник/контекст остаются в USE, состояние — UNKNOWN до безопасного декодирования. Это не позволяет ошибочно сравнить SHA разных byte representations.
4. **Корпусная опора:** RUVSON Adapter возвращает найденные записи и их фактическую гранулярность: song-level meaning, song-level review или конкретный quote anchor. Не найденная строка не становится «отсутствующей в смысле»; UNKNOWN сохраняется.
5. **Преобразование:** TransformationPipeline запускает выбранные плагины. Каждый результат сохраняется отдельно; alignment и параметры версии процессора привязываются к обоим content hashes.
6. **Кандидаты содержания:** извлечённые положения остаются кандидатами/наблюдениями с evidence refs и context refs. Автоматический процессор не может объявить их установленной истиной или решением человека.
7. **Дисциплина:** после определения человеком допустимого типа позиции D регистрирует CLAIM_CREATED с branch, kind, status и context; link_evidence() привязывает источник с relation, dependency_group, method, conditions. Гипотезы/тесты/наблюдения используют точные model_hash/test_hash.
8. **Независимая проверка:** оценщик получает оригинал, производный текст, версию процессора, контекст и доступные эталоны. Измерения хранятся по отдельным измерениям; COMET/MetricX не заменяют контекст, ручную сверку или дисциплину свидетельств.
9. **Различия:** несовпадения не схлопываются. CONFLICT_UNRESOLVED, INTERPRETATION_DIVERGENCE, OMISSION, ADDITION, AMBIGUOUS, UNKNOWN остаются различимыми.
10. **Выбор:** человек получает альтернативы, происхождение, свидетельства, результаты и ограничения. Он выбирает, пересматривает или запускает новую ветвь.
11. **Доставка:** USE отдаёт выбранное письменное выражение через требуемый receiver.
12. **Свидетель:** Nemoy получает снимок run, хеши обоих журналов и результаты независимой проверки; он подтверждает целостность/генеалогию записи, не истинность смысла.

---

## 5. Контракты между узлами

Ниже — интеграционные контракты устройства. Это **связующий DTO-контракт**, а не новая онтология, которую все системы обязаны заменить.

### 5.1. SemanticRun — общий контекст выполнения

~~~json
{
  "schema": "semantic-core.run/1",
  "run_id": "uuid",
  "goal": "human-specified transformation goal",
  "source": {
    "use_evidence_id": "USE evidence ID",
    "sha256": "64 lowercase hex",
    "blob_uri": "urn:sha256:...",
    "media_type": "text/plain",
    "encoding": "utf-8 | declared encoding | UNKNOWN",
    "language": {
      "declared": null,
      "detected": null,
      "detector_id": null,
      "detector_version": null,
      "confidence": null
    }
  },
  "receiver": {
    "target_language": "BCP-47 tag or UNKNOWN",
    "writing_system": null,
    "format": "text/plain"
  },
  "context_ref": {
    "discipline_branch_id": "PID1 or FORK-...",
    "scope": null,
    "conditions": null,
    "relations": null,
    "transformations": null,
    "history": null,
    "scale": null,
    "measurement": null,
    "boundary": null
  },
  "links": {
    "discipline_source_id": null,
    "discipline_claim_ids": [],
    "ruvson_reference_ids": [],
    "transformation_ids": [],
    "evaluation_ids": [],
    "witness_finding_id": null
  }
}
~~~

### 5.2. ArtifactRef — ссылка на неизменяемый текст

Обязательные поля: artifact_id, sha256, blob_uri, media_type, encoding, language_tag (или UNKNOWN), source_ref, parent_artifact_id, run_id. Сам текст хранится в CAS; в журналах передаются ссылки/хеши. Исходный artifact не изменяется. Нормализованный, сегментированный, переведённый и отформатированный варианты — отдельные дочерние артефакты. Для source с не-UTF-8 кодировкой дополнительно указываются `decoded_from_sha256`, `decoder_id`, `decoder_version` и `decoded_text_sha256`; декодированный UTF-8 view является производным артефактом и никогда не подменяет исходные байты.

### 5.3. TransformationReceipt — связь преобразования

Используется уже существующий ProcessingReceipt как база. Дополнительный cross-system контекст: run_id, input_artifact_id, input_sha256, output_artifact_id, output_sha256, processor_id, processor_version, parameters_sha256, language pair, alignment, warnings, quality, started_at, completed_at, status. Неизвестные/отсутствующие параметры не подменяются значениями по умолчанию без записи.

### 5.4. MeaningPositionLink — связь двух моделей утверждений

Не сливаем USE.Claim и ThinkingModel claim: у них разная работа и разные поля.

| Система | Модель | Ответственность |
|---|---|---|
| USE | Claim(subject, predicate, object, polarity, modality, confidence, evidence_refs, context_refs, language, temporal, assumptions) | Машиночитаемая позиция для runtime, преобразований, графовых форматов и приёмников |
| Discipline of Thinking | CLAIM_CREATED(claim_id, branch_id, statement, kind, status, context) | Человечески управляемая позиция в ветви, её эпистемический тип, контекст и состояние оценки |

Связка хранит: run_id, use_claim_id, discipline_claim_id, source_evidence_id, source_sha256, branch_id, mapping_method, mapping_version, created_by (human/agent/processor), epistemic_status. Создание USE Claim **не означает автоматического создания утверждения D**. Машинная находка остаётся observation/candidate, пока не создана или не подтверждена как позиция по правилам Дисциплины мышления.

### 5.5. CorpusReference — ссылка на RUVSON

Обязательные поля: corpus_id, repository, path, file_sha256, catalog_version, unit_id, class/group, essence, meaning, song_ids, axes, granularity, anchor_status, verifier_verdict. Гранулярность нельзя повышать автоматически:
- RUVSON_vse_smysly.json: смысловая единица с привязкой к номерам песен; **не построчная разметка**;
- сверка/*.json: существующие досье отдельных песен; использовать их фактические поля/границы;
- OPE-1 packages: relation candidates/quote anchors; UNKNOWN, UNVERIFIED и UNDETERMINED не повышать до подтверждённого отношения;
- LRC: исходный текст песни и временные метки, если присутствуют.

### 5.6. EvaluationRecord — измерение независимой проверки

evaluation_id, run_id, source_sha256, candidate_sha256, evaluator_id, evaluator_version, model/config hash, language_pair, reference_ids, dimension, raw_score, score_scale, direction, result_status, counterexample, evidence_refs, limitations. Разные оценщики не усредняются в один «балл истины». Для каждого утверждения/теста D создаются версия гипотезы, test hash и observation с исходом yes/no/inconclusive/missing/invalid/not_run по реальному результату проверки.

---

## 6. Владение данными: где истина о чём хранится

| Данные | Владелец | Другие узлы хранят |
| Исходные и производные байты письменного текста, CAS hashes | USE CAS | В D — проверяемый исходный снимок для evidence; в Nemoy — хеш-ссылки |
| Жизненный цикл преобразования, processor receipt, параметры/версии/alignment | USE Ledger | D получает evidence/claim links; Nemoy получает witness snapshot |
| Машиночитаемые транспортные claims/observations/receivers | USE Runtime | D — связанная человечески управляемая позиция, если она зарегистрирована |
| PID0/PID1, ветви, kind/status человеческих позиций, контекст, зависимости, противоречия, гипотезы/версии/тесты/наблюдения, скалярные практики, закон автомата | Discipline of Thinking EventStore | USE хранит внешние ID, SHA и ссылки, но не переопределяет модель D |
| Исходные тексты RUVSON, каталог смыслов, песенные сверки, relation packages | RUVSON | USE читает по SHA, хранит ссылки/результаты в runs; не правит канон RUVSON |
| Результаты внешних оценщиков | Реестр оценки USE с provenance исходной модели | D получает зарегистрированные observations/measurements по версии теста |
| Свидетельская генеалогия/проверка цепи | Nemoy Svidetel | USE/D хранят receipt и ссылки |
| Цель, выбор ветви, интерпретация/принятие результата | Человек | Системы хранят отражение решения и его свидетельства, не забирая волю |

### 6.1. Почему два журнала — не ошибка

USE Ledger/CAS и Discipline EventStore не объединяются в одну таблицу:
- USE отвечает за технический жизненный цикл и точное хранение текстовых артефактов/преобразований.
- Дисциплина мышления отвечает за человеческую организацию утверждений, контекста, свидетельств, противоречий и испытаний.
- В обоих журналах есть своя целостность. Их связывают run_id, source hash и явные внешние ID.
- Между двумя SQLite/JSONL/event stores нет общей транзакции. Поэтому интеграция использует **outbox + идемпотентные команды + сверку**, а не обещание атомарности.

---

## 7. Единый протокол обмена и восстановления

### 7.1. Cross-system event envelope

Все межсистемные команды/события несут:
- event_id — стабильный ID операции;
- run_id — общий запуск;
- idempotency_key — стабильный ключ повтора;
- source_system, target_system, schema_version;
- correlation: use_evidence_id, sha256, optional discipline_source_id, claim_id, transformation_id;
- payload — только необходимая команда/ссылка, не копия всей базы.

### 7.2. Порядок записи

1. USE пишет свой event (semantic.run.started, evidence.ingested, transformation.*).
2. USE записывает outbox event для действия D/R/N.
3. Adapter доставляет команду в целевой узел.
4. Adapter проверяет receipt и возвращает ID/хеш целевого узла.
5. USE пишет semantic.link.created с парой ID и сверенными SHA.
6. Если ответ потерян, retry ищет существующую операцию по idempotency_key/external_ref, а не создаёт вторую позицию.
7. Периодический reconciler сравнивает пары ID, SHA, event heads и незакрытые outbox записи; расхождения открываются как UNKNOWN/INTEGRATION_GAP, не чинятся молча.

### 7.3. Обязательное архитектурное дополнение для D

Текущий D API не имеет полноценного универсального Idempotency-Key для POST команд. Начальный adapter может передавать integration_ref в context источника/claim и сверять GET /api/events до повторной записи, но это не даёт атомарной exactly-once гарантии при конкурентных запросах. Для production-grade интеграции нужен небольшой аддитивный интерфейс D:
- принять внешний idempotency_key на командах source/claim/evidence;
- сохранять его в append-only payload;
- возвращать прежний event/ID при том же ключе и том же payload hash;
- отклонять конфликтующий payload при повторном ключе.

Это конкретный недостающий шов, а не повод переписывать D или переносить его EventStore в USE.

---

## 8. Смысловая обработка: состояния и запреты

| Состояние | Значение | Разрешённое действие |
| SOURCE | Оригинальное письменное свидетельство | Только чтение; не перезаписывать |
| OBSERVATION | Машинная/человеческая находка | Прикрепить evidence, проверить, оспорить |
| INTERPRETATION | Одна из интерпретаций | Сохранить контекст/основание/автора |
| HYPOTHESIS | Проверяемая позиция | Создать версию и тесты с хешами |
| CONFLICT_UNRESOLVED | Несовместимые позиции в сопоставимом контексте | Сохранить обе; не усреднять |
| INTERPRETATION_DIVERGENCE | Одно содержание с разным эпистемическим/языковым оформлением | Сохранить различие; не путать с противоречием |
| AMBIGUOUS | Несколько допустимых прочтений | Передать альтернативы |
| OMISSION / ADDITION | Потеря/добавление при преобразовании | Приложить точные spans и контрпример |
| UNKNOWN | Недостаточно свидетельств/сопоставимости | Не выдавать за PASS |
| HUMAN_DECISION | Выбор/принятие/отклонение человеком | Хранить как действие человека, не как машинно выведенную истину |

Ни один переводчик, оценщик, semantic extractor, RUVSON reference или автомат не может автоматически повышать OBSERVATION/INTERPRETATION до человеческого DECISION или установленной истины.

---

## 9. P0/P1/P2 — очередь интеграции конкретных узлов

### P0 — собрать устройство

| Задача | Архитектурный узел | Исполняемый результат | Приёмка |
| **USE-050** | D ↔ U | DisciplineGateway + cross-system links; source snapshot SHA совпадает; claims/evidence/context/contradictions/hypotheses/tests/observations связываются с USE run | Реальный end-to-end тест с настоящим peer checkout D; повторная доставка не создаёт дубликатов; D audit и обе хеш-цепочки валидны |
| **USE-051** | R ↔ U/D | Read-only RUVSONCorpusAdapter, инвентарь файлов/версий/хешей, каталог смыслов, пять досье, OPE packages | Coverage manifest; не объявляет построчные аннотации там, где их нет; UNKNOWN/UNVERIFIED сохраняются; корпусные связи воспроизводимо разрешаются |
| **USE-052** | H + U + D + R + P + A + N + V | Тонкий SemanticCoreCoordinator (composition root) собирает существующие адаптеры в один run() lifecycle | Реальный источник → CAS → D evidence → процессор → смысловые кандидаты → независимые измерения → human choice → receiver → witness; воспроизводимый run manifest и контрпримеры |

**USE-052 — не центральный монолит.** SemanticCoreCoordinator не имеет собственной копии claims, не заменяет EventStore/CAS и не вводит универсальную онтологию. Его функция — планировать шаги, передавать контракты, связывать ID и восстанавливать незакрытые операции. `Meaning Candidate Mapper` — только адаптер преобразования представлений между USE Claim и D claim; он не принимает решение о значении и не создаёт новую модель смысла.

### P1 — параллельные плагины одного исполнительного контура

- **XLIFF #43:** job/segment exchange и inline-code сохранность; импорт/экспорт подключить как адаптер processor/source/sink.
- **TMX #44:** translation-memory units и поиск совпадений; результат — evidence/reference, не автоматическая смысловая истина.
- **TBX #45:** concept/term resources; терминологические варианты и ограничения предоставлять процессору/проверке.
- **ICU #46:** Unicode/script/normalization/grapheme/locale операции; каждое преобразование — отдельный derived artifact, original не меняется.
- **Translation Engines #47:** несколько backend adapters под существующий Processor protocol; version/config/provenance обязательны.
- **COMET/MetricX #48:** evaluator adapters с raw score, шкалой, моделью, языковой парой, ссылками на источники и ограничениями.
- Другие внешние стандарты и движки включаются через те же порты после проверки PID0 и отсутствия дубля.

### P2 — покрытие и эксплуатация

Языки/письменности; document-level context; терминологическая согласованность; независимые эталоны и human adjudication; несколько приёмников; производственная аутентификация/доступ/наблюдаемость; резервирование и внешнее закрепление контрольных хешей.

---

## 10. Фактические разрывы между сегодняшним состоянием и устройством

Это то, чего пока нет и что нельзя называть уже соединённым:

1. **Нет DisciplineGateway в USE.** В текущем test_repository_integrations.py есть peer-тесты Nemoy, runtime protocol и polymath, но не интеграция disciplina-myshleniya.
2. **Нет RUVSONCorpusAdapter.** RUVSON хранит тексты/смыслы/досье/bridge artifacts, но USE не разрешает эти ссылки как corpus references в своём runtime.
3. **Нет SemanticCoreCoordinator.** Существующие объекты вызываются тестами и отдельными сценариями, но единый run_id lifecycle от source до receiver ещё не собран.
4. **Нет общего cross-system mapping journal.** USE и D имеют свои независимые ID/event hashes; необходимы устойчивые соответствия и reconciliation.
5. **Нет строгого идемпотентного API D для внешних команд.** Это следует решить аддитивно; простой повтор HTTP POST может создать новый ID.
6. **Нет полного корпуса построчных эталонов RUVSON.** Каталог RUVSON_vse_smysly.json описывает смысловые единицы с привязкой к песням; line-level coverage нельзя предполагать.
7. **Нет доказательства общей семантической адекватности всех переводчиков.** Текущие USE тесты подтверждают отдельные контракты/сохранность и контролируемые fixtures, но не универсальную эквивалентность произвольных преобразований.

---

## 11. Первый реальный сквозной сценарий приёмки

Один запуск semantic-core-demo-001:

1. Получить исходный письменный текст (для первого корпуса — выбранный текст RUVSON; затем другой язык/источник).
2. Зафиксировать точный source SHA в USE CAS + ledger.
3. Зафиксировать тот же текст в D; сверить SHA.
4. Найти существующую смысловую единицу RUVSON по song ID/ID каталога; сохранить её уровень song-level и исходный hash. Если есть цитатный якорь, сверить точный span; relation package со статусом UNKNOWN не использовать как подтверждённое направление.
5. Выполнить один реальный текстовый процессор и записать source/output hashes, processor/version и alignment.
6. Создать кандидат смысловой позиции с evidence refs; не повышать её автоматически до решения человека.
7. Запустить хотя бы два независимых измерительных способа: структурный контрпримерный comparator + внешний evaluator или curated reference; разногласие явно сохранить.
8. Записать тест и observation в D с точными immutable test/model hashes.
9. Показать человеку исходник, результат, смысловую опору, альтернативы, evidence, UNKNOWN и обнаруженные потери.
10. Человек выбирает/отклоняет/запрашивает другое преобразование.
11. Доставить письменный результат выбранному receiver.
12. Сохранить Nemoy witness snapshot; проверить USE Ledger, CAS, D EventStore и cross-link reconciliation.

**Приёмка не по одному PASS:** все критические инварианты имеют отдельные статусы и evidence paths. Любая потеря отрицания/роли/отношения/контекста должна дать воспроизводимый контрпример. Если эталона или сопоставимого контекста нет — UNKNOWN.

---

## 12. Правила архитектурного изменения

- Сначала адаптер и контракт к существующему узлу; новый store/schema допустим только при доказанном отсутствии нужного поля/операции.
- Не переносить D в USE и не превращать USE в копию D.
- Не считать весь RUVSON каталогом построчных аннотаций.
- Не превращать relation-candidates UNKNOWN/UNVERIFIED в подтверждённые знания.
- Не объединять физически два журнала ради видимости «единой базы»; связывать их hash-идентификаторами и сверять.
- Не создавать отдельный продукт на каждую интеграцию. Все плагины входят через один runtime lifecycle и общие ports.
- Не выдавать структуру, метрику или API success за смысловую истину.
- Человек остаётся хозяином цели, интерпретации и выбора.

## 13. Архитектурный статус

| Часть | Состояние |
|---|---|
| USE CAS / ledger / source adapters / processor pipeline / ingress / receivers / outbox | **EXISTS** |
| Discipline of Thinking model / event store / API / audit / automaton | **EXISTS** |
| RUVSON text corpus / semantic catalogue / song dossiers / OPE candidates | **EXISTS** |
| Nemoy witness and integrity integration | **EXISTS as adjacent integration** |
| TMX/TBX/XLIFF/ICU/engine/evaluator branches | **IN PROGRESS / separate adapters** |
| DisciplineGateway + stable cross-links | **MISSING — USE-050** |
| RUVSONCorpusAdapter + inventory/coverage manifest | **MISSING — USE-051** |
| SemanticCoreCoordinator + complete run lifecycle | **MISSING — USE-052** |
| Production deployment/security and distributed recovery | **DEFERRED / P2** |

**Итого:** устройство теперь имеет однозначную топологию и контракты. Следующий коммит должен быть не ещё одной схемой, а первым исполняемым мостом D ↔ U по USE-050.


## 16. Закон наличия и незамыкания на себя

Обязательный закон для всех узлов, агентов, расследований и проверок: [LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md](LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md).

Архитектурные следствия:

- Каждый новый узел, адаптер, каталог, индекс или процесс сначала проходит presence-check: возможно, необходимая функция или данные уже существуют в другом органе.
- Связь между существующими органами классифицируется отдельно от наличия самих органов: PRESENT_UNCONNECTED — не отсутствие, а конкретная задача интеграции.
- Все evidence/claim/receipt/corpus references сохраняют первоисточник и lineage; копии и производные представления не считаются независимыми исходниками.
- SELF_GENERATED, SYSTEM_OBSERVATION и MODEL_GENERATED отделяются от EXTERNAL_SOURCE и HUMAN_ORIGIN.
- Самоаудит компонентов допустим, но самоописание и собственный вывод не являются внешней независимой проверкой; независимая верификация не может использовать тот же вывод, предпосылку или единственный общий источник как единственное подтверждение.
- Непроверенные границы, отсутствие доступа и UNKNOWN не повышаются до ABSENT, FALSE или PASS.
- Хозяин сохраняет вопрос, контекст, интерпретацию и выбор; система делает уже существующие отношения доступными и проверяемыми, не присваивая ответ.

Этот закон предотвращает дублирование уже существующих органов и циркулярные доказательства. Он не запрещает self-audit и не создаёт новую онтологию или хранилище.


## 17. Уже существующие органы свидетельства, замера и испытания

Перед созданием нового аудитора/оракула сверяем конкретные существующие механизмы и их фактические границы.

| Уже существующий механизм | Где находится | Что фактически делает | Граница / связь с Semantic Core |
| Немой свидетель, исполнитель | [rtynbirf/nemoy-svidetel/nemoy_witness.py](https://github.com/rtynbirf/nemoy-svidetel/blob/main/nemoy_witness.py) | Читает состояния factum/meta/noosetka, строит Findings и append-only witness ledger с SHA-цепью | Регистрация и целостность свидетельства не доказывают истинность Finding |
| Генеалогия ветвей | [branch_reconciliation.py](https://github.com/rtynbirf/nemoy-svidetel/blob/main/branch_reconciliation.py) | Имеет `Branch.parent_ids`, `Branch.provenance`, MutationLab, IndependentChecker, detached statements и dossier | Текущий IndependentChecker — I1 procedural/hash check; повторный экземпляр того же движка не независимая реализация |
| USE ↔ Nemoy adapter | [USE nemoy_svidetel.py](https://github.com/rtynbirf/polymath-multiagent/blob/main/projects/USE/prototype/integrations/nemoy_svidetel.py) | Сохраняет USE witness records и проверяет ledger/receipt связи | Интеграция уже существует; она удостоверяет целостность/связь записи в своей границе, не семантическую истину |
| Локальный замер Git-объектов | [disciplina-myshleniya/demo/zamer4.py](https://github.com/rtynbirf/disciplina-myshleniya/blob/main/demo/zamer4.py) | Ищет заданные байтовые маркеры среди объектов локальной Git object database | Положительный результат говорит о наличии байтов в проверенной БД; отсутствие маркера не доказывает отсутствие на сервере или в неполном клоне. Это не смысловой оракул |
| Независимый A0-аудит | [singulyar-a0-audit](https://github.com/rtynbirf/singulyar-a0-audit) | Содержит отдельные аудит-скрипты и контролируемые мутации пакета A0 и моста | Полезен для соответствующих package/bridge checks; не доказывает общую семантическую корректность и не является harness поддакивания LLM |
| Протокол абляции | [khozyain / ABLATION_PROTOCOL](https://github.com/rtynbirf/khozyain/blob/main/docs/kanon-46-50/%D1%81%D0%B2%D0%B8%D0%B4%D0%B5%D1%82%D0%B5%D0%BB%D0%B8/%D0%BA%D0%BE%D0%BB%D0%BB%D0%B5%D0%B3%D0%B0_A_05_ABLATION_PROTOCOL.md) | Описывает сравнение вариантов наличия/отсутствия закона | Сам документ помечен «НЕ ПРОВЕРЕНО. Протокол, не результат»; не выдавать его за завершённый эксперимент |

### Точные статусы наличия

- `nemoy_witness.py`, `Branch.parent_ids/provenance`, `MutationLab`, `IndependentChecker` и их metamorphic tests: **PRESENT** в default branch Nemoy.
- USE Nemoy adapter и tests: **PRESENT_CONNECTED** для ledger/receipt/integrity round-trip, но не как внешний semantic-truth oracle.
- `zamer4.py`: **PRESENT_UNCONNECTED** с USE; его предмет — локальный Git object-byte scan.
- Файл с точным именем `svidetel.py` в проверенном default tree `nemoy-svidetel` не обнаружен; фактический исполнитель там называется `nemoy_witness.py`. Это ограниченный результат проверки default tree, не заявление об отсутствии файла во всех ветках/локальных средах.
- Упомянутый Хозяином anti-sycophancy harness с прогонами в чистых сессиях: **PRESENT (сообщено Хозяином), реализация/путь NOT_CHECKED**. Не создавать дубль и не объявлять его подключённым, пока его точный источник не прочитан.
- В [Nemoy PR #5](https://github.com/rtynbirf/nemoy-svidetel/pull/5) предложено дополнить уже существующие `Branch`/MutationLab/IndependentChecker аудитом lineage и оценкой n_eff по фактическим ошибкам. До merge и CI это **PROPOSED**, не main.

Итого: сначала подключаем и расширяем эти органы. «Свидетель не оракул»: свидетель сохраняет и сводит; PID0 наблюдение/исполнение/первичный источник проверяет фактическое утверждение в заданной границе; PID1 сохраняет человеческий контекст, интерпретацию и выбор. Согласие панели моделей само по себе не подтверждает истину.
## 14. Singulyar integration surface (node S)

Singulyar is an active human-facing environment in the complete Semantic Core run, not simply a terminal receiver. It exposes real written works and multilingual variants, lyric fragments, available media-time anchors, audio/voice, multiple presentation modes, search and human interaction. The device must be bidirectional:

- Semantic Core outputs evidence-backed alternatives, source/output provenance, fragment relations, contradictions, uncertainty and review prompts to Singulyar.
- Singulyar returns explicit, permission-scoped human interaction events: selected context, chosen presentation, correction/adjudication, approval/rejection and available media-time anchors.
- USE remains the lifecycle coordinator; D remains the existing Discipline engine; RUVSON owns its corpus; processors and evaluators retain their own models; Nemoy witnesses; Singulyar provides the living human experience and interaction boundary.

**Do not assume the bridges exist just because both repositories exist.** The Singulyar Meaning Router has component tests for deterministic adapter selection and human preference, while the Singulyar Search architecture explicitly marks multimodality as not implemented in v1/v2. Crystal and EIR are candidate integration mechanisms pending exact contract and bridge tests. See §14 of `SEMANTIC_CORE_MISSION.md` for current evidence and the first end-to-end experiment.

Target end-to-end view: original written text → translated alternatives → fragment/line links → available media-time context → semantic claims/relations → counterexamples and independent evaluator observations → explicit human adjudication → append-only Nemoy genealogy. Missing timing, alignment or semantic references remain UNKNOWN. Evaluator scores never choose a winner.


## 15. Исполнительный контракт двунаправленного цикла Singulyar ↔ Semantic Core

Исполняемое ТЗ, последовательность работ и фактический baseline зафиксированы отдельно:
- SINGULYAR_SEMANTIC_CORE_TZ.md — требования, контракты ReviewPackage/HumanChoice, владение данными, security, acceptance и Definition of Done.
- SINGULYAR_SEMANTIC_CORE_ROADMAP.md — зависимости USE-050/051/052 и новые USE-054/055/056, параллельные линии и release gates.
- SINGULYAR_SEMANTIC_CORE_BASELINE.md — подтверждённые механизмы main, открытые PR и ограничения первого RUVSON пилота.

### Новые proposed contracts

- ReviewPackage: singulyar.review.request/1, направление U → S.
- HumanChoice: singulyar.review.choice/1, направление S → U.
- Эти имена и поля имеют статус PROPOSED до появления схем, adapters и contract tests. Не объявлять их существующими API.

### Required end-to-end sequence

1. Singulyar StartRun → USE durable receipt.
2. USE source bytes/CAS/run ledger → verified RUVSON corpus refs.
3. D context/evidence links + real processor alternatives + independent evaluator records.
4. USE ReviewPackage → authenticated Singulyar human review.
5. Singulyar HumanChoice → dedicated authenticated/idempotent USE decision ingress.
6. USE → DisciplineGateway receipt; if unavailable, PENDING_D_SYNC.
7. USE/Nemoy witness and ledger integrity → outbox delivery/readback into Singulyar.
8. Replay/reconciliation verifies no duplicate logical source, candidate, review, choice or witness.

### Non-negotiable boundary

Existing USE-019/020/021/023 are verified main capabilities. They do not prove the reverse human-choice path, full coordinator or complete living cycle. USE-022 fixture audit does not prove arbitrary real-model semantic preservation. USE-050/051/052 remain open on main; USE-054/055/056 are the new tasks for HumanChoice ingress, ReviewPackage/live review and the real RUVSON pilot.

A full integration verdict requires a real user action in a real Singulyar session, durable USE receipt, Discipline cross-link, Nemoy verification and replay. A PWA page load, translation callback, metric score or green unit test alone is insufficient.