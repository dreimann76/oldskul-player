"""Make the demonstration recording of the ritual cues.

    python scripts/demo_the_ritual_cues.py [--music PATH] [--name NAME]

The recording is made through the real window: the ritual is started
by holding a rune, the pattern is given back with real mouse events,
and the recorder hears about every sound the way it hears about every
other sound.

What is in it:

1. **The beginning of a ritual** - ColdSkul is started by holding a
   rune, which sounds its initiation chime over the sweep across the
   jaw.
2. **The end of a stage** - the pattern is given back, which sounds
   the stage chime.
3. **The clue that follows** - the next stage demonstrates its pattern,
   and the first of its shofar notes comes after the chime is over.

That third thing is the one worth hearing: the chime has to be
finished before the first note of the next pattern, or the player
cannot hear the pattern they are being asked to remember.  The
recording is measured afterwards to show that it is.

The cold chimes are at 1572 Hz and the shofar notes are far below it,
so the chime can be looked for in the recording by its own pitch.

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

from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.puzzle_controller import State  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

BUILD = ROOT / "build" / "ritual-cues"
FFMPEG = Path("C:/Program Files/Shotcut/ffmpeg.exe")

#: The rate the audio is decoded at for measuring.
RATE = 8000

#: The pitch of the cold chime, in hertz.  Both of the cold cues are
#: the same strike, so both are at this pitch - and it is far above
#: any of the shofar's notes, so it can be looked for on its own.
CHIME_HZ = 1572.5

#: The notes of ColdSkul's first pattern, and the pitches they are
#: demonstrated at.
COLD_PATTERN = (("jaw2", 261.63), ("jaw4", 659.26), ("jaw6", 440.00))


def say(*parts) -> None:
    print(*parts, flush=True)


# ---- The music --------------------------------------------------------------


def make_drone(path: Path, seconds: int = 40) -> None:
    """A very quiet drone to record against.

    A recording is of the music, so there has to be some.  This is
    quiet enough to sit under the sounds without being in the way of
    them, and it has no click on it, so nothing in the recording can
    be mistaken for a sound.  It is at 220 Hz, which is not the pitch
    of the chime.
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


def hold(window, rune_id: str, seconds: float) -> None:
    """Hold a rune long enough to start something."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    from oldskul.skull.rune_regions import by_id

    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x, y = rune.centre
    point = QPoint(int(x * scale), int(y * scale))
    press = QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    window.mousePressEvent(press)
    window._advance_puzzle(seconds)


def tap(window, rune_id: str) -> None:
    """Touch a rune and let go of it."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    from oldskul.skull.rune_regions import by_id

    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x, y = rune.centre
    point = QPoint(int(x * scale), int(y * scale))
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


# ---- Measuring --------------------------------------------------------------


def decode(path: Path) -> list[int]:
    """The audio of a file, as samples."""
    command = [str(FFMPEG), "-v", "error", "-i", str(path),
               "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120
    )
    raw = result.stdout
    return list(struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2]))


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


def level_at(samples: list[int], start: float, seconds: float,
             frequency: float) -> float:
    """How much of the audio at a moment is at a pitch."""
    a = int(start * RATE)
    b = min(len(samples), a + int(seconds * RATE))
    if b <= a:
        return 0.0
    return goertzel(samples[a:b], RATE, frequency)


