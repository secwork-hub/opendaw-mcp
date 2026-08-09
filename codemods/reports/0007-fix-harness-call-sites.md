# 0007-fix-harness-call-sites

Repair every harness call site that report 0006 proved wrong. create_synth_track takes (name, synth_type) and both are required, so all nine eval sites and the one bench site get an explicit synth type -- 'Vaporisateur' is the value the passing smoke test already uses. Two add_effect names do not exist in the effect registry: 'Stereo' becomes 'StereoTool' and 'Distortion' becomes 'Waveshaper'. The benchmark's p95 index is rewritten as nearest-rank on a zero-based sorted list, which cannot fall below p50 and needs no new import. 'Filter' is deliberately left alone: the registry has no filter device and the follow-up report at the end of this spec is there to pick the right replacement rather than guess one.

Tracked in #70.

### `create_synth_track`

in `scripts/eval_harness.py` -- **9** match(es).

```python
>     106              await server.mcp_opendaw_create_synth_track("TechnoKick", "Vaporisateur")
```

```python
>     126              await server.mcp_opendaw_create_synth_track("DnBBreak", "Vaporisateur")
```

```python
>     147              await server.mcp_opendaw_create_synth_track("AmbientPad", "Vaporisateur")
```

```python
>     165              await server.mcp_opendaw_create_synth_track("LufsTest", "Vaporisateur")
```

```python
>     201              await server.mcp_opendaw_create_synth_track("KickSC", "Vaporisateur")
```

```python
>     202              await server.mcp_opendaw_create_synth_track("BassSC", "Vaporisateur")
```

```python
>     257              await server.mcp_opendaw_create_synth_track("Lead", "Vaporisateur")
```

```python
>     258              await server.mcp_opendaw_create_synth_track("Counter", "Vaporisateur")
```

```python
>     279              await server.mcp_opendaw_create_synth_track("FxChain", "Vaporisateur")
```

### `add_effect`

in `scripts/eval_harness.py` -- **6** match(es).

```python
>     213              await server.mcp_opendaw_add_effect(2, "Compressor")
```

```python
>     263              await server.mcp_opendaw_add_effect(2, "StereoTool")
```

```python
>     282              await server.mcp_opendaw_add_effect(1, "Waveshaper")
```

```python
>     284              await server.mcp_opendaw_add_effect(1, "Filter")
```

```python
>     286              await server.mcp_opendaw_add_effect(1, "Delay")
```

```python
>     288              await server.mcp_opendaw_add_effect(1, "Reverb")
```

### `points`

in `scripts/eval_harness.py` -- **2** match(es).

```python
      219              # add volume automation on bass to simulate duck pattern
      220              # duck: volume dips when kick hits, recovers between
>     221              points = json.dumps([
      222                  [0.0, 0.3],   # beat 0: kick hits → bass ducked
      223                  [0.5, 0.8],   # between kicks → bass recovers
```

```python
      229                  [3.5, 0.8],
      230              ])
>     231              auto_result = await server.mcp_opendaw_add_automation(2, 0, "mix", points)
      232              auto_data = json.loads(auto_result) if isinstance(auto_result, str) else auto_result
      233  
```

### `p95`

in `scripts/bench_bridge.py` -- **5** match(es).

```python
        2  """
        3  Bridge latency benchmark for opendaw-mcp.
        4  
>       5  Measures p50/p95 latency of typical operations:
        6  - get_full_project_state (read)
        7  - set_bpm (write)
        8  - create_synth_track (create)
```

```python
       60              "iterations": iterations,
       61              "errors": errors,
       62              "p50_ms": None,
>      63              "p95_ms": None,
       64              "mean_ms": None,
       65          }
       66  
```

```python
       66  
       67      latencies_sorted = sorted(latencies)
       68      p50 = statistics.median(latencies)
>      69      p95_idx = int(0.95 * (len(latencies_sorted) - 1) + 0.5)
       70      p95 = latencies_sorted[max(p95_idx, 0)]
       71  
       72      return {
```

```python
       67      latencies_sorted = sorted(latencies)
       68      p50 = statistics.median(latencies)
       69      p95_idx = int(0.95 * (len(latencies_sorted) - 1) + 0.5)
>      70      p95 = latencies_sorted[max(p95_idx, 0)]
       71  
       72      return {
       73          "operation": name,
```

