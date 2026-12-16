import html
import re

import httpx2

from core.config import load_settings

_TIMEOUT_SECONDS = 10.0

_TAG_PATTERN = re.compile(r"<[^>]*>")


def _clean_snippet(text: str) -> str:
    text = _TAG_PATTERN.sub("", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    return " ".join(text.split())


async def web_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """Ищет в веб через SearXNG. При любой ошибке возвращает пустой список."""
    settings = load_settings()
    url = f"{settings.searxng_base_url}/search"
    params = {"q": query, "format": "json"}

    try:
        async with httpx2.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
    except (httpx2.HTTPError, ValueError):
        return []

    if not isinstance(payload, dict):
        return []

    limit = max(max_results, 0)
    return [
        {
            "title": _clean_snippet(item.get("title", "")),
            "url": item.get("url", ""),
            "snippet": _clean_snippet(item.get("content", "")),
        }
        for item in payload.get("results", [])[:limit]
    ]
