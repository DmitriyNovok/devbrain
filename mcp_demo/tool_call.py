from typing import Any


def word_count(text: str) -> int:
    return len(text.split())


def handle(call: dict[str, Any]) -> int | str:
    tools = {"word_count": word_count}

    if call['name'] not in tools:
        return 'denied'

    return tools[call["name"]](**call["arguments"])


word_count_call = {
    "name": "word_count",
    "arguments": {"text": "Hello World!"},
}

delete_all_call = {
    "name": "delete_all",
    "arguments": {},
}

print(handle(word_count_call))
print(handle(delete_all_call))
