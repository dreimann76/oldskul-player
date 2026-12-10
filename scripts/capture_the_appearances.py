"""Capture the appearance selector, as the player finds it.

    .\\.venv\\Scripts\\python.exe scripts\\capture_the_appearances.py [folder]

The pictures are the selector itself: the one the player gets by
holding the note on the skull's forehead, with one, two and three
appearances found.  They show that the selector says nothing about
what has not been found - there is no locked entry, no silhouette and
no question mark in any of them.

Nothing is shown on the desktop: the window is built and never shown,
and the dialog is composed into a picture rather than opened.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.pop("QT_QPA_PLATFORM", None)      # the real font database
# The run is silent: the music is muted at the output, so the capture
# does not make a sound on the machine that is running it.
os.environ.setdefault("OLDSKUL_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

#: The states that are captured: what has been found, and the name of
#: the picture.
STATES = (
    ("one", ("coldskul",)),
    ("two", ("coldskul", "burnskul")),
    ("three", ("coldskul", "burnskul", "thirdencounter")),
)


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.appearance_selector import AppearanceSelector
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    folder = sys.argv[1] if len(sys.argv) > 1 else "docs/images/appearances"
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    print("the pictures are written to", out.resolve())

    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
    )

    for name, found in STATES:
        window._puzzle.reset_progress()
        window._alien_unlocked = False
        for key in found:
            if key == "thirdencounter":
                window._alien_unlocked = True
            else:
                window._puzzle.mark_unlocked(key)

        selector = AppearanceSelector(window, window)
        # The dialog is laid out and painted, but it is never put on
        # the screen: the desktop is not touched.
        selector.setAttribute(Qt.WA_DontShowOnScreen, True)
        selector.show()
        app.processEvents()
        selector.adjustSize()
        selector.layout().activate()
        app.processEvents()
        picture = selector.grab()
        path = out / f"selector-{name}.png"
        picture.save(str(path))
        print(f"  selector-{name}.png   {picture.width()}x{picture.height()}")
        selector.close()

    _capture_the_note(window, out)
    window.close()
    return 0


def _capture_the_note(window, out: Path) -> None:
    """The forehead, with the note lit and with it not lit.

    The pictures are the forehead itself, so that the light on the
    note can be seen not to reach the runes beside it.
    """
    from PySide6.QtCore import QRect

    scale = window._art_scale()
    # The forehead, in source-image pixels: the note and both of the
    # runes beside it.
    crop = QRect(
        int(250 * scale), int(20 * scale),
        int((1080 - 250) * scale), int((285 - 20) * scale),
    )

    def shot(name: str) -> None:
        picture = window._render_picture()
        picture.copy(crop).save(str(out / name))
        print(f"  {name}")

    # Nothing has been found: the note is only artwork.
    window._puzzle.reset_progress()
    window._alien_unlocked = False
    window.set_relic_mode("standard")
    shot("note-inert.png")

    # Something has been found: the note carries an accent.
    window._puzzle.mark_unlocked("coldskul")
    shot("note-lit.png")

    # And under the pointer it is brighter.
    window._note_hover = True
    shot("note-hover.png")
    window._note_hover = False

    # The accent is the colour of the look the relic is wearing.
    window.set_relic_mode("coldskul")
    shot("note-lit-blizzard.png")


if __name__ == "__main__":
    sys.exit(main())