def chime_tail(samples: list[int], start: float, frequency: float,
               window: float = 0.05) -> float:
    """When the chime in the recording stops.

    The level at the chime's own pitch is measured a window at a time
    from the moment the chime was asked for, and the last window that
    is still a tenth of the chime's own level is where it ends.
    """
    loudest = 0.0
    for index in range(40):
        moment = start + index * window
        loudest = max(loudest, level_at(samples, moment, window, frequency))
    if loudest <= 0:
        return start
    last = start
    for index in range(80):
        moment = start + index * window
        if moment + window > len(samples) / RATE:
            break
        if level_at(samples, moment, window, frequency) >= loudest * 0.1:
            last = moment + window
    return last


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
    # must not happen inside the recording.
    tick(window, 1.0, advance=False)

    recorder = window._recorder
    recorder._output = output
    window.start_recording()
    if not recorder.is_recording():
        raise SystemExit("the recording did not start")
    start = time.monotonic()

    played: list[tuple] = []
    controller = window.puzzle_controller()
    original = controller._on_tone

    def spy(tone: str, purpose: str) -> None:
        played.append((purpose, tone, time.monotonic() - start))
        original(tone, purpose)

    controller._on_tone = spy

    def at(seconds: float) -> None:
        """Wait until the wall's clock reaches a moment."""
        while time.monotonic() - start < seconds:
            if not recorder.is_recording():
                return
            tick(window, 0.02)

    def wait(seconds: float) -> None:
        """Wait for a while, from now."""
        at(time.monotonic() - start + seconds)

    # 1. The ritual begins.  Holding the first rune of the jaw starts
    #    ColdSkul, and its chime sounds over the sweep.
    at(1.0)
    if recorder.is_recording():
        hold(window, "jaw1", 1.2)
        say(f"  the ritual began at {time.monotonic() - start:.2f}s")

    # 2. Its pattern is demonstrated, and the player is asked for it.
    for _ in range(400):
        tick(window, 0.02)
        if controller.state() == State.AWAITING:
            break
    say(f"  the pattern was shown, and the player was asked for it at "
        f"{time.monotonic() - start:.2f}s")

    # 3. The pattern is given back, which finishes the stage.
    for rune_id, _pitch in COLD_PATTERN:
        tap(window, rune_id)
    say(f"  the pattern was given back at {time.monotonic() - start:.2f}s")

    # 4. The stage is done, and the next one begins.
    for _ in range(400):
        tick(window, 0.02)
        if controller.state() == State.CLUE:
            break
    say(f"  the next stage began at {time.monotonic() - start:.2f}s")

    # 5. The next stage's first note has to be in the recording - it is
    #    the note that the chime must not be sitting on.
    wait(2.5)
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
        default="demo-ritual-cues.mp4",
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
    length = len(audio) / RATE
    say("  what was played, and where it is in the recording:")

    # The quiet stretch before the pattern is given back: nothing is
    # sounding there, so it is what the chime is measured against.
    quiet = 5.2
    reference = level_at(audio, quiet, 0.2, CHIME_HZ)

    chimes = []
    for purpose, tone, when in played:
        if purpose == "init":
            chimes.append((when, "the initiation chime"))
        elif purpose == "complete":
            chimes.append((when, "the stage chime"))
        elif purpose == "clue":
            pitch = dict(COLD_PATTERN).get(tone)
            if pitch is not None:
                there = level_at(audio, when, 0.25, pitch)
                say(f"    {purpose + ' ' + tone:16s} at {when:5.2f}s  "
                    f"({pitch:6.1f} Hz is {there:9.1f} there)")

    for when, label in chimes:
        there = level_at(audio, when, 0.3, CHIME_HZ)
        ratio = there / reference if reference > 0 else 0.0
        say(f"    {label:22s} at {when:5.2f}s  "
            f"({CHIME_HZ:.0f} Hz is {there:9.1f} there, and "
            f"{ratio:8.1f} times the level of the quiet stretch)")

    # The chime has to be over before the next clue's first note.
    stage = [when for when, label in chimes if label == "the stage chime"]
    clues = [when for purpose, _tone, when in played if purpose == "clue"]
    if stage and clues:
        after = [c for c in clues if c > stage[0]]
        if after:
            end = chime_tail(audio, stage[0], CHIME_HZ)
            say(f"  the stage chime is over at {end:.2f}s, and the next "
                f"note of the pattern is at {after[0]:.2f}s")
            say(f"  the gap between them: {after[0] - end:+.2f}s")
            if after[0] < end:
                say("  ** THE CHIME RUNS INTO THE NEXT NOTE **")
                return 1
    else:
        say("  ** THE NEXT NOTE OF THE PATTERN IS NOT IN THE RECORDING **")
        return 1
    say(f"  the recording is {length:.2f}s long")
    say(f"  the highest sample in the file: {max((abs(s) for s in audio), default=0)}")
    say("")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
