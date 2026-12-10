"""Capture the crown while a forehead rune is lit, for looking at.

The pictures are written to ``docs/images/rituals`` so that the light
can be looked at without playing the game: the whole relic at the size
the player draws it, and the crown itself, larger, where the
engraving can be read.

The window is built offscreen and asked to paint itself, so nothing
touches the desktop.

    python scripts/capture_crown.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

OUT = ROOT / "docs" / "images" / "rituals"

#: The crown, in the artwork's own pixels: from the left of Raidho to
#: the right of Dagaz, and from the top of the crown to the eyebrows.
CROWN = (330.0, 160.0, 990.0, 310.0)


def _capture(window, name: str, crop=None) -> None:
    """Save the window's picture, or the part of it asked for."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    picture = window.grab()
    if crop is not None:
        scale = window._art_scale()
        x, y, right, bottom = crop
        picture = picture.copy(
            int(x * scale), int(y * scale),
            int((right - x) * scale), int((bottom - y) * scale),
        )
    picture.save(str(path))
    print(f"wrote {path} ({picture.width()}x{picture.height()})")


def _light(window, rune_id: str) -> None:
    """Light one rune, the way the demonstration does."""
    from oldskul.skull.puzzle_controller import Flash

    controller = window.puzzle_controller()
    puzzle = controller.puzzle()
    colour = puzzle.colour if puzzle is not None else (0.5, 0.74, 1.0)
    controller._flashes = [
        Flash(rune_id, colour, 10.0, 1.0, 10.0),
    ]
    window.update()


def main() -> int:
    from oldskul.audio.player import AudioEngine

    QApplication.instance() or QApplication([])
    window = SkullPlayerWindow(AudioEngine(), Playlist())

    # At the size the player draws the relic.
    window.set_scale_factor(1.0)
    _light(window, "raidho")
    _capture(window, "09-the-crown-raidho-lit")

    _light(window, "dagaz")
    _capture(window, "10-the-crown-dagaz-lit")

    # And the crown itself, at the artwork's own size, where the
    # engraving can be read.  The window's largest preset is still
    # smaller than the artwork, so the picture is made at the
    # artwork's own width - one window pixel to one artwork pixel.
    geometry = window.geometry_()
    window.resize(geometry.source_width, geometry.source_height)
    window._apply_mask()
    _light(window, "raidho")
    _capture(window, "11-the-crown-raidho-lit-large", CROWN)
    _light(window, "dagaz")
    _capture(window, "12-the-crown-dagaz-lit-large", CROWN)

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
