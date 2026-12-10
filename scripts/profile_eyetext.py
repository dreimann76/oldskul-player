"""Developer command: break down the cost of the skull's eye text.

    .\\.venv\\Scripts\\python.exe scripts\\profile_eyetext.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.ui.theme_manager import ThemeManager

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=ThemeManager().get("classic"))
    app.processEvents()
    scale = window._art_scale()
    image = QImage(window.width(), window.height(), QImage.Format_ARGB32)
    image.fill(0)

    def bench(label, call, frames=120):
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

    print("=== The eye text, part by part ===")
    bench("the whole eye text", lambda p: window._paint_eye_text(p, scale))
    bench("the marquee", lambda p: window._paint_marquee(p, scale))

    # The readouts on their own.
    from oldskul.skull.eyetext import (
        GLOW_RATIO,
        TEXT_AMBER,
        TEXT_LABEL,
        draw_text_in_zone,
        fit_font,
        pick_font,
    )

    geometry = window._geometry

    def readouts(p):
        for region_id, text, font_px, colour, align, padding in (
            ("zone_right_time", "1:23 / 4:27", 34, TEXT_AMBER,
             Qt.AlignCenter, 0.0),
            ("zone_right_format", "MP3 320k", 30, TEXT_LABEL,
             Qt.AlignLeft, 8.0),
            ("zone_right_stereo", "STEREO", 24, TEXT_LABEL,
             Qt.AlignCenter, 0.0),
        ):
            region = geometry.regions.get(region_id)
            x0, y0, x1, y1 = region.bounding_box()
            zone = QRectF(
                x0 * scale, y0 * scale, (x1 - x0) * scale, (y1 - y0) * scale
            )
            font = pick_font(round(font_px * scale))
            font = fit_font(text, font, zone.width() - 2 * padding, 6)
            draw_text_in_zone(
                p, text, zone, font, colour=colour,
                glow_width=font.pixelSize() * GLOW_RATIO,
                align=align, padding=padding,
            )

    bench("the three readouts", readouts)

    # The strip on its own.
    path, shape = window._marquee_geometry(scale)

    def strip(p):
        p.save()
        pen = QPen(QColor(255, 168, 60), max(1.0, 3.0 * scale))
        p.setPen(pen)
        p.setBrush(QBrush(QColor(12, 8, 5)))
        p.drawPath(shape)
        p.restore()

    bench("the eye-patch strip", strip)

    from oldskul.skull.eyetext import draw_marquee

    font = window._marquee_font(scale)

    def title(p):
        p.save()
        p.setClipPath(shape, Qt.IntersectClip)
        draw_marquee(
            p, "OldSkul Player", path, window._marquee_offset * scale, font,
            TEXT_AMBER, glow_width=font.pixelSize() * GLOW_RATIO,
            gap=font.pixelSize() * 1.5,
        )
        p.restore()

    bench("the scrolling title", title)

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
