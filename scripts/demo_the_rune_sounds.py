"""Make the demonstration recording of the new rune sounds.

    python scripts/demo_the_rune_sounds.py [--music PATH]

The recording is made through the real window: the runes are pressed
with real mouse events, the demonstration is started by holding a
rune, and the recorder hears about every sound the way it hears about
every other sound.

What is in it:

1. **Some rune input** - three runes touched in turn, which sounds the
   short bronze bell, one note for each.
2. **A clue sequence** - ColdSkul is started and shows its pattern,
   which sounds the shofar at the same notes.

A recording needs music to record - that is what a recording is - so
the music is either a track of the listener's choosing (``--music``)
or, when none is given, a very quiet drone that the sounds can be
heard over.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse: the events are made inside the window and nothing leaves the
machine.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# These scripts click the runes for their own reasons, and the clicks
# are not a player exploring the relic: the ColdSkul hint is switched
# off so that it does not appear in what they show.
os.environ.setdefault("OLDSKUL_HINT", "0")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.rune_regions import by_id  # noqa: E402
from oldskul.skull.rune_sounds import JAW_NOTES as NOTES  # noqa: E402
from oldskul.skull.rune_sounds import note_for  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

BUILD = ROOT / "build" / "rune-sounds"
FFMPEG = Path("C:/Program Files/Shotcut/ffmpeg.exe")

#: The rate the audio is decoded at for measuring.
RATE = 8000

#: The runes that are touched, and when.
INPUT = (
    (1.0, "jaw2"),
    (1.7, "jaw4"),
    (2.4, "jaw6"),
)

#: When the ritual is started, and how long it is given to show its
#: pattern.
START_PUZZLE = 3.6
PUZZLE_SECONDS = 7.0


def say(*parts) -> None:
    print(*parts, flush=True)


# ---- The music --------------------------------------------------------------


def make_drone(path: Path, seconds: int = 40) -> None:
    """A very quiet drone to record against.

    A recording is of the music, so there has to be some.  This is
    quiet enough to sit under the sounds without being in the way of
    them, and it has no click on it, so nothing in the recording can
    be mistaken for a sound.
    """
    rate = 8000
    frames = bytearray()
    for index in range(rate * seconds):
        t = index / rate
        value = 0.03 * math.sin(2 * math.pi * 220.0 * t)
        frames += struct.pack("<h", int(max(-1.0, min(1.0, value)) * 32767))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))


# ---- The window -------------------------------------------------------------


def rune_point(window, rune_id: str) -> QPoint:
    """Where a rune is, in the window."""
    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x, y = rune.centre
    return QPoint(int(x * scale), int(y * scale))


def tap(window, rune_id: str) -> None:
    """Touch a rune and let go of it."""
    point = rune_point(window, rune_id)
    press = QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    window.mousePressEvent(press)
    release = QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    )
    window.mouseReleaseEvent(release)


def hold(window, rune_id: str, seconds: float) -> None:
    """Hold a rune long enough to start something."""
    point = rune_point(window, rune_id)
    press = QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    window.mousePressEvent(press)
    window._advance_puzzle(seconds)


def tick(window, seconds: float, advance: bool = True) -> None:
    """Let the relic run for a while.

    The ritual's clock is turned here, on the wall's clock, rather
    than by the window's own timer - so that the demonstration
    happens at a known moment and not twice as fast.
    """
    app = QApplication.instance()
    wall = time.monotonic()
    last = wall
    while time.monotonic() - wall < seconds:
        app.processEvents()
        now = time.monotonic()
        if advance:
            window._advance_puzzle(now - last)
        last = now
        window._on_relic_tick()
        time.sleep(1 / 120)


def make_window(app):
    """A skull window whose dialogs are recorded rather than shown."""
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist())
    window.show()
    app.processEvents()
    window.problems = []
    window.offered = []
    window._report_recording_problem = (
        lambda message: window.problems.append(message)
    )
    window._offer_the_recording = (
        lambda path, silent=False, music=True, dropped=0: window.offered.append(
            (path, silent, music, dropped)
        )
    )
    window._confirm_silent_recording = lambda: True
    return engine, window


# ---- Measuring --------------------------------------------------------------


def decode(path: Path, band: str = "") -> list[int]:
    """The audio of a file, as samples."""
    command = [str(FFMPEG), "-v", "error", "-i", str(path)]
    if band:
        command += ["-af", band]
    command += ["-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120
    )
    raw = result.stdout
    return list(struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2]))


#: The band the rune sounds are in.  The music's tone is above it.
SOUND_BAND = "highpass=f=150,lowpass=f=700"


def onsets(samples: list[int], threshold: int = 1500) -> list[float]:
    """When the sounds begin, in seconds.

    A sound is found by the rise at its attack, because a bell rings
    on for half a second and two notes half a second apart never have
    a quiet between them.
    """
    step = max(1, RATE // 200)
    total = len(samples) // step
    levels = []
    for index in range(total):
        chunk = samples[index * step:(index + 1) * step]
        levels.append(math.sqrt(sum(s * s for s in chunk) / len(chunk)))
    look = 6
    found: list[float] = []
    for index in range(1, total):
        if levels[index] <= threshold:
            continue
        before = max(levels[max(0, index - look):index])
        if levels[index] > before * 3.0:
            found.append(index * step / RATE)
    return found


def peak(samples: list[int]) -> int:
    return max((abs(s) for s in samples), default=0)


def goertzel(samples: list[int], rate: int, frequency: float) -> float:
    """How much of a sound is at one frequency."""
    total = len(samples)
    if total < 64:
        return 0.0
    k = int(0.5 + total * frequency / rate)
    omega = 2.0 * math.pi * k / total
    coefficient = 2.0 * math.cos(omega)
    s1 = s2 = 0.0
    for value in samples:
        s0 = value + coefficient * s1 - s2
        s2 = s1
        s1 = s0
    real = s1 - s2 * math.cos(omega)
    imaginary = s2 * math.sin(omega)
    return math.sqrt(real * real + imaginary * imaginary) / total


def note_energy(samples: list[int], start: float, seconds: float,
                frequency: float) -> float:
    """How much of a stretch of the audio is at a pitch."""
    a = int(start * RATE)
    b = min(len(samples), a + int(seconds * RATE))
    if b <= a:
        return 0.0
    return goertzel(samples[a:b], RATE, frequency)


def rise_time(samples: list[int], start: float, seconds: float,
              frequency: float) -> float:
    """How long the sound takes to reach its level, in seconds.

    This is what tells the two instruments apart in the recording:
    the bell is struck and is there at once, and the shofar has to be
    blown up to its note.
    """
    a = int(start * RATE)
    b = min(len(samples), a + int(seconds * RATE))
    chunk = samples[a:b]
    step = RATE // 100
    levels = []
    for index in range(0, len(chunk) - step, step):
        levels.append(goertzel(chunk[index:index + step], RATE, frequency))
    if not levels:
        return 0.0
    peak = max(levels)
    if peak <= 0:
        return 0.0
    high = None
    for index, level in enumerate(levels):
        if level >= peak * 0.9:
            high = index
            break
    if high is None:
        return 0.0
    low = 0
    for index in range(high, -1, -1):
        if levels[index] <= peak * 0.1:
            low = index
            break
    return (high - low) / 100.0


def streams(path: Path) -> dict:
    """The streams of a file, by kind."""
    result = subprocess.run(
        [
            str(FFMPEG).replace("ffmpeg.exe", "ffprobe.exe"), "-v", "error",
            "-show_entries", "stream=codec_type,duration", "-of", "json",
            str(path),
        ],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    try:
        data = json.loads(result.stdout.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return {}
    return {entry.get("codec_type"): entry for entry in data.get("streams", [])}


# ---- The recording ----------------------------------------------------------


def record(app, music: Path, output: Path):
    """Make one recording, and say what was played and when."""
    engine, window = make_window(app)
    engine.load(str(music))
    app.processEvents()
    engine.play()
    app.processEvents()

    # The window's own ritual clock is stopped, so that the
    # demonstration happens at the moment this script says it does.
    window._tick.stop()

    # The window is warmed up before the recording starts.  The first
    # drawing of the relic is slow - it builds its caches - and that
    # must not happen inside the recording, or the first rune is
    # touched a second late.
    tick(window, 1.0, advance=False)

    recorder = window._recorder
    recorder._output = output
    window.start_recording()
    if not recorder.is_recording():
        raise SystemExit("the recording did not start")
    start = time.monotonic()

    played: list[tuple] = []

    # Every sound the controller asks for is watched, so that the
    # demonstration's own notes are known and can be looked for in
    # the recording afterwards.
    controller = window.puzzle_controller()
    original = controller._on_tone

    def spy(tone: str, purpose: str) -> None:
        played.append((f"{purpose} {tone}", time.monotonic() - start))
        original(tone, purpose)

    controller._on_tone = spy

    def at(seconds: float) -> None:
        """Wait until the wall's clock reaches a moment."""
        while time.monotonic() - start < seconds:
            if not recorder.is_recording():
                return
            tick(window, 0.02)

    for when, rune_id in INPUT:
        at(when)
        if not recorder.is_recording():
            break
        tap(window, rune_id)
        played.append((f"note {rune_id}", time.monotonic() - start))

    at(START_PUZZLE)
    if recorder.is_recording():
        hold(window, "jaw1", 1.2)
        tick(window, PUZZLE_SECONDS)

    tick(window, 1.0)
    window.stop_recording()
    frames = recorder.frames()
    repeated = recorder.repeated_frames()
    window.close()
    return output, played, frames, repeated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--music",
        type=Path,
        default=None,
        help="a track to record against; a quiet drone is used if none "
             "is given",
    )
    parser.add_argument(
        "--name",
        default="demo-rune-sounds.mp4",
        help="the name of the recording",
    )
    arguments = parser.parse_args()

    BUILD.mkdir(parents=True, exist_ok=True)
    drone = BUILD / "quiet-drone.wav"
    make_drone(drone)
    music = arguments.music if arguments.music else drone
    if not music.is_file():
        say(f"there is no music at {music}")
        return 1

    app = QApplication.instance() or QApplication([])

    say(f"=== {arguments.name}")
    say(f"  the music: {music}")
    out, played, frames, repeated = record(app, music, BUILD / arguments.name)
    if not out.is_file():
        say(f"  the file was not made: {out}")
        return 1
    found = streams(out)
    say(f"  {out}")
    say(f"  the picture is {found.get('video', {}).get('duration', 0)}s, "
        f"the sound is {found.get('audio', {}).get('duration', 0)}s")
    say(f"  frames: {frames}, of which the encoder could not keep up "
        f"with: {repeated}")

    audio = decode(out)
    for label, when in played:
        rune_id = label.split()[-1]
        position = note_for(rune_id)
        wanted = NOTES[position - 1][2] if position else 0.0
        there = note_energy(audio, when, 0.25, wanted) if wanted else 0.0
        elsewhere = note_energy(audio, when + 1.5, 0.25, wanted) if wanted else 0.0
        ratio = there / elsewhere if elsewhere > 0 else 0.0
        say(f"    {label:14s} at {when:5.2f}s  ({wanted:6.1f} Hz is "
            f"{ratio:7.1f} times stronger there than 1.5s later)")
    say(f"  the highest sample in the file: {peak(audio)}")
    say("")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
