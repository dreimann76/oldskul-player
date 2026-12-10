"""The Record Demo: recording the running relic into an MP4.

The tests that need FFmpeg are skipped when there is none, because
FFmpeg is not part of the project - it is something the user provides.
Set ``OLDSKUL_FFMPEG`` to point at one, or put ``ffmpeg.exe`` on the
PATH, and these run.
"""

from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import time
import wave
from pathlib import Path

import pytest

from oldskul.audio.player import Track
from oldskul.skull.recording import (
    CANVAS_HEIGHT,
    ffmpeg_candidates,
    CANVAS_WIDTH,
    FRAME_RATE,
    REPEAT,
    DemoRecorder,
    RecordingError,
    default_output_path,
    find_ffmpeg,
)

#: How many seconds the synthetic track is.
TRACK_SECONDS = 6

#: The rate the synthetic track is written at.
RATE = 44100

#: The position in the synthetic track the recordings start from.
START = 1.0


def _ffmpeg() -> str | None:
    """The FFmpeg these tests will use, if there is one."""
    return str(find_ffmpeg()) if find_ffmpeg() else None


needs_ffmpeg = pytest.mark.skipif(
    find_ffmpeg() is None, reason="FFmpeg is needed to record"
)


class FakeClock:
    """A clock the test moves by hand.

    The recorder keeps its frame schedule on a clock, and the test
    needs to know exactly which frame was taken when - otherwise the
    test measures how fast the machine is rather than what was
    recorded.
    """

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeEngine:
    """A player that only knows where it is in the track.

    The recorder asks the player three things: what is playing, where
    it is, and whether it is playing. That is all a test needs to
    stand in for one.
    """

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
def skull_window(qapp, fake_qt):
    """A Skull Relic window, with the player mocked out."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    fake_player, fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    window = SkullPlayerWindow(
        AudioEngine(), Playlist(), theme=ThemeManager().get("classic")
    )
    yield window
    window.close()


@pytest.fixture
def track(tmp_path: Path) -> Path:
    """A synthetic track with a click at the start of every second.

    The clicks are what the synchronisation test measures against: a
    recording that put the picture and the sound in the wrong place
    would put the picture's flashes somewhere else.
    """
    path = tmp_path / "synthetic.wav"
    frames = bytearray()
    for index in range(RATE * TRACK_SECONDS):
        t = index / RATE
        value = 0.05 * math.sin(2 * math.pi * 220.0 * t)
        if int(t) != int(t - 1 / RATE):        # a click on the second
            value += 0.7
        sample = struct.pack("<h", int(max(-1.0, min(1.0, value)) * 32767))
        frames += sample + sample
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(bytes(frames))
    return path


def _picture(brightness: int):
    """A picture of one brightness, for the recorder to take."""
    from PySide6.QtGui import QImage

    picture = QImage(200, 180, QImage.Format_ARGB32_Premultiplied)
    picture.fill(
        0xFF000000 | (brightness << 16) | (brightness << 8) | brightness
    )
    return picture


def _record(engine: FakeEngine, frames: int = 30, output=None) -> Path:
    """Record a short stretch and return the file it made."""
    clock = FakeClock()
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    for index in range(frames):
        engine._position = START + index / FRAME_RATE
        recorder.capture(_picture(40))
        clock.advance(1 / FRAME_RATE)
        # The encoder is real, so it is fed at a real rate.
        time.sleep(1 / FRAME_RATE)
    engine._position = START + frames / FRAME_RATE
    path = recorder.stop()
    assert path is not None
    return path


def _streams(path: Path) -> list[dict]:
    """The streams inside a file, as FFmpeg sees them."""
    probe = find_ffmpeg().with_name("ffprobe.exe")
    if not probe.is_file():
        probe = find_ffmpeg().with_name("ffprobe")
    result = subprocess.run(
        [
            str(probe),
            "-v", "error",
            "-show_streams",
            "-of", "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return json.loads(result.stdout).get("streams", [])


def _brightness_per_frame(path: Path) -> list[float]:
    """The mean brightness of every frame of a recording."""
    result = subprocess.run(
        [
            _ffmpeg(), "-v", "error", "-i", str(path),
            "-vf", "scale=64:36",
            "-f", "rawvideo", "-pix_fmt", "gray", "-",
        ],
        capture_output=True,
        timeout=120,
    )
    raw = result.stdout
    size = 64 * 36
    frames = []
    for start in range(0, len(raw) - size + 1, size):
        frame = raw[start:start + size]
        frames.append(sum(frame) / len(frame))
    return frames


def _first_transient(path: Path) -> float:
    """When the first loud moment of the recorded audio is, in seconds."""
    result = subprocess.run(
        [
            _ffmpeg(), "-v", "error", "-i", str(path),
            "-ac", "1", "-ar", "8000",
            "-f", "s16le", "-",
        ],
        capture_output=True,
        timeout=120,
    )
    raw = result.stdout
    samples = struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2])
    if not samples:
        return -1.0
    loudest = max(abs(s) for s in samples) or 1
    for index, sample in enumerate(samples):
        if abs(sample) > loudest * 0.5:
            return index / 8000.0
    return -1.0


def _transients(path: Path, seconds: int) -> list[float]:
    """Where the click on each second of the recorded audio is.

    The track has a click on every second, and the click is far
    louder than the music under it, so the loudest moment around each
    second is that click.  Its place is the moment the sound is
    checked against.
    """
    result = subprocess.run(
        [
            _ffmpeg(), "-v", "error", "-i", str(path),
            "-ac", "1", "-ar", "8000",
            "-f", "s16le", "-",
        ],
        capture_output=True,
        timeout=120,
    )
    raw = result.stdout
    samples = struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2])
    moments = []
    for second in range(seconds):
        first = max(0, int((second - 0.1) * 8000))
        last = min(len(samples), int((second + 0.1) * 8000))
        if last <= first:
            moments.append(-1.0)
            continue
        loudest = max(range(first, last), key=lambda i: abs(samples[i]))
        moments.append(loudest / 8000.0)
    return moments


# ---- Finding FFmpeg -------------------------------------------------------


def test_ffmpeg_is_looked_for_where_it_can_be_put(monkeypatch, tmp_path) -> None:
    """The environment is the first place to look."""
    binary = tmp_path / "ffmpeg.exe"
    binary.write_bytes(b"not really ffmpeg")
    monkeypatch.setenv("OLDSKUL_FFMPEG", str(binary))
    assert ffmpeg_candidates()[0] == binary


def test_a_missing_ffmpeg_is_not_invented(monkeypatch, tmp_path) -> None:
    """An environment that points at nothing means no FFmpeg."""
    monkeypatch.setenv("OLDSKUL_FFMPEG", str(tmp_path / "nothing.exe"))
    assert find_ffmpeg() is None


def test_the_music_is_noticed_starting_even_when_the_state_lags(track) -> None:
    """A player that has only just been told to play still counts.

    The player says that it is playing, but not always at once, and a
    recording that waits for the state alone misses the beginning of
    the song - and with it the awakening, which is the moment the
    music starts.  So the position is watched as well.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    recorder = DemoRecorder(engine)
    recorder.start()
    try:
        # The relic is asleep: the frames are on the clock.
        recorder.capture(_picture(40))
        assert recorder.frames() >= 1
        assert recorder.has_sound() is False

        # The music begins: the position moves, though the state has
        # not caught up yet.
        engine._position = START + 0.5
        recorder.capture(_picture(41))
    finally:
        recorder.cancel()

    assert recorder.has_sound() is True, "the music was not noticed"


