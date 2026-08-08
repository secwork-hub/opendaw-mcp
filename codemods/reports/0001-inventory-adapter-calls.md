# 0001-inventory-adapter-calls

Read the one function that nobody outside a checkout can read, and inventory every .adapters() call site around it, before proposing an edit for #63. Report only -- this spec changes nothing. The retracted root cause in #44 came from reasoning about code that had not been read; this is the cheap way to avoid repeating that.

Tracked in #63.

### `async def mcp_opendaw_get_full_project_state`

in `server.py` -- **1** match(es).

```python
    10405      track_index: Track index within the AU.
    10406      region_index: Region index.
    10407      delta_beats: Shift amount in beats (positive = content moves left, region shrinks from left).
    10408  
    10409      Returns new position, duration, and loopDuration, or error.
    10410      """
    10411      delta_ppqn = int(delta_beats * 960)
    10412      result = await bridge.evaluate(f"""() => {{
    10413          const h = window.DAW_HELPERS;
    10414          const auAdapters = h.allAUs();
    10415          if ({unit_index} >= auAdapters.length) return {{error: "No AU at {unit_index}"}};
    10416          const auAdapter = auAdapters[{unit_index}];
    10417          const trackAdapters = auAdapter.tracks.collection.adapters();
    10418          if ({track_index} >= trackAdapters.length) return {{error: "No track {track_index}"}};
    10419          const trackAdapter = trackAdapters[{track_index}];
    10420          const regions = trackAdapter.regions.collection.asArray();
    10421          if ({region_index} >= regions.length) return {{error: "No region {region_index}"}};
    10422          const region = regions[{region_index}];
    10423          try {{
    10424              h.editing.modify(() => {{
    10425                  region.moveContentStart({delta_ppqn});
    10426              }});
    10427              return {{
    10428                  success: true,
    10429                  new_position: region.position,
    10430                  new_duration: region.duration,
    10431                  new_loop_duration: region.loopDuration,
    10432              }};
    10433          }} catch(e) {{
    10434              return {{error: e.message}};
    10435          }}
    10436      }}""")
    10437      return _wrap_eval(result)
    10438  
    10439  
    10440  # ─────────────────────────────────────────────────────────────────────
    10441  # Inspection Helpers (155-157) — using DAW_HELPERS
    10442  # ─────────────────────────────────────────────────────────────────────
    10443  
    10444  @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
    10445  async def mcp_opendaw_get_track_info(unit_index: int, track_index: int) -> str:
    10446      """Get detailed info about a track — type, regions, clips, enabled state, target.
    10447  
    10448      unit_index: AU index.
    10449      track_index: Track index within the AU.
    10450  
    10451      Returns track metadata and region/clip counts.
    10452      """
    10453      result = await bridge.evaluate(f"""() => {{
    10454          const h = window.DAW_HELPERS;
    10455          try {{
    10456              const track = h.track({unit_index}, {track_index});
    10457              const regions = track.regions.collection.asArray();
    10458              const clips = track.clips.collection.adapters();
    10459              const typeNames = ['undefined', 'notes', 'audio', 'value'];
    10460              return {{
    10461                  index: track.indexField.getValue(),
    10462                  type: typeNames[track.type] || String(track.type),
    10463                  enabled: track.enabled.getValue(),
    10464                  exclude_piano_mode: track.excludePianoMode?.getValue?.() ?? false,
    10465                  region_count: regions.length,
    10466                  clip_count: clips.length,
    10467                  regions: regions.map(r => ({{
    10468                      position: r.position,
    10469                      duration: r.duration,
    10470                      complete: r.complete,
    10471                      mute: r.mute,
    10472                      label: r.label,
    10473                      is_mirrored: r.isMirrowed,
    10474                  }})),
    10475                  clips: clips.map(c => ({{
    10476                      index: c.indexField?.getValue?.() ?? 0,
    10477                      label: c.label,
    10478                      mute: c.mute?.getValue?.() ?? false,
    10479                      duration: c.duration?.getValue?.() ?? 0,
    10480                  }})),
    10481              }};
    10482          }} catch(e) {{
    10483              return {{error: e.message}};
    10484          }}
    10485      }}""")
    10486      return _wrap_eval(result)
    10487  
    10488  @mcp.tool()
    10489  async def mcp_opendaw_set_track_enabled(unit_index: int, track_index: int, enabled: bool) -> str:
    10490      """Enable or disable a track (equivalent to track mute in the UI).
    10491  
    10492      unit_index: AU index.
    10493      track_index: Track index within the AU.
    10494      enabled: True to enable, false to mute/disable.
    10495  
    10496      Returns success with old and new enabled state.
    10497      """
    10498      val = "true" if enabled else "false"
    10499      result = await bridge.evaluate(f"""() => {{
    10500          const h = window.DAW_HELPERS;
    10501          try {{
    10502              const track = h.track({unit_index}, {track_index});
    10503              const oldVal = track.enabled.getValue();
    10504              h.modify(() => {{
    10505                  track.enabled.field.setValue({val});
    10506              }});
    10507              return {{success: true, old_enabled: oldVal, new_enabled: {val}}};
    10508          }} catch(e) {{
    10509              return {{error: e.message}};
    10510          }}
    10511      }}""")
    10512      return _wrap_eval(result)
    10513  
    10514  @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
>   10515  async def mcp_opendaw_get_full_project_state() -> str:
    10516      """Get a complete snapshot of the project — all AUs, tracks, regions, effects, mixer state.
    10517  
    10518      One call to inspect the entire project structure. Useful for agents to understand
    10519      the current state before making changes.
    10520      """
    10521      result = await bridge.evaluate("""() => {
    10522          const h = window.DAW_HELPERS;
    10523          const aus = h.allAUs();
    10524          const typeNames = ['undefined', 'notes', 'audio', 'value'];
    10525          const project = h.project;
    10526          return {
    10527              bpm: project.timelineBox.bpm.getValue(),
    10528              duration_beats: project.lastRegionAction() / h.ppqn.Quarter,
    10529              au_count: aus.length,
    10530              units: aus.map(au => {
    10531                  const np = au.namedParameter;
    10532                  const tracks = au.tracks.collection.adapters();
    10533                  const fxAdapters = au.audioEffects.adapters();
    10534                  const midiFxAdapters = au.midiEffects.adapters();
    10535                  return {
    10536                      index: au.indexField.getValue(),
    10537                      label: au.label,
    10538                      type: au.isOutput ? 'output' : (au.isInstrument ? 'instrument' : 'bus'),
    10539                      volume_db: np.volume.getValue(),
    10540                      panning: np.panning.getValue(),
    10541                      mute: np.mute.getValue(),
    10542                      solo: np.solo.getValue(),
    10543                      track_count: tracks.length,
    10544                      audio_effect_count: fxAdapters.length,
    10545                      midi_effect_count: midiFxAdapters.length,
    10546                      effects: fxAdapters.map(fx => fx.label),
    10547                      midi_effects: midiFxAdapters.map(fx => fx.label),
    10548                      tracks: tracks.map(t => {
    10549                          const tbox = t.box;
    10550                          const regCount = h.regionBoxes(tbox).length;
    10551                          const clipCount = h.clipBoxes(tbox).length;
    10552                          return {
    10553                              type: typeNames[t.type] || String(t.type),
    10554                              region_count: regCount,
    10555                              clip_count: clipCount,
    10556                          };
    10557                      }),
    10558                  };
    10559              }),
    10560          };
    10561      }""")
    10562      return _wrap_eval(result)
    10563  
    10564  @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
    10565  async def mcp_opendaw_get_region_info(unit_index: int, track_index: int, region_index: int) -> str:
    10566      """Get detailed info about a single region — position, duration, loop, mute, content.
    10567  
    10568      unit_index: AU index.
    10569      track_index: Track index within the AU.
    10570      region_index: Region index.
    10571  
    10572      Returns region metadata including type-specific info (notes count, audio file, automation events).
    10573      """
    10574      result = await bridge.evaluate(f"""() => {{
    10575          const h = window.DAW_HELPERS;
    10576          try {{
    10577              const region = h.region({unit_index}, {track_index}, {region_index});
    10578              const info = {{
    10579                  position: region.position,
    10580                  duration: region.duration,
    10581                  complete: region.complete,
    10582                  loop_offset: region.loopOffset,
    10583                  loop_duration: region.loopDuration,
    10584                  mute: region.mute,
    10585                  label: region.label,
    10586                  hue: region.hue,
    10587                  is_mirrored: region.isMirrowed,
    10588                  type: region.type,
    10589              }};
    10590              // Type-specific info
    10591              if (region.isNoteRegion?.()) {{
    10592                  const optCol = region.optCollection;
    10593                  if (optCol.nonEmpty()) {{
    10594                      info.note_count = optCol.unwrap().events.asArray().length;
    10595                  }}
    10596              }} else if (region.isAudioRegion?.()) {{
    10597                  const optFile = region.optFile;
    10598                  if (optFile.nonEmpty()) {{
    10599                      info.file_name = optFile.unwrap().fileName;
    10600                      info.duration_seconds = optFile.unwrap().endInSeconds - optFile.unwrap().startInSeconds;
    10601                  }}
    10602                  info.time_base = region.timeBase;
    10603                  info.has_stretch = !region.isPlayModeNoStretch;
    10604              }}
    10605              return info;
    10606          }} catch(e) {{
    10607              return {{error: e.message}};
    10608          }}
    10609      }}""")
    10610      return _wrap_eval(result)
    10611  
    10612  
    10613  # ─────────────────────────────────────────────────────────────────────
    10614  # Clip Operations (158-159)
    10615  # ─────────────────────────────────────────────────────────────────────
    10616  
    10617  @mcp.tool()
    10618  async def mcp_opendaw_clone_clip(unit_index: int, track_index: int, clip_index: int, consolidate: bool = False) -> str:
    10619      """Clone a clip (note or value) on the same track. Optionally consolidate (make event collection unique).
    10620  
    10621      unit_index: AU index.
    10622      track_index: Track index within the AU.
    10623      clip_index: Clip index to clone.
    10624      consolidate: If true, the clone gets its own independent event collection (not shared).
    10625  
```

