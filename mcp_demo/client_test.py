"""Tiny stdio MCP client: runs server.py and walks initialize -> tools/list -> tools/call."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SERVER = Path(__file__).with_name("server.py")


def show(direction: str, message: dict[str, Any]) -> None:
    print(f"{direction} {json.dumps(message, ensure_ascii=False)}")


def rpc(
    proc: subprocess.Popen[str],
    req_id: int,
    method: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    request = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
    show(">>", request)
    assert proc.stdin is not None and proc.stdout is not None
    proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    while True:
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("server closed stdout")
        message = json.loads(line)
        show("<<", message)
        if message.get("id") == req_id:
            return message


def main() -> None:
    proc = subprocess.Popen(
        [sys.executable, str(SERVER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    try:
        rpc(
            proc,
            1,
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "mcp-demo-client", "version": "0.1.0"},
            },
        )
        notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        show(">>", notification)
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(notification) + "\n")
        proc.stdin.flush()
        rpc(proc, 2, "tools/list")
        rpc(
            proc,
            3,
            "tools/call",
            {"name": "word_count", "arguments": {"text": "MCP — это просто протокол"}},
        )
    finally:
        if proc.stdin:
            proc.stdin.close()
        proc.wait(timeout=5)


if __name__ == "__main__":
    main()