def test_a_recording_that_never_plays_says_that_it_is_silent(track) -> None:
    """A silent file is not left behind without a word about it."""
    engine = FakeEngine(track)
    engine._state = "stopped"
    recorder = DemoRecorder(engine)
    recorder.start()
    recorder.capture(_picture(40))

    assert recorder.has_sound() is False

    recorder.cancel()


def test_a_recording_with_no_pictures_says_so(track, tmp_path) -> None:
    """An empty file is reported plainly.

    FFmpeg's own complaint - that a stream map matches no streams -
    is a puzzle; what it means is that the relic was never drawn.
    """
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4")
    recorder.start()
    # No picture is ever given to the recorder, so the encoder is
    # never given a frame either.
    recorder._frames.close()
    recorder._writer.join(timeout=5.0)

    with pytest.raises(RecordingError) as caught:
        recorder.stop()
    assert "no pictures" in str(caught.value)


def test_a_recording_without_ffmpeg_says_so(monkeypatch, tmp_path, track) -> None:
    """The recording refuses, and says what is missing."""
    monkeypatch.setenv("OLDSKUL_FFMPEG", str(tmp_path / "nothing.exe"))
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine)
    with pytest.raises(RecordingError) as caught:
        recorder.start()
    assert "FFmpeg" in str(caught.value)
    assert not recorder.is_recording()


# ---- The frame schedule ----------------------------------------------------


def _recording(engine: FakeEngine, clock: FakeClock) -> DemoRecorder:
    """A recorder that is recording, without an FFmpeg behind it.

    What is being tested here is the *schedule* - which frames are
    made, and what is in them - rather than the encoding, so the
    recorder is put into the recording state directly and the frames
    are looked at in the queue where they are waiting.
    """
    recorder = DemoRecorder(engine, clock=clock)
    recorder._recording = True
    recorder._start_time = clock.now
    return recorder


def _brightness_of(picture) -> int:
    """How bright the picture is."""
    return picture.pixel(0, 0) & 0xFF


