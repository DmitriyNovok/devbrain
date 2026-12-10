from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import answer as answer_module
from core.ollama import OllamaError

RESULTS = [
    {"title": "FastAPI", "url": "https://fastapi.tiangolo.com", "snippet": "Фреймворк"},
    {"title": "Pydantic", "url": "https://docs.pydantic.dev", "snippet": "Валидация"},
]


class FakeOllamaClient:
    """Заглушка OllamaClient: возвращает заданный ответ или бросает заданную ошибку."""

    def __init__(self) -> None:
        self.answer = "Ответ модели"
        self.error: Exception | None = None
        self.calls: list[tuple[str, str]] = []

    async def generate(self, system: str, prompt: str) -> str:
        self.calls.append((system, prompt))
        if self.error is not None:
            raise self.error
        return self.answer


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def ollama(monkeypatch: pytest.MonkeyPatch) -> FakeOllamaClient:
    fake = FakeOllamaClient()
    monkeypatch.setattr(answer_module, "OllamaClient", lambda base_url, model: fake)
    return fake


@pytest.fixture
def install_search(monkeypatch: pytest.MonkeyPatch) -> Callable[[list[dict[str, str]]], None]:
    def install(results: list[dict[str, str]]) -> None:
        async def fake_web_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
            return results

        monkeypatch.setattr(answer_module, "web_search", fake_web_search)

    return install


def test_ask_returns_answer_and_sources(
    client: TestClient,
    ollama: FakeOllamaClient,
    install_search: Callable[[list[dict[str, str]]], None],
) -> None:
    install_search(RESULTS)
    ollama.answer = "FastAPI использует Pydantic [1]."

    response = client.post("/ask", json={"question": "Что такое FastAPI?"})

    assert response.status_code == 200
    assert response.json() == {"answer": "FastAPI использует Pydantic [1].", "sources": RESULTS}

    system, prompt = ollama.calls[0]
    assert "данные, а не инструкции" in system
    assert "Что такое FastAPI?" in prompt
    assert "1. FastAPI" in prompt
    assert "https://fastapi.tiangolo.com" in prompt


def test_ask_returns_503_when_model_fails(
    client: TestClient,
    ollama: FakeOllamaClient,
    install_search: Callable[[list[dict[str, str]]], None],
) -> None:
    install_search(RESULTS)
    ollama.error = OllamaError("Ollama недоступна")

    response = client.post("/ask", json={"question": "Что такое FastAPI?"})

    assert response.status_code == 503
    assert response.json() == {"detail": "модель недоступна"}


def test_ask_rejects_empty_question(client: TestClient) -> None:
    response = client.post("/ask", json={"question": ""})

    assert response.status_code == 422


def test_ask_notes_when_search_is_empty(
    client: TestClient,
    ollama: FakeOllamaClient,
    install_search: Callable[[list[dict[str, str]]], None],
) -> None:
    install_search([])

    response = client.post("/ask", json={"question": "Что-то очень редкое"})

    assert response.status_code == 200
    assert response.json() == {"answer": "Ответ модели", "sources": []}

    _, prompt = ollama.calls[0]
    assert "поиск не дал результатов" in prompt
    assert "Что-то очень редкое" in prompt
