# ТЗ SING-USE-001: двунаправленный цикл Singulyar ↔ Semantic Core

**Версия:** 1.0 · **Дата:** 2026-12-06 · **Приоритет:** P0  
**Миссия:** SEMANTIC_CORE_MISSION.md  
**Архитектура:** SEMANTIC_CORE_ARCHITECTURE.md  
**Дорожная карта:** SINGULYAR_SEMANTIC_CORE_ROADMAP.md  
**Фактический baseline:** SINGULYAR_SEMANTIC_CORE_BASELINE.md

---

## 0. Главная цель

**Создать одно работающее Семантическое ядро текста: смысл = Дисциплина мышления = культура = человек.** USE — механизм исполнения и интеграции; Discipline — существующее операционное основание; RUVSON — корпус письменных произведений и смысловых материалов; процессоры и оценщики — средства; Nemoy — генеалогия; человек — владелец контекста, интерпретации и выбора.

**Singulyar — живая человеческая среда Semantic Core, а не только UI или downstream-потребитель.** В ней человек выбирает произведение и контекст, видит исходник и варианты, сопоставляет строки и доступные временные позиции, получает доказательства и контрпримеры, принимает решение и возвращает его в общий процесс.

Это ТЗ описывает недостающие связи поверх существующих органов. Оно не предлагает переписывать USE, Discipline, RUVSON, Crystal или Singulyar.

## 1. Целевой результат

Человек открывает в Singulyar реальное произведение RUVSON, выбирает язык/вариант и запускает исследование или преобразование. Устройство:

1. фиксирует точный исходный текст, редакцию, байты и SHA-256;
2. связывает его с RUVSON song/track IDs и только подтверждёнными корпусными ссылками;
3. извлекает существующие фрагменты и имеющиеся временные привязки, не создавая отсутствующие;
4. запускает реальные текстовые процессоры;
5. сохраняет каждый выход как отдельное неизменяемое производное свидетельство;
6. выделяет смысловые кандидаты и проверяет пропозиции, участников, роли, отношения, отрицание, модальность, количество/единицы, время, добавления и пропуски;
7. запускает независимые оценщики на конкретных версиях источника и результата;
8. предъявляет в Singulyar оригинал, варианты, фрагменты, оценки, доказательства, UNKNOWN и контрпримеры;
9. принимает только явное человеческое действие;
10. связывает решение с Discipline, USE и Nemoy, не превращая его автоматически в универсальную истину и не изменяя исходный корпус;
11. позволяет восстановить весь процесс по одному run_id и повторить безопасные операции без дублирования событий.

**Результат — законченный двунаправленный, воспроизводимый, проверяемый цикл работы со смыслом реального письменного произведения.** Перевод, UI или отчёт по отдельности этим результатом не являются.

## 2. Объём

### 2.1. Входит в P0

- Выбор произведения, редакции и текстового фрагмента из существующего Singulyar/RUVSON UI.
- Read-only доступ к исходному корпусу и реестрам.
- Точная регистрация source bytes, SHA-256, byte length, encoding, media type, source_ref, Git ref/blob OID, edition и language metadata.
- Использование существующего Singulyar browser translation bridge и/или подключённых серверных translation processors.
- Сохранение нескольких переводческих альтернатив.
- Связь исходных и целевых фрагментов с явной системой координат и методом alignment.
- Связь с временными SyncUnit только после проверки source↔sync соответствия.
- Семантический audit с независимым от production-кода тестовым oracle и мутациями.
- Фактический COMET inference; MetricX — отдельный evaluator adapter, запускаемый при наличии проверенного checkpoint/runtime.
- ReviewPackage из USE в Singulyar.
- HumanChoice из Singulyar в USE с authenticated actor, review_id, revision и idempotency.
- Запись человеческого выбора в Discipline через USE-050. При недоступности D решение остаётся в USE как PENDING_D_SYNC; цикл не маркируется полностью завершённым.
- Nemoy witness после проверки цепочки происхождения.
- Доставка обновлённого состояния в Singulyar существующим outbox/receiver механизмом.
- Replay, recovery, deduplication, conflict detection и аудит.

### 2.2. Не входит в P0

