"""The rune sounds in the recording.

The rune sounds are played through Qt's own sound effects, and the
recorder never hears them - so a recording of a ritual is silent at
the very moments the player is pressing runes.  These tests are about
the fixing of that: the sounds are reported while a recording runs,
put on the recording's own clock, and mixed into the exported file
with the music.

Everything here is measured against the *decoded* audio of the
finished file.  A file that has an AAC stream in it is not evidence
that anything can be heard in it.
"""

from __future__ import annotations

import math
import struct
import subprocess
import time
import wave
from pathlib import Path

import pytest

from oldskul.audio.player import Track
from oldskul.skull.recording import (
    FRAME_RATE,
    MAX_EVENTS,
    DemoRecorder,
    RecordingError,
    SoundEvent,
    find_ffmpeg,
)

#: The rate the audio is decoded at for measuring.
MEASURE_RATE = 8000

#: The position in the synthetic track the recordings start from.
START = 1.0

needs_ffmpeg = pytest.mark.skipif(
    find_ffmpeg() is None, reason="FFmpeg is needed to record"
)


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeEngine:
    """A player that only knows where it is in the track."""

    def __init__(self, path: Path) -> None:
        self._track = Track(path=path, title="Synthetic")
        self._position = START
        self._state = "playing"
        self._rate = 1.0

    def current_track(self) -> Track:
        return self._track

    def position(self) -> float:
        return self._position

    def playback_state(self) -> str:
        return self._state

    def player(self):
        return self

    def playbackRate(self) -> float:
        return self._rate


@pytest.fixture
def track(tmp_path: Path) -> Path:
    """A quiet synthetic track, with a click on every second."""
    path = tmp_path / "synthetic.wav"
    frames = bytearray()
    for index in range(44100 * 6):
        t = index / 44100
        value = 0.02 * math.sin(2 * math.pi * 220.0 * t)
        if int(t) != int(t - 1 / 44100):
            value += 0.25
        sample = struct.pack("<h", int(max(-1.0, min(1.0, value)) * 32767))
        frames += sample + sample
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(44100)
        handle.writeframes(bytes(frames))
    return path


def _picture(brightness: int = 40):
    from PySide6.QtGui import QImage

    picture = QImage(200, 180, QImage.Format_ARGB32_Premultiplied)
    picture.fill(
        0xFF000000 | (brightness << 16) | (brightness << 8) | brightness
    )
    return picture


def _decode(path: Path) -> list[int]:
    """The audio of a file, as samples."""
    result = subprocess.run(
        [
            str(find_ffmpeg()), "-v", "error", "-i", str(path),
            "-ac", "1", "-ar", str(MEASURE_RATE), "-f", "s16le", "-",
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120,
    )
    raw = result.stdout
    return list(struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2]))