### `.audioEffects.adapters()`

in `server.py` -- **8** match(es).

```python
    10525          const project = h.project;
    10526          return {
    10527              bpm: project.timelineBox.bpm.getValue(),
    10528              duration_beats: project.lastRegionAction() / h.ppqn.Quarter,
    10529              au_count: aus.length,
    10530              units: aus.map(au => {
    10531                  const np = au.namedParameter;
    10532                  const tracks = au.tracks.collection.adapters();
>   10533                  const fxAdapters = au.audioEffects.adapters();
    10534                  const midiFxAdapters = au.midiEffects.adapters();
    10535                  return {
    10536                      index: au.indexField.getValue(),
    10537                      label: au.label,
    10538                      type: au.isOutput ? 'output' : (au.isInstrument ? 'instrument' : 'bus'),
    10539                      volume_db: np.volume.getValue(),
    10540                      panning: np.panning.getValue(),
    10541                      mute: np.mute.getValue(),
```

```python
    12504      Modular is a patchable modular synthesizer inside an audio effect slot.
    12505      """
    12506      result = await bridge.evaluate("""() => {
    12507          const h = window.DAW_HELPERS;
    12508          try {
    12509              const aus = h.allAUs();
    12510              const modulars = [];
    12511              for (let i = 0; i < aus.length; i++) {
>   12512                  const effects = aus[i].audioEffects.adapters();
    12513                  for (let j = 0; j < effects.length; j++) {
    12514                      if (effects[j].box instanceof window.DAW_ModularDeviceBox) {
    12515                          const modAdapter = effects[j];
    12516                          const modular = modAdapter.modular();
    12517                          modulars.push({
    12518                              au_index: i,
    12519                              effect_index: j,
    12520                              label: modAdapter.labelField.getValue(),
```

