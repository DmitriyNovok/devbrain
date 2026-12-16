import asyncio
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from app.services import web_search as web_search_module

SEARXNG_URL = "http://127.0.0.1:8888/search"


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

    async def get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
    ) -> httpx2.Response:
        self.calls.append((url, params))
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


@pytest.fixture
def install_client(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., FakeAsyncClient]:
    """Подменяет httpx2.AsyncClient в модуле web_search фейком."""

    def install(
        response: httpx2.Response | None = None,
        error: Exception | None = None,
    ) -> FakeAsyncClient:
        client = FakeAsyncClient(response=response, error=error)
        monkeypatch.setattr(
            web_search_module.httpx2,
            "AsyncClient",
            lambda **kwargs: client,
        )
        return client

    return install


def make_response(results: list[dict[str, Any]], status_code: int = 200) -> httpx2.Response:
    return httpx2.Response(
        status_code,
        json={"results": results},
        request=httpx2.Request("GET", SEARXNG_URL),
    )


def test_web_search_maps_searxng_results(install_client: Callable[..., FakeAsyncClient]) -> None:
    client = install_client(
        response=make_response(
            [
                {"title": "FastAPI", "url": "https://fastapi.tiangolo.com", "content": "Фреймворк"},
                {"title": "Pydantic", "url": "https://docs.pydantic.dev", "content": "Валидация"},
            ]
        )
    )

    results = asyncio.run(web_search_module.web_search("fastapi"))

    assert results == [
        {"title": "FastAPI", "url": "https://fastapi.tiangolo.com", "snippet": "Фреймворк"},
        {"title": "Pydantic", "url": "https://docs.pydantic.dev", "snippet": "Валидация"},
    ]
    assert set(results[0]) == {"title", "url", "snippet"}

    url, params = client.calls[0]
    assert url == SEARXNG_URL
    assert params == {"q": "fastapi", "format": "json"}


def test_web_search_returns_empty_list_on_timeout(
    install_client: Callable[..., FakeAsyncClient],
) -> None:
    install_client(error=httpx2.TimeoutException("timeout"))

    assert asyncio.run(web_search_module.web_search("fastapi")) == []


def test_web_search_returns_empty_list_on_bad_status(
    install_client: Callable[..., FakeAsyncClient],
) -> None:
    install_client(response=make_response([], status_code=500))

    assert asyncio.run(web_search_module.web_search("fastapi")) == []


def test_web_search_truncates_to_max_results(
    install_client: Callable[..., FakeAsyncClient],
) -> None:
    results = [
        {"title": f"Результат {i}", "url": f"https://example.com/{i}", "content": "..."}
        for i in range(5)
    ]
    install_client(response=make_response(results))

    found = asyncio.run(web_search_module.web_search("test", max_results=2))

    assert [item["url"] for item in found] == [
        "https://example.com/0",
        "https://example.com/1",
    ]


def test_web_search_returns_empty_list_for_zero_limit(
    install_client: Callable[..., FakeAsyncClient],
) -> None:
    install_client(
        response=make_response([{"title": "T", "url": "https://example.com", "content": "C"}])
    )

    assert asyncio.run(web_search_module.web_search("test", max_results=0)) == []


def test_web_search_cleans_snippets_and_titles(
    install_client: Callable[..., FakeAsyncClient],
) -> None:
    client = install_client(
        response=make_response(
            [
                {
                    "title": " <b>Заголовок</b>  пример ",
                    "url": "https://example.com",
                    "content": "<b>Жирный</b> текст&nbsp;с пробелом\nи таб",
                }
            ]
        )
    )

    results = asyncio.run(web_search_module.web_search("test"))

    assert results == [
        {
            "title": "Заголовок пример",
            "url": "https://example.com",
            "snippet": "Жирный текст с пробелом и таб",
        }
    ]


def test_web_search_cleans_whitespace_only_snippet(
    install_client: Callable[..., FakeAsyncClient],
) -> None:
    install_client(
        response=make_response(
            [{"title": "   \n\t  ", "url": "https://example.com", "content": "  \n\t "}]
        )
    )

    results = asyncio.run(web_search_module.web_search("test"))

    assert results == [{"title": "", "url": "https://example.com", "snippet": ""}]


def test_web_search_cleans_html_entities(
    install_client: Callable[..., FakeAsyncClient],
) -> None:
    install_client(
        response=make_response(
            [
                {
                    "title": "Title &amp; больше",
                    "url": "https://example.com",
                    "content": "Просто &quot;quoted&quot; и &amp; другое",
                }
            ]
        )
    )

    results = asyncio.run(web_search_module.web_search("test"))

    assert results[0]["title"] == "Title & больше"
    assert results[0]["snippet"] == 'Просто "quoted" и & другое'
