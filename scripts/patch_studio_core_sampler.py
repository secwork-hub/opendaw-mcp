#!/usr/bin/env python3
"""Re-apply the SF2 global-zone patch to the wasm soundfont simplifier.

SF2 spec 7.3/7.9 lets a preset or an instrument declare a GLOBAL zone whose
generators apply to every zone inside it. soundfont2 parses that zone out
separately as `globalZone`, and @opendaw/studio-core-wasm's simplifySoundfont
reads only `preset.zones` / `instrument.zones` — so every globally declared
generator (sampleModes/loop, envelopes, initial volume, pan) never reached the
wasm blob. Banks that declare them globally (GeneralUser GS, FSBS kit…) played
as unlooped one-shots: staccato dots regardless of note duration.

The patch merges each global zone's generators UNDER its per-zone generators
(zone wins), so the existing numeric/rangeOf/combined helpers see the union.
Precedence: instrument zone > instrument global > preset zone > preset global.
Idempotent; re-run after npm install/reinstall.

Site history: up to studio-core 0.2.3 this lived in the TS sampler
(@opendaw/studio-core/dist/processors.js, minified). In studio-core-wasm 0.0.15
the readable `dist/soundfont-simplify.js` is imported ONLY by `dist/boot.js`,
which nothing imports (package exports are `.`, the two worker bundles and
`./wasm/*`; headless-daw's main.ts pulls the bundles by `?url` / `?worker&url`).
Each of those two PREBUILT MINIFIED bundles inlines its own copy of the walk —
that is where the soundfont actually becomes a wasm blob. So this script
patches all three: the bundles because they are live, the readable file because
it is the same defect and it becomes live the day boot.js gets wired.
EngineVariant documents no built-in engine fallback.

Path follows the headless-daw layout: <root>/agent-daw/headless-daw.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

WASM_DIST = "node_modules/@opendaw/studio-core-wasm/dist"
REL = f"{WASM_DIST}/soundfont-simplify.js"
MARKER = "const mergeGlobal = (zone, global)"

# ponytail: three exact-match hunks against an unminified 144-line vendor file,
# each guarded on a single occurrence — no JS parser for this. Ceiling: any
# upstream reformat of these lines makes the guard fail and the script exits
# non-zero WITHOUT writing, so it can never half-patch; upgrade path is a real
# JS transform if the site keeps moving between packages.
HUNKS = (
    (
        "const rangeOf = (zone, type) => zone.generators[type]?.range ?? { lo: 0, hi: 127 };\n",
        "const rangeOf = (zone, type) => zone.generators[type]?.range ?? { lo: 0, hi: 127 };\n"
        "// ponytail: SF2 7.3/7.9 global zones carry generators that apply to EVERY zone of\n"
        "// the preset/instrument. soundfont2 hands them over as `globalZone`; this simplifier\n"
        "// read only `.zones`, so globally declared loop/envelope/volume/pan never reached\n"
        "// the wasm blob and such banks played as unlooped one-shots. Zone wins over global.\n"
        "// Ceiling: global-zone MODULATORS stay dropped — the blob format (REGION_STRIDE,\n"
        "// blob.rs) has no modulator fields at all, so that is an upstream contract change,\n"
        "// not something a patch can carry.\n"
        "const mergeGlobal = (zone, global) => global?.generators\n"
        "    ? { ...zone, generators: { ...global.generators, ...zone.generators } }\n"
        "    : zone;\n",
    ),
    (
        "        for (const presetZone of preset.zones) {\n",
        "        for (const presetZoneRaw of preset.zones) {\n"
        "            const presetZone = mergeGlobal(presetZoneRaw, preset.globalZone);\n",
    ),
    (
        "            for (const instZone of presetZone.instrument.zones) {\n",
        "            for (const instZoneRaw of presetZone.instrument.zones) {\n"
        "                const instZone = mergeGlobal(instZoneRaw, presetZone.instrument.globalZone);\n",
    ),
)

# The two reachable sites. Anchors are byte-identical in both bundles: esbuild
# minified the same source, and only the identifiers AFTER the anchor differ
# (offline worker uses A_/ea, processor a_/Zn) — so one table serves both.
# The rename trick (loop var s->s0, then s as the first declarator of the
# existing `let` list) needs no helper declaration, hence no per-file naming.
BUNDLE_RELS = (f"{WASM_DIST}/wasm-offline-worker.js", f"{WASM_DIST}/wasm-processor.js")
BUNDLE_MARKER = "a.globalZone"
BUNDLE_HUNKS = (
    (
        "for(let s of a.zones){let ",
        "for(let s0 of a.zones){let s=a.globalZone?.generators"
        "?{...s0,generators:{...a.globalZone.generators,...s0.generators}}:s0,",
    ),
    (
        "for(let f of s.instrument.zones){let ",
        "for(let f0 of s.instrument.zones){let f=s.instrument.globalZone?.generators"
        "?{...f0,generators:{...s.instrument.globalZone.generators,...f0.generators}}:f0,",
    ),
)

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    os.environ.get("HEADLESS_DAW_DIR", os.path.expanduser("~/agent-daw/headless-daw"))
)


def apply(rel: str, marker: str, hunks: tuple) -> None:
    target = root / rel
    if not target.exists():
        sys.exit(f"ERROR: {target} missing — wrong root or "
                 "@opendaw/studio-core-wasm not installed")
    src = target.read_text()
    if marker in src:
        print("patch already applied:", target)
        return
    for old, new in hunks:
        count = src.count(old)
        if count != 1:
            sys.exit(f"ERROR: expected 1 patch site in {target}, found {count} "
                     "(upstream changed — re-derive manually)")
        src = src.replace(old, new)
    target.write_text(src)
    print("patched:", target)


apply(REL, MARKER, HUNKS)
for rel in BUNDLE_RELS:
    apply(rel, BUNDLE_MARKER, BUNDLE_HUNKS)
print("bundles are served straight from node_modules (?url / ?worker&url), so no "
      "deps rebuild is needed — but drop node_modules/.vite/deps and restart the "
      "vite server (systemctl --user restart opendaw-vite) so no cached asset is "
      "served, then reload the page/worker")
