#!/usr/bin/env python3
"""Fetch SOTA SF2 soundfonts into assets/soundfonts/ (manifest, idempotent).

All URLs direct-download verified 2026-08-17 (freepats / Collins / freepats-
github releases). Big banks are git-ignored; this script is the recovery point.

Usage:
    fetch_soundfonts.py [--big] [--only NAME ...]
"""

from __future__ import annotations

import argparse
import glob
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

DEST = Path(__file__).resolve().parents[1] / "assets" / "soundfonts"

# name → (url, archive kind: "7z" | "tar.xz" | "raw", big-only flag)
MANIFEST = {
    "muldjordkit.sf2": (
        "https://github.com/freepats/muldjordkit/releases/download/"
        "2020-10-18/MuldjordKit-SF2-20201018.7z",
        "7z",
        False,
    ),
    "finger_bass.sf2": (
        "https://github.com/freepats/electric-bass-YR/releases/download/"
        "2019-09-30/FingerBassYR-SF2-20190930.7z",
        "7z",
        False,
    ),
    "dist_guitar.sf2": (
        "https://github.com/freepats/electric-guitar-FSBS-dist1/releases/download/"
        "2022-09-11/EGuitarFSBS-dist1-SF2-20220911.7z",
        "7z",
        False,
    ),
    "generaluser_gs.sf2": (
        "https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/"
        "master/GeneralUser-GS.sf2",
        "raw",
        False,
    ),
    "salamander_grand.sf2": (
        "https://freepats.zenvoid.org/Piano/SalamanderGrandPiano/"
        "SalamanderGrandPiano-SF2-V3+20200602.tar.xz",
        "tar.xz",
        True,  # 310 MB — RAM risk in the browser soundfont2 parser
    ),
    "realfont_2.3.sf2": (
        "https://files.michan.es/RealFont_2_3.SF2",
        "raw",
        True,  # 411 MB GM bank (AUR soundfont-realfont source URL)
    ),
}


def _download(url: str, dst: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=600) as r, open(dst, "wb") as f:
        shutil.copyfileobj(r, f)


def _extract_sf2(archive: Path, kind: str) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="sf2x_"))
    if kind == "7z":
        subprocess.run(["7z", "x", "-y", f"-o{tmp}", str(archive)], check=True,
                       stdout=subprocess.DEVNULL)
    elif kind == "tar.xz":
        subprocess.run(["tar", "-xf", str(archive), "-C", str(tmp)], check=True)
    found = sorted(glob.glob(str(tmp / "**" / "*.sf2"), recursive=True))
    if not found:
        raise RuntimeError(f"no .sf2 inside {archive.name}")
    return Path(found[0])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--big", action="store_true", help="also fetch >100 MB banks")
    ap.add_argument("--only", nargs="*", default=[], help="subset of dest names")
    args = ap.parse_args()

    DEST.mkdir(parents=True, exist_ok=True)
    for name, (url, kind, big) in MANIFEST.items():
        if args.only and name not in args.only:
            continue
        if big and not args.big:
            print(f"SKIP {name} (big, use --big)")
            continue
        dst = DEST / name
        if dst.exists() and dst.stat().st_size > 1000:
            print(f"OK   {name} ({dst.stat().st_size // 1048576} MB, cached)")
            continue
        print(f"GET  {name} ← {url[:72]}…")
        with tempfile.NamedTemporaryFile(suffix="." + kind.replace(".", "_")) as t:
            _download(url, Path(t.name))
            if kind == "raw":
                shutil.copy(t.name, dst)
            else:
                shutil.move(str(_extract_sf2(Path(t.name), kind)), dst)
        print(f"     → {dst} ({dst.stat().st_size // 1048576} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