```python
    12542      Returns modules with their type, label, x/y position, inputs, outputs, and parameter values.
    12543      Module types: gain, delay, multiplier, audio-input, audio-output.
    12544      """
    12545      result = await bridge.evaluate(f"""() => {{
    12546          const h = window.DAW_HELPERS;
    12547          try {{
    12548              const au = h.allAUs()[{au_index}];
    12549              if (!au) return {{error: "No AU at index {au_index}"}};
>   12550              const effects = au.audioEffects.adapters();
    12551              const modDev = effects[{effect_index}];
    12552              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
    12553                  return {{error: "No Modular device at effect {effect_index}"}};
    12554              const modular = modDev.modular();
    12555              const mods = modular.modules.map((m, i) => {{
    12556                  const inputs = m.inputs.map(c => ({{name: c.name, address: c.address.toString()}}));
    12557                  const outputs = m.outputs.map(c => ({{name: c.name, address: c.address.toString()}}));
    12558                  const params = {{}};
```

```python
    12601  
    12602      Returns connections with source and target module/connector info.
    12603      """
    12604      result = await bridge.evaluate(f"""() => {{
    12605          const h = window.DAW_HELPERS;
    12606          try {{
    12607              const au = h.allAUs()[{au_index}];
    12608              if (!au) return {{error: "No AU at index {au_index}"}};
>   12609              const effects = au.audioEffects.adapters();
    12610              const modDev = effects[{effect_index}];
    12611              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
    12612                  return {{error: "No Modular device at effect {effect_index}"}};
    12613              const modular = modDev.modular();
    12614              const conns = modular.connections.map((c, i) => {{
    12615                  const srcBox = c.source.box;
    12616                  const tgtBox = c.target.box;
    12617                  return {{
```