def test_the_frames_are_on_the_musics_clock(track) -> None:
    """The wall clock does not decide when a frame is made.

    The picture and the sound have to be on one timeline, so a frame
    is made when the *music* has moved on, not when the clock has.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = _recording(engine, clock)

    engine._position = START
    recorder.capture(_picture(40))
    assert recorder._submitted == 1

    # The wall clock runs on, but the music does not: no new frame.
    clock.advance(0.5)
    recorder.capture(_picture(50))
    assert recorder._submitted == 1, (
        "a frame was made although the music had not moved on"
    )

    # The music moves on by one frame: a frame is made.
    engine._position = START + 1 / FRAME_RATE
    recorder.capture(_picture(60))
    assert recorder._submitted == 2


def test_the_frames_are_one_thirtieth_of_a_second_of_music_apart(track) -> None:
    """The schedule is the music's, at a steady rate."""
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = _recording(engine, clock)

    for index in range(45):
        engine._position = START + index / FRAME_RATE
        recorder.capture(_picture(40))
        clock.advance(1 / FRAME_RATE)

    assert recorder._music_start_position == START
    # The recording's clock is the music's clock, and a frame is made
    # for every thirtieth of a second of it - so the frame at the
    # music's own moment is the one that has just been made, and the
    # next one is a thirtieth of a second away.
    assert recorder._submitted == 45
    assert recorder.video_time() == pytest.approx(
        (recorder._submitted - 1) / FRAME_RATE
    )


def test_a_frame_is_given_the_picture_of_its_own_moment(track) -> None:
    """The picture in a frame is the one that was on the screen then.

    A frame given a later picture would show the relic reacting before
    the music that made it react.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = _recording(engine, clock)

    for index in range(45):
        engine._position = START + index / FRAME_RATE
        recorder.capture(_picture(40 + index))
        clock.advance(1 / FRAME_RATE)

    queued = list(recorder._frames._items)
    assert len(queued) == 45
    for index, item in enumerate(queued):
        assert item is not REPEAT
        assert _brightness_of(item) == 40 + index, (
            f"frame {index} was given the wrong picture"
        )


def test_a_slow_encoder_costs_the_picture_of_a_frame_not_the_frame(
    track,
) -> None:
    """The recording keeps its length when the encoder cannot keep up.

    The frame is still made and still counts, so the sound still lines
    up with it; what is lost is the picture of that one frame, which
    shows the picture before it again.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = _recording(engine, clock)
    # There is no room for any picture: the encoder is behind.
    recorder._frames._limit = 0

    for index in range(45):
        engine._position = START + index / FRAME_RATE
        recorder.capture(_picture(40 + index))
        clock.advance(1 / FRAME_RATE)

    assert recorder._submitted == 45, "frames were dropped"
    queued = list(recorder._frames._items)
    assert len(queued) == 45, "the queue is shorter than the schedule"
    assert all(item is REPEAT for item in queued), (
        "a frame that had no room was given a picture anyway"
    )


def test_a_frame_is_not_given_a_later_picture(track) -> None:
    """A picture taken after a frame's moment is not put into it.

    The pictures are kept with the moments they were taken at, and a
    frame is given the last picture taken by the time it comes - so a
    picture taken later belongs to a later frame.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = _recording(engine, clock)

    engine._position = START
    recorder.capture(_picture(40))
    # A second picture, taken a thousandth of a second later - still
    # within the first frame's time.
    engine._position = START + 0.001
    recorder.capture(_picture(90))
    clock.advance(1 / FRAME_RATE)
    # The music moves on to the next frame's time.
    engine._position = START + 1 / FRAME_RATE
    recorder.capture(_picture(120))
    clock.advance(1 / FRAME_RATE)

    queued = list(recorder._frames._items)
    assert len(queued) == 2
    assert _brightness_of(queued[0]) == 40, (
        "the frame was given a picture that was taken after it"
    )
    # The next frame is given the picture that was on the screen at its
    # own moment.
    assert _brightness_of(queued[1]) == 120, (
        "the later frame was not given the picture of its own moment"
    )


# ---- Recording before the music starts --------------------------------------


#: How bright the dormant picture is, and how bright the music's is.
DORMANT = 10
AWAKE = 220


def _capture_seconds(
    recorder: DemoRecorder,
    engine: FakeEngine,
    clock: FakeClock,
    seconds: float,
    brightness: int,
    playing: bool,
) -> None:
    """Capture for a number of seconds.

    The encoder is real, so it is fed at a real rate.
    """
    frames = int(round(seconds * FRAME_RATE))
    for index in range(frames):
        recorder.capture(_picture(brightness))
        if playing:
            # The music moves on *after* the picture, so that the
            # frame is the picture of the moment it belongs to.
            engine._position = engine._position + 1 / FRAME_RATE
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)


@needs_ffmpeg
def test_the_music_joins_the_recording_where_it_really_began(
    track, tmp_path
) -> None:
    """The silence before the music is kept, and the music is not moved.

    A recording that began two seconds before the music does must
    have two seconds of dormant video and silence in front of it, and
    the music must start at the second second - not at the beginning.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    engine._position = 0.0
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()

    # Two seconds of dormant skull, with no sound.
    _capture_seconds(recorder, engine, clock, 2.0, DORMANT, playing=False)

    # The music starts, at the track's first click.
    engine._state = "playing"
    engine._position = START
    _capture_seconds(recorder, engine, clock, 3.0, AWAKE, playing=True)

    path = recorder.stop()
    assert path is not None

    # The video is dark for the first two seconds and bright after.
    brightness = _brightness_per_frame(path)
    assert len(brightness) >= 5 * FRAME_RATE - 2, "the video is too short"
    dark = brightness[: 2 * FRAME_RATE - 2]
    bright = brightness[2 * FRAME_RATE + 2:]
    assert max(dark) < min(bright), (
        "the video does not change when the music does"
    )

    # And the sound starts at the same moment the video does.
    transient = _first_transient(path)
    assert transient == pytest.approx(2.0, abs=0.12), (
        f"the sound starts at {transient:.3f}s, not at the second second"
    )


