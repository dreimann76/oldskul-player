"""Capture the Skull Relic before and after the donor crown Dagaz.

The pictures are the ones the player's own window paints - the same
paint path, the same light, the same artwork - and nothing is shown on
the desktop: the window is built and never shown, and the picture is
composed into the window's own image.

Two states are captured for each artwork:

- **dormant**, the relic as it sits;
- **awakened**, the relic awake, with the bronze darkened and the brow
  down.

The before is the artwork as it was before the crown transplant - the
approved jaw composite, with the master's own A-like rune in the
crown; the after is the artwork that ships, with the donor's Dagaz.

    python scripts/capture_crown_transplant.py

The figures go to docs/images/crown-transplant/.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull import assets  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402
from oldskul.ui.theme_manager import ThemeManager  # noqa: E402

OUT = ROOT / "docs" / "images" / "crown-transplant"
SOURCE = (
    ROOT / "src" / "oldskul" / "skull" / "assets" / "skull_relic" / "source"
)
BEFORE = SOURCE / "skull_base_jaw.png"


def build_window():
    """A skull window, built and never shown."""
    theme = ThemeManager().get("classic")
    window = SkullPlayerWindow(AudioEngine(), Playlist(), theme=theme)
    if not window.is_ready():
        raise SystemExit("skull interface unavailable: %s" % window.load_error())
    return window


def paint(window) -> object:
    """One picture, the way the window's own paint does."""
    picture = window._picture_image()
    picture.fill(0)
    painter = QPainter(picture)
    window._paint_relic(painter)
    painter.end()
    return picture


def _pixels(picture):
    """A picture as an RGB array, top row first."""
    rgba = picture.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = rgba.width(), rgba.height()
    data = np.frombuffer(bytes(rgba.constBits()), dtype=np.uint8)
    return data.reshape(height, rgba.bytesPerLine() // 4, 4)[:, :width, :3].copy()


def _save(name: str, array) -> None:
    import cv2

    cv2.imwrite(str(OUT / name), array[:, :, ::-1])
    print("   wrote %s" % (OUT / name))


def _before_loader():
    """The artwork as it was before the crown transplant."""
    image = QImage(str(BEFORE))
    if image.isNull():
        raise SystemExit("cannot read %s" % BEFORE)
    return image


def _capture(label: str, loader) -> dict:
    """The relic in both of its states, as the window paints it."""
    assets.load_base_image = loader
    window = build_window()

    dormant = _pixels(paint(window))
    _save("01-%s-dormant.png" % label, dormant)

    window._relic.set_awake(True)
    window._relic.update(2.0)
    awakened = _pixels(paint(window))
    _save("02-%s-awakened.png" % label, awakened)

    return {"dormant": dormant, "awakened": awakened}


def _pair(before, after, name: str, gap: int = 8) -> None:
    """Two pictures, side by side."""
    separator = np.full((before.shape[0], gap, 3), 90, np.uint8)
    _save(name, np.hstack([before, separator, after]))


def _crown(picture):
    """The crown, as the player draws it.

    The crown is in the upper right of the relic, and the player draws
    it small - so the crop is taken out of the picture as it is drawn,
    not out of the artwork.
    """
    height, width = picture.shape[:2]
    top = int(height * 0.03)
    left = int(width * 0.58)
    return picture[top:top + int(height * 0.22), left:left + int(width * 0.30)]


def _zoom(picture, factor: int = 3):
    import cv2

    return cv2.resize(picture, (picture.shape[1] * factor,
                                 picture.shape[0] * factor),
                      interpolation=cv2.INTER_NEAREST)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])

    original_loader = assets.load_base_image

    before = _capture("before", _before_loader)
    after = _capture("after", original_loader)

    assets.load_base_image = original_loader

    for state in ("dormant", "awakened"):
        _pair(before[state], after[state], "03-%s-before-after.png" % state)

    # The crown on its own, at the size the player draws it, and
    # enlarged.
    for state in ("dormant", "awakened"):
        _pair(_crown(before[state]), _crown(after[state]),
              "04-%s-crown-before-after.png" % state)

    _pair(_zoom(_crown(before["dormant"])), _zoom(_crown(after["dormant"])),
          "05-crown-close-up.png")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
