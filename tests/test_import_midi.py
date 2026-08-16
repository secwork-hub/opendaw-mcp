"""Tests for _extract_midi_notes — the parser behind import_midi.

The bridge JS reads n.start / n.duration / n.pitch / n.velocity (openDAW
ticks, PPQN 960); regression here means import_midi silently emits NaN.
"""
import mido

from server import _extract_midi_notes


def _write(tmp_path, messages, ticks_per_beat=480, name="t.mid", extra_tracks=()):
    mid = mido.MidiFile(ticks_per_beat=ticks_per_beat)
    for msgs in (messages, *extra_tracks):
        track = mido.MidiTrack()
        mid.tracks.append(track)
        for m in msgs:
            track.append(m)
    path = tmp_path / name
    mid.save(str(path))
    return str(path)


def test_basic_pairing_tick_conversion(tmp_path):
    """note_on@0 + note_off@480 at PPQN 480 = 1 beat = 960 openDAW ticks."""
    path = _write(tmp_path, [
        mido.Message("note_on", note=60, velocity=100, time=0),
        mido.Message("note_off", note=60, velocity=0, time=480),
    ])
    notes = _extract_midi_notes(path)
    assert len(notes) == 1
    n = notes[0]
    assert n["pitch"] == 60
    assert n["start"] == 0
    assert n["duration"] == 960  # 960 PPQN scaling: 480 * (960/480)
    assert n["velocity"] == round(100 / 127.0, 3)


def test_note_on_zero_velocity_is_release(tmp_path):
    """Running-status release: note_on vel=0 must close the note."""
    path = _write(tmp_path, [
        mido.Message("note_on", note=62, velocity=90, time=0),
        mido.Message("note_on", note=62, velocity=0, time=240),
    ])
    notes = _extract_midi_notes(path)
    assert len(notes) == 1
    assert notes[0]["duration"] == 480  # 240 ticks @480 ppqn -> 0.5 beat


def test_retrigger_closes_previous(tmp_path):
    """note_on on an already-open pitch closes the old note first."""
    path = _write(tmp_path, [
        mido.Message("note_on", note=64, velocity=80, time=0),
        mido.Message("note_on", note=64, velocity=120, time=480),
        mido.Message("note_off", note=64, velocity=0, time=480),
    ])
    notes = _extract_midi_notes(path)
    assert len(notes) == 2
    assert notes[0]["start"] == 0 and notes[0]["duration"] == 960
    assert notes[1]["start"] == 960 and notes[1]["duration"] == 960


def test_open_notes_closed_at_track_end(tmp_path):
    path = _write(tmp_path, [
        mido.Message("note_on", note=67, velocity=64, time=0),
        mido.Message("note_on", note=69, velocity=64, time=240),
        mido.MetaMessage("end_of_track", time=240),  # track ends at tick 480
    ])
    notes = _extract_midi_notes(path)
    assert len(notes) == 2
    by_pitch = {n["pitch"]: n for n in notes}
    assert by_pitch[67]["duration"] == 960   # held 0..480 ticks, x2 scaling
    assert by_pitch[69]["duration"] == 480   # held 240..480


def test_multitrack_sort(tmp_path):
    """Notes from later tracks still land start-sorted."""
    path = _write(tmp_path,
        [
            mido.Message("note_on", note=72, velocity=100, time=480),
            mido.Message("note_off", note=72, velocity=0, time=240),
        ],
        extra_tracks=([
            mido.Message("note_on", note=60, velocity=100, time=0),
            mido.Message("note_off", note=60, velocity=0, time=120),
        ],))
    notes = _extract_midi_notes(path)
    assert [n["pitch"] for n in notes] == [60, 72]
    assert all(n["duration"] > 0 for n in notes)
    assert notes[1]["start"] > notes[0]["start"]


def test_ppqn_960_passthrough(tmp_path):
    """A 960-PPQN file needs no rescaling."""
    path = _write(tmp_path, [
        mido.Message("note_on", note=55, velocity=127, time=0),
        mido.Message("note_off", note=55, velocity=0, time=960),
    ], ticks_per_beat=960)
    notes = _extract_midi_notes(path)
    assert notes[0]["duration"] == 960
    assert notes[0]["velocity"] == 1.0


def test_empty_file(tmp_path):
    path = _write(tmp_path, [mido.MetaMessage("track_name", name="empty")])
    assert _extract_midi_notes(path) == []


def test_tool_rejects_missing_file(tmp_path):
    """import_midi must fail cleanly on bad input, not crash the server."""
    import asyncio
    import json
    from server import mcp_opendaw_import_midi
    out = json.loads(asyncio.run(mcp_opendaw_import_midi(
        file_path=str(tmp_path / "nope.mid"), unit_index=-1, track_index=0, offset_beats=0)))
    assert "error" in out
