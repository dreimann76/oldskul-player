"""Put the relic's looks side by side, for looking at.

    .\\.venv\\Scripts\\python.exe scripts\\compare_the_looks.py [folder]

The four looks are captured by ``scripts/capture_the_modes.py``; this
puts them on one picture, so that they can be compared with each other
rather than one at a time.

The platform is the real one, so that the labels are drawn with real
fonts.  Nothing is shown on the desktop: the picture is composed in
memory and written out.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.pop("QT_QPA_PLATFORM", None)      # the real font database
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

#: The pictures, and what they are.
LOOKS = (
    ("look-standard.png", "Standard"),
    ("look-blizzard.png", "ColdSkul - Blizzard"),
    ("look-inferno.png", "BurnSkul - Inferno"),
    ("look-alien.png", "AlienSkul"),
)


def main() -> int:
    app = QApplication.instance() or QApplication([])

    folder = Path(
        sys.argv[1] if len(sys.argv) > 1
        else Path(os.environ.get("TEMP", ".")) / "oldskul-modes"
    )
    if not folder.is_dir():
        print(f"There are no pictures at {folder}")
        return 1

    pictures = []
    for name, label in LOOKS:
        path = folder / name
        if not path.is_file():
            print(f"There is no picture at {path}")
            return 1
        pictures.append((QImage(str(path)), label))

    size = 540
    margin = 12
    caption = 34
    width = size * 2 + margin * 3
    height = size * 2 + margin * 3 + caption * 2

    out = QImage(width, height, QImage.Format_RGB32)
    out.fill(0x20)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.Antialiasing, True)
    font = QFont()
    font.setPointSize(13)
    painter.setFont(font)

    for index, (picture, label) in enumerate(pictures):
        column = index % 2
        row = index // 2
        x = margin + column * (size + margin)
        y = margin + row * (size + margin + caption)
        painter.drawImage(x, y, picture.scaled(
            size, size,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        ))
        painter.setPen(0xE0E0E0)
        painter.drawText(x, y + size + caption - 8, label)

    painter.end()
    target = folder / "the-looks-compared.png"
    out.save(str(target), "PNG")
    print("the comparison is at", target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
