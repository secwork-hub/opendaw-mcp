#!/usr/bin/env python3
"""Curate one-shot drum kit for the openDAW Playfield drum lane.

Source: freepats MuldjordKit (CC-BY 4.0, real multilayer acoustic kit).
Output: assets/drums/kit/*.wav — 16-bit/44.1k mono, trimmed, normalized.
Kick gets a gentle 40–100 Hz shelf (kick sub-punch, the Gemini-flagged gap).
Rerunnable and idempotent (regenerates kit/ from the extracted source).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "drums" / "MuldjordKit SFZ+WAV-20201018" / "samples"
OUT = ROOT / "assets" / "drums" / "kit"

# pad name -> (source dir, count of round-robin variants to keep)
PLAN = {
    "kick": ("KdrumL", 4),
    "snare": ("Snare1", 4),
    "hat_closed": ("HihatClosed", 4),
    "hat_open": ("HihatOpen", 2),
    "tom1": ("Tom1", 2),
    "tom2": ("Tom2", 2),
    "tom3": ("Tom3", 2),
    "tom4": ("Tom4", 2),
    "crash": ("CrashL", 2),
    "ride": ("RideL", 2),
}


def pick(d: Path, count: int) -> list[Path]:
    """Top velocity layers — one-shots need full-force hits, not pianissimo."""
    files = sorted(d.glob("*.wav"), key=lambda p: int(p.name.split("-")[0]))
    if not files:
        raise SystemExit(f"no wavs in {d}")
    return files[-count:]


def encode(src: Path, dst: Path, extra: list[str]) -> None:
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-i", str(src),
        "-af", ",".join(extra),
        "-ac", "1", "-ar", "44100", "-sample_fmt", "s16",
        "-c:a", "pcm_s16le", str(dst),
    ]
    subprocess.run(cmd, check=True)


def main() -> int:
    if not SRC.is_dir():
        print(f"ERROR: extracted kit not found at {SRC}", file=sys.stderr)
        return 1
    OUT.mkdir(exist_ok=True)
    n = 0
    for name, (dirname, count) in PLAN.items():
        for i, src in enumerate(pick(SRC / dirname, count)):
            dst = OUT / f"{name}_rr{i + 1}.wav"
            common = [
                "silenceremove=start_periods=1:start_threshold=-45dB",
                "areverse",
                "silenceremove=start_periods=1:start_threshold=-60dB",
                "areverse",
            ]
            if name == "kick":
                # ponytail: sub-punch shelf is the commercial-reference gap
                # Gemini named (kick body 40–100 Hz) — bake it into the sample
                # so the mix stage stays generic.
                common.insert(0, "equalizer=f=70:t=q:w=1.2:g=4")
            common.append("alimiter=limit=0.98")
            encode(src, dst, common)
            # ponytail: silenceremove can eat a whole hit on quiet-ish layers
            # (happened to hat_closed_rr1) — fail loud instead of shipping
            # a 78-byte placeholder pad.
            if dst.stat().st_size < 2048:
                raise SystemExit(f"ERROR: {dst.name} trimmed to nothing (src {src})")
            n += 1
            print(f"{dst.name} <- {src.parent.name}/{src.name}")
    print(f"OK: {n} one-shots in {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
