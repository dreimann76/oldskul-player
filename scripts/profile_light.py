"""Developer command: break down the cost of the relic's light.

The light is the most expensive thing the skull draws, so this times
its parts separately - the tinting, the clipped core, the clipped
spill - to show which one is worth attacking.

    .\\.venv\\Scripts\\python.exe scripts\\profile_light.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import QBrush, QImage, QPainter, QRadialGradient  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.awakened import EyeLight  # noqa: E402
from oldskul.skull.renderer import BRONZE_BRIGHTNESS  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.ui.theme_manager import ThemeManager

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=ThemeManager().get("classic"))
    window.set_relic_awakened(1.0)
    window.set_spectrum([max(0.0, 0.9 - i * 0.024) for i in range(32)])
    window.set_channel_levels([0.8, 0.4])
    app.processEvents()

    renderer = window._renderer
    scale = window._art_scale()
    bands = [max(0.0, 0.9 - i * 0.024) for i in range(32)]
    light = EyeLight(bands, 0.8)

    image = QImage(window.width(), window.height(), QImage.Format_ARGB32)
    image.fill(0)

    def bench(label, call, frames=120):
        # warm up
        for _ in range(5):
            painter = QPainter(image)
            call(painter)
            painter.end()
        started = time.perf_counter()
        for _ in range(frames):
            painter = QPainter(image)
            call(painter)
            painter.end()
        elapsed = (time.perf_counter() - started) / frames * 1000
        print(f"  {label:<34} {elapsed:>7.3f} ms")
        return elapsed

    print("=== The light, part by part ===")
    print(f"  scale {scale:.3f}")

    bench(
        "the whole light",
        lambda p: renderer.paint_relic_light(
            p, scale, light, light
        ),
    )

    shape = renderer._emitter_shape("left", scale)
    print(f"  emitter shape: {shape[0].width()}x{shape[0].height()}")

    def tint(p):
        renderer._tint("left", shape[0], Qt.white)

    bench("the tint alone", tint)

    recess = renderer._recess_region("left", scale)
    print(f"  recess rects: {len(recess)}")

    def core(p):
        p.setClipRegion(recess)
        p.drawImage(shape[1], shape[0])

    bench("clip + draw the core", core)

    lit = renderer._window_region(
        "light_left", BRONZE_BRIGHTNESS, True, scale
    )
    print(f"  lit-bronze rects: {len(lit)}")

    def spill(p):
        p.setClipRegion(lit)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setBrush(QBrush(QColor_placeholder := Qt.white))
        p.drawEllipse(QPointF(150, 190), 60, 60)

    bench("clip + fill the spill", spill)

    def eyebrow(p):
        p.setClipRegion(lit)
        p.drawImage(shape[1], shape[0])

    bench("clip + drawImage", eyebrow)

    def core_aa(p):
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setClipRegion(recess)
        p.drawImage(shape[1], shape[0])

    bench("clip + draw the core (AA)", core_aa)

    def core_aa_opacity(p):
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setClipRegion(recess)
        p.setOpacity(0.8)
        p.drawImage(shape[1], shape[0])
        p.setOpacity(1.0)

    bench("clip + draw the core (AA + opacity)", core_aa_opacity)

    gradient = QRadialGradient(QPointF(150, 190), 97)
    gradient.setColorAt(0.0, Qt.white)
    gradient.setColorAt(1.0, Qt.transparent)

    def spill_gradient(p):
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setClipRegion(lit)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setBrush(QBrush(gradient))
        p.drawEllipse(QPointF(150, 190), 97, 97)

    bench("clip + gradient spill (AA)", spill_gradient)

    # The real methods, timed one at a time.
    print()
    print("=== The real methods ===")

    originals = {
        name: getattr(renderer, name)
        for name in ("_paint_eye_light", "_paint_nasal_light")
    }
    totals = {name: 0.0 for name in originals}
    for name, original in originals.items():
        def timed(*args, _original=original, _name=name, **kwargs):
            start = time.perf_counter()
            try:
                return _original(*args, **kwargs)
            finally:
                totals[_name] += time.perf_counter() - start
        setattr(renderer, name, timed)

    frames = 120
    for _ in range(frames):
        painter = QPainter(image)
        renderer.paint_relic_light(painter, scale, light, light)
        painter.end()
    for name in originals:
        print(
            f"  {name:<34} {totals[name] / frames * 1000:>7.3f} ms"
        )
    for name, original in originals.items():
        setattr(renderer, name, original)

    # What the cavity costs, measured against the same light without
    # it. The two are timed alternately, so that the machine's own
    # drift cannot be mistaken for the cavity's cost.
    print()
    print("=== The cavity's cost ===")

    original = renderer._paint_nasal_light
    whole = []
    without = []
    for _ in range(9):
        for name, results in (("with", whole), ("without", without)):
            if name == "without":
                renderer._paint_nasal_light = lambda *a, **k: None
            else:
                renderer._paint_nasal_light = original
            start = time.perf_counter()
            for _ in range(frames):
                painter = QPainter(image)
                renderer.paint_relic_light(painter, scale, light, light)
                painter.end()
            results.append((time.perf_counter() - start) / frames * 1000)
    renderer._paint_nasal_light = original
    print(f"  with the cavity    {min(whole):>7.3f} ms")
    print(f"  without the cavity {min(without):>7.3f} ms")
    print(f"  the cavity costs   {min(whole) - min(without):>7.3f} ms")

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
