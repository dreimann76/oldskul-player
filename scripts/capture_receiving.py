"""Developer command: the light's receiving geometry.

Draws the **diagnostic map** - the artwork with the surfaces each eye
can light laid over it, the surfaces the brow is in front of shaded
as blocked, and the letterforms marked as the only emitting surfaces
- and renders the awakened relic through the real paint path so the
map and the picture can be seen together.

    .\\.venv\\Scripts\\python.exe scripts\\capture_receiving.py
    .\\.venv\\Scripts\\python.exe scripts\\capture_receiving.py --out C:\\shots
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygon,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "images" / "lighting"

#: The fixed spectrum: a bass-heavy passage.
BASS = tuple(max(0.02, 0.95 * (0.80 ** index)) for index in range(32))

#: The colours the map uses. The eyes are the two channels, so they
#: are the two ends of the same spectrum.
LEFT_COLOUR = QColor(0, 210, 255)
RIGHT_COLOUR = QColor(255, 70, 210)
BLOCKED_COLOUR = QColor(70, 10, 20)
EMITTING_COLOUR = QColor(255, 245, 220)


def blocked_path(brow) -> QPainterPath:
    """The shape of the brow's own mass, from its crease upwards."""
    columns = brow.columns
    path = QPainterPath()
    path.moveTo(columns[0], 0)
    for x in columns:
        path.lineTo(x, int(brow.crease(x) or 0))
    path.lineTo(columns[-1], 0)
    path.closeSubpath()
    return path


def diagnostic_map(layout, brow_of, out: Path) -> None:
    """The map of what can receive what."""
    from oldskul.skull.assets import load_base_image, load_eye_letterform
    from oldskul.skull.renderer import region_path

    image = load_base_image().copy()
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing, True)

    # The artwork, dimmed, so the map is what is being looked at.
    painter.fillRect(image.rect(), QColor(0, 0, 0, 120))

    for eye, colour in (("left", LEFT_COLOUR), ("right", RIGHT_COLOUR)):
        brow = brow_of(eye)
        if not brow.columns:
            continue
        # The surfaces this eye's light can reach: the socket it sits
        # in and the brow above it.
        area = QPainterPath()
        area.addPath(region_path(layout.regions[f"eye_{eye}_mask"], 1.0))
        area.addPath(region_path(layout.regions[f"brow_{eye}"], 1.0))
        area = area.simplified()

        painter.setClipPath(area)
        painter.fillPath(area, QBrush(QColor(colour.red(), colour.green(),
                                            colour.blue(), 70)))
        # The brow's own mass, which is in front of the socket and is
        # in the way.
        painter.fillPath(
            blocked_path(brow),
            QBrush(QColor(BLOCKED_COLOUR.red(), BLOCKED_COLOUR.green(),
                          BLOCKED_COLOUR.blue(), 235)),
        )
        painter.setClipping(False)

        # The crease itself, so the boundary can be seen.
        painter.setPen(QPen(colour, 3))
        previous = None
        for x in brow.columns:
            point = QPoint(x, int(brow.crease(x) or 0))
            if previous is not None:
                painter.drawLine(previous, point)
            previous = point

    # The nasal opening, which is lit by both eyes through the skull.
    aperture = layout.regions.get("nasal_aperture")
    if aperture is not None:
        painter.setPen(QPen(QColor(255, 220, 90), 4))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(region_path(aperture, 1.0))

    painter.end()

    # The letterforms: the only surfaces the light leaves from. Each
    # is tinted on its own, so that the shape's own edge is kept, and
    # the brow is taken off it - the socket's ellipse reaches up into
    # the brow, and the brow is not part of the letter.
    for eye in ("left", "right"):
        shape = load_eye_letterform(eye)
        brow = brow_of(eye)
        if shape is None or not brow.columns:
            continue
        tint = QImage(shape.size(), QImage.Format_ARGB32)
        tint.fill(EMITTING_COLOUR)
        shaper = QPainter(tint)
        shaper.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        shaper.drawImage(0, 0, shape)
        shaper.end()

        # The brow's own mass, as a mask to take off the letter.
        shade = QImage(shape.size(), QImage.Format_ARGB32)
        shade.fill(Qt.transparent)
        shaper = QPainter(shade)
        shaper.setPen(QPen(QColor(255, 255, 255)))
        shaper.setBrush(QBrush(QColor(255, 255, 255)))
        shaper.drawPath(blocked_path(brow))
        shaper.end()
        shaper = QPainter(tint)
        shaper.setCompositionMode(QPainter.CompositionMode_DestinationOut)
        shaper.drawImage(0, 0, shade)
        shaper.end()

        painter = QPainter(image)
        painter.drawImage(0, 0, tint)
        painter.end()

    # A legend, on a panel of its own.
    legend = QImage(image.width(), 96, QImage.Format_ARGB32)
    legend.fill(QColor(18, 18, 22))
    pen = QPainter(legend)
    pen.setFont(QFont())
    for index, (colour, text) in enumerate((
        (LEFT_COLOUR, "the O's light - the left channel"),
        (RIGHT_COLOUR, "the S's light - the right channel"),
        (EMITTING_COLOUR, "the emitting surface: the letterform"),
        (BLOCKED_COLOUR, "the brow's own mass: nothing gets past it"),
        (QColor(255, 220, 90), "the nasal opening: lit from both eyes"),
    )):
        y = 8 + index * 18
        pen.setPen(QPen(colour, 3))
        pen.drawLine(12, y + 8, 40, y + 8)
        pen.setPen(QColor(232, 226, 214))
        pen.drawText(50, y + 13, text)
    pen.end()

    sheet = QImage(image.width(), image.height() + legend.height(),
                   QImage.Format_ARGB32)
    sheet.fill(QColor(18, 18, 22))
    painter = QPainter(sheet)
    painter.drawImage(0, 0, image)
    painter.drawImage(0, image.height(), legend)
    painter.end()
    sheet.save(str(out), "PNG")


