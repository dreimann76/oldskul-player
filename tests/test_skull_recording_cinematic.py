"""The recorder, and the awakening cinematic.

A recording made across an awakening has to have the same sound in it
as the awakening did: the music faded out and stopped, the horn
sounded, and the music came back faded in.  These tests make such a
recording - with a synthetic track and a synthetic soundtrack - and
look at the sound that came out of it.

**The sound is decoded and measured.**  The size of the file and what
FFmpeg says about its streams are not enough: a recording can have a
sound track and still have the wrong sound in it.
"""

from __future__ import annotations

import math
import struct
import subprocess
import wave
from pathlib import Path

import pytest

from oldskul.audio.player import Track
from oldskul.skull.recording import (
    FRAME_RATE,
    DemoRecorder,
    MusicSpan,
    find_ffmpeg,
)

#: The rate the audio is decoded at.  Low enough to be quick, high
#: enough for the tones to be told apart.
RATE = 8000

#: The frequency of the music.
MUSIC = 220.0

#: The frequency of the soundtrack.  It is far from the music's, so
#: that the two can be told apart in the same recording.
HORN = 1000.0

#: The position in the track the recordings start from.
START = 1.0


def _ffmpeg() -> str | None:
    """The FFmpeg these tests will use, if there is one."""
    return str(find_ffmpeg()) if find_ffmpeg() else None


needs_ffmpeg = pytest.mark.skipif(
    find_ffmpeg() is None, reason="FFmpeg is needed to record"
)


# ---- The pieces -----------------------------------------------------------


def _tone(path: Path, seconds: float, frequency: float, amplitude=0.3) -> Path:
    """A steady tone, written as a WAV file."""
    frames = bytearray()
    for index in range(int(RATE * seconds)):
        value = amplitude * math.sin(2 * math.pi * frequency * index / RATE)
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


# ---- Measuring the sound --------------------------------------------------


def _samples(path: Path) -> list[int]:
    """The audio of a recording, decoded."""
    result = subprocess.run(
        [
            _ffmpeg(), "-v", "error", "-i", str(path),
            "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-",
        ],
        capture_output=True,
        timeout=120,
    )
    raw = result.stdout
    return list(struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2]))


def _energy(samples, start: float, end: float, frequency: float) -> float:
    """How much of a frequency is in a stretch of the audio.

    This is a correlation with the tone, which is what a filter at
    that frequency would give: a tone in the stretch makes it large,
    and silence or a different tone makes it small.
    """
    first = max(0, int(start * RATE))
    last = min(len(samples), int(end * RATE))
    if last <= first:
        return 0.0
    real = 0.0
    imaginary = 0.0
    for index in range(first, last):
        angle = 2 * math.pi * frequency * index / RATE
        real += samples[index] * math.cos(angle)
        imaginary += samples[index] * math.sin(angle)
    return math.hypot(real, imaginary) / (last - first)


def _level(samples, start: float, end: float) -> float:
    """How loud a stretch of the audio is."""
    first = max(0, int(start * RATE))
    last = min(len(samples), int(end * RATE))
    if last <= first:
        return 0.0
    total = sum(abs(sample) for sample in samples[first:last])
    return total / (last - first) / 32768.0


def _onset(samples, frequency: float, threshold: float = 300.0):
    """When a tone first appears in the audio.

    The audio is looked at a frame at a time, so the answer is to
    within a frame.
    """
    step = int(RATE / FRAME_RATE)
    for start in range(0, max(1, len(samples) - step), step):
        window = samples[start:start + step]
        if not window:
            break
        real = 0.0
        imaginary = 0.0
        for index, sample in enumerate(window):
            angle = 2 * math.pi * frequency * (start + index) / RATE
            real += sample * math.cos(angle)
            imaginary += sample * math.sin(angle)
        if math.hypot(real, imaginary) / len(window) > threshold:
            return start / RATE
    return None


# ---- The scenario ---------------------------------------------------------


