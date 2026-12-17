from collections.abc import AsyncIterator, Callable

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
    """Заглушка OllamaClient.generate_stream: отдаёт чанки, затем может упасть."""

    def __init__(self, chunks: list[str], error: Exception | None = None) -> None:
        self.chunks = chunks
        self.error = error
        self.calls: list[tuple[str, str]] = []

    async def generate_stream(self, system: str, prompt: str) -> AsyncIterator[str]:
        self.calls.append((system, prompt))
        for chunk in self.chunks:
            yield chunk
        if self.error is not None:
            raise self.error


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def install_model(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[list[str], Exception | None], FakeOllamaClient]:
    def install(
        chunks: list[str],
        error: Exception | None = None,
    ) -> FakeOllamaClient:
        fake = FakeOllamaClient(chunks, error)
        monkeypatch.setattr(answer_module, "OllamaClient", lambda base_url, model: fake)
        return fake

    return install


def _patch_search(
    monkeypatch: pytest.MonkeyPatch,
    results: list[dict[str, str]],
) -> None:
    async def fake_web_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
        return results

    monkeypatch.setattr(answer_module, "web_search", fake_web_search)


def test_ask_stream_sends_sources_before_tokens(
    client: TestClient,
    install_model: Callable[[list[str], Exception | None], FakeOllamaClient],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_search(monkeypatch, RESULTS)
    fake = install_model(["Привет", "\nмир"])

    with client.stream("POST", "/ask/stream", json={"question": "Что?"}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = response.read().decode()

    assert "event: sources" in body
    assert '"title": "FastAPI"' in body
    assert 'event: token\ndata: {"text": "Привет"}' in body
    assert '"text": "\\nмир"' in body
    assert "event: done" in body

    sources_pos = body.index("event: sources")
    token_pos = body.index("event: token")
    done_pos = body.index("event: done")
    assert sources_pos < token_pos < done_pos

    _, prompt = fake.calls[0]
    assert "Что?" in prompt


def test_ask_stream_reports_error_after_tokens(
    client: TestClient,
    install_model: Callable[[list[str], Exception | None], FakeOllamaClient],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_search(monkeypatch, RESULTS)
    install_model(["Начало ответа"], error=OllamaError("Ollama недоступна"))

    with client.stream("POST", "/ask/stream", json={"question": "Что?"}) as response:
        body = response.read().decode()

    assert 'event: token\ndata: {"text": "Начало ответа"}' in body
    assert 'event: error\ndata: {"message": "модель недоступна"}' in body
    assert "event: done" not in body


def test_ask_stream_sends_empty_sources_when_search_is_empty(
    client: TestClient,
    install_model: Callable[[list[str], Exception | None], FakeOllamaClient],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_search(monkeypatch, [])
    fake = install_model([])

    with client.stream("POST", "/ask/stream", json={"question": "Редкий вопрос"}) as response:
        body = response.read().decode()

    assert "event: sources\ndata: []" in body
    assert "event: done" in body

    _, prompt = fake.calls[0]
    assert "поиск не дал результатов" in prompt
