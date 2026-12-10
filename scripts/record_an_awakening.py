"""Record an awakening, the way the player records one.

    .\\.venv\\Scripts\\python.exe scripts\\record_an_awakening.py coldskul
    .\\.venv\\Scripts\\python.exe scripts\\record_an_awakening.py burnskul --tone

This makes a recording across a **real** awakening: the music is
faded out and stopped, the horn sounds, and the music comes back
faded in.  The recording is made the way the player makes one - the
same window, the same paint path, the same recorder - and it is then
measured: the music has to be in two pieces, the horn has to be
between them, and there must be nothing under the horn.

``--tone`` records a steady tone instead of the real music.  A tone
is not music, but it makes the recording *measurable*: the fade out
and the fade in can be seen in the level, and the horn can be told
from the music by its pitch.

The recording is written to the temporary folder, and its name says
which awakening it is.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse: the window is built and driven with the offscreen platform.
"""

from __future__ import annotations

import math
import os
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

from demo_music import a_demo_track, say_where_the_music_is

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

#: The rate the recording's audio is measured at.
RATE = 8000

#: Where the recordings are written.
FOLDER = Path(os.environ.get("TEMP", ".")) / "oldskul-awakenings"

#: The music's frequency, used to tell the music from the horn.
MUSIC = 220.0

#: The horn's frequency.  It is far from the music's, so that the two
#: can be told apart in the same recording.
HORN = 1000.0


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    arguments = [part for part in sys.argv[1:] if not part.startswith("-")]
    flags = {part for part in sys.argv[1:] if part.startswith("-")}
    mode = (arguments[0] if arguments else "coldskul").lower()
    if mode not in ("coldskul", "burnskul"):
        say("the awakening must be coldskul or burnskul")
        return 2

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.recording import framing_by_name
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    FOLDER.mkdir(parents=True, exist_ok=True)
    tone = "--tone" in flags
    if tone:
        track = _tone_file(FOLDER / f"tone-{mode}.wav")
        say("the music is a steady tone, so that the recording can be measured")
    else:
        track = _track()
        if track is None:
            say("no music was found to record with")
            say_where_the_music_is()
            return 1
        say("the music is:", track.name)

    engine = AudioEngine()
    engine.load(track)
    engine.set_volume(20)
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
        framing="close-up",
    )
    # The window must never put a dialog on the desktop.
    window._watch_recording = lambda: None
    window._report_recording_problem = lambda message: None
    window._offer_the_recording = lambda path: None

    recorder = window._recorder
    recorder.set_framing(framing_by_name("close-up"))
    output = FOLDER / f"awakening-{mode}{'-tone' if tone else ''}.mp4"
    recorder._output = output

    # Let the relic wake up before the recording starts, so that the
    # recording has the light in it.
    engine.play()
    end = time.monotonic() + 12.0
    while time.monotonic() < end:
        app.processEvents()
        if window._relic.eased() > 0.98:
            break
        time.sleep(0.05)
    say("the relic is awake at", round(window._relic.eased(), 3))

    recorder.start()
    began = time.monotonic()
    # A moment of music before the awakening.
    _run(app, window, recorder, 2.0)
    say("the awakening begins")
    window._start_the_awakening(mode)
    # The awakening, and a moment of music after it.
    while window._cinematic.is_busy():
        _run(app, window, recorder, 0.2)
        if time.monotonic() - began > 45.0:
            break
    _run(app, window, recorder, 3.0)
    path = recorder.stop()
    say("the recording is:", path)
    say("it took", round(time.monotonic() - began, 1), "seconds")
    if path is None:
        say("the recording was not made")
        return 1
    _timeline(recorder)
    _report(path)
    return 0


def _tone_file(path: Path) -> Path:
    """A steady tone, written as a WAV file the player can play."""
    frames = bytearray()
    for index in range(44100 * 90):
        value = 0.3 * math.sin(2 * math.pi * MUSIC * index / 44100)
        sample = struct.pack("<h", int(value * 32767))
        frames += sample + sample
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(44100)
        handle.writeframes(bytes(frames))
    return path


def _run(app, window, recorder, seconds: float) -> None:
    """Draw the relic and record it, for so long."""
    frames = int(seconds * 30)
    for _ in range(frames):
        picture = window._render_picture()
        recorder.capture(picture)
        app.processEvents()
        time.sleep(1 / 30)


def _track() -> Path | None:
    """A real recording to make the demo with."""
    return a_demo_track()


# ---- Measuring the recording ----------------------------------------------


def _ffmpeg() -> str:
    """The FFmpeg to measure with."""
    from oldskul.skull.recording import find_ffmpeg

    found = find_ffmpeg()
    if found is None:
        raise SystemExit("FFmpeg is needed to measure the recording")
    return str(found)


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
    """How much of a frequency is in a stretch of the audio."""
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


def _timeline(recorder) -> None:
    """Say what the recorder built the recording out of.

    The stretches of music and the sounds that were heard, with the
    moments they belong at.
    """
    say("the stretches of music:")
    for span in recorder._spans:
        end = span.end if span.end is not None else 0.0
        say(
            f"   {span.start:6.2f} s to {end:6.2f} s"
            f"   from {span.source_start:6.2f} s in the track"
            f"   fade in {span.fade_in:.2f}   fade out {span.fade_out:.2f}"
        )
    say("the sounds:")
    for event in recorder.events():
        say(
            f"   {event.time:6.2f} s   {event.name}"
            f"   at {event.volume:.2f}"
            f"   for {event.duration if event.duration is not None else 'all of it'}"
        )


def _report(path: Path) -> None:
    """Say what is in the recording."""
    probe = subprocess.run(
        [
            _ffmpeg().replace("ffmpeg", "ffprobe"),
            "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,duration",
            "-of", "default=noprint_wrappers=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    say("the streams are:")
    for line in probe.stdout.splitlines():
        say("   ", line)

    samples = _samples(path)
    say(f"the recording is {len(samples) / RATE:.2f} seconds long")
    say("   the music's energy, quarter of a second by quarter of a second:")
    step = int(RATE * 0.25)
    for start in range(0, len(samples) - step, step):
        window = samples[start:start + step]
        level = math.sqrt(sum(x * x for x in window) / len(window)) / 32768.0
        music = _energy(samples, start / RATE, (start + step) / RATE, MUSIC)
        horn = _energy(samples, start / RATE, (start + step) / RATE, HORN)
        say(
            f"   {start / RATE:6.2f} s   level {level:.4f}"
            f"   music {music:8.1f}   horn {horn:8.1f}"
        )


if __name__ == "__main__":
    sys.exit(main())