def render_awakened(scale: float, level: float, pitch: float):
    """The real window, awake and playing."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    theme = ThemeManager().get("classic")
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=theme)
    window.set_scale_factor(scale)
    window.show()
    window.set_spectrum(list(BASS))
    window.set_channel_levels([level, level])
    window.set_relic_awakened(1.0)
    window._relic.options.pitch = pitch
    app = QApplication.instance()
    for _ in range(4):
        window.grab()
        app.processEvents()
    image = window.grab().toImage()
    window.close()
    return image


def comparison(before: Path, after: Path, out: Path, layout) -> None:
    """The two implementations, side by side.

    The top row is the whole relic; the bottom row is the socket's
    upper corner, where the light used to reach the wrong side of the
    brow.
    """
    first = QImage(str(before))
    second = QImage(str(after))
    if first.isNull() or second.isNull():
        return

    column = 460
    gap = 10
    label = 26
    full_height = int(column * first.height() / first.width())
    box = layout.regions["eye_left_mask"].bounding_box()
    scale = 0.38109756097560976
    crop_box = QRect(
        int((box[0] - 30) * scale), int((box[1] - 30) * scale),
        int((box[2] - box[0] + 60) * scale),
        int((box[3] - box[1] + 60) * scale),
    )
    crop = first.copy(crop_box)
    crop_height = int(column * crop.height() / crop.width())

    width = gap + 2 * (column + gap)
    height = gap + label + full_height + gap + label + crop_height + gap
    canvas = QImage(width, height, QImage.Format_ARGB32)
    canvas.fill(QColor(18, 18, 22))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    font = QFont()
    font.setPointSize(9)
    painter.setFont(font)

    for index, (source, title) in enumerate((
        (first, "before: the light reaching the wrong side of the brow"),
        (second, "after: the brow is in front of the socket"),
    )):
        x = gap + index * (column + gap)
        painter.setPen(QColor(232, 226, 214))
        painter.drawText(x, gap, column, label,
                         Qt.AlignLeft | Qt.AlignVCenter, title)
        painter.drawImage(QRect(x, gap + label, column, full_height), source)
        painter.setPen(QColor(232, 226, 214))
        painter.drawText(x, gap + label + full_height + gap, column, label,
                         Qt.AlignLeft | Qt.AlignVCenter, "the O's socket")
        zoom = source.copy(crop_box).scaled(
            column, crop_height, Qt.IgnoreAspectRatio,
            Qt.SmoothTransformation,
        )
        painter.drawImage(QRect(x, gap + label + full_height + gap + label,
                                column, crop_height), zoom)
    painter.end()
    canvas.save(str(out), "PNG")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--name", default="receiving")
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--level", type=float, default=0.85)
    parser.add_argument("--pitch", type=float, default=12.0)
    parser.add_argument("--offscreen", action="store_true")
    options = parser.parse_args()

    if options.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    options.out.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])

    from oldskul.skull.assets import load_layout
    from oldskul.skull.receiving import Brow

    layout = load_layout()
    brows = {eye: Brow(eye) for eye in ("left", "right")}

    diagnostic_map(layout, lambda eye: brows[eye],
                   options.out / f"{options.name}-map.png")

    image = render_awakened(options.scale, options.level, options.pitch)
    image.save(str(options.out / f"{options.name}-after.png"), "PNG")
    for eye in ("left", "right"):
        box = layout.regions[f"eye_{eye}_mask"].bounding_box()
        scale = 0.38109756097560976
        image.copy(
            QRect(
                int((box[0] - 40) * scale),
                int((box[1] - 40) * scale),
                int((box[2] - box[0] + 80) * scale),
                int((box[3] - box[1] + 80) * scale),
            )
        ).scaled(480, 480, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).save(
            str(options.out / f"{options.name}-after-{eye}.png"), "PNG"
        )

    print()
    print(f"wrote {options.out / f'{options.name}-map.png'}")
    print(f"wrote {options.out / f'{options.name}-after.png'}")

    before = options.out / f"{options.name}-before.png"
    if before.is_file():
        comparison(before, options.out / f"{options.name}-after.png",
                   options.out / f"{options.name}-comparison.png", layout)
        print(f"wrote {options.out / f'{options.name}-comparison.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