class Awakening:
    """A recording made across an awakening.

    The music plays, a cinematic fades it out and stops it, the horn
    sounds, and the music comes back.  The recorder is told about
    each of those, exactly as the window tells it.
    """

    def __init__(self, tmp_path: Path, monkeypatch) -> None:
        self.track = _tone(tmp_path / "music.wav", 30.0, MUSIC)
        self.horn = _tone(tmp_path / "horn.wav", 2.0, HORN, amplitude=0.4)
        self.engine = FakeEngine(self.track)
        self.clock = FakeClock()
        self.recorder = DemoRecorder(
            self.engine, output=tmp_path / "demo.mp4", clock=self.clock
        )
        # The soundtrack is put in as an ordinary sound, so that the
        # recorder can be given the file that was played.
        from oldskul.skull import rune_sounds

        monkeypatch.setattr(
            rune_sounds,
            "sample_file",
            lambda name, directory=None: (
                self.horn if "awakening" in name else None
            ),
        )
        self._horn_at = 0.0
        self._position = START

    # ---- The playing ------------------------------------------------------

    def play(self, frames: int) -> None:
        """The music plays for so many frames."""
        for _ in range(frames):
            self._position += 1 / FRAME_RATE
            self.engine._position = self._position
            self.recorder.capture(_picture(40))
            self.clock.advance(1 / FRAME_RATE)

    def wait(self, frames: int) -> None:
        """The music is away for so many frames."""
        for _ in range(frames):
            self.recorder.capture(_picture(40))
            self.clock.advance(1 / FRAME_RATE)

    # ---- The cinematic ----------------------------------------------------

    def fade_out(self, fade: float = 0.4) -> None:
        """The cinematic begins fading the music out."""
        self.recorder.note_music_fading_out(fade)

    def pause(self) -> None:
        """The cinematic has faded the music out and stopped it."""
        self.recorder.note_music_paused()

    def horn_sounds(self, seconds: float = 1.5) -> None:
        """The soundtrack begins to sound."""
        self._horn_at = self.recorder.video_time()
        self.recorder.add_event("coldskul_awakening", 1.0, seconds)

    def horn_cut(self) -> None:
        """The soundtrack is cut short."""
        self.recorder.cut_event(
            "coldskul_awakening", self.recorder.video_time()
        )

    def resume(self, fade: float = 0.4) -> None:
        """The cinematic puts the music back."""
        self.recorder.note_music_resumed(self._position, fade)

    # ---- Finishing --------------------------------------------------------

    def stop(self) -> Path:
        """Finish the recording and return the file it made."""
        path = self.recorder.stop()
        assert path is not None
        return path

    @property
    def horn_at(self) -> float:
        """When the horn sounded, in the recording's own time."""
        return self._horn_at


# ---- The tests ------------------------------------------------------------


@needs_ffmpeg
def test_the_music_stops_and_comes_back(tmp_path, monkeypatch) -> None:
    """A recording across an awakening has the music in two pieces.

    The music is there before the awakening and after it, and it is
    not there during it: the cinematic stopped it, and a recording
    that carried on playing it would not be what was heard.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)                      # one second of music
    scene.fade_out()
    scene.pause()
    scene.wait(60)                      # two seconds of awakening
    scene.resume()
    scene.play(30)                      # one second of music again
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 0.1, 0.5, MUSIC) > 1000, "the music is not there"
    assert _energy(samples, 1.5, 2.5, MUSIC) < 100, (
        "the music went on playing through the awakening"
    )
    assert _energy(samples, 3.5, 3.9, MUSIC) > 1000, (
        "the music did not come back"
    )


@needs_ffmpeg
def test_the_music_fades_out_and_fades_in(tmp_path, monkeypatch) -> None:
    """The music is quieter at the ends of its two pieces.

    The fade is in the recording, not only in the live playback: the
    fade-out is at the end of the first piece of music and the
    fade-in is at the start of the second.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out(0.4)
    scene.pause()
    scene.wait(60)
    scene.resume(0.4)
    scene.play(30)
    path = scene.stop()

    samples = _samples(path)
    full = _energy(samples, 0.1, 0.4, MUSIC)
    faded = _energy(samples, 0.85, 0.99, MUSIC)
    assert faded < full * 0.6, "the music did not fade out"

    full = _energy(samples, 3.6, 3.9, MUSIC)
    faded = _energy(samples, 3.02, 3.2, MUSIC)
    assert faded < full * 0.6, "the music did not fade in"


