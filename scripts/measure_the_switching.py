"""Measure what repeated switching between the presentations costs.

The two presentations are windows onto one player, and a player who
switches between them a lot should not be paying for the windows that
went away.  This measures what is left behind after a run of switches:
how many windows are still alive, how much memory the process is
using, and whether the player's tap on the decoded stream is still
there.

    python scripts/measure_the_switching.py
"""

from __future__ import annotations

import gc
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.app import PresentationHost  # noqa: E402
from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.settings.manager import Settings  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402
from oldskul.ui.main_window import MainWindow  # noqa: E402


def _live_windows() -> tuple[int, int]:
    """How many of each kind of window are still alive."""
    gc.collect()
    skulls = sum(
        1 for obj in gc.get_objects()
        if isinstance(obj, SkullPlayerWindow)
    )
    classics = sum(
        1 for obj in gc.get_objects()
        if isinstance(obj, MainWindow)
    )
    return skulls, classics


def _rss_mb() -> float:
    """The process's working set, in megabytes."""
    import ctypes
    from ctypes import wintypes

    class _Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(_Counters), wintypes.DWORD
    ]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

    counters = _Counters()
    counters.cb = ctypes.sizeof(_Counters)
    psapi.GetProcessMemoryInfo(
        kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    )
    return counters.WorkingSetSize / (1024 * 1024)


def main() -> int:
    from oldskul.ui.theme_manager import ThemeManager

    app = QApplication.instance() or QApplication([])
    theme = ThemeManager().get("classic")
    engine = AudioEngine()
    host = PresentationHost(engine, Playlist(), theme, Settings())

    def settle() -> None:
        app.processEvents()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()

    host.show_classic()
    settle()
    before = (_live_windows(), _rss_mb())
    print(f"after the first window:      {before[0]}  {before[1]:.1f} MB")

    for round_number in range(1, 76):
        host.show_skull(notify=False)
        settle()
        host.show_classic()
        settle()
        switches = round_number * 2
        if switches in (2, 10, 30, 60, 100, 150):
            skulls, classics = _live_windows()
            print(
                f"after {switches:3d} switches:  "
                f"{skulls} skull(s), {classics} classic(s)  "
                f"{_rss_mb():.1f} MB"
            )

    skulls, classics = _live_windows()
    memory = _rss_mb()
    print()
    print(f"the windows that are still alive: {skulls} skull(s), {classics} classic(s)")
    print(f"the memory now:                   {memory:.1f} MB")
    print(f"the memory then:                  {before[1]:.1f} MB")
    print(f"the growth:                        {memory - before[1]:+.1f} MB")

    output = engine.player().audioBufferOutput()
    print()
    print(f"the player's tap on the music: {'there' if output else 'GONE'}")

    host.window.close()
    settle()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
