import asyncio
import json
import httpx2


class ChatClientError(Exception):
    """Ошибка обращения к модели в учебном клиенте."""


class OllamaChat:
    def __init__(self, model: str = "qwen2.5:7b", base_url: str = "http://localhost:11434") -> None:
        self.model = model
        self.base_url = base_url
        self.history: list[dict[str, str]] = []

    def add(self, role: str, text: str) -> None:
        self.history.append({"role": role, "content": text})

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)

    def load(self, path: str) -> None:
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.history = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            raise ChatClientError("Не удалось прочитать историю") from exc

    async def ask(self, text: str) -> str:
        self.add("user", text)

        try:
            async with httpx2.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                     json={
                        "model": self.model, "stream": False, "messages": self.history
                        },
                    )
                response.raise_for_status()
                data = response.json()
        except httpx2.HTTPError as exc:
            raise ChatClientError("Ollama недоступна") from exc

        answer = data["message"]["content"]
        self.add("assistant", answer)
        return answer


async def run_demo() -> None:
    chat = OllamaChat()
    print("Ответ 1:", await chat.ask("Привет! Меня зовут Дмитрий. Я — Инженер и Архитектор ПТК"), flush=True)
    print("Ответ 2:", await chat.ask("Как меня зовут и кто я?"), flush=True)
    print("Всего в памяти сообщений:", len(chat.history), flush=True)

    bad = OllamaChat(base_url="http://localhost:19999")
    try:
        await bad.ask("Это должно упасть")
        print("ОШИБКА ТЕСТА: исключение не сработало")
    except ChatClientError as e:
        print("Исключение поймано верно:", e)


async def ask_alone(question: str) -> str:
    return await OllamaChat().ask(question)


async def parallel_answers(questions: list[str]) -> list[str]:
    tasks = [ask_alone(q) for q in questions]
    return await asyncio.gather(*tasks)


async def run_parallel_demo() -> None:
    import time

    questions = [
        "Назови одной командой перезапуск контейнера в Docker (без пояснений).",
        "Какой командой git посмотреть историю из 3 коммитов (одна строка)?",
        "Как на Python открыть файл только на чтение (одна строка кода)?",
    ]

    start = time.perf_counter()
    sequential = [await ask_alone(q) for q in questions]
    seq_time = time.perf_counter() - start

    start = time.perf_counter()
    parallel = await parallel_answers(questions)
    par_time = time.perf_counter() - start

    print(f"\nПоследовательно ({len(sequential)} ответов): {seq_time:.2f} сек")
    print(f"Параллельно ({len(parallel)} ответов): {par_time:.2f} сек")
    for q, ans in zip(questions, parallel):
        print(f"- {q} => {ans.strip()[:120]}")


def run_persistence_demo() -> None:
    chat = OllamaChat()
    chat.add("user", "Сохрани мой диалог")
    chat.add("assistant", "История сохранена в JSON.")
    chat.save("labs/chat_history.json")

    restored = OllamaChat()
    restored.load("labs/chat_history.json")
    print("До сохранения:  ", chat.history)
    print("После загрузки: ", restored.history)
    assert restored.history == chat.history, "История не совпадает!"

    missing = OllamaChat()
    try:
        missing.load("labs/no_such_file.json")
        print("ОШИБКА ТЕСТА: файл не найден, но ошибки не было")
    except ChatClientError as e:
        print("Ошибка чтения поймана верно:", e)


if __name__ == "__main__":
    run_persistence_demo()
