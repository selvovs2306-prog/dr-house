# Dr. House — движок рассуждений (роль B)

## Контекст

Хакатон, челлендж #2 «Dr. House is live!». Команда из 4 человек, ~24 часа.
Задача челленджа: система находит скрытую первопричину симптомов, когда очевидный
диагноз неверен, работает с шумными / неполными / ложными данными и показывает
пошаговую цепочку доказательств.

Критерии судей:
- точность нахождения скрытой причины — 35%
- преодоление bias и работа с гипотезами — 25%
- объяснимость и цепочка рассуждений — 20%
- техническое исполнение — 20%

Мы выбрали медицинский домен. Данные только синтетические. Позиционирование:
поддержка решений врача, не медицинское изделие.

Полный план команды: https://claude.ai/artifact/9t1CfsByFjsxy6iQ847B9m

### Роли
- **A** — пишет пациентов (`cases/*.json`) и справочник болезней/лекарств (`kb/`).
- **B (я, этот репозиторий / папка `engine/`)** — движок: проверяет гипотезы, считает баллы, строит цепочку доказательств.
- **C** — LLM (текст → симптомы, генерация гипотез, человеческое объяснение) и сервер FastAPI.
- **D** — интерфейс (доска гипотез) и питч.

## Главный принцип

**Движок — обычный детерминированный Python, без LLM и без сети.**
LLM у C только предлагает гипотезы и пересказывает результат. Баллы, противоречия
и вердикт считает этот код. Одинаковый вход → одинаковый выход.

## Эталонный пример (на нём всё проверяем)

Учащённое сердцебиение, затуманенное зрение, небольшая температура, покрасневшая
сухая кожа, спутанность сознания. Врачи думают: вирусная инфекция или аритмия.
Лечение не помогает.

Скрытая причина: за 2 дня до симптомов назначены глазные капли с атропином →
системное всасывание → **антихолинергическое отравление**. Пациент сам про капли
не сказал (не посчитал их «лекарством») — данные из аптеки противоречат его словам.

Движок должен:
1. Найти, что аритмия не объясняет температуру, сухую кожу и зрение; вирус не
   объясняет зрение и сухую кожу; лечение обоих не помогло.
2. Найти лекарство, начатое за 1–7 дней до начала симптомов, и по справочнику
   связать его с антихолинергическим синдромом.
3. Заметить противоречие «пациент: новых лекарств нет» vs «аптека: атропин».
4. Поставить антихолинергическое отравление на 1-е место и объяснить почему.

**Сценарий демо:** без аптечных записей отравление НЕ должно быть на 1-м месте
(у токсического синдрома нет найденной причины). После добавления аптечной записи
(`hidden_findings`) — выходит на 1-е место.

## Структура проекта

```
cases/            # пациенты (JSON), пишет A
cases/blind/      # слепые пациенты от C — НЕ подгонять под них веса
kb/diseases.json  # справочник болезней
kb/drugs.json     # лекарство → какие синдромы может вызвать
engine/
  __init__.py
  loader.py       # загрузка case + kb, валидация полей
  findings.py     # отклонения от нормы, онсет симптомов, надёжность источников
  scoring.py      # оценка гипотез
  temporal.py     # поиск экспозиций (лекарства и т.п.) в окне до онсета
  conflicts.py    # противоречия между источниками
  next_test.py    # что проверить дальше
  diagnose.py     # diagnose(case, kb, hypotheses=None) -> dict (контракт ниже)
  vocab.py        # known_codes / known_diseases / unknown_codes — списки для LLM у C
  causal.py       # первопричина: болезнь → болезнь (can_be_caused_by)
tests/            # unit-тесты на tests/fixtures/kb/, демо-тесты на настоящем kb/
evaluate.py       # прогон всех кейсов, топ-1 / топ-3 точность
perturb.py        # «испорченные» копии кейсов для evaluate.py
sensitivity.py    # устойчивость к весам (только cases/) → docs/SENSITIVITY.md
kb/labels.json      # названия кодов en / sk для интерфейса (движок не читает)
api/                # роль C: сервер FastAPI поверх движка (store.py — логика, main.py — адреса)
  llm.py            # LLM (OpenAI-совместимый API, настройки в .env): текст → коды, пересказ
  textparse.py      # запасной разбор текста без LLM: словарь из kb + синонимы + отрицания
  medparse.py       # лекарства и воздействия из текста с датой начала (без LLM)
  clinparse.py      # предполагаемый диагноз и прошлое лечение из текста (без LLM)
ui/                 # роль D: интерфейс Streamlit (backend.py — store напрямую или HTTP)
docs/
  ROLE_A_GUIDE.md   # что и в каком формате пишет A
  ENGINE_API.md     # как C подключает движок, адреса сервера
  examples/         # готовые ответы движка
README.md           # как запустить всё вместе
```

