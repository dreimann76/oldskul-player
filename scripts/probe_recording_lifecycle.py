"""Time every step of a recording, and say where the time goes.

    python scripts/probe_recording_lifecycle.py

The skull is hidden for the whole recording, so the pictures come
from the renderer rather than from the paint event.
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
OUT = ROOT / "build" / "probe-lifecycle.mp4"
FFPROBE = Path("C:/Program Files/Shotcut/ffprobe.exe")


def say(*parts) -> None:
    print(*parts, flush=True)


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
    say("recording started")

    # The writer thread is watched: the number of frames it has
    # actually written is what tells us whether FFmpeg kept up.
    writer = recorder._writer
    process = recorder._process

    window.hide()
    app.processEvents()

    wall = time.monotonic()
    ticks = 0
    while time.monotonic() - wall < 4.0:
        app.processEvents()
        window._on_relic_tick()
        ticks += 1
        time.sleep(1 / 120)

    say(f"ticks: {ticks}")
    say(f"frames submitted: {recorder.frames()}")
    say(f"frames pending: {recorder._frames.pending()}")
    say(f"frames written: {writer.written()}")
    say(f"ffmpeg alive: {process.poll() is None}")
    say(f"state: {engine.playback_state()} position: {engine.position():.3f}")
    say(f"has sound: {recorder.has_sound()}")

    # ---- The stop, timed -------------------------------------------------
    stop_wall = time.monotonic()
    original_close = recorder._frames.close

    def timed_close() -> None:
        mark = time.monotonic()
        original_close()
        say(f"  frames.close: {time.monotonic() - mark:.3f}s")

    recorder._frames.close = timed_close

    original_join = writer.join

    def timed_join(timeout=None):
        mark = time.monotonic()
        result = original_join(timeout)
        say(f"  writer.join: {time.monotonic() - mark:.3f}s")
        return result

    writer.join = timed_join

    original_communicate = process.communicate

    def timed_communicate(*args, **kwargs):
        mark = time.monotonic()
        result = original_communicate(*args, **kwargs)
        say(f"  process.communicate: {time.monotonic() - mark:.3f}s")
        return result

    process.communicate = timed_communicate

    try:
        path = recorder.stop()
        say(f"stop: {time.monotonic() - stop_wall:.3f}s -> {path}")
    except Exception as exc:
        say(f"stop failed after {time.monotonic() - stop_wall:.3f}s: {exc}")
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
        say(result.stdout.decode("utf-8", "replace"))

    say(f"total: {time.monotonic() - wall:.3f}s")
    window.close()
    # Qt's teardown is not what is being measured, and it has been
    # known to hang on a machine with no screen.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    raise SystemExit(main())
