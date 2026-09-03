#!/usr/bin/env python3
"""Re-apply the offline-render deadlock patches to @opendaw/studio-core.

Four independent hangs, one symptom: OfflineEngineRenderer.render() spins in
`while (!await queryLoadingComplete()) Wait.timeSpan(100)` forever.

1. samples/GlobalSampleLoaderManager.js — the AWAITED OPFS `SampleStorage.save`
   sat before `loader.setLoaded`. save() fans ~3 Workers.Opfs.write messages per
   sample into ONE multiplexed worker; a 717-AudioFileBox project invalidating
   them all posts ~2151 writes that get posted and never answered.
   Promises.tryCatch catches a REJECTION, not a promise that never settles, so
   setLoaded stayed unreachable, #load's .finally never ran, #pending{uuid}
   stayed set, and patch 2 could not fire either (r19: 136 loaders
   pEmpty/noTransition, MC recent:0, zero "OPFS write failed", 600s timeout, no
   WAV). Fix: build peaks from the in-memory peaksBuffer -> #cache.add ->
   setLoaded, then fire-and-forget the save. The OPFS write is a persistent
   cache, not part of the in-memory transition the offline render waits on.
2. samples/GlobalSampleLoaderManager.js — the #pending branch resolved only on a
   cache HIT. A settled-but-uncached loader is orphaned in its initial
   "progress" state with no future transition; re-drive #load (recurses once
   into the fresh-fetch branch, which by then hits #cache).
3. dist/OfflineEngineRenderer.js — subscribe() replays nothing: a sample that
   finished loading before the worker asked never transitions again, so
   fetchAudio/fetchSoundfont hang. Guard both with a current-state replay. The
   2026-08-28 studio-core update silently reverted this one, which is why it
   lives in a script and not in a hand edit.
4. soundfont/DefaultSoundfontLoader.js — #fetch awaited the OPFS
   `SoundfontStorage.save` before `#setState({type:"loaded"})`. That save posts
   2 Workers.Opfs.write msgs into the SAME single multiplexed worker as item 1,
   so the flood that stalls sample writes stalls soundfont loads too, and
   Promises.tryCatch cannot catch a promise that never settles. Same fix shape
   as item 1.

Items 1-3 verified together by r20 on a 2174-box / 717-AudioFileBox tri-mix
project: render 11.5s, has_audio=True, sampleManager 1434/1434 loaded,
pEmpty:0, noTransition:0, pending:0, dur 210.24s, TILE_CHECK OK. r21 re-ran the
same project with item 4 in place and got the same numbers (render 11.7s,
1434/1434, pEmpty:0, noTransition:0, pending:0, dur 210.24s, TILE_CHECK OK,
RATE 0.056). That is a NON-REGRESSION proof, nothing more: the tri-mix has no
soundfont boxes, so item 4 is still unexercised end to end and needs a project
that actually loads a bank.

Idempotent; re-run after any `npm install` in headless-daw. Then drop the vite
pre-bundle AND restart — a restart alone keeps serving a stale
node_modules/.vite/deps bundle built from the unpatched source:

    rm -rf <root>/node_modules/.vite/deps && systemctl --user restart opendaw-vite

Path follows the headless-daw layout: <root>/agent-daw/headless-daw.

ponytail: OLD strings are pinned to @opendaw/studio-core 0.2.4. The
OfflineEngineRenderer pair is reconstructed from the patched file (no pristine
0.2.4 backup on disk), so on a version bump the count==1 assertion fails loud
and you re-derive — same contract as patch_studio_core_nam.py. Nothing here
upstreams: the fork at agent-daw/openDAW declares studio-core 0.0.154 and is
not linked into the runtime, so patching it changes no served byte.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# (dist-relative path, already-applied marker, OLD, NEW)
PATCHES = (
    (
        "dist/samples/GlobalSampleLoaderManager.js",
        'this.#load(loader);\n                }\n            });',
        '''                if (cached.nonEmpty()) {
                    const { data, peaks, meta } = cached.unwrap();
                    loader.setLoaded(data, peaks, meta);
                }
            });''',
        '''                if (cached.nonEmpty()) {
                    const { data, peaks, meta } = cached.unwrap();
                    loader.setLoaded(data, peaks, meta);
                }
                else {
                    // ponytail: the awaited op settled WITHOUT populating the
                    // cache (round-1 provider reject -> setError, or an OPFS
                    // save that skipped #cache.add). Its .finally already
                    // removed #pending{uuid}, so this loader is now orphaned in
                    // its initial "progress" state with no future transition —
                    // OfflineEngineRenderer.fetchAudio never settles and the
                    // offline render's queryLoadingComplete gate deadlocks
                    // forever (v18: 140 loaders pEmpty/noTransition). Re-drive
                    // the load: #pending is gone, so this recurses once into
                    // the fresh-fetch branch below (no infinite loop) and by now
                    // the page-scoped audio maps are populated, so it resolves
                    // to setLoaded (or setError — either way a settling state).
                    this.#load(loader);
                }
            });''',
    ),
    (
        "dist/samples/GlobalSampleLoaderManager.js",
        '.catch(error => console.warn("SampleStorage save failed (non-fatal):"',
        '''        const storeResult = await Promises.tryCatch(SampleStorage.get().save({ uuid, audio, peaks: peaksBuffer, meta }));
        if (storeResult.status === "resolved") {
            const peaks = SamplePeaks.from(new ByteArrayInput(peaksBuffer));
            this.#cache.add({ uuid, data: audio, peaks, meta });
            loader.setLoaded(audio, peaks, meta);
        }
        else {
            const error = storeResult.error;
            console.warn(error);
            loader.setError(error instanceof Error ? error.message : String(error));
        }''',
        '''        const peaks = SamplePeaks.from(new ByteArrayInput(peaksBuffer));
        // ponytail: the OPFS save is a persistent-cache write, NOT part of the
        // in-memory loaded transition the offline render needs. Awaiting it here
        // froze ~136 loaders forever under the heal's ~717-way invalidate flood:
        // ~2151 concurrent Workers.Opfs.write msgs stall the single opfs worker
        // (r19: pEmpty:136, MC recent:0, zero "OPFS write failed" = writes were
        // posted but never answered). Promises.tryCatch catches a REJECTION, not
        // a promise that never settles, so the old awaited guard could not help;
        // and the hung #fetchFromApi never reached #load's .finally, leaving
        // #pending{uuid} set so the pending-branch re-drive never fired either.
        // Cache + setLoaded from the in-memory audio first (the offline render
        // resolves via #cache -> fetchAudio), then fire-and-forget the save.
        // Ceiling: if a durable OPFS cache ever becomes load-bearing, await the
        // save AFTER setLoaded instead of dropping the await.
        this.#cache.add({ uuid, data: audio, peaks, meta });
        loader.setLoaded(audio, peaks, meta);
        SampleStorage.get().save({ uuid, audio, peaks: peaksBuffer, meta })
            .catch(error => console.warn("SampleStorage save failed (non-fatal):", error));''',
    ),
    (
        "dist/OfflineEngineRenderer.js",
        "if (handler.data.nonEmpty()) {",
        '''                    else if (state.type === "loaded") {
                        resolve(handler.data.unwrap("handler.data"));
                        subscription.terminate();
                    }
                });
            }),''',
        '''                    else if (state.type === "loaded") {
                        resolve(handler.data.unwrap("handler.data"));
                        subscription.terminate();
                    }
                });
                // ponytail: subscribe fires only on FUTURE state transitions —
                // a sample that finished loading before the worker asked never
                // transitions again and this promise hangs forever (loading-gate
                // deadlock: queryLoadingComplete answers false eternally).
                // Re-applied 2026-09-03: the 08-28 studio-core update silently reverted it.
                if (handler.data.nonEmpty()) {
                    resolve(handler.data.unwrap());
                    subscription.terminate();
                }
            }),''',
    ),
    (
        "dist/OfflineEngineRenderer.js",
        "if (handler.soundfont.nonEmpty()) {",
        '''                    else if (state.type === "loaded") {
                        resolve(handler.soundfont.unwrap("handler.soundfont"));
                        subscription.terminate();
                    }
                });
            }),''',
        '''                    else if (state.type === "loaded") {
                        resolve(handler.soundfont.unwrap("handler.soundfont"));
                        subscription.terminate();
                    }
                });
                // ponytail: same replay-current-state guard as fetchAudio
                if (handler.soundfont.nonEmpty()) {
                    resolve(handler.soundfont.unwrap());
                    subscription.terminate();
                }
            }),''',
    ),
    (
        "dist/soundfont/DefaultSoundfontLoader.js",
        'SoundfontStorage save failed (non-fatal):',
        '''        const [file, meta] = fetchResult.value;
        const storeResult = await Promises.tryCatch(SoundfontStorage.get().save({ uuid: this.#uuid, file, meta }));
        if (storeResult.status === "resolved") {
            const { status, value: SoundFont2, error } = await ExternalLib.SoundFont2();
            if (status === "rejected")
                return console.warn(error);
            this.#soundfont = Option.wrap(new SoundFont2(new Uint8Array(file)));
            this.#meta = Option.wrap(meta);
            this.#setState({ type: "loaded" });
        }
        else {
            const error = storeResult.error;
            console.warn(error);
            const reason = error instanceof Error ? error.message : String(error);
            this.#setState({ type: "error", reason });
        }''',
        '''        const [file, meta] = fetchResult.value;
        // ponytail: twin of the sample-loader fix above. The OPFS save is a
        // persistent cache, NOT part of the loaded transition the offline render
        // waits on: SoundfontStorage.save posts 2 Workers.Opfs.write msgs into
        // the SAME single multiplexed worker that the ~2151 concurrent sample
        // writes stall, and Promises.tryCatch catches a REJECTION, not a promise
        // that never settles. Awaiting it orphaned the loader in its initial
        // "progress" state with no future transition, so fetchSoundfont never
        // settled and queryLoadingComplete spun forever. Build the SoundFont2
        // from the in-memory bytes and setState first, then fire-and-forget.
        // Dropping the awaited error branch loses nothing: a partial/torn cache
        // is self-healing, because #get's SoundfontStorage.load rejects on the
        // missing half and re-fetches from the provider.
        // Ceiling: if the OPFS soundfont cache ever becomes load-bearing, await
        // the save AFTER setState instead of dropping the await.
        const { status, value: SoundFont2, error } = await ExternalLib.SoundFont2();
        if (status === "rejected")
            return console.warn(error);
        this.#soundfont = Option.wrap(new SoundFont2(new Uint8Array(file)));
        this.#meta = Option.wrap(meta);
        this.#setState({ type: "loaded" });
        SoundfontStorage.get().save({ uuid: this.#uuid, file, meta })
            .catch(err => console.warn("SoundfontStorage save failed (non-fatal):", err));''',
    ),
)

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    os.environ.get("HEADLESS_DAW_DIR", os.path.expanduser("~/agent-daw/headless-daw"))
)
core = root / "node_modules/@opendaw/studio-core"
for rel, marker, old, new in PATCHES:
    target = core / rel
    if not target.exists():
        sys.exit(f"ERROR: {target} missing — wrong root or "
                 "@opendaw/studio-core not installed")
    src = target.read_text()
    if marker in src:
        print("patch already applied:", rel)
        continue
    count = src.count(old)
    if count != 1:
        sys.exit(f"ERROR: expected 1 patch site in {target}, found {count} "
                 "(upstream changed — re-derive manually)")
    target.write_text(src.replace(old, new))
    print("patched:", rel)
print("now: rm -rf " + str(core.parent.parent / ".vite/deps") +
      " && systemctl --user restart opendaw-vite")
