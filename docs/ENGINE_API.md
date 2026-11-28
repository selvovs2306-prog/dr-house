# Движок для роли C: как подключить

Инструкция для C (LLM + сервер FastAPI). Движок — обычная библиотека на Python:
вы её **импортируете и вызываете функции**. Сети, файлов-посредников и LLM внутри
движка нет. Одинаковый вход → одинаковый ответ.

**Сервер уже подключён к движку:** [`api/`](../api/) (адреса — `api/main.py`,
логика — `api/store.py`). Осталось дописать LLM-части: в `api/store.py` они помечены
`LLM HOOK` (разбор текста `parse_text`, пересказ `explain`, генерация гипотез).

```powershell
pip install -r api/requirements.txt
```

```powershell
uvicorn api.main:app --reload
```

Список адресов с кнопками «попробовать»: http://localhost:8000/docs

| Адрес | Что делает |
|---|---|
| `GET /cases` | Список пациентов демо |
| `GET /cases/{id}/board` · `POST /diagnose {"case_id"}` | Экран доски: `case`, `result`, `previous_scores`, `warnings`, `explanation_text` |
| `POST /cases/{id}/add-finding` | Кнопка демо: `{"finding_id": "m1"}`, `{"ids": [...]}` или пусто (всё) |
| `POST /cases/{id}/reset` | Начать демо заново |
| `POST /diagnose/custom` | Пациент из текста: `{"case": {...}, "hypotheses": [...]}` |
| `POST /parse-text` | Текст врача → находки (пока по ключевым словам) |
| `GET /vocabulary?lang=sk` | Коды, болезни, лекарства и названия — для LLM |

Интерфейс D (`ui/`) по умолчанию вызывает те же функции `api/store.py` напрямую,
без HTTP. Чтобы он ходил на сервер: `$env:DR_HOUSE_API_URL = "http://127.0.0.1:8000"`.

---

## 1. Что импортировать

```python
from engine import (
    load_kb, load_case,              # загрузка справочника и пациента из файлов
    prepare_case,                    # проверка пациента, собранного из текста
    diagnose,                        # главная функция: оценка гипотез
    reveal_hidden, public_case,      # кнопка демо и безопасная копия для интерфейса
    known_codes, known_diseases, known_exposures,   # списки для LLM
    unknown_codes, unknown_exposures,               # поиск опечаток LLM
    ValidationError,                 # ошибка формата пациента
)
```

Зависимостей у движка нет (только стандартная библиотека Python 3.11+). FastAPI
нужен только серверу.

## 2. Функции

| Функция | Принимает | Возвращает | Зачем |
|---|---|---|---|
| `load_kb("kb")` | папку справочника | `kb` (dict) | Один раз при старте сервера |
| `load_case(path)` | путь к `cases/*.json` | пациент (dict) | Пациенты для демо |
| `prepare_case(case)` | пациент-dict | проверенная копия | Пациент, которого **вы собрали сами** из текста врача. При ошибке — `ValidationError` с понятным текстом |
| `diagnose(case, kb, hypotheses=None)` | пациент, справочник, список болезней от LLM (можно не передавать — тогда все болезни справочника) | результат (dict) | Главное. Формат — в `CLAUDE.md`, раздел «Контракт: ответ движка» |
| `reveal_hidden(case, finding_ids=None)` | пациент, какие скрытые данные раскрыть (`None` — все) | новая копия пациента | Кнопка «добавить аптечные данные» |
| `public_case(case)` | пациент | копия **без** `ground_truth` и без скрытых данных, плюс `hidden_available` | То, что можно отдать в интерфейс D |
| `known_codes(kb)` | справочник | список кодов находок | Дать LLM: «переводи симптомы только в эти коды» |
| `known_diseases(kb)` | справочник | список болезней | Дать LLM: «гипотезы выбирай только отсюда» |
| `known_exposures(kb)` | справочник | список лекарств и воздействий | Дать LLM для разбора лекарств |
| `unknown_codes(case, kb)` | пациент, справочник | коды, которых нет в справочнике | Поймать опечатку LLM (`dry_skin` вместо `dry_flushed_skin`) |
| `unknown_exposures(case, kb)` | пациент, справочник | лекарства, которых нет в справочнике | То же для лекарств |

Все функции **ничего не меняют** во входных данных: возвращают новые копии.

