"""Record a demo with the *frozen* build and look at the bottom of it.

    $env:OLDSKUL_PROBE = "scripts/probe_the_shine.py"
    $env:OLDSKUL_PROBE_NAME = "oldskul-shine-probe"
    pyinstaller --noconfirm --clean --distpath build/probe-dist scripts/probe.spec
    Copy-Item build/probe-dist/oldskul-shine-probe.exe dist/

This is a console probe, built from the **real** packaging
specification - ``scripts/probe.spec`` derives it from
``oldskul.spec`` - with the entry script replaced by this one and the
console left on, so that what it finds can be read.

It records a demo **the way the player records one** - the same
window, the same paint path, the same recorder - and writes the MP4
where it can be looked at.  The question it answers is the one the
source tree cannot: whether the bottom of the skull is clean in the
build that actually ships.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse: the window is built and driven with the offscreen platform.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from demo_music import a_demo_track, say_where_the_music_is

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

#: How long the recording runs, in seconds.
SECONDS = 9.0

#: How many pictures a second it has.
FPS = 30

#: Where the recording is written.
OUTPUT = Path(os.environ.get("TEMP", ".")) / "oldskul-shine-probe" / "demo.mp4"


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.recording import framing_by_name
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    say("frozen:", bool(getattr(sys, "frozen", False)))
    say("the executable is:", sys.executable)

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
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    recorder._output = OUTPUT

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
    frames = int(SECONDS * FPS)
    began = time.monotonic()
    for index in range(frames):
        picture = window._render_picture()
        recorder.capture(picture)
        app.processEvents()
        now = time.monotonic()
        time.sleep(max(0.0, 1.0 / FPS - (now - began - index / FPS)))
    path = recorder.stop()
    say("the recording is:", path)
    say("it took", round(time.monotonic() - began, 1), "seconds")
    return 0


def _track() -> Path | None:
    """A real recording to make the demo with."""
    return a_demo_track()


if __name__ == "__main__":
    sys.exit(main())