```python
       74          "iterations": len(latencies),
       75          "errors": errors,
       76          "p50_ms": round(p50, 1),
>      77          "p95_ms": round(p95, 1),
       78          "mean_ms": round(statistics.mean(latencies), 1),
       79          "min_ms": round(min(latencies), 1),
       80          "max_ms": round(max(latencies), 1),
```

### `Results saved to`

in `scripts/bench_bridge.py` -- **1** match(es).

```python
      135  
      136      output = {
      137          "benchmark": "bridge_latency",
      138          "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
      139          "daw_url": OPENDAW_URL,
      140          "results": results,
      141      }
      142  
      143      print(json.dumps(output, indent=2))
      144  
      145      # Write to file for CI artifact
      146      out_path = os.environ.get("BENCH_OUTPUT", "/tmp/bench_results.json")
      147      with open(out_path, "w") as f:
      148          json.dump(output, f, indent=2)
>     149      print(f"\nResults saved to {out_path}", file=sys.stderr)
      150  
      151  
      152  if __name__ == "__main__":
      153      asyncio.run(main())
```

### `StereoTool`

in `server.py` -- **17** match(es).
Showing the first 2.

```python
     1406  @mcp.tool()
     1407  async def mcp_opendaw_add_effect(unit_index: int, effect_type: str) -> str:
     1408      """Add an audio effect to an audio unit's effect chain.
     1409  
     1410  effect_type: One of the audio effect names from mcp_opendaw_list_effects:
     1411      Compressor, Crusher, DattorroReverb, Delay, Fold, Gate,
>    1412      Maximizer, NeuralAmp (Tone3000), Reverb, Revamp, StereoTool,
     1413      Tidal, Vocoder, Waveshaper, Werkstatt
     1414  
     1415  Returns effect_index — use it with mcp_opendaw_set_effect_parameter.
     1416      """
     1417      safe_effect = effect_type.replace('"', '').replace('\\', '').replace("'", "")
     1418      result = await bridge.evaluate(f"""() => {{
```

```python
     2204      """Set a boolean parameter on an audio effect.
     2205  
     2206      Covers device-specific boolean fields not exposed through the generic float setter:
     2207      - Compressor: lookahead, automakeup, autoattack, autorelease
     2208      - Gate: inverse
     2209      - Maximizer: lookahead
>    2210      - StereoTool: invertL, invertR, swap
     2211      - NeuralAmp: mono
     2212      - Delay: freeTimeSync (if available)
     2213  
     2214      unit_index: Audio unit index.
     2215      effect_index: Effect position in the chain (0-based).
     2216      parameter_name: Boolean field name (e.g. "lookahead", "automakeup", "inverse", "mono").
```

### `cutoff`

in `server.py` -- **38** match(es).
Showing the first 3.

```python
     2630  Returns:
     2631    - oscillators: [{index, waveform, volume, octave, tune}]
     2632    - lfo: {waveform, rate, sync, attack, decay, release}
     2633    - noise: {volume, attack, decay, release}
>    2634    - main: cutoff, resonance, attack, release, filterEnvelope, decay, sustain, etc.
     2635  """
     2636      result = await bridge.evaluate(f"""() => {{
     2637          const h = window.DAW_HELPERS;
     2638          const unitIdx = {unit_index};
```

```python
     2791  
     2792  unit_index: Audio unit index (-1 = auto-detect first non-master AU with an instrument).
     2793  
     2794  Returns instrument type, all parameter fields with values, units, and constraints.
>    2795  Works with: Vaporisateur (cutoff/resonance/ADSR/etc), Tape (flutter/wow/noise/saturation),
     2796  Nano (volume/release), Soundfont (presetIndex), MIDIOutput (channel), Playfield, Apparat.
     2797  """
     2798      result = await bridge.evaluate(f"""() => {{
     2799          const h = window.DAW_HELPERS;
```

```python
     2851  async def mcp_opendaw_set_instrument_param(unit_index: int, param_name: str, value: float, param_index: int) -> str:
     2852      """Set a parameter on the instrument connected to an audio unit.
     2853  
     2854  unit_index: Audio unit index (-1 = auto-detect first non-master AU with an instrument).
>    2855  param_name: Field name (e.g. "cutoff", "resonance", "attack", "flutter", "volume", "channel").
     2856  value: New value for the parameter.
     2857  param_index: Alternative — set by field index instead of name (-1 = use name).
     2858  
     2859  Works with any instrument type. Returns old and new values.
```

## Changes

- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/bench_bridge.py`: replaced **1** occurrence(s)
- `scripts/bench_bridge.py`: replaced **1** occurrence(s)

