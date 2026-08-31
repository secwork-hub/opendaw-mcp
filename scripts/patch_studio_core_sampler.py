#!/usr/bin/env python3
"""Re-apply the SF2 global-zone patch to @opendaw/studio-core's sampler.

The openDAW sampler reads instrument-zone generators only, silently dropping
SF2 global-zone generators (sampleModes/loop, envelopes, initial volume).
Every bank that declares them globally (GeneralUser GS, FSBS kit…) played
as unlooped one-shots — staccato dots regardless of note duration.
This patch merges instrument.globalZone.generators into each zone
(per-zone precedence). Idempotent; re-run after npm install/reinstall.

Path follows the headless-daw layout: <root>/agent-daw/headless-daw.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

OLD = "let l=a.instrument.zones;for(let u=0;u<l.length;u++){let d=l[u];this.#s(e.pitch,s,d)&&"
NEW = (
    "let l=a.instrument.zones;let gz=a.instrument.globalZone;"
    "for(let u=0;u<l.length;u++){let d=l[u];"
    "if(gz)d={keyRange:d.keyRange,modulators:d.modulators,sample:d.sample,"
    "generators:Object.assign({},gz.generators,d.generators)};"
    "this.#s(e.pitch,s,d)&&"
)

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    os.environ.get("HEADLESS_DAW_DIR", os.path.expanduser("~/agent-daw/headless-daw"))
)
target = root / "node_modules/@opendaw/studio-core/dist/processors.js"
src = target.read_text()
if "gz=a.instrument.globalZone" in src:
    print("patch already applied:", target)
    sys.exit(0)
count = src.count(OLD)
if count != 1:
    sys.exit(f"ERROR: expected 1 patch site in {target}, found {count} "
             "(upstream changed — re-derive manually)")
target.write_text(src.replace(OLD, NEW))
print("patched:", target)
print("restart the vite server (systemctl --user restart opendaw-vite) "
      "to drop the transform cache")