- Переписывание PWA Singulyar или создание отдельного review-продукта.
- Замена Meaning Router, Crystal, EIR или Singulyar Search новым ядром.
- Перенос EventStore Discipline или CAS USE в третью общую базу.
- Автоматическое изменение исходных песенных текстов в RUVSON.
- Признание всех 157 языковых субтитров эталонными или проверенными человеком.
- Автоматическое утверждение смысловой эквивалентности по COMET/MetricX.
- Полная мультимодальная семантическая модель аудио/видео. Аудио и временные метки здесь — контекст представления и навигации вокруг письменного текста, а не замена текстового предмета Semantic Core.
- Массовый перевод всех языков до подтверждения первого сквозного цикла.
- Автоматическое повышение машинных кандидатов до человеческого решения.

## 3. Существующая основа — повторно использовать

### 3.1. USE main

Подтверждённые механизмы:
- Source adapters и сохранение исходных байтов.
- CAS с адресацией по содержимому.
- TransformationPipeline и ProcessingReceipt.
- SingulyarTranslationResultProcessor для envelope use.translation.result/1.
- BrowserResultIngress, scoped capability, SQLite WAL/FULL receipts, replay/crash recovery.
- Host capability endpoint, CORS allowlist, TLS policy, rate limiting, revocation и monitoring hooks.
- Durable outbox/worker, CloudEvents и receiver projections.
- Claims, context, contradictions, interpretation divergences и strict evidence gate.
- Nemoy как соседний witness/integrity механизм.

Это не означает, что весь SemanticCoreCoordinator или обратный HumanChoice путь уже реализован.

### 3.2. Singulyar peer

Подтверждённые механизмы и границы:
- PWA/offline-first пользовательская среда.
- SINGULYAR-LINK 0.7.0 и browser Translator/LanguageDetector path.
- use.translation.result/1 request/result bridge с request_id и source_evidence_id.
- Meaning Router: declared capabilities, readiness, priority, deterministic selection, human preference и честный отказ при отсутствии подходящего адаптера. Это маршрутизатор представления/выхода, не semantic adjudicator.
- Crystal отделяет смысл события от представления, канала, транспорта и хранения. Он может быть протокольным адаптером, но не второй канонической базой USE.
- Emergent Intent Runtime — исследовательский прототип сохранения намерения и восстановления; его ограничения (нет сети, multi-writer, identity, AI model, external audit; consent не восстанавливается после restart) не позволяют ставить его в критический runtime path без дополнительной реализации.
- Singulyar Search описывает evidence/provenance/UNKNOWN; его архитектура прямо помечает мультимодальность v1/v2 как не реализованную.
- Корпус письменных текстов и SRT→pulse-sync/1 с line-level временными единицами.

### 3.3. Правило повторного использования

До добавления нового класса, схемы, базы или маршрута исполнитель указывает:
1. проверенный существующий механизм/файл/контракт;
2. почему он не покрывает нужный переход;
3. минимальный additive bridge;
4. старые тесты, защищающие от регрессии;
5. новый end-to-end тест, доказывающий соединение.

Нельзя создавать второй переводческий bridge, второй outbox, второй CAS, вторую модель claims или второй event journal только ради удобства интеграции.

## 4. Владение данными и обязанности узлов

| Узел | Владеет | Что получает/передаёт |
|---|---|---|
| Discipline (D) | Человеческие смысловые позиции, контекст, гипотезы, тесты, наблюдения, противоречия и decision genealogy | Получает подтверждённые ссылки/человеческие решения через gateway; не копируется в USE |
| USE (U) | Run lifecycle, source/derived evidence refs, CAS, transformation receipts, evaluator records, outbox и integration mapping | Координирует обмен; не принимает человеческие решения за D/H |
| RUVSON (R) | Канонические исходные тексты, редакции, corpus catalogue и проверенные цитатные anchors | Read-only references; изменения корпуса только отдельным owner-governed workflow |
| Processors (P) | Собственные реализации и версии моделей/ресурсов | Получают exact source + parameters; возвращают derived bytes + provenance/alignment/warnings |
| Assessors (A) | Версии evaluator models, их методики и raw outputs | Возвращают observations, не semantic truth |
| Nemoy (N) | Append-only witness genealogy и integrity receipts | Свидетельствует о цепочке; не арбитр содержания |
| Singulyar (S) | Пользовательская сессия, UI state, локальное представление и отправленные interaction events | Получает review packages; передаёт ограниченные human interaction events |
| Human (H) | Цель, контекст, интерпретация и окончательный выбор | Явно выбирает/исправляет/оспаривает; выбор связывается с конкретной версией |