```python
    12657  
    12658  
    12659      safe_module_type = module_type.replace('"', '').replace('\\', '').replace("'", "")
    12660      result = await bridge.evaluate(f"""() => {{
    12661          const h = window.DAW_HELPERS;
    12662          try {{
    12663              const au = h.allAUs()[{au_index}];
    12664              if (!au) return {{error: "No AU at index {au_index}"}};
>   12665              const effects = au.audioEffects.adapters();
    12666              const modDev = effects[{effect_index}];
    12667              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
    12668                  return {{error: "No Modular device at effect {effect_index}"}};
    12669              const modular = modDev.modular();
    12670              const BoxClass = window.{box_global};
    12671              if (!BoxClass) return {{error: "Box class not available: {box_global}"}};
    12672              const graph = h.boxGraph;
    12673              const uuid = h.uuid.generate();
```

```python
    12711      """
    12712      safe_src_name = json.dumps(source_output_name)
    12713      safe_tgt_name = json.dumps(target_input_name)
    12714      result = await bridge.evaluate(f"""() => {{
    12715          const h = window.DAW_HELPERS;
    12716          try {{
    12717              const au = h.allAUs()[{au_index}];
    12718              if (!au) return {{error: "No AU at index {au_index}"}};
>   12719              const effects = au.audioEffects.adapters();
    12720              const modDev = effects[{effect_index}];
    12721              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
    12722                  return {{error: "No Modular device at effect {effect_index}"}};
    12723              const modular = modDev.modular();
    12724              const modules = modular.modules;
    12725              if ({source_module_index} >= modules.length) return {{error: "No source module at index {source_module_index}"}};
    12726              if ({target_module_index} >= modules.length) return {{error: "No target module at index {target_module_index}"}};
    12727              const srcMod = modules[{source_module_index}];
```

```python
    12763      Returns success or error.
    12764      """
    12765      safe_param = json.dumps(param_name)
    12766      result = await bridge.evaluate(f"""() => {{
    12767          const h = window.DAW_HELPERS;
    12768          try {{
    12769              const au = h.allAUs()[{au_index}];
    12770              if (!au) return {{error: "No AU at index {au_index}"}};
>   12771              const effects = au.audioEffects.adapters();
    12772              const modDev = effects[{effect_index}];
    12773              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
    12774                  return {{error: "No Modular device at effect {effect_index}"}};
    12775              const modular = modDev.modular();
    12776              const modules = modular.modules;
    12777              if ({module_index} >= modules.length) return {{error: "No module at index {module_index}"}};
    12778              const m = modules[{module_index}];
    12779              // Try namedParameter first (works if adapter exposes it), then direct box field
```

```python
    12834  
    12835      Returns success or error. All connections to/from this module are also removed.
    12836      """
    12837      result = await bridge.evaluate(f"""() => {{
    12838          const h = window.DAW_HELPERS;
    12839          try {{
    12840              const au = h.allAUs()[{au_index}];
    12841              if (!au) return {{error: "No AU at index {au_index}"}};
>   12842              const effects = au.audioEffects.adapters();
    12843              const modDev = effects[{effect_index}];
    12844              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
    12845                  return {{error: "No Modular device at effect {effect_index}"}};
    12846              const modular = modDev.modular();
    12847              const modules = modular.modules;
    12848              if ({module_index} >= modules.length) return {{error: "No module at index {module_index}"}};
    12849              const m = modules[{module_index}];
    12850              const label = m.attributes.label.getValue();
```

