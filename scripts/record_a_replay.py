"""Record a direct replay, and measure what came out of it.

    .\\.venv\\Scripts\\python.exe scripts\\record_a_replay.py coldskul
    .\\.venv\\Scripts\\python.exe scripts\\record_a_replay.py burnskul
    .\\.venv\\Scripts\\python.exe scripts\\record_a_replay.py thirdencounter

This makes a recording across a **direct replay** - the awakening
played on its own, without its ritual - and then measures the sound
that came out of it.  The recording is made the way the player makes
one: the same window, the same paint path, the same recorder.

**The sound is decoded and measured**, because the size of the file
and what FFmpeg says about its streams are not enough.  What has to
be true is:

* the music fades out and stops,
* the soundtrack is where the recorder says it is,
* nothing of the music is under the soundtrack,
* the music comes back afterwards,
* and, for the Final Transmission, the silence in the middle of it is
  still there - 1.75 seconds of nothing at all.

The music is a steady tone, so that the music can be told from the
soundtrack in the same recording.  A tone is not music, but it makes
the recording *measurable*.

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

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

#: The rate the recording's audio is measured at.
RATE = 8000

#: Where the recordings are written.
FOLDER = Path(os.environ.get("TEMP", ".")) / "oldskul-replays"

#: The music's frequency, used to tell the music from the soundtrack.
MUSIC = 220.0

#: The three appearances that can be replayed.
MODES = {
    "coldskul": "coldskul",
    "burnskul": "burnskul",
    "thirdencounter": "thirdencounter",
}

#: The Final Transmission's silence, in the table it was written
#: against: from 10.00 s to 11.75 s of an 18.45 s piece.
SILENCE_START = 10.00
SILENCE_END = 11.75
TABLE_SECONDS = 18.45


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    arguments = [part for part in sys.argv[1:] if not part.startswith("-")]
    mode = (arguments[0] if arguments else "coldskul").lower()
    if mode not in MODES:
        say("the replay must be coldskul, burnskul or thirdencounter")
        return 2

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.recording import framing_by_name
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    FOLDER.mkdir(parents=True, exist_ok=True)
    track = _tone_file(FOLDER / f"tone-{mode}.wav")
    say("the music is a steady tone, so that the recording can be measured")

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

    # The appearance has to have been found before it can be replayed.
    window._puzzle.mark_unlocked("coldskul")
    window._puzzle.mark_unlocked("burnskul")
    window._alien_unlocked = True

    recorder = window._recorder
    recorder.set_framing(framing_by_name("close-up"))
    output = FOLDER / f"replay-{mode}.mp4"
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
    # A moment of music before the replay.
    _run(app, window, recorder, 2.0)
    say("the replay begins")
    if not window.replay_awakening(mode):
        say("the replay would not start")
        return 1
    # The replay, and a moment of music after it.
    while window._cinematic.is_busy():
        _run(app, window, recorder, 0.2)
        if time.monotonic() - began > 60.0:
            break
    _run(app, window, recorder, 3.0)
    path = recorder.stop()
    say("the recording is:", path)
    if path is None:
        say("the recording was not made")
        return 1
    _timeline(recorder)
    return _report(path, recorder, mode)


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
        timeout=180,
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


def _level(samples, start: float, end: float) -> float:
    """How loud a stretch of the audio is."""
    first = max(0, int(start * RATE))
    last = min(len(samples), int(end * RATE))
    if last <= first:
        return 0.0
    total = 0
    for index in range(first, last):
        total += samples[index] * samples[index]
    return math.sqrt(total / (last - first)) / 32768.0


def _timeline(recorder) -> None:
    """Say what the recorder built the recording out of."""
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


def _report(path: Path, recorder, mode: str) -> int:
    """Measure the recording, and say whether it is right."""
    samples = _samples(path)
    say(f"the recording is {len(samples) / RATE:.2f} seconds long")

    events = [event for event in recorder.events() if event.name]
    if not events:
        say("there is no soundtrack in the recording")
        return 1
    event = events[0]
    begin = event.time
    length = event.duration or 0.0
    end = begin + length

    before = _energy(samples, 0.5, begin - 0.2, MUSIC)
    during = _energy(samples, begin + 0.2, end - 0.2, MUSIC)
    after = _energy(samples, end + 0.3, end + 2.0, MUSIC)
    loud = _level(samples, begin + 0.2, end - 0.2)
    quiet = _level(samples, begin - 0.15, begin)

    say("")
    say(f"the soundtrack is at {begin:.2f} s, for {length:.2f} s")
    say(f"   the music before it   {before:9.1f}")
    say(f"   the music under it   {during:9.1f}")
    say(f"   the music after it   {after:9.1f}")
    say(f"   the level under it   {loud:9.4f}")
    say(f"   the level before it  {quiet:9.4f}")

    problems = []
    if before < 500.0:
        problems.append("the music was not there before the soundtrack")
    if during > before * 0.2:
        problems.append("the music was still playing under the soundtrack")
    if after < 500.0:
        problems.append("the music did not come back afterwards")
    if loud < 0.005:
        problems.append("the soundtrack was not in the recording")

    if mode == "thirdencounter":
        scale = length / TABLE_SECONDS if length > 0 else 1.0
        silence_start = begin + SILENCE_START * scale
        silence_end = begin + SILENCE_END * scale
        silent = _level(samples, silence_start, silence_end)
        say("")
        say(
            f"the silence is from {silence_start:.2f} s"
            f" to {silence_end:.2f} s"
        )
        say(f"   the level in it      {silent:9.4f}")
        say(f"   it is {SILENCE_END - SILENCE_START:.2f} s long")
        if silent > 0.004:
            problems.append("the silence was not silent")

    say("")
    say("the music's energy, quarter of a second by quarter of a second:")
    step = int(RATE * 0.25)
    for start in range(0, len(samples) - step, step):
        window = samples[start:start + step]
        level = math.sqrt(sum(x * x for x in window) / len(window)) / 32768.0
        music = _energy(samples, start / RATE, (start + step) / RATE, MUSIC)
        say(
            f"   {start / RATE:6.2f} s   level {level:.4f}"
            f"   music {music:8.1f}"
        )

    if problems:
        say("")
        for problem in problems:
            say("NOT RIGHT:", problem)
        return 1
    say("")
    say("the recording is right: the music faded out, the soundtrack")
    say("was where it was said to be, and the music came back.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