Python 3.11+, зависимости минимальные: стандартная библиотека + pytest.
Никаких pandas, если без них можно.

## Контракт: пациент (вход)

```json
{
  "id": "atropine_01",
  "anchor_diagnosis": "viral_infection",
  "ground_truth": "anticholinergic_toxicity",
  "patient": {"age": 68, "sex": "F"},
  "symptom_onset": "2026-11-12",
  "findings": [
    {"id": "f1", "type": "symptom", "code": "tachycardia",      "source": "exam",    "reliability": 0.9},
    {"id": "f2", "type": "symptom", "code": "blurred_vision",   "source": "patient", "reliability": 0.7},
    {"id": "f3", "type": "symptom", "code": "fever",            "value": 37.9, "unit": "C", "source": "exam", "reliability": 0.9},
    {"id": "f4", "type": "symptom", "code": "dry_flushed_skin", "source": "exam",    "reliability": 0.9},
    {"id": "f5", "type": "symptom", "code": "confusion",        "source": "exam",    "reliability": 0.85},
    {"id": "f6", "type": "history", "code": "denies_new_medications", "source": "patient", "reliability": 0.6}
  ],
  "medications": [],
  "treatments": [
    {"for": "viral_infection", "name": "symptomatic", "outcome": "no_effect"},
    {"for": "arrhythmia",      "name": "rate_control", "outcome": "no_effect"}
  ],
  "hidden_findings": [
    {"id": "m1", "type": "medication", "name": "atropine_eye_drops", "start": "2026-11-10", "source": "pharmacy", "reliability": 0.95}
  ]
}
```

- `ground_truth` читает ТОЛЬКО `evaluate.py`. Движок его никогда не трогает.
- `hidden_findings` — данные, которые «приходят» по кнопке в демо
  (`POST /cases/{id}/add-finding` у C). Элемент с `type: "medication"` при
  добавлении попадает в `medications`, `type: "exposure"` — в `exposures`.
- `exposures` (необязательно) — не-лекарственные воздействия (курение, пыль), формат
  как у `medications`. Дают экспозиции, но не противоречат `denies_new_medications`.
- Нормальный результат: `{"code": "hba1c", "normal": true}` или код `normal_hba1c`.
- Отсутствующий признак: `{"code": "diaphoresis", "present": false}` — «потливости нет».
  Ожидаемый болезнью (typical) → слабый довод против (zeta=0.5), из `confirm` → сильный
  (beta); из `against` → объясняется болезнью.
- `reliability` 0..1: лаборатория/аптека > осмотр > слова пациента.

## Контракт: справочник (согласовать с A)

`kb/diseases.json`:
```json
{
  "anticholinergic_toxicity": {
    "prior": "rare",
    "requires_exposure": true,
    "typical": ["tachycardia", "blurred_vision", "mydriasis", "fever", "dry_flushed_skin", "confusion", "urinary_retention"],
    "against": ["diaphoresis"],
    "confirm": ["mydriasis", "urinary_retention"]
  },
  "viral_infection": {
    "prior": "common",
    "requires_exposure": false,
    "typical": ["fever", "fatigue", "myalgia", "tachycardia"],
    "against": [],
    "confirm": ["crp"]
  },
  "arrhythmia": {
    "prior": "common",
    "requires_exposure": false,
    "typical": ["tachycardia", "palpitations", "dizziness"],
    "against": [],
    "confirm": ["ecg"]
  }
}
```

