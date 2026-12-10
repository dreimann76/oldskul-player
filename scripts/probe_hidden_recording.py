"""Record with the skull hidden, and check the file.

The log said a recording made while the skull was not on the screen
ended with "the relic was never drawn".  This makes such a recording
and looks at what came out of it.

    python scripts/probe_hidden_recording.py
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
OUT = ROOT / "build" / "probe-hidden.mp4"
FFPROBE = Path("C:/Program Files/Shotcut/ffprobe.exe")


def main() -> int:
    app = QApplication.instance() or QApplication([])
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist())
    window.show()
    app.processEvents()

    engine.load(str(FIXTURE))
    app.processEvents()
    engine.play()
    app.processEvents()

    recorder = window._recorder
    recorder._output = OUT
    recorder.start()
    print("recording started")

    # The skull goes away, and the recording carries on without it.
    window.hide()
    app.processEvents()
    wall = time.monotonic()
    while time.monotonic() - wall < 5.0:
        app.processEvents()
        window._on_relic_tick()
        time.sleep(1 / 60)
        if int(time.monotonic() - wall) % 1 == 0:
            print("  ...", recorder.frames(), "frames", flush=True)

    print("frames submitted:", recorder.frames())
    print("state:", engine.playback_state(), "position:", engine.position())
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
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
