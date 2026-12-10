"""Developer command: profile the Skull Relic's rendering cost.

Measures where the frame time actually goes, rather than assuming.
Run it against any checkout to compare:

    .\\.venv\\Scripts\\python.exe scripts\\profile_skull.py
    .\\.venv\\Scripts\\python.exe scripts\\profile_skull.py --frames 300

The report has three parts:

* **Cold start** - what the first frame costs (asset loading, mask
  building, artwork surgery).
* **Per-layer** - the average cost of each painting layer, measured by
  wrapping the renderer's methods.
* **Memory** - the process working set and private commit, plus the
  number of entries in the renderer's caches, so a cache that grows
  without bound is visible.

Screenshots are never written; this is a measuring tool only.
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import math
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


# ---- Process memory -------------------------------------------------------


class _MemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


def process_memory() -> tuple[int, int]:
    """(working set, private commit) in bytes."""
    counters = _MemoryCounters()
    counters.cb = ctypes.sizeof(_MemoryCounters)
    kernel32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi
    handle = kernel32.GetCurrentProcess()
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(_MemoryCounters),
        ctypes.c_ulong,
    ]
    psapi.GetProcessMemoryInfo.restype = ctypes.c_int
    if not psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(handle), ctypes.byref(counters), counters.cb
    ):
        return 0, 0
    return int(counters.WorkingSetSize), int(counters.PrivateUsage)


def mb(value: int) -> str:
    return f"{value / (1024 * 1024):.1f} MB"


# ---- The measurement ------------------------------------------------------


LAYERS = (
    "paint_base",
    "paint_socket_depth",
    "paint_relic_light",
    "paint_spectrum",
    "_paint_eye_text",
    "_paint_toggles",
    "paint_seek",
    "paint_volume",
    "_paint_feedback",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=120)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument(
        "--cold", action="store_true", help="Also time the cold start."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "Change the spectrum on every frame, as real playback does. "
            "This is where the per-frame caches are stressed."
        ),
    )
    options = parser.parse_args()

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    theme = ThemeManager().get("classic")

    if options.cold:
        gc.collect()
        before = process_memory()
        started = time.perf_counter()
        engine = AudioEngine()
        window = SkullPlayerWindow(engine, Playlist(), theme=theme)
        window.set_scale_factor(options.scale)
        app.processEvents()
        cold = time.perf_counter() - started
        after = process_memory()
        print("=== Cold start ===")
        print(f"  build time          {cold * 1000:.0f} ms")
        print(
            f"  memory              {mb(before[0])} -> {mb(after[0])} "
            f"working set, {mb(after[1])} private"
        )
        print(
            "  (the mask building and artwork surgery happen on the "
            "first paint)"
        )
    else:
        engine = AudioEngine()
        window = SkullPlayerWindow(engine, Playlist(), theme=theme)
        window.set_scale_factor(options.scale)

    renderer = window._renderer

    # The awakened, playing state - the state the user measured.
    if hasattr(window, "set_relic_awakened"):
        window.set_relic_awakened(1.0)
    window.set_spectrum([max(0.0, 0.9 - index * 0.024) for index in range(32)])
    if hasattr(window, "set_channel_levels"):
        window.set_channel_levels([0.8, 0.4])
    app.processEvents()

    # ---- Per-layer timing ------------------------------------------------
    totals: dict[str, float] = defaultdict(float)
    calls: dict[str, int] = defaultdict(int)

    def wrap(owner, name):
        original = getattr(owner, name)

        def timed(*args, **kwargs):
            start = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                totals[name] += time.perf_counter() - start
                calls[name] += 1

        setattr(owner, name, timed)

    for name in LAYERS:
        if hasattr(renderer, name):
            wrap(renderer, name)
        elif hasattr(window, name):
            wrap(window, name)

    # ---- The frame loop --------------------------------------------------
    width = window.width()
    height = window.height()
    image = QImage(width, height, QImage.Format_ARGB32)
    image.fill(0)

    # Warm up, so the caches are in the state a running player is in.
    for _ in range(3):
        painter = QPainter(image)
        window.render(painter, QPoint())
        painter.end()

    totals.clear()
    calls.clear()
    gc.collect()
    memory_before = process_memory()

    started = time.perf_counter()
    for index in range(options.frames):
        if options.live:
            # Real playback changes the spectrum on every analysis
            # frame, so the light's colour changes with it.
            phase = index * 0.21
            window.set_spectrum(
                [
                    max(
                        0.0,
                        0.9 * math.exp(-((band - 6 - 3 * math.sin(phase)) / 12.0) ** 2)
                        * (0.6 + 0.4 * math.sin(phase + band * 0.3)),
                    )
                    for band in range(32)
                ]
            )
        painter = QPainter(image)
        window.render(painter, QPoint())
        painter.end()
    elapsed = time.perf_counter() - started

    memory_after = process_memory()

    print()
    print("=== Per-layer frame cost ===")
    print(f"  frames               {options.frames}")
    print(f"  total                {elapsed * 1000:.0f} ms")
    print(f"  per frame            {elapsed / options.frames * 1000:.2f} ms")
    print(f"  max fps (paint only) {options.frames / elapsed:.0f}")
    print()
    for name in LAYERS:
        if name not in totals:
            continue
        per_frame = totals[name] / options.frames * 1000
        share = totals[name] / elapsed * 100 if elapsed else 0
        print(
            f"  {name:<20} {per_frame:>7.3f} ms/frame  "
            f"{share:>5.1f}%  ({calls[name]} calls)"
        )

    # ---- Caches ----------------------------------------------------------
    print()
    print("=== Caches ===")
    for name in ("_cache", "_graded", "_emitter_cache", "_mask_cache",
                 "_recess_cache", "_window_region_cache", "_depth_cache",
                 "_tint_buffers"):
        cache = getattr(renderer, name, None)
        if isinstance(cache, dict):
            print(f"  renderer.{name:<20} {len(cache)} entries")
    from oldskul.skull import assets

    for name in ("_shape_cache", "_recess_cache", "_letterform_cache",
                 "_letterform_crop_cache"):
        cache = getattr(assets, name, None)
        if isinstance(cache, dict):
            print(f"  assets.{name:<24} {len(cache)} entries")

    # ---- Memory ----------------------------------------------------------
    print()
    print("=== Memory ===")
    print(
        f"  working set           {mb(memory_before[0])} -> "
        f"{mb(memory_after[0])}"
    )
    print(
        f"  private commit        {mb(memory_before[1])} -> "
        f"{mb(memory_after[1])}"
    )
    print(
        f"  growth over the run   "
        f"{mb(memory_after[0] - memory_before[0])}"
    )

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
