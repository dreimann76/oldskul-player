"""Record an awakening **inside the frozen build**, and check the bundle.

    $env:OLDSKUL_PROBE = "scripts/probe_the_awakening.py"
    $env:OLDSKUL_PROBE_NAME = "oldskul-awakening-probe"
    .\.venv\Scripts\pyinstaller.exe --noconfirm --clean --distpath build/probe-dist scripts/probe.spec
    Copy-Item build/probe-dist/oldskul-awakening-probe.exe dist/

This is a console probe, built from the **real** packaging
specification - ``scripts/probe.spec`` derives it from
``oldskul.spec`` - with the entry script replaced by this one and the
console left on, so that what it finds can be read.

It answers the questions the source tree cannot:

* **are the two soundtracks in the bundle**, and are they the
  approved files, byte for byte?
* **does the packaged recording path work**: a recording made by the
  frozen application, across a real awakening, with the music fading
  out, the horn sounding and the music fading back in;
* **is the artwork the same artwork**, to the byte?

Nothing here touches the desktop, the cursor, the keyboard or the
mouse: the window is built and driven with the offscreen platform.
"""

from __future__ import annotations

import hashlib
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

#: Where the probe's files are written.
FOLDER = Path(os.environ.get("TEMP", ".")) / "oldskul-awakening-probe"

#: The music's frequency, used to tell the music from the horn.
MUSIC = 220.0

#: The horn's frequency.  It is far from the music's, so that the two
#: can be told apart in the same recording.
HORN = 1000.0

#: The approved soundtracks, and their marks.  The ColdSkul one is
#: twenty-four bits and the BurnSkul one is sixteen.
APPROVED = {
    "coldskul": "94f9840f8c6266e211c7db0a20c947b2",
    "burnskul": "e23d706c2f36af6e9a2cba8e8378ba02",
}


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull import assets
    from oldskul.skull.cinematic import soundtrack_path
    from oldskul.skull.recording import find_ffmpeg, framing_by_name
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    say("frozen:", bool(getattr(sys, "frozen", False)))
    say("the executable is:", sys.executable)

    problems = 0

    # ---- The soundtracks ------------------------------------------------
    say("")
    say("the soundtracks in the bundle:")
    for mode in ("coldskul", "burnskul"):
        path = soundtrack_path(mode)
        if path is None:
            say(f"   {mode}: NOT THERE")
            problems += 1
            continue
        mark = _md5(path)
        say(f"   {mode}: {path.name}  {mark}")
        if mark != APPROVED[mode]:
            say(f"      the approved mark is {APPROVED[mode]}")
            problems += 1

    # ---- The environmental beds -----------------------------------------
    say("")
    say("the environmental source recordings:")
    beds = [
        name for name in _asset_names()
        if "wind_to_blizzard" in name or "ignition_to_embers" in name
    ]
    if beds:
        for name in beds:
            say("   NOT ALLOWED IN THE BUNDLE:", name)
        problems += 1
    else:
        say("   none of them are in the bundle")

    # ---- The artwork ----------------------------------------------------
    say("")
    say("the artwork:")
    artwork = assets.load_base_image()
    say("   the bundled skull artwork is", artwork.width(), "by", artwork.height())
    say("   its mark is", _md5(_artwork_file()))

    # ---- A recording, made the way the player makes one -----------------
    say("")
    ffmpeg = find_ffmpeg()
    say("the FFmpeg is:", ffmpeg)
    if ffmpeg is None:
        say("there is no FFmpeg, so no recording can be made")
        return 1

    FOLDER.mkdir(parents=True, exist_ok=True)
    track = _tone_file(FOLDER / "tone.wav")
    engine = AudioEngine()
    engine.load(track)
    engine.set_volume(20)
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
        framing="close-up",
    )
    window._watch_recording = lambda: None
    window._report_recording_problem = lambda message: None
    window._offer_the_recording = lambda path: None

    recorder = window._recorder
    recorder.set_framing(framing_by_name("close-up"))
    output = FOLDER / "awakening.mp4"
    recorder._output = output

    engine.play()
    end = time.monotonic() + 12.0
    while time.monotonic() < end:
        app.processEvents()
        if window._relic.eased() > 0.98:
            break
        time.sleep(0.05)
    say("the relic is awake at", round(window._relic.eased(), 3))

    recorder.start()
    _run(app, window, recorder, 2.0)
    say("the awakening begins")
    window._start_the_awakening("coldskul")
    while window._cinematic.is_busy():
        _run(app, window, recorder, 0.2)
        if time.monotonic() > end + 60.0:
            break
    _run(app, window, recorder, 3.0)
    path = recorder.stop()
    say("the recording is:", path)
    if path is None:
        say("the recording was not made")
        return 1

    say("")
    say("the stretches of music:")
    for span in recorder._spans:
        say(
            f"   {span.start:6.2f} s   from {span.source_start:6.2f} s"
            f" in the track   fade in {span.fade_in:.2f}"
            f"   fade out {span.fade_out:.2f}"
        )
    say("the sounds:")
    for event in recorder.events():
        say(
            f"   {event.time:6.2f} s   {event.name}"
            f"   at {event.volume:.2f}"
            f"   for {event.duration if event.duration is not None else 'all of it'}"
        )

    say("")
    _report(path)
    say("")
    if problems:
        say(f"THERE WERE {problems} PROBLEMS WITH THE BUNDLE")
        return 1
    say("the bundle is as it should be")
    return 0


def _run(app, window, recorder, seconds: float) -> None:
    """Draw the relic and record it, for so long."""
    for _ in range(int(seconds * 30)):
        picture = window._render_picture()
        recorder.capture(picture)
        app.processEvents()
        time.sleep(1 / 30)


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


def _md5(path: Path) -> str:
    """The mark of a file."""
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _artwork_file() -> Path:
    """The artwork file, in the bundle or in the tree."""
    from oldskul.skull import assets

    return assets.asset_dir() / "skull_base.png"


def _asset_names() -> list[str]:
    """The names of the files in the skull's assets."""
    from oldskul.skull import assets

    root = assets.asset_dir()
    names = []
    for path in root.rglob("*"):
        if path.is_file():
            names.append(str(path.relative_to(root)))
    return names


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


def _report(path: Path) -> None:
    """Say what is in the recording."""
    samples = _samples(path)
    say(f"the recording is {len(samples) / RATE:.2f} seconds long")
    say("    the time     the level   the music   the horn")
    step = int(RATE * 0.25)
    for start in range(0, len(samples) - step, step):
        window = samples[start:start + step]
        level = math.sqrt(sum(x * x for x in window) / len(window)) / 32768.0
        music = _energy(samples, start / RATE, (start + step) / RATE, MUSIC)
        horn = _energy(samples, start / RATE, (start + step) / RATE, HORN)
        say(
            f"   {start / RATE:7.2f} s   {level:.4f}   {music:8.1f}"
            f"   {horn:8.1f}"
        )


if __name__ == "__main__":
    sys.exit(main())
