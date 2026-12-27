![opendaw-mcp — Your agent. A real DAW.](assets/brand/readme-cover.svg)

# opendaw-mcp

**Give your AI agent control of a real DAW.**

An MCP server for [openDAW](https://github.com/andremichelle/openDAW), a browser-based digital audio workstation. Create tracks and notes, route effects, mix, and render audio through an AI agent.

[Quick start](#quick-start) · [Workflow assistant](#assistant--session-aware-chat-reaassist-style) · [Tool catalog](TOOL_CATALOG.md) · [Examples](examples/)

## How it works

```text
AI agent → MCP (stdio/SSE) → Python → Playwright → headless Chromium → openDAW
```

The server drives a real openDAW instance via `page.evaluate()`. Project state lives in the browser's V8 context; Chromium starts lazily on the first DAW tool call.

**Start with lite mode**, the default. Use full mode when you need the complete tool surface; see [mode configuration](#lite-mode--recommended-for-weak-machines).

<!-- REPO-METRICS: tools=554 skills=2 dsp=134 examples=226 -->

<details>
<summary>Repository metrics and recognition</summary>

[![MCP Tools](https://img.shields.io/badge/MCP%20Tools-554-brightgreen)](TOOL_CATALOG.md)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-2-blue)](SKILLS/)
[![DSP Scripts](https://img.shields.io/badge/DSP%20Scripts-134-orange)](scripts/)
[![Examples](https://img.shields.io/badge/Examples-226-blue)](examples/)

<!-- badges:start -->
[![Featured on Twelve Tools](https://twelve.tools/badge0-white.svg)](https://twelve.tools)
<!-- badges:end -->

</details>

**Checks:** run the local [`make gate`](#development) before pushing. This project does not rely on a passing GitHub Actions badge.

## Quick start

Requirements: Python 3.10+, Node.js 20+ (only to build the openDAW host once), Chromium via Playwright.

```bash
pip install -r requirements.txt
playwright install chromium

# Build the openDAW headless host once — it is a separate, small Vite app
# (NOT the openDAW monorepo, which has no headless-daw directory):
git clone --depth 1 https://github.com/andremichelle/openDAW-headless ../headless-daw
cd ../headless-daw
# its vite.config.ts readFileSync()s these certs at config load, even for `vite build`
openssl req -x509 -newkey rsa:2048 -keyout localhost-key.pem -out localhost.pem -days 365 -nodes -subj "/CN=localhost"
npm install && npm run build
cd ..

# Serve the built host statically on http://localhost:5174 (no Node needed at runtime):
OPENDAW_STATIC_DIR=../headless-daw/dist python scripts/serve_static.py &

python server.py   # stdio transport
```

Client config example:

```json
{
  "mcpServers": {
    "opendaw": {
      "command": "python",
      "args": ["server.py"],
      "env": {
        "OPENDAW_URL": "http://localhost:5174",
        "OPENDAW_MCP_MODE": "lite"
      }
    }
  }
}
```

## Assistant — session-aware chat (ReaAssist-style)

`assistant.py` is a single-file, stdlib-only workflow assistant: it spawns this server in lite mode, reads the project state before every turn, and executes tool calls from any OpenAI-compatible endpoint with tool support. Destructive tools (`*delete*`) ask for confirmation unless `--yes` is passed.

```bash
OPENAI_BASE_URL=https://api.openai.com/v1 OPENAI_API_KEY=... \
OPENAI_MODEL=gpt-4o-mini python assistant.py        # --yes to skip confirms
python assistant.py --selftest                      # offline logic check
```

The full session still needs the headless host from Quick start; `--no-context` skips the per-turn state read. `tools/list` and chat work without it; DAW tools launch Chromium on first use.

## Lite mode — recommended for weak machines

Full mode registers all 553 tools; every tool schema costs tokens on each agent turn. Lite mode registers a curated set of 45 essential tools — about 91% less schema payload and a faster startup:


> **Note:** Lite mode is now the default. You only need to set `OPENDAW_MCP_MODE=full` if you want all tools.

```bash
OPENDAW_MCP_MODE=lite python server.py
```

Lite covers: project state, tracks, instruments, notes, regions, effects, mixing, BPM, markers, scriptable devices, render/export, and core composition helpers (drum pattern, bassline, melody, chord progression, mix preset).

## Low-memory tuning

Chromium is launched with low-RAM flags by default: `--disable-dev-shm-usage` (safe on Docker's 64 MB `/dev/shm`), `--disable-gpu`, `--mute-audio`, a V8 heap cap, and no background networking. Offline rendering is unaffected.

In Docker, `OPENDAW_SERVE_MODE=static` (the default in the image) replaces the Vite dev server with a zero-dependency Python static server (`scripts/serve_static.py`, ~10 MB RAM instead of ~300–500 MB for Node + Vite). The image builds the headless host at build time, so no Node.js is needed at runtime.

| Variable | Default | Description |
|---|---|---|
| `OPENDAW_V8_HEAP_MB` | `512` | V8 heap cap for the DAW page (`--max-old-space-size`) |
| `OPENDAW_CHROMIUM_ARGS` | — | Extra Chromium args, space-separated |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` | — | Use system Chromium instead of the bundled one |

## Environment variables

> **Note:** As of this update, `OPENDAW_MCP_MODE=lite` is now the default mode for better token efficiency. Use `OPENDAW_MCP_MODE=full` to enable all 500+ tools.


| Variable | Default | Description |
|---|---|---|
| `OPENDAW_URL` | `http://localhost:5174` | URL of the served openDAW host |
| `OPENDAW_HOST_DIR` | `../headless-daw` | Path to headless DAW host directory |
| `OPENDAW_EXPORT_DIR` | `../exports` | Rendered audio output directory |
| `OPENDAW_MCP_MODE` | `lite` | `lite` = 45 tools (default), `full` = all tools |
| `OPENDAW_SERVE_MODE` | `static` (Docker image) | `static` = serve a pre-built host via `scripts/serve_static.py` (no Node); `vite` = Vite dev server |
| `OPENDAW_STATIC_DIR` | `/opendaw/headless-daw/dist` | Directory served in static mode |
| `MCP_TRANSPORT` | `stdio` | `stdio` or `sse` |
| `FASTMCP_HOST` / `FASTMCP_PORT` | `127.0.0.1` / `8000` | SSE bind address |
| `NODE_BIN_DIR` | — | Prepended to PATH for Vite lookup (vite mode only) |

## Docker

```bash
docker build -t opendaw-mcp .
docker run --rm -p 8080:8080 opendaw-mcp
```

The image builds the openDAW headless host ([openDAW-headless](https://github.com/andremichelle/openDAW-headless)) from source, serves its static build via `scripts/serve_static.py`, and runs the server in SSE mode on `:8080`. There is no Node.js in the runtime image; give the container at least 1 GB RAM for comfortable rendering.

## Development

```bash
pip install -e ".[dev]"   # uv-managed venv has no pip: uv pip install -e ".[dev]"
make gate                 # registry + consistency + docs + selftest + ruff + pytest
python -m pytest tests/ -q
ruff check server.py opendaw_mcp
```

`make gate` is the pre-push check; nothing runs it for you.

See [ARCHITECTURE.md](ARCHITECTURE.md) for internals and [TOOL_CATALOG.md](TOOL_CATALOG.md) for the full tool list.

## License

Apache-2.0 — see [LICENSE](LICENSE).

## Related Zero-Dependency Tools

- [audio-pack-qc](https://github.com/secwork-hub/audio-pack-qc) — Zero-dependency Rust CLI & GitHub Action for offline WAV BS.1770-4 LUFS, true peak & cover release pack QC.
- [mcp-budget](https://github.com/secwork-hub/mcp-budget) — Zero-dependency Rust CLI & GitHub Action auditing MCP, Skills, and Rules token budgets (`--format github`, `--format html`, redacted secret checks).
- [anti-slop-kit](https://github.com/secwork-hub/anti-slop-kit) — Controlled-language writing skills & deterministic prose linters.