@needs_ffmpeg
def test_a_recording_with_no_pictures_says_what_to_do(
    track, tmp_path
) -> None:
    """A recording with no pictures is explained, not just reported.

    The relic is drawn for the recording whether it is on the screen
    or not, so a recording with no pictures in it is not the usual
    cause of anything - and the message has to say what to do about
    it rather than merely report that it happened.
    """
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4")
    recorder.start()
    # No picture is ever given to the recorder.
    recorder._frames.close()
    recorder._writer.join(timeout=5.0)

    with pytest.raises(RecordingError) as caught:
        recorder.stop()

    message = str(caught.value)
    assert "no pictures" in message
    assert "record again" in message, "the message does not say what to do"


@needs_ffmpeg
def test_a_recording_of_one_frame_is_refused(track, tmp_path) -> None:
    """A blink is not a recording."""
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(
        engine, output=tmp_path / "demo.mp4", clock=clock
    )
    recorder.start()
    recorder.capture(_picture(AWAKE))
    clock.advance(1 / FRAME_RATE)

    with pytest.raises(RecordingError) as caught:
        recorder.stop()

    assert "too short" in str(caught.value)
    assert not (tmp_path / "demo.mp4").exists()


@needs_ffmpeg
def test_a_failed_recording_leaves_no_file_behind(track, tmp_path) -> None:
    """A file that cannot be played is worse than no file.

    FFmpeg can make half a file before it gives up, and a half file
    left in the Videos folder is something the user finds later and
    cannot play.
    """
    engine = FakeEngine(track)
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output)
    recorder.start()
    recorder.capture(_picture(AWAKE))
    # The music file is not where it says it is, so the mux fails.
    track.unlink()

    with pytest.raises(RecordingError):
        recorder.stop()

    assert not output.exists(), "a broken file was left behind"


@needs_ffmpeg
def test_a_second_recording_has_pictures_in_it(track, tmp_path) -> None:
    """One recording must not leave the next one broken.

    The pictures wait in a queue, and that queue is closed when a
    recording ends.  A recording that carried on using the closed
    queue would have no pictures in it at all - and the file would be
    refused as empty, which reads as "the relic was never drawn" and
    leaves the user with a recorder that only works once.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(
        engine, output=tmp_path / "demo.mp4", clock=clock
    )

    for number in range(2):
        recorder.start()
        for index in range(10):
            engine._position = START + index / FRAME_RATE
            recorder.capture(_picture(40))
            clock.advance(1 / FRAME_RATE)
            # The encoder is real, so it is fed at a real rate.
            time.sleep(1 / FRAME_RATE)
        engine._position = START + 10 / FRAME_RATE
        path = recorder.stop()
        assert path is not None, f"recording {number + 1} was refused"
        assert path.is_file()


@needs_ffmpeg
def test_a_recording_after_a_cancelled_one_has_pictures(
    track, tmp_path
) -> None:
    """A recording that was thrown away must not spoil the next one."""
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(
        engine, output=tmp_path / "demo.mp4", clock=clock
    )

    recorder.start()
    recorder.capture(_picture(40))
    recorder.cancel()

    recorder.start()
    for index in range(10):
        engine._position = START + index / FRAME_RATE
        recorder.capture(_picture(40))
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    engine._position = START + 10 / FRAME_RATE
    path = recorder.stop()

    assert path is not None, "the recording after a cancellation was refused"
    assert path.is_file()


@needs_ffmpeg
def test_a_recording_that_never_played_is_refused_without_a_word(
    track, tmp_path
) -> None:
    """A recording with no sound is not handed over as a success.

    A file that looks like a demo and has nothing to hear is not what
    the user asked for, and they are not given one to find later
    either.  The recording is refused, and the refusal says why.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    _capture_seconds(recorder, engine, clock, 1.5, DORMANT, playing=False)

    with pytest.raises(RecordingError) as caught:
        recorder.stop()

    assert "no sound" in str(caught.value)
    assert not output.exists(), "a file was left behind anyway"


