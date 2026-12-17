import asyncio
from collections.abc import AsyncIterator, Callable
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


class FakeStreamResponse:
    def __init__(self, lines: list[str], status_code: int = 200) -> None:
        self.lines = lines
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx2.Request("POST", OLLAMA_URL)
            raise httpx2.HTTPStatusError(
                f"status {self.status_code}",
                request=request,
                response=self,
            )

    async def aiter_lines(self) -> AsyncIterator[str]:
        for line in self.lines:
            yield line


class _FakeStreamCM:
    def __init__(self, client: "FakeStreamClient") -> None:
        self.client = client

    async def __aenter__(self) -> FakeStreamResponse:
        if self.client.error is not None:
            raise self.client.error
        assert self.client.response is not None
        return self.client.response

    async def __aexit__(self, *args: object) -> None:
        return None


class FakeStreamClient:
    def __init__(
        self,
        response: FakeStreamResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []

    async def __aenter__(self) -> "FakeStreamClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    def stream(self, method: str, url: str, json: dict[str, Any] | None = None) -> _FakeStreamCM:
        self.calls.append((method, url, json))
        return _FakeStreamCM(self)


@pytest.fixture
def install_stream_client(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., FakeStreamClient]:
    def install(
        lines: list[str] | None = None,
        status_code: int = 200,
        error: Exception | None = None,
    ) -> FakeStreamClient:
        response = FakeStreamResponse(lines or [], status_code)
        client = FakeStreamClient(response=response, error=error)
        monkeypatch.setattr(
            ollama_module.httpx2,
            "AsyncClient",
            lambda **kwargs: client,
        )
        return client

    return install


async def _collect(stream: Any) -> list[str]:
    return [chunk async for chunk in stream]


def test_generate_stream_yields_chunks_with_newlines(
    install_stream_client: Callable[..., FakeStreamClient],
) -> None:
    fake = install_stream_client(
        lines=[
            '{"message": {"content": "Привет"}, "done": false}',
            '{"message": {"content": "\\nмир"}, "done": false}',
            '{"message": {"content": ""}, "done": true}',
        ]
    )
    client = OllamaClient("http://localhost:11434", MODEL)

    chunks = asyncio.run(_collect(client.generate_stream("системный", "пользовательский")))

    assert chunks == ["Привет", "\nмир"]

    method, url, payload = fake.calls[0]
    assert method == "POST"
    assert url == OLLAMA_URL
    assert payload is not None
    assert payload["stream"] is True
    assert payload["model"] == MODEL


def test_generate_stream_raises_on_http_error(
    install_stream_client: Callable[..., FakeStreamClient],
) -> None:
    install_stream_client(lines=[], status_code=500)
    client = OllamaClient("http://localhost:11434", MODEL)

    with pytest.raises(OllamaError, match="недоступна"):
        asyncio.run(_collect(client.generate_stream("системный", "пользовательский")))


def test_generate_stream_raises_on_error_line(
    install_stream_client: Callable[..., FakeStreamClient],
) -> None:
    install_stream_client(lines=['{"error": "model not found"}'])
    client = OllamaClient("http://localhost:11434", MODEL)

    with pytest.raises(OllamaError, match="model not found"):
        asyncio.run(_collect(client.generate_stream("системный", "пользовательский")))


def test_generate_stream_raises_on_network_error(
    install_stream_client: Callable[..., FakeStreamClient],
) -> None:
    install_stream_client(error=httpx2.ConnectError("нет соединения"))
    client = OllamaClient("http://localhost:11434", MODEL)

    with pytest.raises(OllamaError, match="недоступна"):
        asyncio.run(_collect(client.generate_stream("системный", "пользовательский")))
