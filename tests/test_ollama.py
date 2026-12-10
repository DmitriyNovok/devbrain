import asyncio
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from core import ollama as ollama_module
from core.ollama import OllamaClient, OllamaError

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5-coder:7b"


class FakeAsyncClient:
    """Заглушка httpx2.AsyncClient: отдаёт заданный ответ или бросает заданную ошибку."""

    def __init__(
        self,
        response: httpx2.Response | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    async def __aenter__(self) -> "FakeAsyncClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def post(self, url: str, json: dict[str, Any] | None = None) -> httpx2.Response:
        self.calls.append((url, json))
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


@pytest.fixture
def install_client(monkeypatch: pytest.MonkeyPatch) -> Callable[..., FakeAsyncClient]:
    def install(
        response: httpx2.Response | None = None,
        error: Exception | None = None,
    ) -> FakeAsyncClient:
        client = FakeAsyncClient(response=response, error=error)
        monkeypatch.setattr(
            ollama_module.httpx2,
            "AsyncClient",
            lambda **kwargs: client,
        )
        return client

    return install


def make_response(payload: Any, status_code: int = 200) -> httpx2.Response:
    return httpx2.Response(
        status_code,
        json=payload,
        request=httpx2.Request("POST", OLLAMA_URL),
    )


def test_generate_returns_message_content(install_client: Callable[..., FakeAsyncClient]) -> None:
    fake = install_client(response=make_response({"message": {"content": "Готово"}}))
    client = OllamaClient("http://localhost:11434", MODEL)

    answer = asyncio.run(client.generate("системный", "пользовательский"))

    assert answer == "Готово"
    url, payload = fake.calls[0]
    assert url == OLLAMA_URL
    assert payload == {
        "model": MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": "системный"},
            {"role": "user", "content": "пользовательский"},
        ],
    }


def test_generate_raises_on_http_error(install_client: Callable[..., FakeAsyncClient]) -> None:
    install_client(response=make_response({}, status_code=500))
    client = OllamaClient("http://localhost:11434", MODEL)

    with pytest.raises(OllamaError, match="недоступна"):
        asyncio.run(client.generate("системный", "пользовательский"))


@pytest.mark.parametrize(
    "payload",
    [
        {"foo": "bar"},
        {"message": {}},
        {"message": {"content": 123}},
        ["не словарь"],
    ],
)
def test_generate_raises_on_unexpected_json(
    install_client: Callable[..., FakeAsyncClient],
    payload: Any,
) -> None:
    install_client(response=make_response(payload))
    client = OllamaClient("http://localhost:11434", MODEL)

    with pytest.raises(OllamaError, match="неожиданной структуры"):
        asyncio.run(client.generate("системный", "пользовательский"))


def test_generate_raises_on_network_error(install_client: Callable[..., FakeAsyncClient]) -> None:
    install_client(error=httpx2.ConnectError("нет соединения"))
    client = OllamaClient("http://localhost:11434", MODEL)

    with pytest.raises(OllamaError, match="недоступна"):
        asyncio.run(client.generate("системный", "пользовательский"))
