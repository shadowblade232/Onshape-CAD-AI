"""Browser app and HTTP API for the Onshape MCP server."""

import argparse
import hmac
import json
import os
from typing import Any

from loguru import logger
from mcp.types import TextContent
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from .server import call_tool, list_tools


DEFAULT_MODEL = "gpt-5"
MAX_TOOL_ROUNDS = 8


APP_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Onshape Bot</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #17201a;
      --muted: #5f6f68;
      --line: #d9e1dc;
      --panel: #f7faf8;
      --accent: #1d7f5c;
      --accent-ink: #ffffff;
      --warn: #a85b16;
      --surface: #ffffff;
      --field: #ffffff;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--surface);
      color: var(--ink);
    }
    main {
      min-height: 100vh;
      display: grid;
      grid-template-columns: minmax(260px, 360px) minmax(0, 1fr);
    }
    aside {
      border-right: 1px solid var(--line);
      padding: 20px;
      background: var(--panel);
      overflow: auto;
    }
    section {
      min-height: 100vh;
      display: grid;
      grid-template-rows: auto 1fr auto;
    }
    header {
      padding: 18px 24px;
      border-bottom: 1px solid var(--line);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    h1 {
      margin: 0;
      font-size: 22px;
      line-height: 1.2;
      font-weight: 720;
      letter-spacing: 0;
    }
    h2 {
      margin: 0 0 10px;
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0;
      color: var(--muted);
    }
    .status {
      display: grid;
      gap: 10px;
      margin: 18px 0 24px;
      font-size: 14px;
      color: var(--muted);
    }
    .status b { color: var(--ink); font-weight: 650; }
    .auth {
      display: none;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 8px;
      margin: 0 0 24px;
    }
    .auth.visible { display: grid; }
    .auth input {
      min-width: 0;
      height: 40px;
      padding: 9px 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      font: inherit;
      background: var(--field);
      color: var(--ink);
    }
    .auth button {
      min-width: 68px;
      height: 40px;
    }
    .tools {
      display: grid;
      gap: 8px;
      margin: 0;
      padding: 0;
      list-style: none;
    }
    .tools li {
      padding: 10px 0;
      border-bottom: 1px solid var(--line);
      font-size: 14px;
      overflow-wrap: anywhere;
    }
    .tools strong {
      display: block;
      font-size: 14px;
      font-weight: 650;
      color: var(--ink);
    }
    .tools span {
      display: block;
      margin-top: 4px;
      color: var(--muted);
      line-height: 1.35;
    }
    #messages {
      padding: 22px 24px;
      overflow: auto;
      display: flex;
      flex-direction: column;
      gap: 14px;
      background: #fbfcfb;
    }
    .message {
      width: min(760px, 100%);
      padding: 12px 14px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface);
      white-space: pre-wrap;
      line-height: 1.45;
      overflow-wrap: anywhere;
    }
    .message.user {
      align-self: flex-end;
      border-color: #bad9ce;
      background: #edf8f4;
    }
    .message.error {
      border-color: #e6c9aa;
      color: var(--warn);
      background: #fff8ef;
    }
    form {
      border-top: 1px solid var(--line);
      padding: 16px 24px 20px;
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 10px;
      background: var(--surface);
    }
    textarea {
      resize: none;
      min-height: 52px;
      max-height: 160px;
      padding: 13px 14px;
      border-radius: 8px;
      border: 1px solid var(--line);
      font: inherit;
      line-height: 1.35;
      color: var(--ink);
      background: #ffffff;
    }
    button {
      min-width: 104px;
      height: 52px;
      border: 0;
      border-radius: 8px;
      background: var(--accent);
      color: var(--accent-ink);
      font: inherit;
      font-weight: 700;
      cursor: pointer;
    }
    button:disabled {
      opacity: 0.58;
      cursor: progress;
    }
    code {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.95em;
    }
    @media (max-width: 820px) {
      main { grid-template-columns: 1fr; }
      aside {
        border-right: 0;
        border-bottom: 1px solid var(--line);
        max-height: 34vh;
      }
      section { min-height: 66vh; }
      header, #messages, form { padding-left: 16px; padding-right: 16px; }
      form { grid-template-columns: 1fr; }
      button { width: 100%; }
    }
  </style>
