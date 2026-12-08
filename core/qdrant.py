from typing import Any


class QdrantClient:
    """Интерфейс клиента Qdrant. Реализация появится в следующих задачах."""

    def __init__(self, url: str) -> None:
        self.url = url

    async def ensure_collection(self, collection: str, vector_size: int) -> None:
        """Создаёт коллекцию с заданной размерностью векторов, если её нет."""
        raise NotImplementedError

    async def upsert(self, collection: str, points: list[dict[str, Any]]) -> None:
        """Сохраняет точки (id, vector, payload) в коллекцию."""
        raise NotImplementedError

    async def search(
        self,
        collection: str,
        vector: list[float],
        limit: int,
    ) -> list[dict[str, Any]]:
        """Возвращает до limit ближайших точек по вектору."""
        raise NotImplementedError
