"""Record while the relic is asleep, and let the music join later.

This is the case the recorder is meant to cover: the recording begins
with the music stopped, the music starts a moment later, and the
awakening is in the video.

    python scripts/probe_dormant.py
"""

from __future__ import annotations

import os
import subprocess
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
OUT = ROOT / "build" / "probe-dormant.mp4"
FFPROBE = Path("C:/Program Files/Shotcut/ffprobe.exe")


def main() -> int:
    app = QApplication.instance() or QApplication([])
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist())
    window.show()
    app.processEvents()

    engine.load(str(FIXTURE))
    app.processEvents()
    print("state before the recording:", engine.playback_state())

    recorder = window._recorder
    recorder.start()
    print("recording started, state:", engine.playback_state())

    # Four seconds of the relic asleep.
    wall = time.monotonic()
    while time.monotonic() - wall < 4.0:
        app.processEvents()
        time.sleep(1 / 60)
    print(
        "  asleep: submitted=%d pending=%d"
        % (recorder.frames(), recorder._frames.pending())
    )

    # Now the music starts: this is the awakening.
    engine.play()
    app.processEvents()
    wall = time.monotonic()
    while time.monotonic() - wall < 4.0:
        app.processEvents()
        time.sleep(1 / 60)
    print(
        "  awake: submitted=%d pending=%d playing=%s position=%.2f"
        % (
            recorder.frames(),
            recorder._frames.pending(),
            engine.playback_state(),
            engine.position(),
        )
    )

    try:
        path = recorder.stop()
        print("recorded:", path)
    except Exception as exc:
        print("stop failed:", exc)
        return 1

    if FFPROBE.is_file() and path is not None:
        result = subprocess.run(
            [
                str(FFPROBE), "-v", "error",
                "-show_entries",
                "stream=codec_type,nb_frames,duration",
                "-of", "default=nw=1", str(path),
            ],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        print(result.stdout.decode("utf-8", "replace"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