Каждый узел сохраняет собственное хранилище. Связь осуществляется stable IDs, SHA-256, typed references, event IDs, idempotency keys и reconciliation.

## 5. Сквозной цикл

### 5.1. Запуск из Singulyar

Человек выбирает song_id/track_id, source edition/файл, текст целиком или доступный line/fragment range, target language, processor candidates, контекст, представление и on-device/external processing с явным описанием.

Singulyar отправляет StartRun command. UI не считает запуск успешным до durable receipt от USE.

### 5.2. Захват и регистрация исходника

USE получает точные source bytes без нормализации или переписывания, сохраняет их в CAS и фиксирует SHA-256, byte length, encoding, media type, source_ref, Git ref/blob OID, edition и language metadata. Создаёт source evidence и run event. Любое нормализованное/декодированное представление создаётся как отдельный derived artifact + transformation receipt.

Byte offsets, Unicode code points, UTF-16 code units и grapheme clusters — разные системы координат. Любой span обязан объявлять offset_unit и точную версию исходного артефакта.

### 5.3. Корпусные и временные связи

RUVSONCorpusAdapter возвращает только подтверждённые song/track IDs, exact source edition/file hash, semantic unit IDs и их granularity, verified quote anchors, rights/provenance metadata, если они доступны.

Singulyar sync adapter может вернуть SyncUnit: songId, version, text, startMs, endMs, level, source artifact ref/hash, lineage и alignment status.

**Наличие тайминга не доказывает принадлежность конкретной строке оригинального авторского текста.** До reconciliation между source text, subtitle source и SyncUnit статус связи остаётся CANDIDATE/UNKNOWN. Если level=line, запрещено показывать его как word timing.

### 5.4. Преобразования и альтернативы

Каждый Processor запускается отдельно и создаёт candidate_id, processor_id/version, model/checkpoint/revision/hash, runtime/browser/version/configuration, source/target language/script, user-activation and on-device/external flags, source/output evidence IDs и SHA-256, alignment spans/coordinate unit, warnings/errors/status/limitations, transformation receipt и duration.

Статусы translated, same, no-api, no-source, downloadable, downloading, unavailable, need-action и error остаются разными. Неуспех не маскируется под пустой или «примерно переведённый» результат.

Несколько движков обрабатывают один immutable source snapshot. Их результаты не перезаписывают друг друга и не выбираются автоматически.

### 5.5. Семантический аудит и независимые оценки

Semantic audit обязан проверять отдельными инвариантами:
- proposition/event;
- participants/entities;
- semantic roles;
- relation/predicate;
- polarity/negation;
- modality/epistemic status;
- quantity + unit;
- temporal scope;
- condition/cause/contrast;
- references/pronouns where resolvable;
- omission/addition;
- ambiguity and interpretation divergence;
- fragment coverage/alignment.

Для каждого инварианта фиксируются source span + coordinate type; target span + coordinate type; expected/reference record + provenance/granularity; actual candidate; status PASS/FAIL/UNKNOWN/CONFLICT/AMBIGUOUS; comparison method/version; exact counterexample; reviewer/annotator provenance where applicable.

Модельное извлечение frame — candidate observation, а не gold label. Золотой эталон должен иметь собственную provenance и человеческую/независимую проверку.

COMET/MetricX записывают raw score, model/checkpoint revision/hash, library/runtime, source/output hashes, score direction/scale, language pair, evaluation mode и limitations. Нельзя смешивать raw scores разных моделей в универсальный балл, объявлять победителя или подменять semantic audit/человеческую адъюдикацию.

### 5.6. ReviewPackage: USE → Singulyar

