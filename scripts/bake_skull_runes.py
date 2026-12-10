"""Bake the relic's runes into masks.

The skull's engravings are cut with thin, angular Elder Futhark
letters - the same hand as the runes already in the artwork.  They are
drawn here from the system font and saved as masks, so the player
never depends on that font being installed.

Run it from the project root:

    python scripts/bake_skull_runes.py

Each mask is the rune's ink on a transparent ground, cropped tight, so
the player can scale it to any size.
"""

from __future__ import annotations

import os
import sys

os.environ.pop("QT_QPA_PLATFORM", None)

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication

#: The runes the relic engraves, and the letters they stand for.
RUNES = (
    ("othala", "ᛟ"),
    ("laguz", "ᛚ"),
    ("dagaz", "ᛞ"),
    ("sowilo", "ᛊ"),
    ("kaunan", "ᚲ"),
    ("uruz", "ᚢ"),
    ("raidho", "ᚱ"),
)

#: The font the letters are cut from.
FONT = "MS Gothic"

#: How large the letters are drawn before they are cropped.
SIZE = 400

#: Where the masks are written.
OUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "src",
    "oldskul",
    "skull",
    "assets",
    "skull_relic",
    "runes",
)


def ink_box(image: QImage) -> QRect:
    """The box the ink of a rune occupies."""
    left, top = image.width(), image.height()
    right = bottom = 0
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 127:
                left = min(left, x)
                top = min(top, y)
                right = max(right, x)
                bottom = max(bottom, y)
    if right < left:
        return QRect()
    return QRect(left, top, right - left + 1, bottom - top + 1)


def render(char: str) -> QImage:
    """A rune, drawn large on a transparent ground."""
    canvas = QImage(SIZE * 2, SIZE * 2, QImage.Format_ARGB32)
    canvas.fill(QColor(0, 0, 0, 0))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.TextAntialiasing, True)
    painter.setFont(QFont(FONT, SIZE))
    painter.setPen(QColor(255, 255, 255))
    painter.drawText(SIZE // 2, SIZE + SIZE // 4, char)
    painter.end()
    return canvas


def main() -> int:
    app = QApplication.instance() or QApplication([])
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, char in RUNES:
        canvas = render(char)
        box = ink_box(canvas)
        if box.isEmpty():
            print(f"{name}: nothing drawn", file=sys.stderr)
            return 1
        mask = canvas.copy(box)
        path = os.path.join(OUT_DIR, f"{name}.png")
        mask.save(path, "PNG")
        print(f"{name}: {mask.width()}x{mask.height()} -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