@needs_ffmpeg
def test_the_soundtrack_is_in_the_recording(tmp_path, monkeypatch) -> None:
    """The horn is in the recording, and it is in the right place."""
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.pause()
    scene.wait(15)
    scene.horn_sounds(1.0)
    scene.wait(60)
    scene.resume()
    scene.play(30)
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 1.6, 2.4, HORN) > 1000, "the horn is not there"
    # The horn is where the cinematic said it was, to within a frame.
    assert _energy(samples, 1.0, 1.4, HORN) < 200, "the horn is too early"
    assert _energy(samples, 2.6, 3.0, HORN) < 200, "the horn is too late"


@needs_ffmpeg
def test_there_is_no_music_under_the_soundtrack(tmp_path, monkeypatch) -> None:
    """The horn is not played over the top of the music.

    The music is in two pieces and the horn is in the gap between
    them: a recording with the music running under the horn would
    have both tones in the same moment.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.pause()
    scene.wait(15)
    scene.horn_sounds(1.0)
    scene.wait(60)
    scene.resume()
    scene.play(30)
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 1.6, 2.4, HORN) > 1000
    assert _energy(samples, 1.6, 2.4, MUSIC) < 200, (
        "the music is under the horn"
    )


@needs_ffmpeg
def test_a_cut_short_soundtrack_is_only_in_the_recording_for_its_time(
    tmp_path, monkeypatch
) -> None:
    """A horn that was cut short is not in the recording whole.

    The cinematic was cancelled with the horn sounding, and the horn
    stopped where it was stopped.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.pause()
    scene.wait(15)
    scene.horn_sounds(1.5)
    scene.wait(30)
    scene.horn_cut()
    scene.wait(60)
    scene.resume()
    scene.play(30)
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 1.6, 2.2, HORN) > 1000, "the horn is not there"
    assert _energy(samples, 2.6, 3.4, HORN) < 200, (
        "the horn went on playing after it was cut short"
    )


@needs_ffmpeg
def test_a_recording_that_stops_in_the_middle_of_the_horn_cuts_it(
    tmp_path, monkeypatch
) -> None:
    """A recording that ends with the horn sounding ends with the horn.

    The horn is only in the recording for as long as it was heard.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.pause()
    scene.wait(15)
    scene.horn_sounds(1.5)
    scene.wait(30)
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 1.6, 2.4, HORN) > 1000, "the horn is not there"
    # Nothing is there after the recording ends.
    assert _level(samples, 2.6, 3.0) < 0.01, "the horn went on past the end"


@needs_ffmpeg
def test_a_recording_started_during_the_awakening_has_the_music_in_it(
    tmp_path, monkeypatch
) -> None:
    """A recording begun in the middle of an awakening still works.

    The music was away when the recording began, and it comes back
    while the recording is running: the music joins the recording
    where it came back, and the frames before it are the silence
    that came first.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    # The music is away: the cinematic has stopped it, and the player
    # has not started it again.
    scene.engine._state = "paused"
    scene.wait(30)                      # the recording begins with no music
    assert scene.recorder.has_music() is False
    scene.resume()
    scene.play(60)
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 0.1, 0.5, MUSIC) < 200, (
        "there is music before it came back"
    )
    assert _energy(samples, 1.5, 1.9, MUSIC) > 1000, (
        "the music did not join the recording"
    )