def _onsets(
    samples: list[int], threshold: int = 2000, gap: float = 0.05
) -> list[float]:
    """When the sounds begin, in seconds.

    A sound is found by the **rise** at its attack, not by the silence
    after it.  A bell rings on for half a second, so two notes that
    are half a second apart never have a quiet between them - and a
    detector that waited for the quiet would find one note where
    there are two.
    """
    step = max(1, MEASURE_RATE // 200)
    total = len(samples) // step
    levels = []
    for index in range(total):
        chunk = samples[index * step:(index + 1) * step]
        levels.append(math.sqrt(sum(s * s for s in chunk) / len(chunk)))

    # How far back to look for the level the sound rose from.
    look = max(1, int(gap / (step / MEASURE_RATE)))
    found: list[float] = []
    for index in range(1, total):
        if levels[index] <= threshold:
            continue
        before = max(levels[max(0, index - look):index])
        if levels[index] > before * 3.0:
            found.append(index * step / MEASURE_RATE)
    return found


def _level(samples: list[int], start: float, end: float) -> float:
    """How loud a stretch of the audio is."""
    a = int(start * MEASURE_RATE)
    b = min(len(samples), int(end * MEASURE_RATE))
    if b <= a:
        return 0.0
    chunk = samples[a:b]
    return math.sqrt(sum(s * s for s in chunk) / len(chunk))


def _peak(samples: list[int]) -> int:
    return max((abs(s) for s in samples), default=0)


def _video_duration(path: Path) -> float:
    """How long the picture in a file is, in seconds."""
    import json

    result = subprocess.run(
        [
            str(find_ffmpeg()).replace("ffmpeg.exe", "ffprobe.exe"),
            "-v", "error",
            "-show_entries", "stream=codec_type,duration",
            "-of", "json", str(path),
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
    )
    data = json.loads(result.stdout.decode("utf-8", "replace"))
    for entry in data.get("streams", []):
        if entry.get("codec_type") == "video":
            return float(entry.get("duration", 0))
    return 0.0


def _record(
    engine: FakeEngine,
    clock: FakeClock,
    output: Path,
    frames: int = 30,
    events=(),
    playing: bool = True,
) -> Path:
    """Record for a while, with some sounds in it, and stop."""
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    for index in range(frames):
        if playing:
            # The music moves on *after* the picture, so that the
            # frame is the picture of the moment it belongs to.
            engine._position = engine._position + 1 / FRAME_RATE
        recorder.capture(_picture())
        for name, at, volume in events:
            if index == at:
                recorder.add_event(name, volume)
        clock.advance(1 / FRAME_RATE)
        # The encoder is real, so it is fed at a real rate.
        time.sleep(1 / FRAME_RATE)
    path = recorder.stop()
    assert path is not None
    return path


# ---- The clock the sounds are put on ---------------------------------------


def test_a_sound_heard_while_dormant_goes_on_the_wall_clock(track, tmp_path):
    """Before the music starts, the recording's clock is the wall's."""
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4", clock=clock)
    recorder.start()
    for index in range(10):
        recorder.capture(_picture())
        if index == 4:
            recorder.add_event("bell_jaw_3", 0.5)
        clock.advance(1 / FRAME_RATE)

    events = recorder.events()
    assert len(events) == 1
    assert events[0].name == "bell_jaw_3"
    assert events[0].volume == 0.5
    # Four frames have gone by, and a frame is a thirtieth of a second.
    assert events[0].time == pytest.approx(4 / FRAME_RATE, abs=0.001)
    recorder.cancel()


def test_a_sound_heard_while_the_music_plays_goes_on_the_music_clock(
    track, tmp_path
):
    """Once the music is playing, the recording's clock is the music's."""
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4", clock=clock)
    recorder.start()
    for index in range(10):
        recorder.capture(_picture())
        if index == 6:
            recorder.add_event("bell_jaw_5", 0.5)
        engine._position = engine._position + 1 / FRAME_RATE
        clock.advance(1 / FRAME_RATE)

    events = recorder.events()
    assert len(events) == 1
    # The sound is at the music's position, on the recording's grid.
    assert events[0].time == pytest.approx(6 / FRAME_RATE, abs=0.001)
    recorder.cancel()


def test_a_sound_heard_outside_a_recording_is_not_kept(track, tmp_path):
    """Nothing is recorded outside a recording."""
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4", clock=clock)
    recorder.add_event("bell_jaw_3", 0.5)
    assert recorder.events() == []


# ---- The sounds in the file ------------------------------------------------


@needs_ffmpeg
def test_a_sound_is_in_the_file_at_the_moment_it_was_heard(track, tmp_path):
    """The tap is where it was played."""
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    for index in range(30):
        recorder.capture(_picture())
        if index == 15:
            recorder.add_event("bell_jaw_3", 0.5)
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    path = recorder.stop()
    assert path is not None

    onsets = _onsets(_decode(path))
    assert len(onsets) == 1, f"expected one sound, found {onsets}"
    assert onsets[0] == pytest.approx(15 / FRAME_RATE, abs=0.06), (
        f"the sound is at {onsets[0]:.3f}s, not at {15 / FRAME_RATE:.3f}s"
    )


@needs_ffmpeg
def test_several_sounds_are_all_in_the_file(track, tmp_path):
    """Every tap is there, and each is where it was played."""
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    wanted = []
    for index in range(60):
        recorder.capture(_picture())
        if index in (5, 20, 40):
            wanted.append(index / FRAME_RATE)
            recorder.add_event("bell_jaw_3", 0.5)
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    path = recorder.stop()
    assert path is not None

    onsets = _onsets(_decode(path))
    assert len(onsets) == 3, f"expected three sounds, found {onsets}"
    for found, expect in zip(onsets, wanted):
        assert found == pytest.approx(expect, abs=0.06), (
            f"the sound is at {found:.3f}s, not at {expect:.3f}s"
        )


@needs_ffmpeg
def test_a_recording_with_no_music_has_the_sounds_in_it(track, tmp_path):
    """The relic was dormant, but the runes were played.

    The file has the taps in it, and no music - and it is not refused
    as a silent recording, because it is not silent.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    for index in range(30):
        recorder.capture(_picture())
        if index == 10:
            recorder.add_event("bell_jaw_3", 0.5)
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)

    assert recorder.has_music() is False
    assert recorder.has_sound() is True

    path = recorder.stop()
    assert path is not None, "a recording with sounds in it was refused"

    samples = _decode(path)
    onsets = _onsets(samples)
    assert len(onsets) == 1
    assert onsets[0] == pytest.approx(10 / FRAME_RATE, abs=0.06)


@needs_ffmpeg
def test_the_music_keeps_its_level_when_the_sounds_are_mixed_in(
    track, tmp_path
):
    """A tap must not turn the music down.

    The mixer divides by the number of things it is mixing, and the
    result has to be put back - otherwise the music is quieter every
    time a rune is pressed.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    quiet = tmp_path / "quiet.mp4"
    loud = tmp_path / "loud.mp4"

    # The same recording, with and without a sound in it.
    _record(engine, clock, quiet, frames=60)
    engine._position = START
    clock.now = 1000.0
    _record(
        engine, clock, loud, frames=60,
        events=[("bell_jaw_3", 10, 0.5)],
    )

    without = _decode(quiet)
    with_sound = _decode(loud)

    # A stretch well after the sound, where the music is alone again.
    # The bell rings on for a good part of a second, so the stretch
    # has to be past it.
    before = _level(without, 1.2, 1.5)
    after = _level(with_sound, 1.2, 1.5)
    assert before > 0
    assert after == pytest.approx(before, rel=0.12), (
        f"the music went from {before:.0f} to {after:.0f}"
    )


@needs_ffmpeg
def test_sounds_that_overlap_do_not_clip_the_file(track, tmp_path):
    """Two taps at once must not turn into a crack.

    The mixer adds them together, and the sum can be more than the
    file can hold - so the peaks are limited rather than cut off.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    for index in range(30):
        recorder.capture(_picture())
        if index == 10:
            recorder.add_event("bell_jaw_3", 1.0)
            recorder.add_event("bell_jaw_5", 1.0)
            recorder.add_event("bell_jaw_6", 1.0)
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    path = recorder.stop()
    assert path is not None

    samples = _decode(path)
    assert _peak(samples) < 32767, "the file is clipping"
    # And the sound is still there - limiting it must not lose it.
    assert len(_onsets(samples, threshold=2000)) >= 1


@needs_ffmpeg
def test_a_sound_past_the_last_frame_is_left_out(track, tmp_path):
    """A sound with no picture to go with is not moved into one.

    Moving it back would put a sound where nothing was heard.  It is
    left out instead, and the recording keeps its length.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    for index in range(30):
        recorder.capture(_picture())
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    # The recording has stopped, but a sound is reported anyway.
    recorder.add_event("bell_jaw_3", 0.5)
    recorder._recording = True
    recorder._events[-1] = SoundEvent("bell_jaw_3", 99.0, 0.5)

    length = recorder._written / FRAME_RATE
    kept, dropped = recorder._events_in_range(length)
    assert kept == []
    assert len(dropped) == 1


@needs_ffmpeg
def test_a_recording_that_lost_frames_keeps_its_length_and_its_sounds(
    track, tmp_path
):
    """A slow encoder costs pictures, not length, and not the sound.

    The frames that had no room show the picture before them again,
    but the frame count is the same - so the recording is exactly as
    long as it should be, and the sounds are still where they were
    played.  A recording that has lost frames must not be a shorter
    recording, or the sound would slide against the picture.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    # There is no room for any picture: the encoder is behind.
    recorder._frames._limit = 0
    for index in range(30):
        recorder.capture(_picture())
        if index == 10:
            recorder.add_event("bell_jaw_3", 0.5)
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    path = recorder.stop()
    assert path is not None

    # The loss is counted, so that it can be reported.
    assert recorder.repeated_frames() == 30, "the loss was not counted"

    # The recording is as long as thirty frames of music.
    length = _video_duration(path)
    assert length == pytest.approx(30 / FRAME_RATE, abs=0.05), (
        f"the recording is {length:.3f}s long, not {30 / FRAME_RATE:.3f}s"
    )

    # And the sound is still where it was played.
    onsets = _onsets(_decode(path))
    assert len(onsets) == 1, f"expected one sound, found {onsets}"
    assert onsets[0] == pytest.approx(10 / FRAME_RATE, abs=0.06), (
        f"the sound is at {onsets[0]:.3f}s, not at {10 / FRAME_RATE:.3f}s"
    )


def test_a_rune_note_is_reported_like_any_other_sound(track, tmp_path, qapp):
    """The sound of a rune is a sound too, and it is in the recording.

    It is a recording rather than a made tone, but it was audible, and
    what was audible goes in.
    """
    from oldskul.skull import rune_sounds

    sounds = rune_sounds.RuneSounds()
    heard = []
    sounds.set_event_sink(lambda name, volume: heard.append((name, volume)))
    sounds.play("bell_jaw_3")
    assert heard, "the note was not reported"
    assert heard[0][0] == "bell_jaw_3"

    # And a sound that was not heard is not reported: with the sounds
    # off, nothing is played, so there is nothing to put in the file.
    heard.clear()
    sounds.set_enabled(False)
    sounds.play("bell_jaw_3")
    assert not heard, "a sound that was not heard was reported"


def test_a_recording_ends_when_the_track_changes(track, tmp_path):
    """A different track is a different piece of music.

    The part that would be cut out of it would be the wrong part, so
    the recording ends rather than carry on with a sound that does
    not match its picture.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4", clock=clock)
    recorder.start()
    recorder.capture(_picture())

    other = tmp_path / "other.wav"
    other.write_bytes(track.read_bytes())
    engine._track = Track(path=other, title="Another")

    assert recorder.playback_broke() == "the track changed"
    recorder.cancel()


@needs_ffmpeg
def test_too_many_sounds_are_mixed_into_one_file_instead(track, tmp_path):
    """There is a limit, and past it the sounds are not lost.

    Each sound would be an input to FFmpeg, and the command line is
    not endless.  Past the limit the sounds are mixed into one file
    first - so that every one of them is still in the recording.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    for index in range(30):
        recorder.capture(_picture())
        if index == 5:
            for extra in range(MAX_EVENTS + 10):
                recorder.add_event("bell_jaw_3", 0.5)
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    path = recorder.stop()
    assert path is not None, "a recording with many sounds in it was refused"

    # The sounds are not merely present: they are where they were
    # played, and the file is not a mess of them.
    samples = _decode(path)
    onsets = _onsets(samples)
    assert len(onsets) >= 1, "the sounds were left out"
    assert onsets[0] == pytest.approx(5 / FRAME_RATE, abs=0.06), (
        f"the sound is at {onsets[0]:.3f}s, not at {5 / FRAME_RATE:.3f}s"
    )
    assert _peak(samples) < 32700, "the file is clipping"
