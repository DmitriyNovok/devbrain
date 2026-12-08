# DevBrain

Локальный ассистент разработчика: поиск и ответы по личной кодовой базе и документации.
Работает только на своей машине, без доступа извне.

Текущее состояние — каркас первой задачи: приложение стартует, `/health` отвечает,
клиенты Ollama и Qdrant объявлены как интерфейсы без реализации.

## Стек

- Python 3.12, пакеты и окружение — [uv](https://docs.astral.sh/uv/)
- FastAPI + Uvicorn
- pydantic-settings для конфига
- Qdrant (docker), Ollama

## Структура

```text
devbrain/
├── app/
│   ├── api/        # FastAPI-роутеры
│   ├── services/   # бизнес-логика (индексация, поиск)
│   ├── models/     # pydantic-схемы
│   └── main.py     # create_app() и точка входа ASGI
├── core/
│   ├── config.py   # Settings из переменных окружения
│   ├── ollama.py   # интерфейс OllamaClient
│   └── qdrant.py   # интерфейс QdrantClient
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
