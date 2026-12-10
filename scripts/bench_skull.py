"""Developer command: measure the Skull Relic's CPU use while it runs.

The profiler measures how long a frame takes to draw. This measures
what the process actually costs while it sits in its event loop,
which is what the player burns while the music plays.

    .\\.venv\\Scripts\\python.exe scripts\\bench_skull.py --seconds 10
    .\\.venv\\Scripts\\python.exe scripts\\bench_skull.py --mode stopped

The ``playing`` mode feeds the window synthetic spectrum and level
signals at the analyser's own cadence, so the skull redraws exactly as
often as it does with real music - without needing an audio device.
"""

from __future__ import annotations

import argparse
import ctypes
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profile_skull import mb, process_memory  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=8.0)
    parser.add_argument(
        "--mode",
        choices=("playing", "stopped", "paused"),
        default="playing",
        help=(
            "playing: synthetic signals at the analyser's cadence. "
            "stopped: nothing at all. paused: the relic holds its "
            "posture, but no signals arrive."
        ),
    )
    options = parser.parse_args()

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=ThemeManager().get("classic"))
    window.set_relic_awakened(1.0)

    # A title, so the marquee has something to scroll.
    from oldskul.audio.player import Track

    engine._current = Track(
        path=Path("sample.mp3"),
        title="Oh Lord",
        artist="Foxy Shazam",
        duration=267.0,
        bitrate=320,
        channels=2,
        format="MP3",
    )

    counter = {"frames": 0}

    def feed() -> None:
        counter["frames"] += 1
        phase = counter["frames"] * 0.21
        window.set_spectrum(
            [
                max(
                    0.0,
                    0.9
                    * math.exp(-((band - 6 - 3 * math.sin(phase)) / 12.0) ** 2)
                    * (0.6 + 0.4 * math.sin(phase + band * 0.3)),
                )
                for band in range(32)
            ]
        )
        window.set_channel_levels([0.8, 0.4])

    if options.mode == "playing":
        timer = QTimer()
        timer.setInterval(33)
        timer.timeout.connect(feed)
        timer.start()
    else:
        timer = None

    window.show()
    app.processEvents()

    # Let the caches settle, then measure.
    time.sleep(0.5)
    app.processEvents()

    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    kernel32.GetProcessTimes.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]

    class _FileTime(ctypes.Structure):
        _fields_ = [
            ("low", ctypes.c_ulong),
            ("high", ctypes.c_ulong),
        ]

        def value(self) -> int:
            return (self.high << 32) | self.low

    def cpu_seconds() -> float:
        creation = _FileTime()
        exited = _FileTime()
        kernel = _FileTime()
        user = _FileTime()
        kernel32.GetProcessTimes(
            ctypes.c_void_p(kernel32.GetCurrentProcess()),
            ctypes.byref(creation),
            ctypes.byref(exited),
            ctypes.byref(kernel),
            ctypes.byref(user),
        )
        return (kernel.value() + user.value()) / 1e7

    memory_before = process_memory()
    cpu_before = cpu_seconds()
    wall_before = time.perf_counter()

    deadline = wall_before + options.seconds
    while time.perf_counter() < deadline:
        app.processEvents()
        time.sleep(0.002)

    wall = time.perf_counter() - wall_before
    cpu = cpu_seconds() - cpu_before
    memory_after = process_memory()

    print(f"=== The skull window, {options.mode} ===")
    print(f"  wall time             {wall:.1f} s")
    print(f"  cpu time              {cpu:.2f} s")
    print(f"  cpu                   {cpu / wall * 100:.1f} % of one core")
    if options.mode == "playing":
        print(f"  redraws               {counter['frames']}")
    print(
        f"  working set           {mb(memory_before[0])} -> "
        f"{mb(memory_after[0])}"
    )
    print(
        f"  private commit        {mb(memory_before[1])} -> "
        f"{mb(memory_after[1])}"
    )

    if timer is not None:
        timer.stop()
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