</head>
<body>
  <main>
    <aside>
      <h1>Onshape Bot</h1>
      <div class="status">
        <div>Model: <b id="model">checking</b></div>
        <div>OpenAI: <b id="openai">checking</b></div>
        <div>Onshape keys: <b id="onshape">checking</b></div>
        <div>Access: <b id="access">checking</b></div>
      </div>
      <div id="auth" class="auth">
        <input id="token" type="password" placeholder="Access token" autocomplete="current-password" />
        <button id="save-token" type="button">Save</button>
      </div>
      <h2>MCP Tools</h2>
      <ul id="tools" class="tools"></ul>
    </aside>
    <section>
      <header>
        <h1>CAD Session</h1>
        <span id="count"></span>
      </header>
      <div id="messages" aria-live="polite"></div>
      <form id="chat-form">
        <textarea id="message" name="message" placeholder="Ask me to find documents, inspect a Part Studio, or create Onshape features." autocomplete="off"></textarea>
        <button id="send" type="submit">Send</button>
      </form>
    </section>
  </main>
  <script>
    const messages = document.querySelector("#messages");
    const form = document.querySelector("#chat-form");
    const input = document.querySelector("#message");
    const send = document.querySelector("#send");
    const tokenInput = document.querySelector("#token");
    const saveToken = document.querySelector("#save-token");
    const history = [];
    const storedToken = localStorage.getItem("onshapeAppToken") || "";
    tokenInput.value = storedToken;

    function authHeaders() {
      const token = localStorage.getItem("onshapeAppToken");
      return token ? { authorization: `Bearer ${token}` } : {};
    }

    async function apiFetch(url, options = {}) {
      const headers = { ...(options.headers || {}), ...authHeaders() };
      const response = await fetch(url, { ...options, headers });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Request failed");
      return payload;
    }

    function addMessage(role, text, cls = "") {
      const node = document.createElement("div");
      node.className = `message ${role} ${cls}`.trim();
      node.textContent = text;
      messages.appendChild(node);
      messages.scrollTop = messages.scrollHeight;
    }

    async function loadStatus() {
      const status = await fetch("/api/status").then((r) => r.json());
      document.querySelector("#model").textContent = status.model;
      document.querySelector("#openai").textContent = status.openaiConfigured ? "configured" : "missing";
      document.querySelector("#onshape").textContent = status.onshapeConfigured ? "configured" : "missing";
      document.querySelector("#access").textContent = status.authRequired ? "token required" : "open";
      document.querySelector("#auth").classList.toggle("visible", status.authRequired);
    }

    async function loadTools() {
      const data = await apiFetch("/api/tools");
      document.querySelector("#count").textContent = `${data.tools.length} tools`;
      const list = document.querySelector("#tools");
      list.innerHTML = "";
      data.tools.forEach((tool) => {
        const item = document.createElement("li");
        const name = document.createElement("strong");
        const desc = document.createElement("span");
        name.textContent = tool.name;
        desc.textContent = tool.description || "";
        item.append(name, desc);
        list.appendChild(item);
      });
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = "";
      send.disabled = true;
      addMessage("user", text);
      history.push({ role: "user", content: text });
      try {
        const result = await apiFetch("/api/chat", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ message: text, history: history.slice(-12) })
        });
        addMessage("assistant", result.message);
        history.push({ role: "assistant", content: result.message });
      } catch (error) {
        addMessage("assistant", error.message, "error");
      } finally {
        send.disabled = false;
        input.focus();
      }
    });

    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        form.requestSubmit();
      }
    });

    saveToken.addEventListener("click", () => {
      localStorage.setItem("onshapeAppToken", tokenInput.value.trim());
      Promise.all([loadStatus(), loadTools()])
        .then(() => addMessage("assistant", "Access token saved."))
        .catch((error) => addMessage("assistant", error.message, "error"));
    });

    Promise.all([loadStatus(), loadTools()]).then(() => {
      addMessage("assistant", "Ready. Try: list my Onshape documents.");
    }).catch((error) => addMessage("assistant", error.message, "error"));
  </script>
