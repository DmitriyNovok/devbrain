import json
from collections.abc import AsyncIterator

import httpx2

_TIMEOUT_SECONDS = 60.0
# Стриминг: таймаут отсчитывается между чанками, но первая генерация может
# ждать загрузку модели десятки секунд — даём запас.
_STREAM_TIMEOUT_SECONDS = 120.0


class OllamaError(Exception):
    """Ошибка обращения к Ollama."""


class OllamaClient:
    """Клиент HTTP API Ollama."""

    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url
        self.model = model

    async def embed(self, text: str) -> list[float]:
        """Возвращает вектор эмбеддинга для текста."""
        raise NotImplementedError

    async def generate(self, system: str, prompt: str) -> str:
        """Возвращает ответ модели на системный и пользовательский промпты."""
        payload = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }

        try:
            async with httpx2.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx2.HTTPError as exc:
            raise OllamaError("Ollama недоступна или вернула ошибку") from exc
        except ValueError as exc:
            raise OllamaError("Ollama вернула некорректный JSON") from exc

        try:
            content = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise OllamaError("Ollama вернула ответ неожиданной структуры") from exc

        if not isinstance(content, str):
            raise OllamaError("Ollama вернула ответ неожиданной структуры")

        return content

    async def generate_stream(self, system: str, prompt: str) -> AsyncIterator[str]:
        """Отдаёт куски ответа модели по мере генерации."""
        payload = {
            "model": self.model,
            "stream": True,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }

        try:
            async with httpx2.AsyncClient(timeout=_STREAM_TIMEOUT_SECONDS) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/api/chat",
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                        except ValueError as exc:
                            raise OllamaError("Ollama вернула некорректный поток") from exc

                        if not isinstance(data, dict):
                            raise OllamaError("Ollama вернула ответ неожиданной структуры")

                        if "error" in data:
                            raise OllamaError(str(data["error"]))

                        message = data.get("message")
                        if not isinstance(message, dict):
                            continue
                        content = message.get("content")
                        if isinstance(content, str) and content:
                            yield content
        except httpx2.HTTPError as exc:
            raise OllamaError("Ollama недоступна или вернула ошибку") from exc
