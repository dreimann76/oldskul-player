"""Play the Third Encounter **inside the frozen build**, and check the bundle.

    $env:OLDSKUL_PROBE = "scripts/probe_the_encounter.py"
    $env:OLDSKUL_PROBE_NAME = "oldskul-encounter-probe"
    .\.venv\Scripts\pyinstaller.exe --noconfirm --clean --distpath build/probe-dist scripts/probe.spec
    Copy-Item build/probe-dist/oldskul-encounter-probe.exe dist/

This is a console probe, built from the **real** packaging
specification - ``scripts/probe.spec`` derives it from
``oldskul.spec`` - with the entry script replaced by this one and the
console left on, so that what it finds can be read.

It answers the questions the source tree cannot:

* **are the two voices in the bundle**, and are they the approved
  files, byte for byte?
* **does the encounter work in the packaged application**: the secret
  recognised, the music stopped, the voice sounding, the four rounds
  played and the conversation won;
* **does the packaged recording path work**: a recording made by the
  frozen application, across the whole encounter, with the music
  stopping and coming back.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse: the window is built and driven with the offscreen platform.
"""

from __future__ import annotations

import hashlib
import os
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

#: Where the probe's files are written.
FOLDER = Path(os.environ.get("TEMP", ".")) / "oldskul-encounter-probe"

#: The two voices, and their approved marks.
APPROVED = {
    "first_contact": "81b64562a08e2cbab0484de4b44f1cbe",
    "lost_contact": "51f31c22cf22103b5c4bdfc83c1da820",
}

#: The secret, as jaw positions.
SECRET = (3, 4, 5, 2, 1)


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull import assets
    from oldskul.skull.encounter import _rune_id
    from oldskul.skull.recording import find_ffmpeg, framing_by_name
    from oldskul.skull.rune_sounds import sample_file
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    say("frozen:", bool(getattr(sys, "frozen", False)))
    say("the executable is:", sys.executable)

    problems = 0

    # ---- The voices ------------------------------------------------------
    say("")
    say("the voices in the bundle:")
    for name, mark in APPROVED.items():
        path = sample_file(name)
        if path is None:
            say(f"   {name}: NOT THERE")
            problems += 1
            continue
        found = _md5(path)
        say(f"   {name}: {path.name}  {found}")
        if found != mark:
            say(f"      the approved mark is {mark}")
            problems += 1

    # ---- The artwork -----------------------------------------------------
    say("")
    say("the artwork:")
    artwork = assets.load_base_image()
    say("   the bundled skull artwork is", artwork.width(), "by", artwork.height())
    say("   its mark is", _md5(assets.asset_dir() / "skull_base.png"))

    # ---- The encounter ---------------------------------------------------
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
    window._report_recording_problem = lambda message: say("PROBLEM", message)
    window._offer_the_recording = lambda path, **kwargs: None

    recorder = window._recorder
    recorder.set_framing(framing_by_name("close-up"))
    output = FOLDER / "encounter.mp4"
    recorder._output = output

    engine.play()
    end = time.monotonic() + 12.0
    while time.monotonic() < end:
        app.processEvents()
        if window._relic.eased() > 0.98:
            break
        time.sleep(0.05)
    say("the relic is awake at", round(window._relic.eased(), 3))

    window.start_recording()
    encounter = window._encounter

    # ---- The secret ------------------------------------------------------
    for position in SECRET:
        encounter.press(_rune_id(position))
        _run(app, window, 0.2)
    say("the secret has been played:", encounter.describe())

    # ---- The conversation ------------------------------------------------
    deadline = time.monotonic() + 120.0
    while time.monotonic() < deadline:
        state = encounter.state().value
        if state == "awaiting":
            say(f"a round: {encounter.expected()}")
            for position in encounter.expected():
                encounter.press(_rune_id(position))
                _run(app, window, 0.15)
        elif state == "complete":
            say("the conversation has been won")
            break
        elif state == "lost":
            say("the link has been lost")
            problems += 1
            break
        else:
            _run(app, window, 0.2)

    say("the encounter says:", encounter.describe())

    # ---- The Final Transmission -------------------------------------------
    say("")
    say("the final transmission:")
    if not window._final.is_busy():
        say("   THE TRANSMISSION DID NOT BEGIN")
        problems += 1
    else:
        deadline = time.monotonic() + 90.0
        while window._final.is_busy() and time.monotonic() < deadline:
            _run(app, window, 0.2)
        say("   it is over:", not window._final.is_busy())
        say("   the relic's look is now:", window.relic_mode())
        if window._final.is_busy():
            say("   THE TRANSMISSION DID NOT END")
            problems += 1
        if window.relic_mode() != "thirdencounter":
            say("   THE RELIC DID NOT CHANGE")
            problems += 1

    # ---- And again -------------------------------------------------------
    # The encounter has to be playable again: a player who lost it
    # plays the secret a second time, and the relic has to answer a
    # second time.  This is the failure that was reported.
    say("")
    say("the second attempt:")
    for position in SECRET:
        encounter.press(_rune_id(position))
        _run(app, window, 0.2)
    say("   the state after the secret:", encounter.state().value)
    if encounter.state().value != "first_contact":
        say("   THE ENCOUNTER DID NOT START AGAIN")
        problems += 1
    else:
        started = time.monotonic() + 30.0
        while time.monotonic() < started:
            _run(app, window, 0.2)
            if encounter.state().value == "demonstrating":
                break
        if encounter.state().value == "demonstrating":
            say("   the relic answered, and the conversation began")
        else:
            say("   THE CONVERSATION NEVER BEGAN")
            problems += 1

    say("the music is coming back")
    _run(app, window, 4.0)

    # ---- The developer's panel --------------------------------------------
    say("")
    say("the developer's panel:")
    # Without the environment variable the key does nothing at all.
    os.environ.pop("OLDSKUL_RITUAL_DEV", None)
    window._on_developer_shortcut()
    if window._developer_panel is not None:
        say("   THE PANEL OPENED WITHOUT THE ENVIRONMENT")
        problems += 1
    else:
        say("   without the environment the key does nothing")
    # With it, the panel is there.
    os.environ["OLDSKUL_RITUAL_DEV"] = "1"
    window._on_developer_shortcut()
    if window._developer_panel is None:
        say("   THE PANEL DID NOT OPEN")
        problems += 1
    else:
        say("   the panel opened")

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

    window.stop_recording()
    say("")
    say("the recording is:", output)
    if not output.is_file():
        say("the recording was not made")
        return 1

    say("")
    if problems:
        say(f"THERE WERE {problems} PROBLEMS WITH THE BUNDLE")
        return 1
    say("the bundle is as it should be")
    return 0


def _run(app, window, seconds: float) -> None:
    """Draw the relic and record it, for so long."""
    for _ in range(int(seconds * 30)):
        picture = window._render_picture()
        window._recorder.capture(picture)
        app.processEvents()
        time.sleep(1 / 30)


def _tone_file(path: Path) -> Path:
    """A steady tone, written as a WAV file the player can play."""
    import math
    import struct

    frames = bytearray()
    for index in range(44100 * 90):
        value = 0.3 * math.sin(2 * math.pi * 220.0 * index / 44100)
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


if __name__ == "__main__":
    sys.exit(main())
