#!/usr/bin/env python3
"""List presets (bank:preset → name) of an SF2 file — stdlib PHDR reader.

SF2 spec: RIFF/sfbk → LIST/pdta → phdr chunk, 38-byte records
(name[20], preset, bank, …). Last record is the terminal EOP.

Usage: sf2_presets.py file.sf2 [more.sf2 …]
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path


def presets(path: Path) -> list[tuple[int, int, str]]:
    data = path.read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"sfbk":
        raise ValueError(f"{path.name}: not an SF2 file")
    i = 12
    phdr = None
    while i + 8 <= len(data):
        cid, size = data[i : i + 4], struct.unpack_from("<I", data, i + 4)[0]
        body = i + 8
        if cid == b"LIST":
            if data[body : body + 4] == b"pdta":
                j = body + 4
                while j + 8 <= body + size:
                    sid, ssize = data[j : j + 4], struct.unpack_from("<I", data, j + 4)[0]
                    if sid == b"phdr":
                        phdr = data[j + 8 : j + 8 + ssize]
                        break
                    j += 8 + ssize + (ssize & 1)
        i = body + size + (size & 1)
    if phdr is None:
        raise ValueError(f"{path.name}: no phdr chunk")
    out = []
    for k in range(0, len(phdr), 38):
        rec = phdr[k : k + 38]
        if len(rec) < 38:
            break
        name = rec[:20].split(b"\x00")[0].decode("utf-8", "replace")
        preset, bank = struct.unpack_from("<HH", rec, 20)
        if name == "EOS":  # terminal record
            break
        out.append((bank, preset, name))
    return out


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        p = Path(arg)
        print(f"== {p.name}")
        for bank, preset, name in presets(p):
            print(f"   bank {bank:>3} preset {preset:>3} → {name}")