`kb/drugs.json`:
```json
{
  "atropine_eye_drops": {"causes": ["anticholinergic_toxicity"]}
}
```

Окно экспозиции: окно лекарства `"window": {"min_days": 14, "max_days": 60}`, или окно
пары в `causes`: `{"disease": "...", "min_days": 0, "max_days": 180}` (приоритет у пары),
иначе по умолчанию 1–7 дней до онсета. `max_days: null` — без верхней границы.
Не-лекарственные воздействия (курение, пыль) — в `kb/exposures.json`, тот же формат.

Первопричина: у болезни-последствия `"can_be_caused_by": ["type_2_diabetes_mellitus"]`.
Если у первопричины 2 независимых довода (2 разных положительных теста из её `confirm`
или тест + найденная причина-лекарство), она объясняет и находки последствия
(`engine/causal.py`); при одном доводе — строка «a second confirm test or a known cause is needed»; якорь-последствие получает строку «consequence, not
the root cause».

Настоящий справочник теперь пишет A (`kb/`). Заглушка выше заморожена в
`tests/fixtures/kb/` — на ней работают unit-тесты; приёмочные демо-тесты
(`tests/test_demo_atropine.py`) идут на настоящем `kb/`. Медицинские факты проверяет A по
источникам; не добавлять «медицину» из головы в настоящий справочник.

## Контракт: ответ движка (выход `diagnose`)

Версия 2 (финальная на сейчас). Пример — атропин после раскрытия аптеки
(`python -m engine cases/atropine_01.json --reveal`):

```json
{
  "case_id": "atropine_01",
  "anchor": {
    "disease": "viral_infection",
    "verdict": "rejected",
    "rank": 2,
    "unexplained": ["f2", "f4", "f5"],
    "contradicts": [],
    "treatment_failed": true
  },
  "hypotheses": [
    {
      "disease": "anticholinergic_toxicity",
      "score": 0.993,
      "explains": ["f1", "f2", "f3", "f4", "f5"],
      "contradicts": [],
      "unexplained": [],
      "exposures": ["m1"],
      "missing_exposure": false,
      "evidence_chain": [
        "atropine_eye_drops started 2026-11-10 (source: pharmacy), symptoms since 2026-11-12 — 2 days later",
        "According to the KB, atropine_eye_drops causes anticholinergic_toxicity",
        "anticholinergic_toxicity explains 5 of 5 abnormal findings: tachycardia, blurred_vision, fever 37.9C, dry_flushed_skin, confusion",
        "Anchor diagnosis viral_infection does not explain blurred_vision, dry_flushed_skin, confusion; its treatment had no effect → rejected"
      ]
    }
  ],
  "unscored": [],
  "conflicts": [
    {"between": ["f6", "m1"], "note": "Patient denies new medications, but source pharmacy reports atropine_eye_drops since 2026-11-10", "effect": "reliability of patient statements (source: patient) reduced x0.5"}
  ],
  "next_best_test": {
    "kind": "test",
    "code": "mydriasis",
    "separates": ["anticholinergic_toxicity", "viral_infection"],
    "reason": "mydriasis is expected in anticholinergic_toxicity but not in viral_infection"
  }
}
```

Поля:
- `anchor` — `null`, если в кейсе нет `anchor_diagnosis`.
  - `verdict`: `supported` (на 1-м месте и всё объясняет) / `doubtful` (на 1-м,
    но есть необъяснённое, противоречия или лечение не помогло) / `rejected`
    (не на 1-м) / `unknown` (нет в справочнике).
  - `rank` — место якоря (с 1), `null` при `unknown`.
  - `treatment_failed` — было лечение якоря с `outcome: "no_effect"`.
- `hypotheses` — отсортированы по `score` убыв., `score` 0..1 (softmax, сумма 1).
  - `missing_exposure: true` — болезнь требует экспозиции (лекарство), а её не нашли;
    такая гипотеза не может быть выше лучшей «обычной».
  - строка про якорь добавляется в `evidence_chain` лидера.
