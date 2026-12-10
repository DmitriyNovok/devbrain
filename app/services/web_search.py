import httpx2

from core.config import load_settings

_TIMEOUT_SECONDS = 10.0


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
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "snippet": item.get("content", ""),
        }
        for item in payload.get("results", [])[:limit]
    ]
