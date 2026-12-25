import json
import subprocess
from typing import Any

SERVER_SCRIPT = "mcp_demo/server.py"


class McpStdioClient:
    """Минимальный MCP-клиент: запускает сервер и общается с ним через stdin/stdout."""

    def __init__(self) -> None:
        self.proc = subprocess.Popen(
            [".venv/bin/python", SERVER_SCRIPT],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.next_id = 1

    def _rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        req_id = self.next_id
        self.next_id += 1
        request = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("MCP-сервер закрыл stdout")
            message = json.loads(line)
            if message.get("id") == req_id:
                return message.get("result", {})


    def call_tool(self, call: dict[str, Any]) -> str:
        allowed = {"word_count"}
        if call["name"] not in allowed:
            return "denied"
        result = self._rpc("tools/call", {"name": call["name"], "arguments": call["arguments"]})
        return result["content"][0]["text"]


def handle(call: dict[str, Any], client: McpStdioClient) -> str:
    return client.call_tool(call)


def main() -> None:
    client = McpStdioClient()
    try:
        tools = client._rpc("tools/list", {})
        print("Сервер предлагает:", [t["name"] for t in tools["tools"]])
        for call in (
            {"name": "word_count", "arguments": {"text": "hello mcp world"}},
            {"name": "delete_all", "arguments": {}},
        ):
            print(call["name"], "->", handle(call, client))
    finally:
        if client.proc.stdin:
            client.proc.stdin.close()
        client.proc.wait(timeout=5)


if __name__ == "__main__":
    main()
