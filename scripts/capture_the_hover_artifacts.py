"""Capture the two hover artifacts, before and after the fix.

The pointer leaving the skull is the interesting moment: whatever the
pointer was over is not under it any more, and everything that says
"the pointer is here" has to be put away.

The pictures are the window's own - the same paint path the recorder
takes - and the window is never shown.

Run it with::

    .\\.venv\\Scripts\\python.exe scripts\\capture_the_hover_artifacts.py [folder]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.pop("QT_QPA_PLATFORM", None)      # the real font database
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

#: The controls the pointer is put over, and what they are called.
CONTROLS = (
    ("control_volume", "the volume knob"),
    ("control_play_pause", "the transport button"),
)


def _paint(window, path: Path) -> None:
    """Compose one picture, the way the window's own paint does."""
    picture = window._picture_image()
    painter = QPainter(picture)
    window._paint_relic(painter)
    painter.end()
    picture.save(str(path))


def _hover(window, control: str) -> None:
    """Put the pointer over a control, the way a mouse move does."""
    window._hovered = control


def _leave(window) -> None:
    """The pointer has left the skull."""
    window.leaveEvent(QEvent(QEvent.Leave))


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    folder = sys.argv[1] if len(sys.argv) > 1 else "captures"
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    print("the pictures are written to", out.resolve())

    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
        framing="close-up",
    )
    window.resize(1080, 1080)

    _paint(window, out / "hover-00-resting.png")
    print("  hover-00-resting.png")

    for control, name in CONTROLS:
        tag = control.replace("control_", "")
        _hover(window, control)
        _paint(window, out / f"hover-{tag}-01-hovered.png")
        print(f"  hover-{tag}-01-hovered.png  ({name})")

        # The pointer leaves.  Whatever the pointer was over is not
        # under it any more.
        _leave(window)
        _paint(window, out / f"hover-{tag}-02-after-leaving.png")
        print(f"  hover-{tag}-02-after-leaving.png  ({name})")

        # The difference between the resting picture and this one is
        # the artifact: what is still lit that should not be.
        resting = QImage(out / "hover-00-resting.png")
        after = QImage(out / f"hover-{tag}-02-after-leaving.png")
        lit = sum(
            1
            for y in range(0, resting.height(), 2)
            for x in range(0, resting.width(), 2)
            if resting.pixelColor(x, y) != after.pixelColor(x, y)
        )
        print(f"    {lit} sampled pixels are still lit after the pointer left")
        _hover(window, None)

    return 0


if __name__ == "__main__":
    sys.exit(main())