@needs_ffmpeg
def test_a_recording_that_never_played_is_kept_when_it_is_wanted(
    track, tmp_path
) -> None:
    """A silent recording is still worth keeping, when it is asked for.

    The dormant relic is what the user asked to record, so the window
    asks them whether they want the recording without sound, and a
    yes is a yes.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    _capture_seconds(recorder, engine, clock, 1.5, DORMANT, playing=False)
    path = recorder.stop(allow_silent=True)
    assert path is not None

    streams = _streams(path)
    video = next(s for s in streams if s.get("codec_type") == "video")
    assert video.get("width") == 1920
    assert video.get("height") == 1080
    assert not [s for s in streams if s.get("codec_type") == "audio"], (
        "a recording with no music should have no sound"
    )
    assert len(_brightness_per_frame(path)) >= 1.0 * FRAME_RATE - 2


@needs_ffmpeg
def test_a_recording_that_was_already_playing_starts_the_sound_at_once(
    track, tmp_path
) -> None:
    """Recording while the music plays is what it always was.

    There is no silence in front of it, so the sound starts at the
    beginning of the video.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    engine._position = START
    _capture_seconds(recorder, engine, clock, 3.0, AWAKE, playing=True)
    path = recorder.stop()
    assert path is not None

    transient = _first_transient(path)
    assert transient == pytest.approx(0.0, abs=0.12), (
        f"the sound starts at {transient:.3f}s, not at the beginning"
    )


@needs_ffmpeg
def test_the_sound_is_where_the_picture_is_after_a_leading_silence(
    track, tmp_path
) -> None:
    """The sound and the picture are on one timeline.

    The synthetic track clicks on every second. The recording begins
    a second and a half before the music does, so the clicks must land
    on the second and a half second of the video - and on the frames
    where the picture changed.
    """
    delay = 1.5
    engine = FakeEngine(track)
    engine._state = "stopped"
    engine._position = 0.0
    clock = FakeClock()
    output = tmp_path / "demo.mp4"
    recorder = DemoRecorder(engine, output=output, clock=clock)
    recorder.start()
    _capture_seconds(recorder, engine, clock, delay, DORMANT, playing=False)
    engine._state = "playing"
    engine._position = START
    _capture_seconds(recorder, engine, clock, 3.0, AWAKE, playing=True)
    path = recorder.stop()
    assert path is not None

    transient = _first_transient(path)
    assert transient == pytest.approx(delay, abs=0.12), (
        f"the sound starts at {transient:.3f}s, not at {delay}s"
    )

    # The picture changed at the same moment.
    brightness = _brightness_per_frame(path)
    change = next(
        index for index in range(1, len(brightness))
        if brightness[index] > brightness[index - 1] + 20
    )
    assert change / FRAME_RATE == pytest.approx(delay, abs=0.12), (
        f"the picture changed at {change / FRAME_RATE:.3f}s"
    )


# ---- Starting -------------------------------------------------------------


def test_a_recording_needs_music(track) -> None:
    """There has to be something to record."""
    engine = FakeEngine(track)
    engine._track = None
    recorder = DemoRecorder(engine)
    with pytest.raises(RecordingError):
        recorder.start()


def test_a_recording_can_begin_before_the_music_does(track) -> None:
    """The music does not have to be playing to start recording.

    The dormant relic is worth recording: the awakening is a part of
    the performance, and it happens after the music starts.
    """
    engine = FakeEngine(track)
    engine._state = "stopped"
    recorder = DemoRecorder(engine)
    recorder.start()
    try:
        assert recorder.is_recording()
    finally:
        recorder.cancel()


def test_a_recording_needs_a_file_on_this_computer(tmp_path) -> None:
    """A stream is not something the sound can be taken from."""
    engine = FakeEngine(tmp_path / "not-here.mp3")
    recorder = DemoRecorder(engine)
    with pytest.raises(RecordingError):
        recorder.start()


# ---- The recording itself -------------------------------------------------


@needs_ffmpeg
def test_a_recording_is_a_playable_mp4(track, tmp_path) -> None:
    """The file has the picture and the sound in it."""
    path = _record(FakeEngine(track), output=tmp_path / "demo.mp4")
    try:
        streams = _streams(path)
        video = next(s for s in streams if s.get("codec_type") == "video")
        audio = next(s for s in streams if s.get("codec_type") == "audio")
        assert video["codec_name"] == "h264"
        assert video["width"] == CANVAS_WIDTH
        assert video["height"] == CANVAS_HEIGHT
        assert video["r_frame_rate"] == f"{FRAME_RATE}/1"
        assert audio["codec_name"] == "aac"
        assert audio["channels"] == 2
    finally:
        path.unlink(missing_ok=True)


