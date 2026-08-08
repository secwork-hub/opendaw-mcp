# 0003-fix-rename-device-chain

The eleventh broken site, found by the verification report of spec 0002 rather than by the original inventory. rename_device assigns `const chain = <bool> ? au.midiEffects : au.audioEffects`, so chain is an Option<IndexedBoxAdapterCollection<...>> like both of its arms, and chain.adapters() fails identically to the other ten sites. A grep for .audioEffects.adapters() could not have found this one, because the property access and the call are on separate lines behind a local alias. Same guarded unwrap as 0002. The report actions run against the edited buffer and double as assertions: chain.adapters() must come back with zero matches, and the full .adapters() inventory is recorded for the pull request.

Tracked in #63.

### `chain.adapters()`

in `server.py` -- **0** match(es).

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
>   10533                  const fxAdapters = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
```

```python
>   10534                  const midiFxAdapters = (au.midiEffects.nonEmpty() ? au.midiEffects.unwrap().adapters() : []);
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
>   11459              const adapters = chain.nonEmpty() ? chain.unwrap().adapters() : [];
```

```python
>   11491              const midiFx = (au.midiEffects.nonEmpty() ? au.midiEffects.unwrap().adapters() : []);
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
>   12512                  const effects = (aus[i].audioEffects.nonEmpty() ? aus[i].audioEffects.unwrap().adapters() : []);
```

```python
>   12550              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
```

```python
>   12609              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
```

```python
>   12665              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
```

```python
>   12719              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
```

```python
>   12771              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
```

```python
>   12842              const effects = (au.audioEffects.nonEmpty() ? au.audioEffects.unwrap().adapters() : []);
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

- `server.py`: replaced **1** occurrence(s)