- `unscored` — гипотезы, которых нет в справочнике (от C или якорь):
  `[{"disease": "...", "reason": "not in KB: ..."}]`. Их нечем оценить, но они не теряются.
  Сервер (не движок) добавляет сюда предложения LLM: `"source": "llm"`, `label`, `reason`.
- `next_best_test` — `null` или `{kind, code, separates, reason}`:
  - `kind: "records"`, `code: "medication_records"` — в топ-3 есть гипотеза с
    `missing_exposure`, которая объясняет находки не хуже лидера → «запросить данные
    о лекарствах (pharmacy / EHR)». Приоритетнее теста. В демо это повод нажать
    кнопку добавления аптечной записи;
  - `kind: "test"` — признак/анализ, который различает две лучшие гипотезы.

`explanation_text` добавляет C, не движок.

## Алгоритм (первая версия, потом тюнить)

Для каждой гипотезы `h` из списка (если список не передан — все болезни kb):

1. `explains` = отклонения, чей `code` в `kb[h].typical` или `kb[h].confirm`.
2. `contradicts` = находки, чей `code` в `kb[h].against`; нормальный результат теста
   из `confirm`; нормальный результат, записанный в `against` как `normal_<code>`.
3. `unexplained` = аномальные находки (симптомы, отклонения анализов), не попавшие в `explains`.
4. `exposures` = лекарства и воздействия (`medications` + `exposures`), у которых
   `kb_drugs[name].causes` содержит `h` и `start` попал в окно этой пары
   (по умолчанию `[onset − 7 дней, onset − 1 день]`).
5. Балл:
   ```
   raw = Σ rel(f) по explains
       − α · Σ rel(f) по unexplained
       − β · Σ rel(f) по contradicts
       + γ · (есть exposure)
       − δ · (есть treatment для h с outcome "no_effect")
       − ε · (requires_exposure и exposures пуст)
       + prior_bonus(kb[h].prior)
   ```
   Стартовые веса: α=0.5, β=1.0, γ=1.5, δ=1.0, ε=1.5, prior common=+0.5, rare=0.
   Дополнительно: ζ=0.5 — отсутствующий признак (`present: false`); rule_out=3.0 —
   нормальный результат исключающего теста (`normal_bp_repeated`, нормальный `hba1c`);
   температура softmax T=2.0 (только мягче проценты, порядок не меняется).
   Устойчивость к весам: `python sensitivity.py` (каждый вес ×0.5…×2).
   Нормализовать в 0..1 (например, softmax по гипотезам).
   Перед нормализацией: гипотеза с `requires_exposure` без найденной экспозиции
   ограничивается баллом «лучшая обычная гипотеза − 0.5» (`apply_exposure_gate`).
6. Якорь (`anchor_diagnosis`) оценивается так же; вердикт — см. контракт ответа
   (`supported` / `doubtful` / `rejected` / `unknown`).
7. Противоречия: находка `denies_new_medications` (source patient) при непустых
   `medications` → conflict; надёжность находок с `source: "patient"` умножить на 0.5
   и пересчитать.
8. `next_best_test`: сначала `records` (см. контракт), иначе среди `confirm` / `typical`
   двух лучших гипотез — код, который есть у одной и нет у другой и ещё не наблюдался.
9. Каждый шаг, повлиявший на балл, пишет строку в `evidence_chain` (по-английски,
   конкретно: какие факты, какие даты).

## Состояние проекта (обновлено 2026-11-29)

**Всё из исходного плана сделано** (движок, окна, противоречия, якорь, next_best_test,
evaluate, тюнинг заменён анализом устойчивости). Сверх плана: отрицания `present:false`,
исключающие нормальные анализы (`rule_out`), первопричина `can_be_caused_by`, температура
softmax, сервер `api/`, LLM, интерфейс D, записка врача с лекарствами и датами.