@needs_ffmpeg
def test_the_picture_and_the_music_line_up(track, tmp_path) -> None:
    """The picture's flashes land on the music's clicks.

    The recording starts on a click, so the first frame of the picture
    and the first click of the sound are the same moment. If the sound
    were taken from the wrong part of the file - or the picture were
    running ahead of it - the two would not agree.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4", clock=clock)
    recorder.start()
    # The picture is bright on the click and dim between them, so the
    # flashes in the recording are the clicks. The picture follows the
    # music, the way the relic's own light does.
    frames = 90
    for index in range(frames):
        engine._position = START + index / FRAME_RATE
        loud = int(engine._position) != int(engine._position - 1 / FRAME_RATE)
        recorder.capture(_picture(220 if loud else 30))
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    engine._position = START + frames / FRAME_RATE
    path = recorder.stop()
    assert path is not None
    try:
        brightness = _brightness_per_frame(path)
        assert brightness, "the recording has no frames"
        # The recording starts on a click, so its first frame is one of
        # the flashes.
        assert brightness[0] > 100, (
            f"the first frame is not a flash: {brightness[0]:.1f}"
        )
        # And the next two are a second apart.
        peaks = [
            index
            for index in range(1, len(brightness))
            if brightness[index] > brightness[index - 1]
            and brightness[index] >= brightness[index + 1]
            and brightness[index] > 100
        ]
        assert peaks, "no flashes in the recording"
        assert any(abs(peak - FRAME_RATE) <= 2 for peak in peaks), (
            f"the second flash is not a second later: {peaks}"
        )
        assert any(abs(peak - 2 * FRAME_RATE) <= 2 for peak in peaks), (
            f"the third flash is not two seconds later: {peaks}"
        )

        # And the sound starts on its click, not before it.
        first = _first_transient(path)
        assert 0.0 <= first < 0.2, f"the first click is at {first:.3f}s"
    finally:
        path.unlink(missing_ok=True)


@needs_ffmpeg
def test_the_sound_does_not_drift_away_from_the_picture(
    track, tmp_path
) -> None:
    """The clicks stay a second apart all the way through.

    A recording whose sound ran ahead of its picture - a fraction of a
    second for every second - would still line up at the beginning and
    be half a second out at the end.  The clicks are a second apart in
    the file, so they have to be a second apart in the recording, and
    they have to be on the seconds.
    """
    engine = FakeEngine(track)
    clock = FakeClock()
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4", clock=clock)
    recorder.start()
    frames = 180
    for index in range(frames):
        engine._position = START + index / FRAME_RATE
        recorder.capture(_picture(40))
        clock.advance(1 / FRAME_RATE)
        time.sleep(1 / FRAME_RATE)
    engine._position = START + frames / FRAME_RATE
    path = recorder.stop()
    assert path is not None
    try:
        # The track is six seconds long and the recording begins a
        # second into it, so there are five clicks in it.
        moments = _transients(path, 5)
        for number, moment in enumerate(moments):
            # The recording begins on a click, so the first one is at
            # the start and the rest are a second apart.
            expected = float(number)
            assert abs(moment - expected) <= 2 / FRAME_RATE, (
                f"the click at {moment:.3f} s should be at {expected:.3f} s"
            )
    finally:
        path.unlink(missing_ok=True)


@needs_ffmpeg
def test_the_real_window_records_what_it_paints(
    skull_window, qapp, tmp_path, track
) -> None:
    """The picture the window paints is the picture that is recorded.

    The window is the real one and the recorder is the real one; the
    only thing that is stood in for is the player, whose position has
    to be somewhere sensible for the sound to be taken from.
    """
    from oldskul.skull.recording import DemoRecorder

    window = skull_window
    options = window.relic_options()
    options.pitch = 0.0
    window.set_relic_awakened(1.0)
    window._relic._value = 1.0
    window._relic._target = 1.0
    # The window has to be showing for it to paint, and it paints
    # headlessly: the offscreen platform draws into a buffer.
    window.show()
    qapp.processEvents()

    engine = FakeEngine(track)
    recorder = DemoRecorder(engine, output=tmp_path / "demo.mp4")
    window._recorder = recorder
    recorder.start()
    try:
        for index in range(30):
            engine._position = START + index / FRAME_RATE
            window.update()
            qapp.processEvents()
            time.sleep(1 / FRAME_RATE)
        engine._position = START + 30 / FRAME_RATE
        path = recorder.stop()
    finally:
        if recorder.is_recording():
            recorder.cancel()

    assert path is not None
    try:
        assert path.is_file()
        streams = _streams(path)
        video = next(s for s in streams if s.get("codec_type") == "video")
        assert video["width"] == CANVAS_WIDTH
        assert video["height"] == CANVAS_HEIGHT
    finally:
        path.unlink(missing_ok=True)


@needs_ffmpeg
def test_the_recording_ends_when_the_music_stops(track) -> None:
    """A recording whose sound would not match ends where it can."""
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine)
    recorder.start()
    recorder.capture(_picture(40))
    engine._state = "stopped"
    reason = recorder.playback_broke()
    assert reason == "the music stopped"


@needs_ffmpeg
def test_the_recording_ends_when_the_music_is_seeked(track) -> None:
    """A seek would put the sound somewhere else entirely."""
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine)
    recorder.start()
    recorder.capture(_picture(40))
    engine._position = START + 30.0
    recorder.capture(_picture(40))
    reason = recorder.playback_broke()
    assert reason == "the music was seeked"


@needs_ffmpeg
def test_the_recording_ends_when_the_speed_changes(track) -> None:
    """A recording at another speed would not match either."""
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine)
    recorder.start()
    recorder.capture(_picture(40))
    engine._rate = 1.5
    assert recorder.playback_broke() == "the playback speed changed"


@needs_ffmpeg
def test_cancelling_throws_the_recording_away(track) -> None:
    """A cancelled recording leaves nothing behind."""
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine)
    recorder.start()
    recorder.capture(_picture(40))
    time.sleep(1.0)
    temporary = recorder._temporary
    assert temporary is not None and temporary.is_file()
    recorder.cancel()
    assert not recorder.is_recording()
    assert not temporary.exists(), "the temporary file was left behind"


@needs_ffmpeg
def test_a_failed_recording_leaves_nothing_behind(track, monkeypatch) -> None:
    """When the music file goes away, the recording says so."""
    engine = FakeEngine(track)
    recorder = DemoRecorder(engine)
    recorder.start()
    recorder.capture(_picture(40))
    track.unlink()
    with pytest.raises(RecordingError):
        recorder.stop()
    assert recorder._temporary is None



# ---- The framing -----------------------------------------------------------


def test_there_are_two_framings() -> None:
    """The cinematic one and the close-up."""
    from oldskul.skull.recording import FRAMINGS

    assert set(FRAMINGS) == {"cinematic", "close-up"}
    assert FRAMINGS["cinematic"][1:] == (1920, 1080)
    assert FRAMINGS["close-up"][1:] == (1080, 1080)


def test_the_cinematic_framing_shows_the_whole_picture() -> None:
    """It is the framing the demos have always had."""
    from oldskul.skull.recording import framing_by_name

    framing = framing_by_name("cinematic")
    assert framing.width == 1920
    assert framing.height == 1080
    assert framing.crop is None


def test_an_unknown_framing_falls_back_to_the_cinematic_one() -> None:
    """A setting that has been edited by hand must not break the app."""
    from oldskul.skull.recording import DEFAULT_FRAMING, framing_by_name

    framing = framing_by_name("something-else")
    assert framing.width == 1920
    assert framing.height == 1080
    assert DEFAULT_FRAMING == "cinematic"


def test_the_close_up_is_a_square_that_holds_the_whole_skull(qapp) -> None:
    """The crop holds the skull, and it is square.

    The pitch does not clip it either: the perspective is scaled back
    into the frame it started in, so the skull only gets smaller.
    """
    from oldskul.skull.assets import artwork_silhouette_region, load_base_image
    from oldskul.skull.recording import framing_by_name

    framing = framing_by_name("close-up")
    assert framing.width == 1080
    assert framing.height == 1080
    crop = framing.crop
    assert crop is not None
    x, y, width, height = crop

    image = load_base_image()
    bounds = artwork_silhouette_region().boundingRect()

    # The crop is square, in the picture's own proportions.
    assert width * image.width() == pytest.approx(
        height * image.height(), rel=0.01
    ), "the close-up would distort the skull"

    # And it holds the whole of the skull.
    assert x * image.width() <= bounds.x()
    assert y * image.height() <= bounds.y()
    assert (x + width) * image.width() >= bounds.x() + bounds.width()
    assert (y + height) * image.height() >= bounds.y() + bounds.height()


def test_the_close_up_does_not_zoom_the_skull_in() -> None:
    """It is the same picture, cropped.

    The canvas is square, so the skull fills it - but the picture is
    not resampled any further than the cinematic framing resamples it,
    and the bronze keeps its grain.
    """
    from oldskul.skull.assets import load_base_image
    from oldskul.skull.recording import framing_by_name

    image = load_base_image()
    cinematic = framing_by_name("cinematic")
    close_up = framing_by_name("close-up")
    crop = close_up.crop
    assert crop is not None

    # The cinematic framing scales the picture to fit its height.
    cinematic_scale = cinematic.height / image.height()
    # The close-up scales the square crop to fill its canvas.
    close_up_scale = close_up.width / (crop[2] * image.width())
    assert close_up_scale == pytest.approx(cinematic_scale, rel=0.02)


@needs_ffmpeg
def test_the_close_up_is_recorded_as_a_square(track, tmp_path) -> None:
    """The file is written at the framing's own size."""
    from oldskul.skull.recording import framing_by_name

    engine = FakeEngine(track)
    recorder = DemoRecorder(
        engine,
        output=tmp_path / "demo.mp4",
        framing=framing_by_name("close-up"),
    )
    recorder.start()
    clock = FakeClock()
    try:
        for index in range(30):
            engine._position = START + index / FRAME_RATE
            recorder.capture(_picture(40))
            clock.advance(1 / FRAME_RATE)
            time.sleep(1 / FRAME_RATE)
        engine._position = START + 30 / FRAME_RATE
    finally:
        path = recorder.stop()

    assert path is not None
    streams = _streams(path)
    video = next(s for s in streams if s.get("codec_type") == "video")
    assert video.get("width") == 1080
    assert video.get("height") == 1080