## 3. Что делает C, шаг за шагом

### Демо на готовом пациенте

```python
kb = load_kb("kb")
case = load_case("cases/atropine_01.json")

result = diagnose(case, kb)                      # первый экран
case = reveal_hidden(case, {"m1"})               # нажали кнопку
result = diagnose(case, kb)                      # второй экран

send_to_ui = {"case": public_case(case), "result": result}
```

В примере сервера уже есть всё нужное:
- `GET /cases` — список пациентов;
- `GET /cases/{id}` — текущий экран;
- `POST /cases/{id}/add-finding` — кнопка, тело `{"ids": ["m1"]}` или пустое;
- `POST /cases/{id}/reset` — начать демо заново.

### Пациент из текста врача (LLM)

1. Получить списки для LLM: `known_codes(kb)`, `known_diseases(kb)`.
2. LLM превращает текст в находки — **строго в таком формате** (поля обязательны):
   ```json
   {"id": "f1", "type": "symptom", "code": "tachycardia", "source": "patient", "reliability": 0.6}
   ```
   - `type`: `symptom` / `sign` / `lab` / `history`;
   - `source`: `patient` / `exam` / `lab` / `pharmacy` / `ehr`;
   - `reliability`: число 0..1 (слова пациента 0.5–0.7, осмотр 0.8–0.9, анализы 0.9+);
   - нормальный анализ: добавить `"normal": true`.
3. Собрать пациента: `{"id": ..., "symptom_onset": "YYYY-MM-DD", "findings": [...]}`.
   Лекарства — в `medications`: `{"id": "m1", "name": "<из known_exposures>", "start": "YYYY-MM-DD", "source": "patient"}`.
4. Проверить: `unknown_codes(case, kb)`. Если список не пуст, LLM ошиблась с кодом:
   попросить её исправить или показать предупреждение.
5. LLM предлагает гипотезы (только из `known_diseases`), затем
   `diagnose(case, kb, hypotheses=[...])`. Если LLM всё же придумала болезнь не из
   списка, движок не упадёт, а вернёт её в `result["unscored"]`.
6. При ошибке формата `diagnose` бросает `ValidationError`. В примере сервера это
   превращается в ответ 422 с текстом, например `findings[0]: missing 'code'`.

### Пересказ для человека (LLM)

Берите текст **только из результата движка**: `hypotheses[0]`, `evidence_chain`,
`anchor`, `conflicts`, `next_best_test`. Попросите LLM пересказать это 2–3
предложениями и ничего не добавлять от себя. Положите его в `explanation_text`
рядом с результатом. Баллы и вердикты LLM **не меняет**: их считает движок.

## 4. Что отдавать в интерфейс D

```json
{
  "case":   { "...public_case(case): без ground_truth, со списком hidden_available..." },
  "result": { "...diagnose(case, kb)..." },
  "warnings": {"unknown_codes": [], "unknown_exposures": []},
  "explanation_text": "...пересказ от LLM..."
}
```

- **Никогда не отдавайте `ground_truth`** в интерфейс: судьи увидят ответ.
  `public_case` убирает его сам.
- `hidden_available` — что можно раскрыть кнопкой, например
  `[{"id": "m1", "type": "medication", "source": "pharmacy"}]`. Содержимое скрыто,
  чтобы интерфейс не показал аптечную запись раньше времени.
- Включите CORS (в примере уже включён), иначе браузер D не сможет обратиться к
  серверу с другого порта.

Готовые ответы движка для вёрстки без сервера: [`docs/examples/`](examples/).

## 5. Частые ошибки

| Симптом | Причина | Что делать |
|---|---|---|
| `ValidationError: findings[0]: missing 'code'` | LLM не заполнила поле | Проверять ответ LLM по формату из шага 2 |
| Симптом «ничего не объясняет» у всех болезней | Код не из справочника | `unknown_codes(case, kb)` |
| Гипотеза не появилась в `hypotheses` | Болезни нет в справочнике | Она в `result["unscored"]`; давать LLM `known_diseases(kb)` |
| Лекарство не повлияло на результат | Нет в `kb/drugs.json` или дата не в окне | `unknown_exposures(case, kb)`; проверить `start` и `symptom_onset` |
| Браузер пишет «CORS error» | Сервер не разрешил другой порт | `CORSMiddleware`, как в примере |
