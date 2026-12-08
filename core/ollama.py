class OllamaClient:
    """Интерфейс клиента Ollama. Реализация появится в следующих задачах."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url

    async def embed(self, text: str) -> list[float]:
        """Возвращает вектор эмбеддинга для текста."""
        raise NotImplementedError

    async def generate(self, prompt: str) -> str:
        """Возвращает ответ LLM на промпт."""
        raise NotImplementedError