ReviewPackage создаётся как versioned event/record и содержит review_id, review_revision, run_id, exact source artifact ref/hash и selected source spans, candidate list с output evidence ref/hash, processor/model provenance, verified/unknown corpus refs, line/timing anchors только с фактическим alignment status, evaluation records и методику интерпретации, semantic audit rows, exact counterexamples, contradictions and alternatives, warnings, unavailable checks, UNKNOWN, permitted human actions, expiry/authorization scope.

Доставляется через существующий USE outbox/transport/receiver path. Singulyar не обязан синхронно держать HTTP-запрос открытым во время длительной обработки.

### 5.7. HumanChoice: Singulyar → USE

Singulyar показывает оригинал и варианты, сравнение строк/фрагментов, доступный аудио/временной контекст как навигацию (не доказательство семантики), конкретные расхождения и точные фрагменты, оценки с ограничениями, UNKNOWN и действия.

Допустимые решения:
- ACCEPT_CANDIDATE — принять конкретную версию для указанного контекста;
- EDIT_CANDIDATE — сохранить отдельный новый текстовый артефакт;
- REJECT_CANDIDATE — отклонить вариант;
- REQUEST_ALTERNATIVE — запустить новую трансформацию;
- MARK_AMBIGUOUS — оставить несколько допустимых интерпретаций;
- DEFER — отложить рассмотрение без выбора;
- REOPEN — открыть новую revision, не стирая предыдущую.

HumanChoice содержит review_id/revision, run_id, source_evidence_id/hash, candidate_id/hash (если применимо), actor reference, actor session/authorization evidence, action, selected/edited artifact ref, context refs, timestamp, idempotency key и optional rationale.

Человеческое действие фиксирует выбор конкретного человека в конкретном контексте и версии. Оно не превращается автоматически в утверждение, что перевод универсально верен, и не переписывает source corpus.

### 5.8. Возврат в Discipline, USE и Nemoy

USE принимает HumanChoice через отдельный review-decision ingress, а не через translation-result endpoint:
- проверяет authentication/session, capability scope, expiry/revocation, request/review/source/candidate binding;
- проверяет schema/version, payload size, content hashes, allowed action transitions;
- проверяет idempotency key: тот же key + тот же payload возвращает прежний receipt, тот же key + другой payload — conflict;
- сохраняет event и receipt до ответа клиенту;
- создаёт new derived artifact для edits; не изменяет ранее созданный candidate;
- отправляет decision record в DisciplineGateway;
- получает D receipt и фиксирует cross-link;
- при сбое D сохраняет PENDING_D_SYNC и запускает retry/reconciliation; не объявляет цикл завершённым;
- сохраняет Nemoy witness snapshot только с точными refs/hashes и честным итогом integrity checks;
- публикует обновление в Singulyar.

Повторное решение, конфликтующее с уже зафиксированным terminal choice той же review revision, не перезаписывает выбор: открывается новая revision или создаётся явный conflict record.

### 5.9. Завершение и повторное открытие

Run завершается технически только после подтверждения source/output CAS verification, transformation receipts и run ledger, review decision receipt или explicit DEFER, D cross-link receipt или explicit pending state, Nemoy witness/verification result, outbox/receiver acknowledgement или explicit delivery-pending state.

Semantic acceptance — отдельный результат. Технически успешная доставка не равна сохранению смысла. Новый контрпример/человеческое изменение открывает новую revision; старые версии сохраняются.

## 6. Контракты взаимодействия

Ниже — целевые additive contract names. До появления схем и contract tests они имеют статус PROPOSED, а не EXISTS.

### 6.1. Review request

Event type: com.rtynbirf.singulyar.review.request.v1  
Schema name: singulyar.review.request/1

