import json
import re
from pathlib import Path
import httpx2

CORPUS_PATH = Path(__file__).with_name("rag_corpus.json")

QUERIES = [
    "Как перезапустить контейнер?",
    "Как вернуться на шаг назад в истории без удаления кода?",
    "Какие модели уже есть в программе?",
]


def load_corpus(path: Path) -> list[dict[str, str]]:
    return json.loads(path.read_text(encoding="utf-8"))


def tokenize(text: str) -> list[str]:
    return re.findall(r"[а-яёa-z0-9]+", text.lower())


def chunk_text(text: str, size: int = 90, overlap: int = 20) -> list[str]:
    pieces = []
    step = size - overlap
    for start in range(0, len(text), step):
        piece = text[start:start + size]
        if piece != "":
            pieces.append(piece)
    return pieces


def bow_vector(text: str, vocab: list[str]) -> list[float]:
    tokens = tokenize(text)
    if not tokens:
        return [0.0] * len(vocab)
    return [tokens.count(word) / len(tokens) for word in vocab]


def cosine(a: list[float], b: list[float]) -> float:
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a ** 0.5 * norm_b ** 0.5)


def search(query: str, chunks: list[str], vocab: list[str], top_k: int = 3) -> list[tuple[str, float]]:
    qv = bow_vector(query, vocab)
    scored = []
    for chunk in chunks:
        scored.append((chunk, cosine(qv, bow_vector(chunk, vocab))))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]


def embed(text: str) -> list[float]:
    response = httpx2.post("http://localhost:11434/api/embed", json={"model": "nomic-embed-text", "input": text}, timeout=60.0)
    response.raise_for_status()
    return response.json()["embeddings"][0]


def semantic_search( query: str, chunks: list[str], chunk_vectors: list[list[float]], top_k: int = 3) -> list[tuple[str, float]]:
    qv = embed(query)
    scored = []
    for chunk, vec in zip(chunks, chunk_vectors):
        scored.append((chunk, cosine(qv, vec)))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]


def main() -> None:
    docs = load_corpus(CORPUS_PATH)
    chunks: list[str] = []
    for doc in docs:
        chunks.extend(chunk_text(doc["text"], size=200, overlap=30))
    vocab = sorted({word for chunk in chunks for word in tokenize(chunk)})

    print("Считаю эмбеддинги чанков через nomic-embed-text...", flush=True)
    chunk_vectors = [embed(chunk) for chunk in chunks]
    print(f"Чанков: {len(chunks)}, длина вектора: {len(chunk_vectors[0]) if chunk_vectors and chunk_vectors[0] else 0}\n")

    for query in QUERIES:
        print(f"Вопрос: {query}")
        print("  BAG-OF-WORDS (твой словарь слов):")
        for chunk, score in search(query, chunks, vocab, top_k=2):
            print(f"    {score:.3f} | {chunk[:80]}")
        print("  EMBEDDINGS (смысл от модели):")
        for chunk, score in semantic_search(query, chunks, chunk_vectors, top_k=2):
            print(f"    {score:.3f} | {chunk[:80]}")
        print()

    import asyncio
    from core.ollama import OllamaClient

    async def rag_answer(query: str, context_chunk: str) -> str:
        client = OllamaClient("http://localhost:11434", "qwen2.5:7b")
        prompt = f"Вопрос: {query}\n\nФрагмент документа:\n{context_chunk}\n\nОтветь кратко по фрагменту."
        return await client.generate("Отвечай кратко по-русски.", prompt)

    print("=== ГЕНЕРАЦИЯ (top-1 чанк -> модель) ===", flush=True)
    for query in QUERIES:
        top_chunk = semantic_search(query, chunks, chunk_vectors, top_k=1)[0][0]
        answer = asyncio.run(rag_answer(query, top_chunk))
        print(f"Вопрос: {query}\nОтвет: {answer}\n", flush=True)


if __name__ == "__main__":
    main()