Цифры (20 пациентов в `cases/`, `docs/RESULTS.md`): **100% на 1-м месте**; якорь неверный
отвергнут 17/17, верный сохранён 3/3, спрятанную причину дождался 5/5, после скрытых данных 14/14;
слепые (`cases/blind/`, 3 шт.) — 67% top-1, 100% top-3; 6 из 8 весов не влияют
(`docs/SENSITIVITY.md`). 175 тестов (`python -m pytest`, включая `ui/tests`).

Где что: `docs/FEATURES.md` — обзор для команды; `docs/DEVPOST.md` — тексты для Devpost;
`docs/tasks/ROLE_*.md` — задачи ролей (для A — `ROLE_A_NEXT.md`); `docs/ENGINE_API.md`.

**LLM:** PERUN (`https://api.telit-hackathon2026.com/v1`, модель `gpt-oss-120b`), ключ только
в локальном `.env` (в git не попадает, образец `.env.example`). Для демо лучше ключ команды
`Spica/app` со страницы start.telit-hackathon2026.com. Без `.env` всё работает без LLM.

**Команда:** A — данные; LLM-задачи C сделаны B (код C из `api/Api_new` не вошёл, взяты
идеи); D — интерфейс и питч. Пользователь — роль B и лид команды: объяснять по-русски,
простыми словами, git — пошагово.

### Открытые вопросы
- ~~`atropine_10` vs `atropine_03`~~ — решено правилом первопричины: нужно **2 независимых
  довода** (2 разных положительных теста из `confirm` или тест + найденная причина;
  `Weights.root_cause_min_confirm = 2`). В `_03` два анализа → диабет, в `_10` один → почки.
- `hypertension ↔ chronic_kidney_disease` ссылаются друг на друга в `can_be_caused_by`.
- `blind_01`: атропин начат за 5 дней, окно 1–4 — ловушка или ошибка C.
- Перед сдачей: репозиторий публичный, ключ `Spica/app` в `.env` на демо-машине,
  репетиция без интернета, запасное видео (D).

### Что можно добавить (предложено, по приоритету)
1. ~~Записка врача → лечение и якорь~~ — **сделано** (`api/clinparse.py` + LLM): «suspected
   viral infection» → `anchor_diagnosis`, «antibiotics didn't help» → `treatments`.
2. ~~Значок первопричины в UI~~ — отложено: лидер и так выделен, связь видна в цепочке.
3. **Общие противоречия отрицаний**: `denies_smoking` vs курение из EHR и т.п. (сейчас
   только `denies_new_medications` vs лекарство).
4. Ещё контрольные пациенты (гипертония, ХОБЛ) и `kb/SOURCES.md` — A.

## Правила для Claude Code

- Никаких вызовов LLM / сети внутри `engine/`.
- Не читать `ground_truth` нигде, кроме `evaluate.py`.
- Не подгонять веса под `cases/blind/`.
- Формат ответа менять только вместе с командой (от него зависят C и D).
- Функции чистые и маленькие, у каждой — тест.
- **Язык: всё, кроме комментариев, — на английском** (хакатон в Словакии):
  `evidence_chain`, `note`/`effect` в conflicts, сообщения об ошибках, help CLI,
  имена, данные. Сообщения `evidence_chain` — с конкретными фактами и датами.
- Термины (коды симптомов, болезней, лекарств, источников) — как в данных
  (`tachycardia`, `anticholinergic_toxicity`).
- Комментарии и docstring в коде — на двух языках: русский и английский.
- После любых изменений данных (`cases/`, `kb/`): `python -m pytest` и
  `python evaluate.py --markdown docs/RESULTS.md`; при новых пациентах — и `sensitivity.py`.
- `atropine_01` — эталонный демо-случай (атропиновые капли): не менять по смыслу.
- LLM только на входе и выходе: коды проверяются по справочнику, **даты считает код**
  (`api/medparse.py`), пересказ, где лидер не совпадает с движком, отбрасывается.
- Данные от A приходят в новых форматах — поддерживать в движке (окна `window` и словарь
  `causes`, `present`, `normal_*`), а не ломать загрузку; дубли пациентов удалять.
- Ключ API никогда не в git (`.env` в `.gitignore`); перед коммитом проверять индекс.
- Коммитить и пушить только по просьбе пользователя.
