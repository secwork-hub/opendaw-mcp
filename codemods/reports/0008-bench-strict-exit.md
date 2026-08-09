# 0008-bench-strict-exit

Close the second half of #71. The benchmark currently exits 0 even when an operation failed every single iteration -- run 31 reported errors 5/5 for both create_synth_track and create_note and still went green. Two conditions now fail the script after the artifact is written, so the JSON is still uploaded for diagnosis: an operation with p50_ms None had zero successful iterations, and a p95 below p50 means the percentile arithmetic regressed. Single quotes are used inside the added block only to keep the codemod payload free of escaped quotes; ruff does not lint scripts/. The trailing reports gather the eval harness tail, which still exits 0 regardless of score, and the parameter surface of Revamp and Tidal, needed to replace the non-existent 'Filter' effect with a real device rather than a guess.

Tracked in #71.

### `sys.exit`

in `scripts/bench_bridge.py` -- **1** match(es).

```python
      159          for r in results
      160          if r.get('p50_ms') is not None
      161          and r.get('p95_ms') is not None
      162          and r['p95_ms'] < r['p50_ms']
      163      ]
      164      if dead:
      165          print('FAIL: no successful iterations for: ' + ', '.join(dead), file=sys.stderr)
      166      if inverted:
      167          print('FAIL: p95 below p50 for: ' + ', '.join(inverted), file=sys.stderr)
      168      if dead or inverted:
>     169          sys.exit(1)
      170  
      171  
      172  if __name__ == "__main__":
      173      asyncio.run(main())
```

### `overall_score`

in `scripts/eval_harness.py` -- **2** match(es).

```python
      300  
      301      finally:
      302          await server.bridge.stop()
      303  
      304      total_passed = sum(r["passed"] for r in results)
      305      total_checks = sum(r["total"] for r in results)
      306      overall = round(total_passed / total_checks, 2) if total_checks > 0 else 0
      307  
      308      output = {
      309          "benchmark": "agent_eval_harness_v1.2",
      310          "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
      311          "scenarios": results,
>     312          "overall_score": overall,
      313          "total_passed": total_passed,
      314          "total_checks": total_checks,
      315          "scenario_count": len(results),
      316      }
      317  
      318      # Score history: append to history file if EVAL_HISTORY set
      319      history_path = os.environ.get("EVAL_HISTORY", "/tmp/eval_history.json")
      320      history = []
      321      if os.path.exists(history_path):
      322          try:
      323              history = json.loads(open(history_path).read())
      324          except Exception:
```

```python
      317  
      318      # Score history: append to history file if EVAL_HISTORY set
      319      history_path = os.environ.get("EVAL_HISTORY", "/tmp/eval_history.json")
      320      history = []
      321      if os.path.exists(history_path):
      322          try:
      323              history = json.loads(open(history_path).read())
      324          except Exception:
      325              history = []
      326      history.append({
      327          "timestamp": output["timestamp"],
      328          "version": "v1.2",
>     329          "overall_score": overall,
      330          "total_passed": total_passed,
      331          "total_checks": total_checks,
      332          "scenario_count": len(results),
      333      })
      334      # Keep last 50 runs
      335      history = history[-50:]
      336      with open(history_path, "w") as f:
      337          json.dump(history, f, indent=2)
      338  
      339      print(json.dumps(output, indent=2))
      340  
      341      out_path = os.environ.get("EVAL_OUTPUT", "/tmp/eval_results.json")
```

### `Revamp`

in `server.py` -- **66** match(es).
Showing the first 2.

```python
     1402          };
     1403      }""")
     1404      return _wrap_eval(result)
     1405  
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
     1419          const h = window.DAW_HELPERS;
     1420          const ef = window.DAW_EffectFactories;
     1421          const effectType = "{safe_effect}";
     1422          const unitIndex = {unit_index};
```

```python
    12120                  new_value: box.crush.getValue(),
    12121              }};
    12122          }} catch(e) {{
    12123              return {{error: e.message}};
    12124          }}
    12125      }}""")
    12126      return _wrap_eval(result)
    12127  
    12128  @mcp.tool()
    12129  async def mcp_opendaw_set_revamp_filter(unit_index: int, effect_index: int, section: str, enabled: bool, frequency: float = 0.0, gain: float = 0.0, q: float = 1.0, order: int = 1) -> str:
>   12130      """Configure a filter section on a Revamp (parametric EQ) effect.
    12131  
    12132      unit_index: AU index.
    12133      effect_index: Effect index in the audio effect chain (must be a Revamp).
    12134      section: One of: "highpass", "lowshelf", "lowbell", "midbell", "highbell", "highshelf", "lowpass".
    12135      enabled: Enable/disable this filter section.
    12136      frequency: Center/cutoff frequency in Hz (20-20000, exponential).
    12137      gain: Boost/cut in dB (-24 to 24, for shelves and bells only).
    12138      q: Bandwidth/resonance (0.01-10, for bells and LPF).
    12139      order: Filter steepness 1-4 (for HPF/LPF only).
    12140      """
```

### `Tidal`

in `server.py` -- **4** match(es).
Showing the first 2.

```python
     1403      }""")
     1404      return _wrap_eval(result)
     1405  
     1406  @mcp.tool()
     1407  async def mcp_opendaw_add_effect(unit_index: int, effect_type: str) -> str:
     1408      """Add an audio effect to an audio unit's effect chain.
     1409  
     1410  effect_type: One of the audio effect names from mcp_opendaw_list_effects:
     1411      Compressor, Crusher, DattorroReverb, Delay, Fold, Gate,
     1412      Maximizer, NeuralAmp (Tone3000), Reverb, Revamp, StereoTool,
>    1413      Tidal, Vocoder, Waveshaper, Werkstatt
     1414  
     1415  Returns effect_index — use it with mcp_opendaw_set_effect_parameter.
     1416      """
     1417      safe_effect = effect_type.replace('"', '').replace('\\', '').replace("'", "")
     1418      result = await bridge.evaluate(f"""() => {{
     1419          const h = window.DAW_HELPERS;
     1420          const ef = window.DAW_EffectFactories;
     1421          const effectType = "{safe_effect}";
     1422          const unitIndex = {unit_index};
     1423  
```

```python
    11909                  new_value: box.panningMixing.getValue(),
    11910              }};
    11911          }} catch(e) {{
    11912              return {{error: e.message}};
    11913          }}
    11914      }}""")
    11915      return _wrap_eval(result)
    11916  
    11917  @mcp.tool()
    11918  async def mcp_opendaw_set_tidal_rate(unit_index: int, effect_index: int, rate: str) -> str:
>   11919      """Set the LFO rate on a Tidal effect using a musical fraction string.
    11920  
    11921      unit_index: AU index.
    11922      effect_index: Effect index in the audio effect chain (must be a Tidal).
    11923      rate: Musical fraction — one of:
    11924          "1/1", "1/2", "1/3", "3/16", "1/6", "1/8", "3/32", "1/12",
    11925          "1/16", "3/64", "1/24", "1/32", "1/48", "1/64", "1/96", "1/128".
    11926      """
    11927      if rate not in TIDAL_RATE_MAP:
    11928          return _err(f"Invalid rate '{rate}'. Valid: {', '.join(sorted(TIDAL_RATE_MAP.keys()))}")
    11929      idx = TIDAL_RATE_MAP[rate]
```

## Changes

- `scripts/bench_bridge.py`: replaced **1** occurrence(s)

