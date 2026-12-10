"""Developer command: derive the Skull Relic mask assets.

Produces the files under ``src/oldskul/skull/assets/skull_relic/``:

``derived/skull_silhouette.png``
    The artwork's alpha channel as a white-on-transparent silhouette.
    Used for the window's hit area and for shape inspection.

``masks/eye_left.png`` / ``masks/eye_right.png``
    The eye recesses: the eye ellipse from ``skull_layout.json``
    intersected with the artwork's dark, unlit pixels. These are the
    areas that glow when audio is playing.

The source artwork is never modified.

    .\\.venv\\Scripts\\python.exe scripts\\derive_skull_assets.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402

from oldskul.skull.assets import (  # noqa: E402
    asset_dir,
    load_base_image,
    load_layout,
)

#: A pixel counts as "unlit recess" below this brightness.
RECESS_MAX = 70


def save_silhouette(image: QImage, target: Path) -> None:
    """The artwork's alpha channel as a solid silhouette."""
    alpha = image.convertToFormat(QImage.Format_Alpha8)
    out = QImage(image.size(), QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    painter.drawImage(0, 0, alpha)
    painter.end()
    target.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(target), "PNG")
    print(f"wrote {target}")


def save_eye_mask(image: QImage, region, target: Path) -> None:
    """The dark recess inside an eye ellipse, as a mask."""
    width, height = image.width(), image.height()
    rgb = image.convertToFormat(QImage.Format_RGB32)
    data = bytes(rgb.constBits())

    (cx, cy), (rx, ry) = region.points
    out = QImage(width, height, QImage.Format_ARGB32)
    out.fill(Qt.transparent)

    painter = QPainter(out)
    # drawPoint() paints with the *pen*, not the brush.
    painter.setPen(QColor(255, 255, 255))
    for y in range(max(int(cy - ry), 0), min(int(cy + ry) + 1, height)):
        for x in range(max(int(cx - rx), 0), min(int(cx + rx) + 1, width)):
            # Inside the ellipse?
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 > 1.0:
                continue
            offset = (y * width + x) * 4
            r, g, b = data[offset + 2], data[offset + 1], data[offset]
            if (r + g + b) / 3 <= RECESS_MAX:
                painter.drawPoint(x, y)
    painter.end()

    target.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(target), "PNG")
    print(f"wrote {target}")


def save_eye_letterform(image: QImage, region, target: Path) -> None:
    """The bright letterform inside an eye ellipse, as a mask.

    The right eye's S is a bronze letterform on a dark ground. This
    picks out the strokes, so the spectrum can be drawn into the shape
    of the letter rather than over the whole socket.

    A pixel has to be bright *and have bright neighbours* to count.
    The socket's own rim is a bright line along the edge of the hollow,
    and it is not a letter: without this it was painted as if it were
    part of one, and it showed as a thin line of colour running along
    the socket's edge. A letter is a stroke with some body to it.
    """
    width, height = image.width(), image.height()
    rgb = image.convertToFormat(QImage.Format_RGB32)
    data = bytes(rgb.constBits())

    (cx, cy), (rx, ry) = region.points
    out = QImage(width, height, QImage.Format_ARGB32)
    out.fill(Qt.transparent)

    # The brightness of the whole picture, so that a pixel's
    # neighbours can be looked at without going back to the image.
    lightness = bytearray(width * height)
    for y in range(height):
        row = y * width * 4
        for x in range(width):
            offset = row + x * 4
            r, g, b = data[offset + 2], data[offset + 1], data[offset]
            lightness[y * width + x] = (r + g + b) // 3

    painter = QPainter(out)
    # drawPoint() paints with the *pen*, not the brush.
    painter.setPen(QColor(255, 255, 255))
    for y in range(max(int(cy - ry), 0), min(int(cy + ry) + 1, height)):
        for x in range(max(int(cx - rx), 0), min(int(cx + rx) + 1, width)):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 > 1.0:
                continue
            if lightness[y * width + x] <= RECESS_MAX:
                continue
            # The neighbourhood has to be lit as well, so that a line
            # along the edge of the hollow is not taken for a stroke.
            body = True
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if nx < 0 or ny < 0 or nx >= width or ny >= height:
                        continue
                    if lightness[ny * width + nx] <= RECESS_MAX:
                        body = False
                        break
                if not body:
                    break
            if body:
                painter.drawPoint(x, y)
    painter.end()

    target.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(target), "PNG")
    print(f"wrote {target}")


def save_nasal_cavity(image, seed, target: Path) -> None:
    """The nasal cavity: the dark opening and the lip just inside it.

    The cavity is worked out by growing through the artwork's own dark
    pixels from the aperture's centre, so it follows the artwork's
    shape rather than a shape of our own. It is derived once and kept,
    because the artwork does not change and the derivation is not free.
    """
    import json

    from oldskul.skull import receiving

    cavity = receiving.nasal_cavity(image, seed)
    if cavity is None:
        print(f"no nasal cavity was found at {seed}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    # The mask is saved as an ordinary image with the cavity in its
    # alpha, so that it is a PNG anyone can look at.
    cavity.mask.convertToFormat(QImage.Format_ARGB32).save(
        str(target), "PNG"
    )
    meta = {
        "box": list(cavity.box),
        "left": list(cavity.left),
        "right": list(cavity.right),
        "septum": [list(row) for row in cavity.septum],
    }
    target.with_suffix(".json").write_text(
        json.dumps(meta, indent=2) + "\n", "utf-8"
    )
    print(f"wrote {target}")


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    image = load_base_image()
    geometry = load_layout()
    root = asset_dir()

    save_silhouette(image, root / "derived" / "skull_silhouette.png")

    # The layout names each eye's mask file, so the derived assets and
    # the geometry cannot drift apart.
    for eye, spec in geometry.eye_masks.items():
        filename = spec.get("file")
        if not filename:
            continue
        region = geometry.region(spec["region"])
        save_eye_mask(image, region, root / filename)

        # An eye may also name the letterform inside it - the shape the
        # spectrum is drawn into.
        letterform = spec.get("letterform")
        if letterform:
            save_eye_letterform(
                image, region, root / letterform
            )

    # The nasal cavity: the hole in the middle of the face that the
    # two eyes light through the sinuses. Its seed is the aperture's
    # centre, which is inside the cavity.
    aperture = geometry.regions.get("nasal_aperture")
    if aperture is not None:
        (cx, cy), (_rx, _ry) = aperture.points
        save_nasal_cavity(
            image, (int(cx), int(cy)),
            root / "derived" / "nasal_cavity.png",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