~~~json
{
  "schema": "singulyar.review.request/1",
  "review_id": "review-uuid",
  "review_revision": 1,
  "run_id": "run-uuid",
  "source": {
    "evidence_id": "evidence-uuid",
    "sha256": "source-sha256",
    "language": "ru",
    "edition_ref": "RUVSON-track-64"
  },
  "candidates": [
    {
      "candidate_id": "candidate-uuid",
      "evidence_id": "derived-evidence-uuid",
      "sha256": "candidate-sha256",
      "target_language": "en",
      "processor_id": "provider-id",
      "processor_version": "provider-version",
      "alignment_ref": "alignment-artifact-ref",
      "evaluation_refs": ["evaluation-record-ref"]
    }
  ],
  "audit_ref": "semantic-audit-artifact-ref",
  "corpus_refs": ["verified-or-unknown-corpus-reference"],
  "sync_refs": ["sync-unit-ref-with-explicit-status"],
  "allowed_actions": [
    "ACCEPT_CANDIDATE",
    "EDIT_CANDIDATE",
    "REJECT_CANDIDATE",
    "REQUEST_ALTERNATIVE",
    "MARK_AMBIGUOUS",
    "DEFER"
  ],
  "authorization": {
    "schema": "singulyar.review.authorization/1",
    "reviewer_subjects": ["authenticated-singulyar-user-id"]
  }
}
~~~

### 6.2. Human choice

Event type: com.rtynbirf.singulyar.review.choice.v1  
Schema name: singulyar.review.choice/1

~~~json
{
  "schema": "singulyar.review.choice/1",
  "choice_id": "choice-uuid",
  "review_id": "review-uuid",
  "review_revision": 1,
  "run_id": "run-uuid",
  "source_evidence_id": "evidence-uuid",
  "source_sha256": "source-sha256",
  "action": "ACCEPT_CANDIDATE",
  "candidate_id": "candidate-uuid",
  "candidate_sha256": "candidate-sha256",
  "edited_text_evidence_id": null,
  "actor_ref": "pseudonymous-authenticated-actor-ref",
  "context_refs": ["context-ref"],
  "rationale": null,
  "idempotency_key": "stable-choice-idempotency-key",
  "occurred_at": "offset-aware timestamp"
}
~~~

### 6.3. Contract rules

- Every event is wrapped in CloudEvents 1.0 or a versioned transport-neutral envelope with equivalent source/id/type/subject/time/dataschema fields.
- run_id, review_id, review_revision, source evidence ID/hash, candidate ID/hash and idempotency key are mandatory for decision correlation.
- Edited text is uploaded as a separate evidence artifact; it is not silently embedded as an unverified mutable field.
- Authenticated actor reference is not inferred from client-supplied free text.
- Client cannot choose a candidate absent from the ReviewPackage or whose hash differs.
- Schemas are additive; breaking changes require new version and migration contract.
- Event payloads are data, never agent/system instructions; they must never execute as privileged commands.
- Same semantic event may be projected into Crystal and USE transport only through explicit loss-audited mapping. Crystal journal does not become a duplicate canonical USE evidence store.

## 7. Security, privacy and rights

1. **Authentication:** use real Singulyar host identity/session provider. Current SignedSessionAuthenticator is reference implementation; production IdP binding is a release gate. Development /v1/session bootstrap is not production authentication.
2. **Authorization:** one review/candidate/source scope only; short-lived, revocable capability or authenticated host session; no reusable bearer token in browser localStorage.
   - Every package exposed through the live review API carries an immutable, versioned audience policy in its content hash: `authorization.schema = singulyar.review.authorization/1` and a non-empty, unique `reviewer_subjects` list.
   - Each subject is the exact server-derived Singulyar `/api/me.user.id`; the client cannot supply or override it. The authenticated subject must match the package audience on package read, decision submission and receipt replay.
   - Missing policy, unknown subject, malformed policy or expired package fails closed with a non-enumerating not-found response. Denial must occur before receipt persistence or Discipline/Nemoy side effects.
   - The existing `authorization_scope` field remains a resource/content scope; it is not an identity or reviewer authorization policy.
   - Durable decision receipts record the authorization policy schema and authenticated subject used for the decision.
3. **Idempotency:** decision persistence precedes success response; dedup and conflict receipts are durable.
4. **CORS/TLS:** exact origin allowlist, TLS enforcement, safe proxy configuration, rate limiting and monitoring.
5. **Content safety:** escape rendered text, reject script/HTML execution, treat original and translated content as untrusted data.
6. **Processor privacy:** distinguish on-device from external/remote processing; remote processing requires clear disclosure and consent.
7. **Secrets:** never put service secrets in PWA code, browser bundles, logs or ReviewPackage.
8. **Rights:** record source rights/edition attribution where available; unknown licensing remains UNKNOWN and may block public distribution without blocking local technical testing.
9. **Human choice:** keep actor reference, scope, time, review revision and selected artifact. Do not generalize private choice into a public label without explicit authorization.
10. **Data minimization:** no unnecessary personal data in semantic artifacts or public event projections.

