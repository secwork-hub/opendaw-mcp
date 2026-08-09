# 0006-inventory-tool-signatures

Report-only: capture the exact signatures of the tools that the eval harness and the latency benchmark call, so that the fix for the failures newly made visible by #66 is written from the source rather than from guesses.

Tracked in #66.

### `def mcp_opendaw_create_synth_track`

in `server.py` -- **1** match(es).

```python
     1193              unit_index: unitIndex,
     1194              track_index: trackIndex >= 0 ? trackIndex : 0,
     1195              instrument_au: String(instrumentAU.address),
     1196              tape_device: String(tapeDevice.address),
     1197              track_box: String(trackBox.address),
     1198          }};
     1199      }}""")
     1200      return _wrap_eval(result)
     1201  
     1202  @mcp.tool()
>    1203  async def mcp_opendaw_create_synth_track(name: str, synth_type: str) -> str:
     1204      """Create a new instrument audio unit with a synthesizer device and a note track.
     1205  
     1206  Unlike create_instrument_track (which creates a Tape device for audio playback),
     1207  this creates a MIDI synthesizer that responds to notes from create_note.
     1208  
     1209  synth_type: 'vaporisateur' (subtractive synth, default), 'nano' (simple synth),
     1210              'soundfont' (SF2 player, needs sample), 'apparat' (FM synth).
     1211  name: Display name for the instrument.
     1212  
     1213  Returns unit_index and track_index for use with create_note.
```

### `def mcp_opendaw_set_effect_parameter`

in `server.py` -- **4** match(es).

```python
     2143              enabled: effectBox.enabled?.getValue?.() ?? true,
     2144              minimized: effectBox.minimized?.getValue?.() ?? false,
     2145              sidechain_connected: sidechainConnected,
     2146              parameter_count: params.length,
     2147              parameters: params,
     2148          }};
     2149      }}""")
     2150      return _wrap_eval(result)
     2151  
     2152  @mcp.tool()
>    2153  async def mcp_opendaw_set_effect_parameter(unit_index: int, effect_index: int, parameter_name: str, value: float) -> str:
     2154      """Set a parameter on an audio effect.
     2155  
     2156  unit_index: Audio unit index.
     2157  effect_index: Effect position in the chain (0-based).
     2158  parameter_name: Parameter name from mcp_opendaw_list_effect_parameters (e.g. "inputGain", "mix", "equation").
     2159  value: Numeric value for float params. For string params (like Waveshaper equation), pass the string as parameter_name=value pair — use parameter_name="equation" and value as a special case.
     2160  
     2161  Examples:
     2162      set_effect_parameter(0, 0, "inputGain", 12.0)  # Waveshaper +12dB input
     2163      set_effect_parameter(0, 0, "mix", 1.0)          # 100% wet
```

```python
     2193              success: true,
     2194              parameter: paramName,
     2195              old_value: oldValue,
     2196              new_value: field.getValue(),
     2197              effect: effectBox.constructor.name,
     2198          }};
     2199      }}""")
     2200      return _wrap_eval(result)
     2201  
     2202  @mcp.tool()
>    2203  async def mcp_opendaw_set_effect_parameter_bool(unit_index: int, effect_index: int, parameter_name: str, value: bool) -> str:
     2204      """Set a boolean parameter on an audio effect.
     2205  
     2206      Covers device-specific boolean fields not exposed through the generic float setter:
     2207      - Compressor: lookahead, automakeup, autoattack, autorelease
     2208      - Gate: inverse
     2209      - Maximizer: lookahead
     2210      - StereoTool: invertL, invertR, swap
     2211      - NeuralAmp: mono
     2212      - Delay: freeTimeSync (if available)
     2213  
```

```python
     2247              success: true,
     2248              parameter: paramName,
     2249              old_value: oldValue,
     2250              new_value: field.getValue(),
     2251              effect: effectBox.constructor.name,
     2252          }};
     2253      }}""")
     2254      return _wrap_eval(result)
     2255  
     2256  @mcp.tool()
>    2257  async def mcp_opendaw_set_effect_parameter_int(unit_index: int, effect_index: int, parameter_name: str, value: int) -> str:
     2258      """Set an integer parameter on an audio effect.
     2259  
     2260      Covers device-specific integer fields not exposed through the generic float setter:
     2261      - Vocoder: bandCount
     2262      - StereoTool: panningMixing
     2263      - Fold: overSampling
     2264      - Crusher: bits
     2265      - Delay: version (internal)
     2266  
     2267      Note: device-specific tools (set_vocoder_band_count, set_fold_oversampling, etc.)
```

