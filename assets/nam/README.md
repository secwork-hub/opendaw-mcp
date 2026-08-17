# NAM (Tone3000) amp models

Source: tone3000.com (ex-ToneHunt) public Supabase API —
`https://api.tone3000.com/rest/v1/models?select=id,name,model_url&name=ilike.*5150*`
(anon key lives in the tone3000.com JS bundles; `model_url` is a direct
public-storage `.nam` download). Downloaded 2026-08-17.

- `evh5150iii_green_midgain_sd1_v1.nam` — **v1 WaveNet (0.5.4), THE WORKING
  ONE.** Gemini A/B: real amp tone 8.5/10 vs SF2 dist 4.5/10; pipeline `--nam`.
- `evh_5150iii_ch3_od808.nam`, `mesa_triple_rect_higain.nam` — A2
  (SlimmableContainer). nam-wasm 1.0.3 in headless-daw **silently bypasses**
  A2 (render identical to dry, verified by md5). Kept for when the runtime
  gains A2 support.

## Runtime requirement (headless-daw)

`@opendaw/studio-core` resolves `nam.wasm` relative to the worker URL, which
404s under Vite (SPA fallback returns HTML → wasm "magic word" CompileError).
Recovery point: `scripts/patch_studio_core_nam.py` (idempotent; patches both
dist files to `fetch("/nam.wasm")`, copies the wasm to `public/`, verified
against studio-core 0.0.148). Re-run after any `npm install`, then
`systemctl --user restart opendaw-vite`.

ponytail: Vite dev-serve only — the wasm lands in `public/`; the static
`serve_static.py` tree (`dist/`) gets no copy, add one there if that mode
ever runs NAM.

## MCP tool patch (this repo, server.py)

`mcp_opendaw_set_neuralamp_model` guarded on `fxAdapter.getModelJson`, which
this runtime's `NeuralAmpDeviceBox` lacks — guard extended to accept the box
by constructor name, mirrored in `mcp_opendaw_get_neuralamp_model` (both
committed here).