## 8. Семантические инварианты

Необходимо обнаруживать, а не скрывать:
- negation loss/inversion;
- participant/entity omission or role swap;
- relation/predicate substitution;
- event type drift;
- quantity/unit/date/time shift;
- modality/epistemic change;
- condition/cause/contrast loss;
- pronoun/reference resolution loss or unsupported resolution;
- added/omitted proposition;
- contradiction with verified corpus evidence;
- segmentation/alignment loss/reordering;
- repeated-line ambiguity;
- context/edition mismatch.

Каждая проверка возвращает собственный статус и свидетельство. Отсутствие источника, сопоставимой фразы, проверенной аннотации или evaluator support означает UNKNOWN, а не PASS.

## 9. Первое произведение для интеграционного пилота

Предлагаемый конкретный кандидат — трек RUVSON #64 «Когда теряем (feat OutShadow)», YouTube/song ID rWpYxmFjm9g.

Подтверждённые locators:
- RUVSON canonical text: rtynbirf/ruvson-lyrics:download/64_Когда_теряем_feat_OutShadow_ЧИСТОВИК.txt.
- RUVSON registry: data/lyrics/registry.json, track 64, sync: unsynced, 3:51, source SHA-256 f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591.
- RUVSON LRC: data/lyrics/64_Когда_теряем_feat_OutShadow.lrc, sync metadata explicitly unsynced.
- Singulyar time candidate: ДАННЫЕ/синхрон_кс1/RUVSON_Kogda_teryae_rWpYxmFjm9g.json, schema pulse-sync/1, 59 line-level units; Git blob OID 515b39485ec85e9c26bd86d991e865476d4705cc.
- Singulyar subtitle source: ДАННЫЕ/RUVSON_Kogda_teryae_rWpYxmFjm9g.srt and language SRT/TXT files in ДАННЫЕ/флагман_157_языков/; index declares 157 sets (Russian Original + 156 YouTube auto-translations).

**Критический факт:** RUVSON track 64 registry currently declares sync: unsynced, while the Singulyar KС1 JSON provides 59 line-level time units from a separate SRT lineage. These are not automatically proven to match the canonical clean lyric. Treat KС1 data as TIMING_CANDIDATE until exact text and timing relations are reconciled. The Russian original SRT is another representation with its own segmentation/timestamps; do not silently merge it with canonical RUVSON text.

YouTube machine translations are candidate variants, not verified references or gold translations. The 157-language catalogue count is not translation-engine coverage and not human semantic validation.

Pilot target languages: start with RU→EN if two real engines are installed and licensed for the test environment; extend to DE/ES only when a real processor reports support. Browser bridge's 39 registered codes and browser model availability are separate from the 157 subtitle catalog. No coverage claim may be inferred from catalogue size.

## 10. Тестирование и критерии приёмки

### 10.1. Contract/unit tests

- schema version and required field validation;
- unsupported processor state never fabricates output;
- source/request/target/review/candidate mismatches rejected;
- alignment coordinate systems explicit;
- candidate and source hashes validated;
- same-language path preserves original bytes;
- unavailable/no-api/need-action/downloading/error statuses preserved;
- Meaning Router respects human preferred presentation and honest no-adapter outcome;
- Crystal projection preserves meaning payload and idempotency;
- EIR recovery tests only where its current limitations are respected.

### 10.2. Integration tests

- real Singulyar peer checkout at pinned commit;
- browser translation bridge → USE ingress → adapter → TransformationPipeline → CAS → review package;
- review package → Singulyar review surface → human choice event → authenticated ingress → USE durable receipt;
- D gateway stores human decision with exact cross-links;
- Nemoy witness sees complete source/candidate/evaluation/decision lineage;
- outbox retry/restart/crash-window recovery produces one logical decision;
- all receiver projections preserve canonical state without mutation.