```python
     2302              success: true,
     2303              parameter: paramName,
     2304              old_value: oldValue,
     2305              new_value: field.getValue(),
     2306              effect: effectBox.constructor.name,
     2307          }};
     2308      }}""")
     2309      return _wrap_eval(result)
     2310  
     2311  @mcp.tool()
>    2312  async def mcp_opendaw_set_effect_parameter_string(unit_index: int, effect_index: int, parameter_name: str, string_value: str) -> str:
     2313      """Set a string parameter on an audio effect (e.g. Waveshaper equation).
     2314  
     2315  unit_index: Audio unit index.
     2316  effect_index: Effect position in the chain.
     2317  parameter_name: Parameter name (e.g. "equation").
     2318  string_value: String value (e.g. "hardclip", "tanh", "cubicSoft", "sigmoid", "arctan", "asymmetric").
     2319  """
     2320      safe_value = string_value.replace('"', '').replace("'", '').replace('\\', '')
     2321      safe_param = parameter_name.replace('"', '').replace('\\', '').replace("'", "")
     2322      result = await bridge.evaluate(f"""() => {{
```

### `def mcp_opendaw_add_automation`

in `server.py` -- **1** match(es).

```python
     6243          if isinstance(b64, str) and b64:
     6244              wav_bytes = b64mod.b64decode(b64)
     6245              filepath = os.path.join(export_dir, f"{safe_name}.wav")
     6246              with open(filepath, "wb") as f:
     6247                  f.write(wav_bytes)
     6248              result["filepath"] = filepath
     6249              result["file_size_mb"] = round(os.path.getsize(filepath) / (1024*1024), 2)
     6250      return _wrap_eval(result)
     6251  
     6252  @mcp.tool()
>    6253  async def mcp_opendaw_add_automation(unit_index: int, effect_index: int, parameter_name: str, points: str) -> str:
     6254      """Add parameter automation to an effect on an audio unit.
     6255  
     6256  Creates an automation track + value clip + value events.
     6257  Automation points control the parameter over time.
     6258  
     6259  unit_index: Audio unit index.
     6260  effect_index: Effect position in the chain.
     6261  parameter_name: Parameter to automate (e.g. "cutoff", "volume", "mix").
     6262  points: JSON array of [position_beats, value_0_to_1] pairs.
     6263          Example: "[[0, 0.5], [4, 1.0], [8, 0.5]]"
```

### `def mcp_opendaw_connect_sidechain`

in `server.py` -- **1** match(es).

```python
     6732          return {{
     6733              success: true,
     6734              unit_index: unitIdx,
     6735              clip_count: clipList.length,
     6736              clips: clipList,
     6737          }};
     6738      }}""")
     6739      return _wrap_eval(result)
     6740  
     6741  @mcp.tool()
>    6742  async def mcp_opendaw_connect_sidechain(source_unit_index: int, target_unit_index: int, effect_index: int) -> str:
     6743      """Connect one audio unit's output as sidechain source to a Compressor/Gate on another unit.
     6744  
     6745  source_unit_index: Audio unit whose output triggers the sidechain (e.g. drums).
     6746  target_unit_index: Audio unit with the Compressor/Gate effect (e.g. bass).
     6747  effect_index: Effect position on the target unit (must have a sideChain field).
     6748  
     6749  The target effect must be Compressor, Gate, Vocoder, or any effect with Pointers.SideChain.
     6750  """
     6751      result = await bridge.evaluate(f"""() => {{
     6752          const h = window.DAW_HELPERS;
```

### `def mcp_opendaw_render_full`

in `server.py` -- **3** match(es).