</body>
</html>
"""


SYSTEM_PROMPT = """You are an Onshape CAD assistant running beside an MCP server.
Use the available tools when the user asks about Onshape documents, workspaces,
Part Studios, features, variables, sketches, extrudes, parts, assemblies, or CAD
changes. Confirm destructive or broad operations before making them. Keep units
explicit and report the document/workspace/element identifiers you used."""


def _auth_required() -> bool:
    return bool(os.getenv("ONSHAPE_APP_TOKEN"))


def _authorized(request: Request) -> bool:
    expected = os.getenv("ONSHAPE_APP_TOKEN")
    if not expected:
        return True

    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    return scheme.lower() == "bearer" and hmac.compare_digest(token, expected)


def _auth_error() -> JSONResponse:
    return JSONResponse({"error": "Unauthorized. Set the app access token and try again."}, 401)


def _tool_to_dict(tool: Any) -> dict[str, Any]:
    if hasattr(tool, "model_dump"):
        return tool.model_dump()
    if hasattr(tool, "dict"):
        return tool.dict()
    return {
        "name": getattr(tool, "name", ""),
        "description": getattr(tool, "description", ""),
        "inputSchema": getattr(tool, "inputSchema", {}),
    }


def _tool_to_openai(tool: Any) -> dict[str, Any]:
    tool_dict = _tool_to_dict(tool)
    parameters = tool_dict.get("inputSchema") or {"type": "object", "properties": {}}
    return {
        "type": "function",
        "name": tool_dict["name"],
        "description": tool_dict.get("description") or "",
        "parameters": parameters,
        "strict": False,
    }


def _get_field(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _as_openai_input_item(item: Any) -> dict[str, Any]:
    if isinstance(item, dict):
        return item
    if hasattr(item, "model_dump"):
        return item.model_dump(exclude_none=True)
    if hasattr(item, "dict"):
        return item.dict(exclude_none=True)
    return dict(item)


def _extract_text(response: Any) -> str:
    output_text = getattr(response, "output_text", None)
    if output_text:
        return output_text

    chunks: list[str] = []
    for item in getattr(response, "output", []) or []:
        if _get_field(item, "type") == "message":
            for content in _get_field(item, "content", []) or []:
                text = _get_field(content, "text")
                if text:
                    chunks.append(text)
    return "\n".join(chunks).strip()


def _content_to_text(content: Any) -> str:
    if isinstance(content, TextContent):
        return content.text
    if hasattr(content, "text"):
        return str(content.text)
    return str(content)


async def index(_: Request) -> HTMLResponse:
    return HTMLResponse(APP_HTML)


async def status(_: Request) -> JSONResponse:
    return JSONResponse(
        {
            "name": "onshape-bot",
            "model": os.getenv("OPENAI_MODEL", DEFAULT_MODEL),
            "openaiConfigured": bool(os.getenv("OPENAI_API_KEY")),
            "onshapeConfigured": bool(
                os.getenv("ONSHAPE_ACCESS_KEY") and os.getenv("ONSHAPE_SECRET_KEY")
            ),
            "authRequired": _auth_required(),
        }
    )


async def tools(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _auth_error()

    available_tools = [_tool_to_dict(tool) for tool in await list_tools()]
    return JSONResponse({"tools": available_tools})


async def invoke_tool(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _auth_error()

    payload = await request.json()
    name = payload.get("name")
    arguments = payload.get("arguments") or {}
    if not isinstance(name, str) or not name:
        return JSONResponse({"error": "`name` is required"}, status_code=400)
    if not isinstance(arguments, dict):
        return JSONResponse({"error": "`arguments` must be an object"}, status_code=400)

    result = await call_tool(name, arguments)
    return JSONResponse({"content": [_content_to_text(item) for item in result]})


async def chat(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _auth_error()

    if not os.getenv("OPENAI_API_KEY"):
        return JSONResponse(
            {
                "error": (
                    "OPENAI_API_KEY is not set. You can still call /api/tools and "
                    "/api/tool, or set OPENAI_API_KEY to enable chat."
                )
            },
            status_code=503,
        )

    try:
        from openai import AsyncOpenAI
    except ImportError:
        return JSONResponse(
            {"error": "The `openai` package is not installed. Run `pip install -e .` again."},
            status_code=503,
        )

    payload = await request.json()
    message = payload.get("message")
    history = payload.get("history") or []
    if not isinstance(message, str) or not message.strip():
        return JSONResponse({"error": "`message` is required"}, status_code=400)
    if not isinstance(history, list):
        return JSONResponse({"error": "`history` must be an array"}, status_code=400)

    input_items: list[dict[str, Any]] = [
        {
            "role": item.get("role"),
            "content": item.get("content"),
        }
        for item in history
        if isinstance(item, dict)
        and item.get("role") in {"user", "assistant"}
        and isinstance(item.get("content"), str)
    ]
    if not input_items or input_items[-1].get("content") != message:
        input_items.append({"role": "user", "content": message})

    openai_tools = [_tool_to_openai(tool) for tool in await list_tools()]
    client = AsyncOpenAI()
    model = os.getenv("OPENAI_MODEL", DEFAULT_MODEL)

    for _ in range(MAX_TOOL_ROUNDS):
        response = await client.responses.create(
            model=model,
            instructions=SYSTEM_PROMPT,
            input=input_items,
            tools=openai_tools,
        )

        tool_outputs: list[dict[str, Any]] = []
        for item in getattr(response, "output", []) or []:
            if _get_field(item, "type") != "function_call":
                continue

            name = _get_field(item, "name")
            call_id = _get_field(item, "call_id")
            raw_args = _get_field(item, "arguments") or "{}"
            try:
                arguments = json.loads(raw_args)
            except json.JSONDecodeError:
                arguments = {}

            try:
                content = await call_tool(name, arguments)
                output = "\n".join(_content_to_text(part) for part in content)
            except Exception as exc:
                logger.exception("Tool call failed")
                output = f"Tool `{name}` failed: {exc}"

            tool_outputs.append(
                {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": output,
                }
            )

        if not tool_outputs:
            return JSONResponse({"message": _extract_text(response) or "Done."})

        response_output = getattr(response, "output", []) or []
        input_items.extend(_as_openai_input_item(item) for item in response_output)
        input_items.extend(tool_outputs)

    return JSONResponse(
        {"error": "The model used too many tool rounds. Try a smaller request."},
        status_code=502,
    )


def create_app() -> Starlette:
    app = Starlette(
        debug=os.getenv("ONSHAPE_APP_DEBUG") == "true",
        routes=[
            Route("/", index, methods=["GET"]),
            Route("/api/status", status, methods=["GET"]),
            Route("/api/tools", tools, methods=["GET"]),
            Route("/api/tool", invoke_tool, methods=["POST"]),
            Route("/api/chat", chat, methods=["POST"]),
        ],
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv("ONSHAPE_APP_CORS_ORIGINS", "*").split(","),
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    return app


asgi_app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Onshape Bot web app.")
    parser.add_argument("--host", default=os.getenv("ONSHAPE_APP_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("ONSHAPE_APP_PORT", "8080")))
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    import uvicorn

    if args.reload:
        uvicorn.run(
            "onshape_mcp.web_app:asgi_app",
            host=args.host,
            port=args.port,
            reload=True,
            reload_dirs=["./onshape_mcp"],
        )
    else:
        uvicorn.run(asgi_app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