def test_the_framing_is_remembered(tmp_path) -> None:
    """The choice survives being written out and read back."""
    from oldskul.settings.manager import Settings, SettingsManager

    path = tmp_path / "config.json"
    manager = SettingsManager(path)
    settings = Settings()
    settings.framing = "close-up"
    manager.save(settings)

    assert SettingsManager(path).load().framing == "close-up"


def test_an_old_settings_file_still_loads(tmp_path) -> None:
    """A file written before the framing existed is fine."""
    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    path.write_text(
        '{"schema_version": 5, "volume": 70, "theme": "classic"}',
        encoding="utf-8",
    )
    settings = SettingsManager(path).load()
    assert settings.framing == "cinematic"
    assert settings.volume == 70


# ---- The user interface ---------------------------------------------------


def test_the_recording_is_in_the_context_menu(skull_window) -> None:
    """The skull's menu offers the recording."""
    from PySide6.QtWidgets import QMenu

    window = skull_window
    menu = QMenu(window)
    window._fill_context_menu(menu)
    labels = [action.text() for action in menu.actions()]
    assert "Record Demo" in labels
    record_menu = next(
        action.menu() for action in menu.actions() if action.text() == "Record Demo"
    )
    assert [action.text() for action in record_menu.actions()] == [
        "Start Recording", "Framing"
    ]