```python
     5853          if isinstance(b64, str) and b64:
     5854              wav_bytes = b64mod.b64decode(b64)
     5855              filepath = os.path.join(export_dir, f"{safe_name}.wav")
     5856              with open(filepath, "wb") as f:
     5857                  f.write(wav_bytes)
     5858              result["filepath"] = filepath
     5859              result["file_size_mb"] = round(os.path.getsize(filepath) / (1024*1024), 2)
     5860      return _wrap_eval(result)
     5861  
     5862  @mcp.tool()
>    5863  async def mcp_opendaw_render_full(filename: str = "full_mix", sample_rate: int = 48000) -> str:
     5864      """Render the entire project as a single stereo WAV file (full mixdown).
     5865  
     5866      filename: Output filename (without .wav extension).
     5867      sample_rate: Export sample rate (default 48000).
     5868  
     5869      Uses OfflineEngineRenderer with Option.None (no stems config = full mix).
     5870      Renders from beat 0 to the end of the last region.
     5871  
     5872      Returns the path to the exported WAV and audio metadata.
     5873      """
```

```python
    13884          "format": fmt,
    13885          "source_size_bytes": wav_size,
    13886          "output_size_bytes": out_size,
    13887          "compression_ratio": round(out_size / wav_size, 3) if wav_size > 0 else 0,
    13888          "source_size_mb": round(wav_size / (1024*1024), 2),
    13889          "output_size_mb": round(out_size / (1024*1024), 2),
    13890      })
    13891  
    13892  
    13893  @mcp.tool()
>   13894  async def mcp_opendaw_render_full_format(filename: str = "full_mix", sample_rate: int = 48000, format: str = "wav", bitrate: str = "320k") -> str:
    13895      """Render the entire project and convert to MP3 or FLAC in one step.
    13896  
    13897      filename: Output filename (without extension).
    13898      sample_rate: Export sample rate (default 48000).
    13899      format: 'wav' (default), 'mp3', or 'flac'. MP3/FLAC uses system ffmpeg.
    13900      bitrate: MP3 bitrate for CBR (default '320k'). Ignored for WAV/FLAC.
    13901  
    13902      Combines render_full + convert_audio. Returns both WAV and converted file paths.
    13903      """
    13904      # First render to WAV
```

```python
    51138          "total_notes": total_notes,
    51139          "pipeline_steps": pipeline_steps,
    51140          "pipeline_complete": all(s.get("status") == "ok" for s in pipeline_steps) if pipeline_steps else False,
    51141          "ready_for_export": all(r.get("status") == "ok" for r in results),
    51142          "structure": " → ".join(f"{r[0]}({r[1]})" for r in resolved_sections),
    51143          "next_step": "call render_full_song to render the entire track, or export_audio for individual stems",
    51144      }, indent=2)
    51145  
    51146  
    51147  @mcp.tool()
>   51148  async def mcp_opendaw_render_full_song(
    51149      filename: str = "full_song",
    51150      sample_rate: int = 48000,
    51151      tail_beats: int = 4,
    51152  ) -> str:
    51153      """Render the entire project — auto-detects song length from all regions.
    51154  
    51155      Scans all note and audio regions across all tracks to find the latest
    51156      ending point, then renders from beat 0 to that point plus a configurable
    51157      tail for reverb/delay tails. No manual beat counting needed.
    51158  
```

### `create_synth_track`

in `scripts/eval_harness.py` -- **9** match(es).

```python
>     106              await server.mcp_opendaw_create_synth_track("TechnoKick")
```

```python
>     126              await server.mcp_opendaw_create_synth_track("DnBBreak")
```

```python
>     147              await server.mcp_opendaw_create_synth_track("AmbientPad")
```

```python
>     165              await server.mcp_opendaw_create_synth_track("LufsTest")
```

```python
>     201              await server.mcp_opendaw_create_synth_track("KickSC")
```

```python
>     202              await server.mcp_opendaw_create_synth_track("BassSC")
```

```python
>     257              await server.mcp_opendaw_create_synth_track("Lead")
```

```python
>     258              await server.mcp_opendaw_create_synth_track("Counter")
```

```python
>     279              await server.mcp_opendaw_create_synth_track("FxChain")
```

### `add_effect`

in `scripts/eval_harness.py` -- **6** match(es).

```python
>     213              await server.mcp_opendaw_add_effect(2, "Compressor")
```

```python
>     263              await server.mcp_opendaw_add_effect(2, "Stereo")
```

```python
>     282              await server.mcp_opendaw_add_effect(1, "Distortion")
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

## Changes

None -- this spec only reports.

