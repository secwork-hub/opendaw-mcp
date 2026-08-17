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
Patch applied to `node_modules/@opendaw/studio-core/dist/{OfflineEngineRenderer,EngineWorklet}.js`
(re-apply after `npm install`):

```js
// before:
const url = new URL("@opendaw/nam-wasm/nam.wasm", import.meta.url);
const response = await fetch(url);
// after:
const response = await fetch("/nam.wasm");
```

plus `cp node_modules/@opendaw/nam-wasm/dist/nam.wasm public/nam.wasm`,
then `systemctl --user restart opendaw-vite`.

## MCP tool patch (this repo, server.py)

`mcp_opendaw_set_neuralamp_model` guarded on `fxAdapter.getModelJson`, which
this runtime's `NeuralAmpDeviceBox` lacks — guard extended to accept the box
by constructor name (committed here).