def test_the_recording_is_offered_while_one_is_running(skull_window) -> None:
    """While it is recording, the menu offers to stop it."""
    from PySide6.QtWidgets import QMenu

    window = skull_window
    recorder = window._recorder
    recorder._recording = True
    try:
        menu = QMenu(window)
        window._fill_context_menu(menu)
        record_menu = next(
            action.menu()
            for action in menu.actions()
            if action.text() == "Record Demo"
        )
        assert [action.text() for action in record_menu.actions()] == [
            "Stop & Save", "Framing"
        ]
    finally:
        recorder._recording = False



def test_the_framing_is_offered_in_the_menu(skull_window) -> None:
    """The two framings are there to be chosen."""
    from PySide6.QtWidgets import QMenu

    window = skull_window
    menu = QMenu(window)
    window._fill_context_menu(menu)
    record_menu = next(
        action.menu() for action in menu.actions() if action.text() == "Record Demo"
    )
    framing_menu = next(
        action.menu()
        for action in record_menu.actions()
        if action.text() == "Framing"
    )
    labels = [action.text() for action in framing_menu.actions()]
    assert labels == ["Cinematic", "Close-up"]
    # And the one that is in use is the one that is ticked.
    ticked = [
        action.text()
        for action in framing_menu.actions()
        if action.isChecked()
    ]
    assert ticked == ["Cinematic"]


def test_the_framing_can_be_chosen(skull_window) -> None:
    """Choosing a framing tells the recorder about it."""
    window = skull_window
    window.set_framing("close-up")
    assert window.framing() == "close-up"
    assert window._recorder.framing().width == 1080
    assert window._recorder.framing().height == 1080

    window.set_framing("cinematic")
    assert window.framing() == "cinematic"
    assert window._recorder.framing().width == 1920


def test_the_window_keeps_painting_while_a_recording_runs(skull_window) -> None:
    """The dormant relic has to be recorded, so the window must paint.

    The relic's timer stops when the relic has settled - which is
    what a dormant relic does - and a recording that began then would
    have no pictures at all.
    """
    window = skull_window
    recorder = window._recorder
    recorder._recording = True
    try:
        window._relic_timer.start()
        window._on_relic_tick()
        assert window._relic_timer.isActive(), (
            "the window stopped painting during a recording"
        )
    finally:
        recorder._recording = False
        window._relic_timer.stop()


def test_starting_a_recording_starts_the_painting(skull_window, monkeypatch) -> None:
    """A recording that begins while the relic is dormant needs pictures.

    Nothing is moving then, so the relic's timer has stopped - and it
    has to start again, or there is nothing to record.
    """
    window = skull_window
    window._set_relic_awake(False)
    window._relic.update(10.0)
    window._relic_timer.stop()
    assert not window._relic_timer.isActive()

    monkeypatch.setattr(window._recorder, "start", lambda: None)
    window.start_recording()
    try:
        assert window._relic_timer.isActive(), (
            "the window did not start painting for the recording"
        )
    finally:
        window._relic_timer.stop()
        window._hide_indicator()


def test_the_indicator_is_a_window_of_its_own(skull_window) -> None:
    """The indicator is not painted on the skull, so it cannot end up
    in the recording."""
    from PySide6.QtCore import Qt

    window = skull_window
    window._show_indicator()
    indicator = window._indicator
    assert indicator is not None
    assert indicator.isWindow()
    assert indicator.testAttribute(Qt.WA_TranslucentBackground)
    window._hide_indicator()
    assert not indicator.isVisible()


def test_a_recording_is_saved_where_the_videos_are(tmp_path) -> None:
    """The recording goes to the user's Videos folder, without
    overwriting anything that is already there."""
    folder = tmp_path / "Videos"
    folder.mkdir()
    first = default_output_path(folder)
    assert first.parent == folder
    first.write_bytes(b"x")
    second = default_output_path(folder)
    assert second != first
    assert second.exists() is False
