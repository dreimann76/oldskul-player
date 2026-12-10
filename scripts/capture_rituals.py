"""Capture the ritual's light, for looking at.

The pictures are written to ``docs/images/rituals`` so that the light
can be looked at without playing the game: the sweep, a rune lit by
the demonstration, the forehead runes, and the end of a ritual.

The window is built offscreen and asked to paint itself, so nothing
touches the desktop.

    python scripts/capture_rituals.py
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
from oldskul.skull.puzzle_controller import State  # noqa: E402
from oldskul.skull.rune_regions import by_id  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

OUT = ROOT / "docs" / "images" / "rituals"


def _capture(window, name: str) -> None:
    """Save what the window is showing."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    window.grab().save(str(path))
    print(f"wrote {path}")


def _step_to(window, state, limit=200):
    """Step the window's clock until the ritual reaches a state."""
    for _ in range(limit):
        window._advance_puzzle(0.05)
        if window.puzzle_controller().state() == state:
            return True
    return False


def main() -> int:
    from oldskul.audio.player import AudioEngine

    app = QApplication.instance() or QApplication([])
    window = SkullPlayerWindow(AudioEngine(), Playlist())
    window.set_scale_factor(1.5)

    # 1. The relic as it is, with nothing lit.
    _capture(window, "01-the-relic")

    # 2. The sweep that opens a ritual.
    window.puzzle_controller().start_puzzle("coldskul")
    window._advance_puzzle(0.9)
    _capture(window, "02-the-sweep")

    # 3. A jaw rune lit by the demonstration.
    _step_to(window, State.AWAITING)
    window.puzzle_controller().press("jaw2")
    _capture(window, "03-a-jaw-rune-lit")

    # 4. The forehead runes, which are the last stage of ColdSkul.
    window.puzzle_controller().jump_to_stage(2)
    _step_to(window, State.AWAITING)
    window.puzzle_controller().press("raidho")
    _capture(window, "04-a-forehead-rune-lit")

    # 4b. The donor's Dagaz on the crown, which is drawn in light.
    window.puzzle_controller().press("dagaz")
    _capture(window, "04b-the-crowns-dagaz-lit")

    # 5. The end of a ritual: the whole word alight.
    window.puzzle_controller().preview_completion()
    _capture(window, "05-the-end-of-a-ritual")

    # 6. BurnSkul's light, which is warmer.
    window.puzzle_controller().cancel()
    window.puzzle_controller().start_puzzle("burnskul")
    window._advance_puzzle(0.9)
    _capture(window, "06-the-ember-sweep")
    _step_to(window, State.AWAITING)
    window.puzzle_controller().press("jaw6")
    _capture(window, "07-an-ember-rune-lit")

    # 8. The pointer's glimmer, for comparison.
    window.puzzle_controller().cancel()
    from PySide6.QtCore import QPoint

    rune = by_id("jaw4")
    scale = window._art_scale()
    window._puzzle_lighting.set_hover("jaw4")
    window._rune_at(QPoint(int(rune.centre[0] * scale), int(rune.centre[1] * scale)))
    window.update()
    _capture(window, "08-the-pointers-glimmer")

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
