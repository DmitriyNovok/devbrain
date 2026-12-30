# Углубление Python — конспект (30.12.2026)

Свой класс `OllamaChat` в `labs/oop_lab.py` — написан по шагам руками
и проверен на живой локальной `qwen2.5:7b` и файлах JSON.

## Что умеет класс (и какие механизмы Python закрыты)
1. **`__init__`, `self`, свойства объекта** (`self.model`, `self.history`) —
   аналог PHP `__construct`, `$this->model`. `self` — ссылка на **экземпляр**
   (`$this` в PHP), первый параметр каждого метода, при вызове сам не передаётся.
   `add` пишет словарь в список `self.history.append({...})` ↔ `$this->history[] = [...]`.
2. **Вложенные `list`/`dict`** — `self.history` это список словарей; `resp.json()`
   отдаёт словарь со вложенным словарём `data["message"]["content"]` ↔ `$data['message']['content']`.
3. **`async/await`** — `async def` объявляет асинхронную функцию; `await client.post(...)`
   ждёт HTTP-ответ не блокируя поток; `async with ... as client` открывает и закрывает
   клиент автоматически (как `try/finally` для ресурса); точка входа — `asyncio.run(...)`.
4. **`try/except` + своё исключение** — `class ChatClientError(Exception)` свой класс
   ошибки. `except httpx2.HTTPError` и `except (FileNotFoundError, json.JSONDecodeError)`
   (несколько типов через запятую в скобках ↔ PHP `catch (A | B $e)`) ловят чужие ошибки,
   а `raise ChatClientError(...) from exc` превращает их в единое своё (`new ...($e)`).
5. **`asyncio.gather` — параллельность** (`tasks = [ask_alone(q) ...]`,
   `await asyncio.gather(*tasks)`): аналог `Http::pool` в Laravel; `*` перед списком —
   распаковка аргументов (PHP `...$args`); порядок результатов сохраняется.
   На одной машине замер дал: 3 вопроса последовательно **29.96 с**, параллельно **24.85 с**
   (ускорение умеренное — Ollama очередит запросы на одной видеокарте).
6. **Файлы и JSON** — `with open(path, "w", encoding="utf-8") as f` открывает и сам
   закрывает файл; `json.dump(self.history, f, ensure_ascii=False, indent=2)` ↔
   `file_put_contents($path, json_encode($history, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT))`
   (`indent=2` — отступ 2 пробела для читаемости); `json.load(f)` ↔ `json_decode(file_get_contents(...), true)`.

## Ключевой инсайт про LLM
**Модель не хранит память между запросами.** Каждый HTTP-POST к `/api/chat` для неё новый.
Память диалога — это `self.history` классе OllamaChat, который передаётся целиком в поле
`messages` при каждом вызове. Тест подтвердил: второй вопрос «как меня зовут и кто я?»
вернул «Дмитрий и Инженер и Архитектор ПТК» только потому, что история была переслана модели.

## Проверки сессии
- Блок 1 (память в списке): 3 сообщения, последнее `chat.history[-1]` верное.
- Блок 2 (диалог + HTTP): имя и профессия запомнено по `self.history` (4 сообщения);
  битый порт `19999` пойман через `ChatClientError`.
- Блок 3 (параллельность): `asyncio.gather` вернул 3 ответа, время 24.85 с против 29.96 с.
- Блок 4 (файлы): история пережила `save` → `load` (`assert` равенства списков прошёл);
  несуществующий файл и битый JSON `{битый` оба превратились в `ChatClientError`.

## Привычка на будущее
Проверять верх файла автоимпорт IDE (`import re`, `from this import s` —
IDE дописывает их сама, а `this` ещё и печатает Дзен Python при импорте).
