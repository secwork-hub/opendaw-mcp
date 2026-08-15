#!/usr/bin/env python3
"""assistant.py — session-aware workflow assistant for openDAW (ReaAssist-style).

Talks to server.py (this repo) over MCP stdio in lite mode, and to any
OpenAI-compatible chat endpoint with tool calling. Reads project state before
each turn, executes tool calls after an explicit confirm for destructive ones.

    OPENAI_BASE_URL=http://127.0.0.1:8000/v1 OPENAI_API_KEY=... \
    OPENAI_MODEL=glm-5.2 python assistant.py

Stdlib only. Requires the server's own deps (mcp, playwright) for the child.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

MAX_TOOL_ROUNDS = 12
CONTEXT_CHARS = 6000
STATE_TOOL = "mcp_opendaw_get_full_project_state"

SYSTEM_PROMPT = (
    "You are a session-aware workflow assistant for openDAW, running inside the\n"
    "opendaw-mcp bridge. You help with technical session work: tracks, notes,\n"
    "regions, effects, routing, mixing, markers, rendering, and openDAW questions.\n"
    "You are NOT a generative creative tool: the user makes artistic decisions,\n"
    "you execute clearly described technical work via the mcp_opendaw_* tools.\n"
    "The current project state is provided each turn; prefer reading it over\n"
    "guessing. Use tools deliberately, report what you changed, and keep answers\n"
    "short. If a request is destructive (delete track/note/region), say so first.\n"
    "mcp_opendaw_undo / mcp_opendaw_redo revert changes; use them to roll back\n"
    "mistakes, and mcp_opendaw_export_dawproject to save the session before\n"
    "large batches of changes."
)


def is_destructive(name: str) -> bool:
    return "delete" in name.lower()


def mcp_to_openai_tools(mcp_tools: list[dict]) -> list[dict]:
    out = []
    for t in mcp_tools:
        out.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description") or "",
                "parameters": t.get("inputSchema") or {"type": "object", "properties": {}},
            },
        })
    return out


def tool_result_text(result: dict) -> str:
    parts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    text = "\n".join(parts) or json.dumps(result)[:2000]
    if result.get("isError"):
        text = f"TOOL ERROR: {text}"
    return text


class McpChild:
    """Minimal MCP stdio client around `python server.py`."""

    def __init__(self, server_script: Path):
        self.server_script = server_script
        self._id = 0
        self.proc: asyncio.subprocess.Process | None = None
        self._pending: dict[int, asyncio.Future] = {}
        self._reader_task: asyncio.Task | None = None

    async def start(self) -> None:
        env = dict(os.environ, OPENDAW_MCP_MODE="lite", MCP_TRANSPORT="stdio")
        self.proc = await asyncio.create_subprocess_exec(
            sys.executable, str(self.server_script),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=sys.stderr, env=env, cwd=str(self.server_script.parent),
        )
        self._reader_task = asyncio.create_task(self._read_loop())
        await self._request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "opendaw-assistant", "version": "0.1.0"},
        })
        await self._notify("notifications/initialized", {})

    async def _read_loop(self) -> None:
        assert self.proc and self.proc.stdout
        while True:
            line = await self.proc.stdout.readline()
            if not line:
                break
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "id" in msg and msg["id"] in self._pending:
                fut = self._pending.pop(msg["id"])
                if "error" in msg:
                    fut.set_exception(RuntimeError(msg["error"].get("message", str(msg["error"]))))
                else:
                    fut.set_result(msg.get("result"))

    async def _send(self, payload: dict) -> None:
        assert self.proc and self.proc.stdin
        self.proc.stdin.write((json.dumps(payload) + "\n").encode())
        await self.proc.stdin.drain()

    async def _notify(self, method: str, params: dict) -> None:
        await self._send({"jsonrpc": "2.0", "method": method, "params": params})

    async def _request(self, method: str, params: dict, timeout: float = 600.0):
        assert self.proc
        self._id += 1
        fut: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending[self._id] = fut
        await self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        return await asyncio.wait_for(fut, timeout)

    async def list_tools(self) -> list[dict]:
        res = await self._request("tools/list", {})
        return res.get("tools", [])

    async def call_tool(self, name: str, arguments: dict, timeout: float = 600.0) -> dict:
        return await self._request("tools/call", {"name": name, "arguments": arguments}, timeout)

    async def stop(self) -> None:
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
            try:
                await asyncio.wait_for(self.proc.wait(), 5)
            except asyncio.TimeoutError:
                self.proc.kill()
        if self._reader_task:
            self._reader_task.cancel()


def chat_completion(base_url: str, api_key: str, model: str,
                    messages: list[dict], tools: list[dict]) -> dict:
    body = json.dumps({
        "model": model, "messages": messages, "tools": tools, "tool_choice": "auto",
    }).encode()
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise RuntimeError(f"LLM HTTP {e.code}: {detail}") from None


async def fetch_session_state(mcp: McpChild) -> str:
    try:
        res = await mcp.call_tool(STATE_TOOL, {}, timeout=300)
        return tool_result_text(res)[:CONTEXT_CHARS]
    except Exception as e:  # noqa: BLE001 — session context is best-effort
        return f"(project state unavailable: {e})"


def confirm(tool_name: str, arguments: dict) -> bool:
    print(f"  [destructive] {tool_name}({json.dumps(arguments, ensure_ascii=False)[:200]})")
    return input("  run? [y/N] ").strip().lower() == "y"


async def run_turn(mcp: McpChild, tools: list[dict], messages: list[dict],
                   user_text: str, cfg: dict) -> None:
    state = await fetch_session_state(mcp) if not cfg["no_context"] else "(context disabled)"
    messages.append({"role": "user", "content": (
        f"[current project state]\n{state}\n\n[request]\n{user_text}")})
    for _ in range(MAX_TOOL_ROUNDS):
        res = chat_completion(cfg["base_url"], cfg["api_key"], cfg["model"], messages, tools)
        msg = res["choices"][0]["message"]
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            print(f"\n{msg.get('content') or '(no reply)'}\n")
            return
        for call in calls:
            fn = call["function"]
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            if is_destructive(fn["name"]) and not cfg["yes"] and not confirm(fn["name"], args):
                result = "SKIPPED: user declined to run this destructive tool"
            else:
                print(f"  [tool] {fn['name']}({json.dumps(args, ensure_ascii=False)[:120]})")
                try:
                    result = tool_result_text(await mcp.call_tool(fn["name"], args))
                except Exception as e:  # noqa: BLE001 — report, don't crash the loop
                    result = f"TOOL ERROR: {e}"
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": result[:CONTEXT_CHARS]})
    print("\n(hit tool-round limit; stopping)\n")


async def main() -> int:
    cfg = {
        "base_url": os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        "api_key": os.environ.get("OPENAI_API_KEY", ""),
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        "yes": "--yes" in sys.argv,
        "no_context": "--no-context" in sys.argv,
    }
    if "--selftest" in sys.argv:
        tools = mcp_to_openai_tools([{"name": "t", "description": "d"}])
        assert tools[0]["function"]["parameters"]["type"] == "object"
        assert is_destructive("mcp_opendaw_delete_track")
        assert not is_destructive("mcp_opendaw_set_track_volume")
        assert tool_result_text({"content": [{"type": "text", "text": "ok"}]}) == "ok"
        assert tool_result_text({"isError": True, "content": []}).startswith("TOOL ERROR")
        print("selftest OK")
        return 0
    if not cfg["api_key"]:
        print("set OPENAI_API_KEY (and optionally OPENAI_BASE_URL / OPENAI_MODEL)", file=sys.stderr)
        return 2

    server = Path(__file__).resolve().parent / "server.py"
    mcp = McpChild(server)
    print("starting opendaw-mcp server (lite mode)...", file=sys.stderr)
    await mcp.start()
    try:
        raw = await mcp.list_tools()
        tools = mcp_to_openai_tools(raw)
        print(f"ready: {len(tools)} tools, model {cfg['model']}. Ctrl-D to quit.\n", file=sys.stderr)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        while True:
            try:
                user_text = input("you> ").strip()
            except EOFError:
                break
            if user_text:
                await run_turn(mcp, tools, messages, user_text, cfg)
    finally:
        await mcp.stop()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