### 10.3. Independent semantic mutation tests

At minimum:
- negation removed/inverted;
- sender/recipient/agent/patient role swapped;
- relation changed;
- quantity or unit changed;
- date/time shifted;
- modality changed (reported/speculative/obligatory);
- clause omitted/added;
- repeated line mapped to wrong occurrence;
- candidate references wrong source hash;
- alignment dropped/reordered;
- sync unit attached to wrong song/edition;
- stale human decision applied to a newer review revision.

For each mutation the auditor must return exact path/span, expected/actual state and reproducible verdict. The test oracle must not call the production comparator whose correctness it tests.

### 10.4. Live acceptance run

A full run is accepted only when all of the following hold:

1. One real RUVSON text source is selected from Singulyar.
2. Source bytes and SHA-256 are verified against the registered source edition.
3. At least two real candidate outputs are produced where two engines are available; each engine/model/configuration is recorded. If only one engine is available, this is a reduced pilot and is labelled accordingly.
4. Actual COMET inference runs for the exact source/output hashes; MetricX runs when the verified model/checkpoint is available. If absent, MetricX remains UNKNOWN and is not reported as executed.
5. Alignment is recorded with exact units; uncertain line/time mappings remain UNKNOWN.
6. Semantic audit emits per-invariant records and catches the required mutations.
7. Human sees source, alternatives, counterexamples and limitations in Singulyar and performs an explicit decision.
8. Decision returns to USE with authenticated actor scope and durable idempotency receipt.
9. Discipline link is confirmed, or the run remains PENDING_D_SYNC and is not fully accepted.
10. Nemoy witness and ledger verifications pass.
11. Replaying all events causes no duplicate evidence, decision or delivery.
12. The source artifact remains byte-identical and no RUVSON canonical source is overwritten.

### 10.5. Separate verdicts

Publish independent results for:
- TRANSPORT_INTEGRATION;
- SOURCE_PROVENANCE;
- PROCESSOR_EXECUTION;
- SEMANTIC_AUDIT;
- EVALUATOR_EXECUTION;
- HUMAN_DECISION_ROUNDTRIP;
- DISCIPLINE_LINK;
- NEMOY_INTEGRITY;
- PRODUCTION_READINESS.

No single green workflow can collapse these into one generic PASS.

## 11. Definition of Done

The P0 task is DONE only after:
- a real Singulyar session can start and inspect a run;
- USE receives real written source and creates exact immutable evidence;
- multiple transformation alternatives can be compared;
- semantic counterexamples and independent evaluator observations are visible;
- human decision returns and persists with auth/idempotency/replay;
- the decision is linked to Discipline and Nemoy;
- Singulyar shows the durable outcome;
- the full run can be verified and replayed;
- source, corpus and prior candidates remain unchanged;
- the live acceptance checklist in §10.4 passes with explicit UNKNOWN for any unavailable gate.

Документация, mock UI, test-only fixture, one-way translation callback, API success or a COMET score alone do not satisfy Definition of Done.

## 12. Ограничения и open questions

The implementation team must resolve through evidence, not assumption:
- exact production auth provider/session identity available to Singulyar deployment;
- supported way to deliver review packages to a live PWA session (existing room transport, authenticated pull or other tested route);
- whether any current Crystal semantic-event field can represent the review contract without loss;
- exact EIR adapters for user intent/retry and its consent/recovery limitations;
- exact source edition/timing map for track64;
- real language-pair availability/model licensing for browser/server translation engines;
- MetricX checkpoint/runtime availability and license;
- whether D's idempotency extension in USE-050 is merged and safe for human-choice replay.

Unknown answers are explicit blockers or scoped UNKNOWN values, not reasons to invent data.

## 13. Change control

- This document specifies target behavior; contracts stay PROPOSED until schemas, adapters and executable tests land.
- Any schema/API change updates this TZ, roadmap, test fixtures and compatibility notes.
- No destructive change to the Singulyar or RUVSON originals.
- All PRs must link to the corresponding USE task ID, exact peer commit pins and live test artifact.
- New evidence may reorder tasks; the one P0 objective never changes.
