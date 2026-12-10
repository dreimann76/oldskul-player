"""Developer command: compare the brow treatments and the emission.

Renders the **real** Skull Relic window under three variants, so the
B-style brow shadow can be seen with and without, and the corrected
brow lighting and the stronger crimson can be seen beside what they
replace:

* **A** - the current appearance.
* **B** - the same, without the B-style brow shadow.
* **C** - without the brow shadow, with the light kept off the brow's
  surfaces and the emission saturated.

It also writes a comparison sheet, and measures the finished pixels:
the colour the letterform actually ends up, and how much of the
socket's upper region has been washed with the light's own colour.

    .\\.venv\\Scripts\\python.exe scripts\\capture_brow.py
    .\\.venv\\Scripts\\python.exe scripts\\capture_brow.py --out C:\\shots
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "images" / "lighting"

#: The fixed spectrum: a bass-heavy passage.
BASS = tuple(max(0.02, 0.95 * (0.80 ** index)) for index in range(32))

#: What each variant changes. These are the relic's own options, so the
#: variants never leak into one another - each window gets its own set.
VARIANTS = (
    ("A", "the current appearance", {"hooding": 1.0}),
    ("B", "without the B-style brow shadow", {"hooding": 0.0}),
    ("C", "no shadow, light kept off the brow, emission saturated",
     {"hooding": 0.0, "emission": 0.97, "emission_floor": 0.80,
      "socket_fill": 0.62}),
)


def measure(image: QImage, letter, upper: QRect, dormant: QImage = None) -> dict:
    """What the finished picture actually looks like.

    ``letter`` is the letterform's own region and ``upper`` is the
    strip of socket that sits under the brow. The first is the
    emission; the second is where the light lands on the bronze that
    is not the letter, which is the patch the brow should be keeping
    it off.

    ``dormant`` is the same picture with the relic asleep, and it is
    what the letter's colour is measured *against*: the light's own
    colour and the bronze underneath it, so that the composited pixel
    can be said to be how much of the light and how much of the metal.
    """
    lit = []
    box = letter.boundingRect()
    for y in range(box.top(), box.bottom() + 1):
        for x in range(box.left(), box.right() + 1):
            if not letter.contains(QPoint(x, y)):
                continue
            colour = image.pixelColor(x, y)
            if colour.valueF() > 0.25:
                lit.append((colour.red(), colour.green(), colour.blue()))
    mean = [0, 0, 0]
    for rgb in lit:
        for index in range(3):
            mean[index] += rgb[index]
    count = max(1, len(lit))
    mean = [value // count for value in mean]

    mauve = 0
    total = 0
    bright = 0
    for y in range(upper.top(), upper.bottom() + 1):
        for x in range(upper.left(), upper.right() + 1):
            colour = image.pixelColor(x, y)
            r, g, b = colour.red(), colour.green(), colour.blue()
            total += 1
            if r > 90 and g < 70 and b > 20 and r - b < 90 and r - g > 60:
                mauve += 1
            if r > 60:
                bright += 1
    return {
        "mean": mean,
        "mauve": mauve,
        "bright": bright,
        "total": total,
        "dormant": dormant,
    }


def share_of_light(awake: QImage, dormant: QImage, letter, emitter: QColor):
    """How much of the letter's colour is the light and not the metal.

    The emission is laid *over* the bronze, so whatever is left of the
    bronze shows through as a warmth in the letter. The green channel
    is where that shows: the bronze has plenty of green in it and the
    light has none, so the letter's green is the metal's share of the
    colour.
    """
    box = letter.boundingRect()
    lit_green = 0
    dark_green = 0
    count = 0
    for y in range(box.top(), box.bottom() + 1):
        for x in range(box.left(), box.right() + 1):
            if not letter.contains(QPoint(x, y)):
                continue
            lit = awake.pixelColor(x, y)
            dark = dormant.pixelColor(x, y)
            if dark.green() < 20:
                continue
            lit_green += lit.green()
            dark_green += dark.green()
            count += 1
    if not count:
        return 0.0, 0.0, 0.0
    return (
        lit_green // count,
        dark_green // count,
        (lit_green / count) / (dark_green / count),
    )


def sheet(
    images: dict,
    crops: dict,
    out: Path,
    titles: dict,
) -> None:
    """Put the variants side by side, with the whole relic above them."""
    names = list(images)
    column = 300
    gap = 12
    label = 26
    full_height = int(column * images[names[0]].height() / images[names[0]].width())
    crop_height = int(column * crops[names[0]].height() / crops[names[0]].width())
    width = gap + len(names) * (column + gap)
    height = gap + label + full_height + gap + label + crop_height + gap

    canvas = QImage(width, height, QImage.Format_ARGB32)
    canvas.fill(QColor(18, 18, 22))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    font = QFont()
    font.setPointSize(9)
    painter.setFont(font)

    for index, name in enumerate(names):
        x = gap + index * (column + gap)
        painter.setPen(QColor(232, 226, 214))
        painter.drawText(
            x, gap, column, label, Qt.AlignLeft | Qt.AlignVCenter,
            f"{name} - {titles[name]}",
        )
        painter.drawImage(
            QRect(x, gap + label, column, full_height),
            images[name],
        )
        painter.setPen(QColor(232, 226, 214))
        painter.drawText(
            x, gap + label + full_height + gap, column, label,
            Qt.AlignLeft | Qt.AlignVCenter,
            "the right eye, close",
        )
        painter.drawImage(
            QRect(x, gap + label + full_height + gap + label,
                  column, crop_height),
            crops[name],
        )
    painter.end()
    canvas.save(str(out), "PNG")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--level", type=float, default=0.85)
    parser.add_argument("--pitch", type=float, default=12.0)
    parser.add_argument("--offscreen", action="store_true")
    options = parser.parse_args()

    if options.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    options.out.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.assets import eye_letterform_region, load_layout
    from oldskul.skull.spectrum import mixed_colour
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    layout = load_layout()
    theme = ThemeManager().get("classic")

    emitter = mixed_colour(list(BASS))
    print()
    print(f"  the bass's own colour is rgb{emitter.getRgb()[:3]}")

    images: dict = {}
    crops: dict = {}
    titles: dict = {}
    results: dict = {}

    # The relic asleep: the bronze the light is laid over, and what the
    # letter's colour has to be measured against.
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=theme)
    window.set_scale_factor(options.scale)
    window.show()
    app.processEvents()
    for _ in range(4):
        window.grab()
        app.processEvents()
    dormant = window.grab().toImage()
    dormant_scale = window._art_scale()
    dormant_letter = window._renderer._letterform_region(
        "right", dormant_scale
    )
    window.close()

    for name, title, changes in VARIANTS:
        engine = AudioEngine()
        window = SkullPlayerWindow(engine, Playlist(), theme=theme)
        window.set_scale_factor(options.scale)
        window.show()
        window.set_spectrum(list(BASS))
        window.set_channel_levels([options.level, options.level])
        window.set_relic_awakened(1.0)
        window._relic.options.pitch = options.pitch
        for key, value in changes.items():
            setattr(window._relic.options, key, value)
        app.processEvents()
        for _ in range(4):
            window.grab()
            app.processEvents()
        image = window.grab().toImage()

        scale = window._art_scale()
        image.save(str(options.out / f"brow-{name}.png"), "PNG")
        for eye in ("left", "right"):
            box = layout.regions[f"eye_{eye}_mask"].bounding_box()
            crop = image.copy(
                QRect(
                    int((box[0] - 40) * scale),
                    int((box[1] - 40) * scale),
                    int((box[2] - box[0] + 80) * scale),
                    int((box[3] - box[1] + 80) * scale),
                )
            ).scaled(
                480, 480, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
            )
            canvas = QImage(crop.size(), QImage.Format_ARGB32)
            canvas.fill(QColor(16, 16, 20))
            painter = QPainter(canvas)
            painter.drawImage(0, 0, crop)
            painter.end()
            canvas.save(
                str(options.out / f"brow-{name}-{eye}.png"), "PNG"
            )
            if eye == "right":
                crops[name] = crop

        images[name] = image
        titles[name] = title

        # The letterform's own pixels, and the strip of socket that
        # sits under the brow.
        letter = window._renderer._letterform_region("right", scale)
        socket = layout.regions["eye_right_mask"].bounding_box()
        results[name] = measure(
            image,
            letter,
            QRect(
                int(socket[0] * scale), int(socket[1] * scale),
                int((socket[2] - socket[0]) * scale),
                int((socket[3] - socket[1]) * 0.28 * scale),
            ),
        )
        print(f"  wrote the {name} renders")
        window.close()

    sheet(images, crops, options.out / "brow-comparison.png", titles)

    print()
    print("  the letterform's own colour, and the socket under the brow:")
    for name, _, _ in VARIANTS:
        result = results[name]
        r, g, b = result["mean"]
        lit_green, dark_green, share = share_of_light(
            images[name], dormant, dormant_letter, emitter
        )
        print(
            f"    {name}: rgb({r}, {g}, {b}) on the letter"
            f"   |   the bronze's green is {share * 100:.0f}% of what it was"
            f" ({dark_green} -> {lit_green})"
            f"   |   {result['bright']}/{result['total']} px lit under the"
            f" brow, {result['mauve']} of them mauve"
        )

    print()
    print(f"wrote {options.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
