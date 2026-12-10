"""Check, **inside the frozen build**, that asking for the music does
not throw an awakening away.

    $env:OLDSKUL_PROBE = "scripts/probe_the_awakening_play.py"
    $env:OLDSKUL_PROBE_NAME = "oldskul-awakening-play-probe"
    .\.venv\Scripts\pyinstaller.exe --noconfirm --clean --distpath build/probe-dist scripts/probe.spec
    Copy-Item build/probe-dist/oldskul-awakening-play-probe.exe dist/

This is the bug the player found by hand: the awakening took the music
away, the player asked for the music back, and the awakening was
cancelled - so the relic never changed into the look the ritual had
earned it.

The probe does what the player did:

* it starts an awakening, with the music playing;
* it waits for the awakening to have taken the music away;
* it asks for the music back, through the **engine**, so that the
  real command path is the one that is exercised;
* it checks that the awakening is still running, that the music can
  be heard, and that the transformation still happens.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse: the window is built and driven with the offscreen platform.
"""

from __future__ import annotations

import os
import struct
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

#: Where the probe's files are written.
FOLDER = Path(os.environ.get("TEMP", ".")) / "oldskul-awakening-play-probe"

#: How long the tone is.
SECONDS = 120.0


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    say("frozen:", bool(getattr(sys, "frozen", False)))
    say("the executable is:", sys.executable)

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
    window._report_recording_problem = lambda: None
    window._offer_the_recording = lambda path: None

    engine.play()
    _wait_for(app, window, 12.0, lambda: window._relic.eased() > 0.98)
    say("the relic is awake at", round(window._relic.eased(), 3))

    say("")
    say("the awakening begins")
    window._start_the_awakening("coldskul")
    # Until the music has been taken away, the player has no reason
    # to ask for it back.
    _wait_for(app, window, 5.0, lambda: engine.playback_state() == "paused")
    say("   the awakening has taken the music away:")
    say("      the engine is", engine.playback_state())
    say("      the gain is", round(engine.gain(), 3))
    if engine.playback_state() != "paused":
        say("   THE MUSIC WAS NOT TAKEN AWAY")
        return 1

    say("")
    say("the player asks for the music back")
    # The real path: the engine announces the command, and the window
    # hears it.
    engine.play()
    _pump(app, window, 0.5)
    say("   the engine is", engine.playback_state())
    say("   the gain is", round(engine.gain(), 3))
    say("   the awakening is busy:", window._cinematic.is_busy())

    problems = 0
    if not window._cinematic.is_busy():
        say("   THE AWAKENING WAS CANCELLED")
        problems += 1
    if engine.gain() < 0.99:
        say("   THE MUSIC CANNOT BE HEARD")
        problems += 1
    if engine.playback_state() != "playing":
        say("   THE MUSIC IS NOT PLAYING")
        problems += 1

    say("")
    say("the awakening goes on")
    deadline = time.monotonic() + 60.0
    while window._cinematic.is_busy() and time.monotonic() < deadline:
        _pump(app, window, 0.2)
    _pump(app, window, 1.0)
    say("   the relic's look is now:", window.relic_mode())
    if window.relic_mode() != "coldskul":
        say("   THE RELIC DID NOT CHANGE")
        problems += 1

    say("")
    if problems:
        say(f"THERE WERE {problems} PROBLEMS")
        return 1
    say("the awakening survived the player asking for the music")
    window.close()
    return 0


def _pump(app, window, seconds: float) -> None:
    """Draw the relic and turn its clock, for so long."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        window._render_picture()
        app.processEvents()
        time.sleep(0.02)


def _wait_for(app, window, seconds: float, ready) -> bool:
    """Turn the window's clock until something is true."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)
        if ready():
            return True
    return False


def _tone_file(path: Path) -> Path:
    """A quiet tone, so that there is some music to take away."""
    rate = 44100
    count = int(rate * SECONDS)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        frame = struct.pack("<h", 2000)
        handle.writeframes(frame * count)
    return path


if __name__ == "__main__":
    sys.exit(main())
