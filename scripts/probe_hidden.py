"""Does a hidden skull still give the recorder pictures?

The log says a recording made while the skull was not on screen ended
with "the relic was never drawn".  This checks whether a hidden window
is painted at all, which is what decides whether the recorder can be
fed from somewhere other than the paint event.

    python scripts/probe_hidden.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "tone_1khz.wav"


def _run(window, seconds: float = 3.0) -> int:
    """Let the window run, and say how many pictures it gave."""
    recorder = window._recorder
    before = recorder.frames()
    wall = time.monotonic()
    while time.monotonic() - wall < seconds:
        QApplication.instance().processEvents()
        time.sleep(1 / 60)
    return recorder.frames() - before


def main() -> int:
    app = QApplication.instance() or QApplication([])
    window = SkullPlayerWindow(AudioEngine(), Playlist())
    window.show()
    app.processEvents()

    print("visible:", "frames", _run(window))

    window.hide()
    app.processEvents()
    print("hidden:", "frames", _run(window))

    window.show()
    app.processEvents()
    print("shown again:", "frames", _run(window))

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