@needs_ffmpeg
def test_the_music_comes_back_when_the_player_starts_it(tmp_path, monkeypatch) -> None:
    """The music that comes back by itself is in the recording.

    A cinematic that was cancelled leaves the music where the player
    left it, and the player may start it again: the recording has to
    follow, or it would have silence where the music was.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.pause()
    scene.wait(30)
    # The player presses play: the music comes back, with no fade.
    scene.engine._state = "playing"
    scene.resume(0.0)
    scene.play(30)
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 2.5, 2.9, MUSIC) > 1000, (
        "the music that came back is not in the recording"
    )


@needs_ffmpeg
def test_the_soundtrack_is_where_the_cinematic_said_it_would_be(
    tmp_path, monkeypatch
) -> None:
    """The horn is in the recording at the moment the cinematic gave.

    The offset is measured against the sound itself, and it is no
    more than a frame or two: the sound and the picture have to be on
    one timeline, and the sound is the thing that says where the
    timeline is.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.pause()
    scene.wait(15)
    scene.horn_sounds(1.0)
    scene.wait(60)
    scene.resume()
    scene.play(30)
    path = scene.stop()

    samples = _samples(path)
    onset = _onset(samples, HORN)
    assert onset is not None, "the horn is not in the recording"
    assert abs(onset - scene.horn_at) <= 2 / FRAME_RATE, (
        f"the horn is {onset - scene.horn_at:+.3f} s from where it belongs"
    )


@needs_ffmpeg
def test_a_cancelled_awakening_leaves_the_music_stopped(
    tmp_path, monkeypatch
) -> None:
    """A cancelled awakening does not bring the music back.

    The music is where the player left it, and the recording says so:
    there is no music in the second half of it, and no claim that
    there is.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.pause()
    scene.wait(60)
    # The cinematic is cancelled: the music stays where it is.
    scene.wait(30)
    path = scene.stop()

    samples = _samples(path)
    assert _energy(samples, 1.5, 2.5, MUSIC) < 100, (
        "the music went on playing after the awakening was cancelled"
    )
    assert _energy(samples, 3.5, 3.9, MUSIC) < 100, (
        "the music came back after the awakening was cancelled"
    )


@needs_ffmpeg
def test_a_recording_that_stops_during_the_fade_out_fades_the_music(
    tmp_path, monkeypatch
) -> None:
    """The music is fading down when the recording stops.

    The fade is announced when it begins, so the recording has it
    even though the music never stopped.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out(0.4)
    scene.play(6)                       # the recording stops mid-fade
    path = scene.stop()

    samples = _samples(path)
    loud = _energy(samples, 0.1, 0.4, MUSIC)
    faded = _energy(samples, 1.0, 1.19, MUSIC)
    assert loud > 1000, "the music is not there"
    assert faded < loud * 0.6, "the music did not fade out"


def test_a_recording_says_what_it_cannot_show(tmp_path, monkeypatch) -> None:
    """A fade that is abandoned is noted, and the note is kept.

    The recording cannot show the dip - it would have to be a dip
    that does not reach silence - so it says that the dip is not in
    it, rather than passing for a recording that is exactly what was
    heard.
    """
    scene = Awakening(tmp_path, monkeypatch)
    scene.recorder.start()
    scene.play(30)
    scene.fade_out()
    scene.recorder.note_music_fade_abandoned()

    notes = scene.recorder.notes()
    assert notes, "the abandoned fade was not noted"
    assert "fading" in notes[0], notes
    scene.recorder.cancel()


# ---- The graph itself -----------------------------------------------------

def test_the_graph_has_a_branch_for_each_piece_of_music() -> None:
    """Each piece of music is an input and a branch of its own.

    The two pieces are delayed to where they belong and faded at
    their ends, so that the music in the recording is where it was
    heard.
    """
    from oldskul.skull.recording import DemoRecorder as Recorder

    recorder = Recorder.__new__(Recorder)
    spans = [
        MusicSpan(
            source=Path("music.wav"),
            source_start=10.0,
            start=0.0,
            end=5.0,
            fade_out=0.4,
        ),
        MusicSpan(
            source=Path("music.wav"),
            source_start=15.0,
            start=8.0,
            end=12.0,
            fade_in=0.4,
        ),
    ]
    command = recorder._mix_command(
        Path("ffmpeg"), Path("picture.mp4"), Path("out.mp4"), spans, [], 12.0
    )
    graph = command[command.index("-filter_complex") + 1]
    assert graph.count("adelay=") == 2, "there is not a branch for each piece"
    assert "afade=t=out:st=4.600:d=0.400" in graph, "the fade out is missing"
    assert "afade=t=in:st=0:d=0.400" in graph, "the fade in is missing"
    assert "-ss" in command and "10.000" in command, "the source is wrong"
    assert "15.000" in command, "the second piece is from the wrong place"
