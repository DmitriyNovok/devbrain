"""Minimal MCP server over stdio (legacy protocol, <= 2025-11-25)."""

import json
import sys
from pathlib import Path
from typing import Any

LOG_PATH = Path(__file__).with_name("server.log")
PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "word_count",
        "title": "Word Count",
        "description": "Counts words in the given text (split by whitespace).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to count words in."},
            },
            "required": ["text"],
            "additionalProperties": False,
        },
    }
]


def log(direction: str, payload: Any) -> None:
    line = f"{direction} {json.dumps(payload, ensure_ascii=False)}"
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def send(message: dict[str, Any]) -> None:
    log("OUT", message)
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(request: dict[str, Any]) -> dict[str, Any] | None:
    method = request.get("method")
    params = request.get("params") or {}
    req_id = request.get("id")
    log("IN", request)

    if method == "initialize":
        requested = str(params.get("protocolVersion", ""))
        version = requested if requested in PROTOCOL_VERSIONS else "2025-11-25"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "mcp-demo", "version": "0.1.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if name != "word_count":
            text_result = f"Unknown tool: {name}"
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": text_result}], "isError": True},
            }
        text = arguments.get("text")
        if not isinstance(text, str):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": "Invalid arguments: text must be a string"}],
                    "isError": True,
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": str(len(text.split()))}], "isError": False},
        }
    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            log("BAD", line)
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}})
            continue
        response = handle(request)
        if response is not None:
            send(response)


if __name__ == "__main__":
    main()
