# DevBrain

Локальный ассистент разработчика: поиск и ответы по личной кодовой базе и документации.
Работает только на своей машине, без доступа извне.

Текущее состояние: приложение стартует, `/health` отвечает, инструмент
веб-поиска через SearXNG, эндпоинт `POST /ask` с ответом локальной модели
и страница «Поиск» (UI без фреймворков) работают.
Клиент Qdrant пока объявлен как интерфейс без реализации.

## Стек

- Python 3.12, пакеты и окружение — [uv](https://docs.astral.sh/uv/)
- FastAPI + Uvicorn
- pydantic-settings для конфига
- httpx2 для HTTP-запросов
- SearXNG (docker), Qdrant (docker), Ollama

## Структура

```text
devbrain/
├── app/
│   ├── api/        # FastAPI-роутеры
│   ├── services/   # инструменты агента (поиск, файлы)
│   ├── models/     # pydantic-схемы
│   └── main.py     # create_app() и точка входа ASGI
├── core/
│   ├── config.py   # Settings из переменных окружения
│   ├── ollama.py   # клиент Ollama
│   └── qdrant.py   # интерфейс QdrantClient
├── searxng/
│   └── settings.yml  # конфиг SearXNG, включает JSON API
├── tests/
├── compose.yaml
└── .env.example
```

## Установка

```text
uv sync --dev
```

Python 3.12 при необходимости поставится сам: `uv python install 3.12`.

## Конфигурация

Скопируйте `.env.example` в `.env` и поправьте значения. Все переменные и их
назначение описаны в `.env.example`.

## Запуск SearXNG

Перед первым запуском добавьте в `.env` строку `SEARXNG_SECRET` с любой случайной
строкой — без неё SearXNG не стартует, а compose сообщит об ошибке:

```text
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

```text
docker compose up -d searxng
```

Сервис слушает только localhost: http://127.0.0.1:8888. Проверка JSON API:

```text
curl "http://127.0.0.1:8888/search?q=fastapi&format=json"
```

## Запуск Qdrant

```text
docker compose up -d qdrant
```

## Запуск приложения

```text
uv run uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

## Эндпоинты

| Метод | Путь | Ответ |
|-------|------|-------|
| GET | `/` | страница «Поиск» |
| GET | `/health` | `{"status": "ok", "version": "0.1.0"}` |
| POST | `/ask` | `{"answer": "...", "sources": [...]}` |
| POST | `/ask/stream` | поток событий `sources` / `token` / `error` / `done` (SSE) |

## POST /ask

Принимает вопрос, ищет через SearXNG, затем просит локальную модель Ollama
ответить по найденным результатам. Нужны запущенные SearXNG и Ollama с
загруженной моделью (`ollama pull qwen2.5-coder:7b`).

```text
curl -s http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Что в FastAPI отвечает за валидацию данных?"}'
```

```json
{
  "answer": "За валидацию отвечает Pydantic [1]...",
  "sources": [
    {
      "title": "FastAPI",
      "url": "https://fastapi.tiangolo.com/",
      "snippet": "FastAPI framework, high performance..."
    }
  ]
}
```

Если модель недоступна, эндпоинт вернёт `503` с `{"detail": "модель недоступна"}`.
Пустой `question` даёт `422`.

## Страница «Поиск»

Один HTML-файл с ванильным JS (без фреймворков) по адресу `/`:

- заголовок «Поиск»; над полем вопроса — заголовок «Вопрос» и кнопка «Очистить»;
- поле вопроса и кнопка «Найти» под полем;
- Enter отправляет запрос, Shift+Enter — перенос строки;
- во время генерации кнопка блокируется и показывается «Думаю»; текст ответа появляется по мере прихода, источники — сразу после поиска;
- ответ модели — крупный блок, ниже — источники как кликабельные ссылки (url в href);
- пустой вопрос — сообщение «Введите вопрос.»; 503 — «Модель недоступна — проверь, что Ollama запущена»; сеть — «Сервис недоступна».

## Тесты

```text
uv run pytest
```