### `.midiEffects.adapters()`

in `server.py` -- **2** match(es).

```python
    10526          return {
    10527              bpm: project.timelineBox.bpm.getValue(),
    10528              duration_beats: project.lastRegionAction() / h.ppqn.Quarter,
    10529              au_count: aus.length,
    10530              units: aus.map(au => {
    10531                  const np = au.namedParameter;
    10532                  const tracks = au.tracks.collection.adapters();
    10533                  const fxAdapters = au.audioEffects.adapters();
>   10534                  const midiFxAdapters = au.midiEffects.adapters();
    10535                  return {
    10536                      index: au.indexField.getValue(),
    10537                      label: au.label,
    10538                      type: au.isOutput ? 'output' : (au.isInstrument ? 'instrument' : 'bus'),
    10539                      volume_db: np.volume.getValue(),
    10540                      panning: np.panning.getValue(),
    10541                      mute: np.mute.getValue(),
    10542                      solo: np.solo.getValue(),
```

```python
    11483  
    11484      Returns instrument info, audio_effect array, midi_effect array.
    11485      """
    11486      result = await bridge.evaluate(f"""() => {{
    11487          const h = window.DAW_HELPERS;
    11488          try {{
    11489              const au = h.auBox({unit_index});
    11490              const audioFx = h.effectBoxes(au);
>   11491              const midiFx = au.midiEffects.adapters();
    11492              const input = au.input.adapter();
    11493              const instrument = input.isEmpty() ? null : {{
    11494                  label: input.unwrap().labelField.getValue(),
    11495                  type: input.unwrap().box.constructor.name,
    11496                  enabled: input.unwrap().enabledField?.getValue?.() ?? true,
    11497              }};
    11498              return {{
    11499                  au_label: au.label,
```

### `.adapters()`

in `server.py` -- **37** match(es).

```python
>    9358              const tracks = auAdapter.tracks.collection.adapters();
```

```python
>    9414              const tracks = auAdapter.tracks.collection.adapters();
```

```python
>   10194          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   10232          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   10276          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   10326          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   10356          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   10417          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   10458              const clips = track.clips.collection.adapters();
```

```python
>   10532                  const tracks = au.tracks.collection.adapters();
```

```python
>   10533                  const fxAdapters = au.audioEffects.adapters();
```

```python
>   10534                  const midiFxAdapters = au.midiEffects.adapters();
```

```python
>   10632              const clips = track.clips.collection.adapters();
```

```python
>   10638              const newClips = track.clips.collection.adapters();
```

```python
>   10667              const clips = track.clips.collection.adapters();
```

```python
>   10701              const clips = track.clips.collection.adapters();
```

```python
>   10731              const clips = track.clips.collection.adapters();
```

```python
>   10762              const clips = track.clips.collection.adapters();
```

```python
>   11459              const adapters = chain.adapters();
```

```python
>   11491              const midiFx = au.midiEffects.adapters();
```

```python
>   12402              const aus = root.audioUnits.adapters();
```

```python
>   12404              aus.forEach(au => { trackCount += au.tracks.collection.adapters().length; });
```

```python
>   12458              const buses = h.rootBoxAdapter.audioBusses.adapters();
```

```python
>   12483              const buses = h.rootBoxAdapter.audioBusses.adapters();
```

```python
>   12512                  const effects = aus[i].audioEffects.adapters();
```

```python
>   12550              const effects = au.audioEffects.adapters();
```

```python
>   12609              const effects = au.audioEffects.adapters();
```

```python
>   12665              const effects = au.audioEffects.adapters();
```

```python
>   12719              const effects = au.audioEffects.adapters();
```

```python
>   12771              const effects = au.audioEffects.adapters();
```

```python
>   12842              const effects = au.audioEffects.adapters();
```

```python
>   13466                  const tracks = au.tracks.collection.adapters();
```

```python
>   13984          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   14032          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   14080          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   14134          const trackAdapters = auAdapter.tracks.collection.adapters();
```

```python
>   14174          const trackAdapters = auAdapter.tracks.collection.adapters();
```

## Changes

None -- this spec only reports.

