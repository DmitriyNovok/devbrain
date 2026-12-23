# MCP — шпаргалка (23.12.2026, сессия 1)

1. **Цикл tool call.** Модель ничего не исполняет. Harness шлёт запрос с
   массивом `tools` → модель возвращает `tool_call {name, arguments}` →
   harness проверяет права, исполняет в своём коде → добавляет результат
   (`role: tool`) → снова запрос к модели, пока не будет финального текста.
2. **Роли MCP.** Host = OpenCode; MCP client = коннектор внутри host к одному
   серверу; MCP server = твой процесс с `tools/list`/`tools/call` (плюс
   resources/prompts). Модель про MCP не знает — для неё это обычные tools.
3. **Транспорт.** `stdio`: клиент запускает subprocess, сообщения — JSON-RPC
   2.0, по одному на строку, stdout только протокол (логи — stderr/файл).
   Либо Streamable HTTP (POST на endpoint). JSON-RPC: `id`, `method`,
   `params` → `result`/`error`.
4. **Версии.** Legacy (≤ 2025-11-25): `initialize` (protocolVersion,
   capabilities, serverInfo) → `notifications/initialized` → `tools/list` →
   `tools/call`. Modern (2026-07-28): хендшейка нет, версия/инфо в `_meta`
   каждого запроса, проба `server/discover`. OpenCode: `protocol`
   `auto` (проба + fallback на legacy) | `legacy` | `2026-07-28`.
5. **Инструмент.** `name`, `title`, `description`, `inputSchema` (JSON Schema);
   `tools/call` → `result.content[{type:"text", text}]`, `isError`; отдельно
   ошибки протокола (JSON-RPC `error`). Наш сервер: `mcp_demo/server.py`,
   инструмент `word_count`.
6. **Белый список.** Модель видит только объявленные/разрешённые tools.
   Permission на MCP-действие `<server>_<tool>` (дефисы сохраняются):
   `mcp-demo_word_count: deny` убрал инструмент из Code Mode каталога
   (`Unknown tool 'mcp-demo.word_count'`), сервер вызова не получил.
   Нет правила → базовый `allow` OpenCode. Жёсткий запрет — `policies`
   (`Blocked by configuration policy`).
7. **OpenCode V2.** `mcp.servers.<name>`: `type: local|remote`, `command`,
   `cwd`, `environment`, `disabled`, `protocol`, `codemode` (default `true` —
   инструменты идут через Code Mode namespace `mcp-demo`; `false` — напрямую).
   Проверка: `opencode mcp list`, `/mcps`. `opencode mcp add ...`.
8. **Наблюдаемость.** `mcp_demo/client_test.py` показывает сырой JSON-RPC;
   `mcp_demo/server.log` — IN/OUT сервера; `tools/call` пришёл с
   `_meta.ai.opencode/sessionID` и `progressToken`; лог OpenCode — отдельно.
9. **Безопасность.** Описания/схемы/результаты инструментов — недоверенный
   вход для модели (промпт-инъекции, тема 24.12); сервер на хосте работает с
   твоими правами → песочница, минимум прав, без секретов в env; удалённый
   сервер видит аргументы и sessionID; опасные tools — только с подтверждением
   человека. Code Mode исполняет JS модели с доступом к tools.
10. **Почему Code Mode.** В OpenCode V2 модель пишет JS (`execute`), а не
    строит tool_call напрямую; вложенные вызовы всё равно проверяются
    permissions; можно `codemode: false` для прямых инструментов.

Файлы демо: `mcp_demo/server.py`, `mcp_demo/client_test.py`;
сервер зарегистрирован в `opencode.json` как `mcp-demo` (`protocol: legacy`).
Живой тест: модель → Code Mode → MCP → `word_count("...")` → `7`.
