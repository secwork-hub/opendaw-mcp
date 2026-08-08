# 0002-fix-effect-adapter-option

Fix the ten call sites that treat au.audioEffects and au.midiEffects as collections. Both are Option<IndexedBoxAdapterCollection<...>> in the installed @opendaw/studio-adapters 0.1.4 and in upstream main, so .adapters() does not exist on them, and the .collection.adapters() first proposed in #63 would have failed the same way. Option in @opendaw/lib-std exposes isEmpty(), nonEmpty() and unwrap(), so unwrap behind a guard: an audio unit may legitimately have no effect host (audioEffectsField() is itself an Option, and the output unit has none) and get_full_project_state maps over every unit, so a bare unwrap() would only trade a TypeError for an empty-Option panic. The guarded form is the idiom server.py already uses for region collections and instrument inputs. The trailing report actions run against the edited buffer, so they double as assertions: the first two must come back with zero matches.

Tracked in #63.

### `.audioEffects.adapters()`

in `server.py` -- **0** match(es).

### `.midiEffects.adapters()`

in `server.py` -- **0** match(es).

### `unwrap().adapters()`

in `server.py` -- **10** match(es).

```python
    10531                  const np = au.namedParameter;
    10532                  const tracks = au.tracks.collection.adapters();
>   10533                  const fxAdapters = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
    10534                  const midiFxAdapters = (au.midiEffects.nonEmpty() ? au.midiEffects.unwrap().adapters() : []);
    10535                  return {
```

```python
    10532                  const tracks = au.tracks.collection.adapters();
    10533                  const fxAdapters = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
>   10534                  const midiFxAdapters = (au.midiEffects.nonEmpty() ? au.midiEffects.unwrap().adapters() : []);
    10535                  return {
    10536                      index: au.indexField.getValue(),
```

```python
    11489              const au = h.auBox({unit_index});
    11490              const audioFx = h.effectBoxes(au);
>   11491              const midiFx = (au.midiEffects.nonEmpty() ? au.midiEffects.unwrap().adapters() : []);
    11492              const input = au.input.adapter();
    11493              const instrument = input.isEmpty() ? null : {{
```

```python
    12510              const modulars = [];
    12511              for (let i = 0; i < aus.length; i++) {
>   12512                  const effects = (aus[i].audioEffects.nonEmpty() ? aus[i].audioEffects.unwrap().adapters() : []);
    12513                  for (let j = 0; j < effects.length; j++) {
    12514                      if (effects[j].box instanceof window.DAW_ModularDeviceBox) {
```

```python
    12548              const au = h.allAUs()[{au_index}];
    12549              if (!au) return {{error: "No AU at index {au_index}"}};
>   12550              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
    12551              const modDev = effects[{effect_index}];
    12552              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
```

```python
    12607              const au = h.allAUs()[{au_index}];
    12608              if (!au) return {{error: "No AU at index {au_index}"}};
>   12609              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
    12610              const modDev = effects[{effect_index}];
    12611              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
```

```python
    12663              const au = h.allAUs()[{au_index}];
    12664              if (!au) return {{error: "No AU at index {au_index}"}};
>   12665              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
    12666              const modDev = effects[{effect_index}];
    12667              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
```

```python
    12717              const au = h.allAUs()[{au_index}];
    12718              if (!au) return {{error: "No AU at index {au_index}"}};
>   12719              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
    12720              const modDev = effects[{effect_index}];
    12721              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
```

```python
    12769              const au = h.allAUs()[{au_index}];
    12770              if (!au) return {{error: "No AU at index {au_index}"}};
>   12771              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
    12772              const modDev = effects[{effect_index}];
    12773              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
```

```python
    12840              const au = h.allAUs()[{au_index}];
    12841              if (!au) return {{error: "No AU at index {au_index}"}};
>   12842              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
    12843              const modDev = effects[{effect_index}];
    12844              if (!modDev || !(modDev.box instanceof window.DAW_ModularDeviceBox))
```

### `chain.adapters()`

in `server.py` -- **1** match(es).

```python
    11445  
    11446      unit_index: AU index.
    11447      effect_index: Effect index in the chain.
    11448      label: New label/name for the device.
    11449      is_midi_effect: If true, target MIDI effects chain instead of audio effects.
    11450  
    11451      Returns success, or error.
    11452      """
    11453      safe_label = label.replace('"', '').replace('\\', '').replace("'", "")
    11454      result = await bridge.evaluate(f"""() => {{
    11455          const h = window.DAW_HELPERS;
    11456          try {{
    11457              const au = h.au({unit_index});
    11458              const chain = {str(is_midi_effect).lower()} ? au.midiEffects : au.audioEffects;
>   11459              const adapters = chain.adapters();
    11460              if ({effect_index} >= adapters.length) return {{error: "No effect at {effect_index}"}};
    11461              const device = adapters[{effect_index}];
    11462              h.modify(() => {{
    11463                  device.labelField.setValue("{safe_label}");
    11464              }});
    11465              return {{
    11466                  success: true,
    11467                  new_label: device.labelField.getValue(),
    11468              }};
    11469          }} catch(e) {{
    11470              return {{error: e.message}};
    11471          }}
    11472      }}""")
    11473      return _wrap_eval(result)
```

## Changes

- `server.py`: replaced **7** occurrence(s)
- `server.py`: replaced **1** occurrence(s)
- `server.py`: replaced **2** occurrence(s)

