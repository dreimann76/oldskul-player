"""Capture the Skull Relic before and after the donor jaw.

The pictures are the ones the player's own window paints - the same
paint path, the same light, the same engraving - and nothing is shown
on the desktop: the window is built and never shown, and the picture
is composed into the window's own image.

Two states are captured for each artwork:

- **dormant**, the relic as it sits;
- **awakened**, the relic awake, with the bronze darkened and the
  brow down.

The before is the master's own artwork, taken from the source assets;
the after is the artwork that ships.

    python scripts/capture_jaw_transplant.py

The figures go to docs/images/jaw-transplant/, and the awakening is
written as a short animated GIF as well, for the review.
"""

from __future__ import annotations

import os
import subprocess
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

OUT = ROOT / "docs" / "images" / "jaw-transplant"
SOURCE = (
    ROOT / "src" / "oldskul" / "skull" / "assets" / "skull_relic" / "source"
)
ORIGINAL = SOURCE / "skull_base_original.png"

#: How many pictures the awakening is made of.
FRAMES = 36

#: How long the awakening takes, in seconds.
SECONDS = 1.2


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


def awaken(window, awake: bool) -> None:
    """Wake the relic, or put it back to sleep."""
    window._relic.set_awake(awake)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])

    original = assets.load_base_image
    assets.load_base_image = _original_loader
    before = build_window()
    before_picture = paint(before)
    before_picture.save(str(OUT / "14-window-before.png"))
    print("   wrote %s" % (OUT / "14-window-before.png"))

    assets.load_base_image = original
    after = build_window()
    after_picture = paint(after)
    after_picture.save(str(OUT / "15-window-after.png"))
    print("   wrote %s" % (OUT / "15-window-after.png"))

    # The awakening, a picture at a time: the relic comes down, holds
    # for a moment, and goes back up.  The pictures are kept out of the
    # figures folder - they are steps on the way to the animation, and
    # the animation is what is worth keeping.
    import tempfile

    window = after
    step = SECONDS / float(FRAMES) / 2.0
    with tempfile.TemporaryDirectory() as scratch:
        for index in range(FRAMES):
            if index == FRAMES // 4:
                awaken(window, True)
            elif index == (3 * FRAMES) // 4:
                awaken(window, False)
            window._relic.update(step)
            picture = paint(window)
            picture.save(str(Path(scratch) / ("awakening-%02d.png" % index)))
        print("   wrote %d pictures of the awakening" % FRAMES)
        _animation(scratch)

    # the awakened relic on its own
    awaken(window, True)
    window._relic.update(2.0)
    awake_picture = paint(window)
    awake_picture.save(str(OUT / "19-window-awakened.png"))
    print("   wrote %s" % (OUT / "19-window-awakened.png"))

    # the two, side by side, and the jaw on its own
    _side_by_side(_pixels(before_picture), _pixels(after_picture))
    _jaw_pair(_pixels(before_picture), _pixels(after_picture))

    return 0


def _animation(scratch: str) -> None:
    """The awakening as an animation, for the review."""
    ffmpeg = _ffmpeg()
    if ffmpeg is None:
        print("   ffmpeg was not found, so no animation was written")
        return
    gif = OUT / "16-awakening.gif"
    subprocess.run(
        [
            str(ffmpeg), "-y", "-loglevel", "error",
            "-framerate", "12",
            "-i", str(Path(scratch) / "awakening-%02d.png"),
            "-vf", (
                "scale=420:-1:flags=lanczos,"
                "split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse"
            ),
            "-loop", "0",
            str(gif),
        ],
        check=True,
    )
    print("   wrote %s" % gif)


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


def _side_by_side(before, after) -> None:
    """The relic before and after, at the size the player draws it."""
    gap = np.full((before.shape[0], 8, 3), 90, np.uint8)
    _save("17-before-after.png",
          np.hstack([before, gap, after]))


def _jaw_pair(before, after) -> None:
    """The jaw on its own, before and after."""
    top = int(before.shape[0] * 0.83)
    left = int(before.shape[1] * 0.16)
    width = int(before.shape[1] * 0.62)
    a = before[top:before.shape[0], left:left + width]
    b = after[top:after.shape[0], left:left + width]
    gap = np.full((a.shape[0], 6, 3), 90, np.uint8)
    _save("18-jaw-before-after.png", np.hstack([a, gap, b]))


def _original_loader():
    """The master's own artwork, from the source assets."""
    from PySide6.QtGui import QImage

    image = QImage(str(ORIGINAL))
    if image.isNull():
        raise SystemExit("cannot read %s" % ORIGINAL)
    return image


def _ffmpeg():
    """The ffmpeg to write the animation with, if there is one."""
    for candidate in (
        Path(r"C:\Program Files\Shotcut\ffmpeg.exe"),
        Path(r"C:\Program Files (x86)\RemotePC Viewer\ffmpeg.exe"),
    ):
        if candidate.is_file():
            return candidate
    found = shutil_which("ffmpeg")
    return Path(found) if found else None


def shutil_which(name: str):
    from shutil import which

    return which(name)


if __name__ == "__main__":
    raise SystemExit(main())
