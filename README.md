# DevBrain

Локальный ассистент разработчика: поиск и ответы по личной кодовой базе и документации.
Работает только на своей машине, без доступа извне.

Текущее состояние: приложение стартует, `/health` отвечает, есть инструмент
веб-поиска через SearXNG. Клиенты Ollama и Qdrant пока объявлены как интерфейсы без реализации.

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
│   ├── ollama.py   # интерфейс OllamaClient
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
| GET | `/health` | `{"status": "ok"}` |

## Тесты

```text
uv run pytest
```
