# Drum lane — one-shot kit for the Playfield drum machine

`kit/` holds curated one-shots (`<family>_rr1.wav`, 16-bit/44.1k mono,
trimmed, peak-limited) consumed by `scripts/music/midi_to_opendaw.py`
(`--drums-kit`, default-on when `kit/` exists): drum stems render in an
openDAW Playfield instead of the GM SF2 kit.

**Source:** freepats MuldjordKit — real multilayer acoustic kit recorded
by Michael Muljord, **CC-BY 4.0**.
Release: `https://github.com/freepats/muldjordkit/releases/download/2020-10-18/MuldjordKit-SFZ+WAV-20201018.7z`
(landed via the freepats.org percussion page; archive.org + Google Drive
lanes were dead/401 that day).

**Rebuild:** extract the .7z here, then `python3 scripts/build_drum_kit.py`
(top velocity layers, silence-trimmed; kick carries a baked +4 dB @70 Hz
sub-punch shelf — the commercial-reference gap named by the Gemini A/B).

**Verified A/B (gemini-3.7-flash-high, 2026-08-17):** SF2 GM kit vs this
kit on twelfth_echo core_metal — drums overall 2.5/10 → 7.0/10, kick punch
2.5 → 7.0. Second round (rr-split across two Playfield units + drum-bus
room 0.15) judged an obvious win over single-variant: machine-gun broken,
shells gain depth. Remaining gaps: 4+ rr variants/velocity layers,
parallel room-bus compression, kick/bass sidechain.

The extracted `MuldjordKit SFZ+WAV-20201018/` tree and the .7z are
gitignored bulk (604 MB) — local regeneration inputs only.
