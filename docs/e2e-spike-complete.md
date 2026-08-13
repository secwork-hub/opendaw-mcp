## Result: Prototype Validated

The full E2E smoke path passes locally through the minimal test host. The path covers bridge startup, project state, tempo, synth creation, note creation, effects, full rendering, and finite/non-silent audio validation.

```text
1/8 set_bpm(128)              ✓
2/8 create_synth(Vaporisateur)  ✓ unit=1
3/8 add_effect(Delay)          ✓
4/8 create_note(C4)            ✓
5/8 fix_region_duration        ✓ dur=7680
6/8 project_state              ✓ bpm=128
7/8 render_full                ✓ 2ch, 33.75s, max=0.461, rms=0.196
8/8 verify finite+non-silent   ✓ PASS
```

The smoke path also asserts the persisted region-duration invariant: when `create_note` creates the first note region, both `duration` and `loopDuration` are at least four quarter notes (or the note duration when longer).

## Architecture

```text
test_host (Vite + @opendaw/studio-core)
  → main.ts boots: Workers → AudioWorklets → Project.new() → engine.isReady
  → exposes window.opendaw.service (shim wrapping Project)
  → exposes 54 window.DAW_* globals for server.py tool functions
  → no React, no dashboard, no clicks, no routes

bridge.py
  → goto(DAW_URL)
  → wait_for_function("window.opendaw.service")
  → inject DAW_HELPERS (box navigation helpers)
  → server.py MCP tools use DAW_HELPERS + DAW_* globals
```

## Findings and landed fixes

The original spike found four issues. The bridge UUID mapping, Vite package deduplication, offline rendering copy, and post-create note-region duration handling are now present on `main`.

For `create_note`, the callback establishes the region graph and then a second `h.modify()` transaction persists the required duration and loop duration. This distinction matters because the box is not yet fully in the graph while the `NoteRegionBox.create()` callback executes.

For `render_full`, the implementation copies the project before invoking `OfflineEngineRenderer.start()`, avoiding reuse of live AudioWorklet connections. The headless smoke test keeps this behavior covered by rendering real audio and checking that the result is finite and non-silent.

## Current scope

The next maintenance unit is to keep these two invariants explicit and executable: the E2E test checks persisted note-region duration, and this document records the post-create transaction boundary. Changes to render architecture, bridge boot, Vite dependency deduplication, and the headless host remain outside this maintenance unit.
