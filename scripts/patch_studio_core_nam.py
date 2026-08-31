#!/usr/bin/env python3
"""Re-apply the nam.wasm fetch patch to @opendaw/studio-core + copy the wasm.

fetchNamWasm resolves the wasm worker-relative (new URL(..., import.meta.url)),
which 404s under Vite — the SPA fallback returns HTML and wasm compilation
fails with the "magic word" CompileError. Point it at /nam.wasm served from
public/ instead. Idempotent; re-run after npm install/reinstall, then
`systemctl --user restart opendaw-vite`.

Path follows the headless-daw layout: <root>/agent-daw/headless-daw.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

OLD = 'const url = new URL("@opendaw/nam-wasm/nam.wasm", import.meta.url);'
NEW = 'const url = "/nam.wasm";'
TARGETS = ("dist/OfflineEngineRenderer.js", "dist/EngineWorklet.js")

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    os.environ.get("HEADLESS_DAW_DIR", os.path.expanduser("~/agent-daw/headless-daw"))
)
core = root / "node_modules/@opendaw/studio-core"
for rel in TARGETS:
    target = core / rel
    if not target.exists():
        sys.exit(f"ERROR: {target} missing — wrong root or "
                 "@opendaw/studio-core not installed")
    src = target.read_text()
    # ponytail: loose marker — the earlier hand-applied patch wrote
    # `await fetch("/nam.wasm")` (no url var); both variants are equivalent.
    if '/nam.wasm"' in src and OLD not in src:
        print("patch already applied:", target)
        continue
    count = src.count(OLD)
    if count != 1:
        sys.exit(f"ERROR: expected 1 patch site in {target}, found {count} "
                 "(upstream changed — re-derive manually)")
    target.write_text(src.replace(OLD, NEW))
    print("patched:", target)

wasm_src = root / "node_modules/@opendaw/nam-wasm/dist/nam.wasm"
wasm_dst = root / "public/nam.wasm"
if not wasm_src.exists():
    sys.exit(f"ERROR: {wasm_src} missing — @opendaw/nam-wasm not installed")
if not wasm_dst.exists() or wasm_dst.stat().st_size != wasm_src.stat().st_size:
    shutil.copyfile(wasm_src, wasm_dst)
    print("copied:", wasm_dst)
else:
    print("wasm already in place:", wasm_dst)
print("restart the vite server (systemctl --user restart opendaw-vite) "
      "to drop the transform cache")
