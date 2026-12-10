"""Capture the Release 1 ritual balancing, for looking at.

The pictures are written to ``docs/images/flames``:

* BurnSkul's reading stage - the four runes shown from the left, the
  four lit together at their own levels, and the answer going in from
  the dimmest to the brightest;
* BurnSkul's first stage - the old one, which finished by itself, and
  the new one, which waits;
* the ColdSkul hint - the leftmost rune lit in an icy cyan.

Everything is at the size the player sees the relic at, and the
window is built offscreen, so nothing touches the desktop.

    python scripts/capture_the_flames.py
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.puzzle_controller import State  # noqa: E402
from oldskul.skull.puzzles import (  # noqa: E402
    PUZZLES,
    Puzzle,
    Stage,
)
from oldskul.skull.rune_regions import by_id  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

OUT = ROOT / "docs" / "images" / "flames"
ARTWORK = (
    ROOT / "src" / "oldskul" / "skull" / "assets" / "skull_relic" / "skull_base.png"
)

#: The BurnSkul that was shipped before this increment: its first
#: stage was a stage the player only watched.
OLD_BURN_SKUL = Puzzle(
    key="the-old-burnskul",
    name="BurnSkul - The Ember Ritual",
    initiator="jaw7",
    initiator_logical=7,
    colour=(1.00, 0.28, 0.18),
    sweep_left_to_right=False,
    stages=(
        Stage(
            name="The Hidden Ember",
            clue=("jaw6", "jaw3", "jaw5", "jaw2"),
            clue_kind="jaw",
            input_kind="jaw",
            awaits_input=False,
        ),
        Stage(
            name="The Reversal",
            clue=("jaw6", "jaw3", "jaw5", "jaw2"),
            reverse=True,
            clue_kind="jaw",
            input_kind="jaw",
        ),
        Stage(
            name="The Twin Seal",
            clue=("raidho", "dagaz", "dagaz", "raidho"),
            clue_kind="forehead",
            input_kind="jaw",
            mapping={"raidho": "jaw2", "dagaz": "jaw7"},
        ),
    ),
)


def _capture(window, name: str) -> None:
    """Save what the window is showing."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    window.grab().save(str(path))
    print(f"wrote {path}")


def _step_to(window, state, limit=400):
    """Step the window's clock until the ritual reaches a state."""
    for _ in range(limit):
        window._advance_puzzle(0.02)
        if window.puzzle_controller().state() == state:
            return True
    return False


def _step_until(window, test, limit=400):
    """Step the window's clock until something is true."""
    for _ in range(limit):
        window._advance_puzzle(0.02)
        if test(window):
            return True
    return False


def _rune_point(window, rune_id):
    """The window-space centre of a rune."""
    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x, y = rune.centre
    return QPoint(int(x * scale), int(y * scale))


def _tap(window, rune_id) -> None:
    """Press a rune and let go again, without holding it."""
    point = _rune_point(window, rune_id)
    window.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    ))
    window.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    ))


def main() -> int:
    from oldskul.audio.player import AudioEngine

    app = QApplication.instance() or QApplication([])
    window = SkullPlayerWindow(AudioEngine(), Playlist())

    before = hashlib.sha256(ARTWORK.read_bytes()).hexdigest()

    # ---- BurnSkul's first stage, before and after -----------------------
    PUZZLES["the-old-burnskul"] = OLD_BURN_SKUL
    try:
        window.puzzle_controller().start_puzzle("the-old-burnskul")
        # The old first stage finished by itself, so the ritual is
        # already showing the **second** stage's clue, and nothing has
        # been entered.
        _step_until(
            window,
            lambda w: (
                w.puzzle_controller().stage_index() == 1
                and w.puzzle_controller().state() == State.CLUE
            ),
        )
        _capture(window, "01-burnskul-stage1-before-it-finished-by-itself")
        print(
            "  the old ritual, with nothing entered: "
            f"{window.puzzle_controller().describe()}"
        )
        window.puzzle_controller().cancel()

        window.puzzle_controller().start_puzzle("burnskul")
        _step_to(window, State.AWAITING)
        _capture(window, "02-burnskul-stage1-now-it-waits-for-an-answer")
        print(
            "  the new ritual, with nothing entered: "
            f"{window.puzzle_controller().describe()}"
        )
        window.puzzle_controller().cancel()
    finally:
        del PUZZLES["the-old-burnskul"]

    # ---- The band that runs backwards -----------------------------------
    window.puzzle_controller().start_puzzle("burnskul")
    _step_until(
        window,
        lambda w: w.puzzle_controller().hint_sweep() is not None,
    )
    for _ in range(40):
        window._advance_puzzle(0.02)
        hint = window.puzzle_controller().hint_sweep()
        if hint is not None and hint[0] > 0.45:
            break
    _capture(window, "03-burnskul-the-band-runs-backwards")
    window.puzzle_controller().cancel()

    # ---- BurnSkul's reading stage --------------------------------------
    window.puzzle_controller().start_puzzle("burnskul")
    window.puzzle_controller().jump_to_stage(1)

    # The four runes, one at a time, from the left.
    for index, rune_id in enumerate(("jaw2", "jaw4", "jaw5", "jaw6")):
        _step_until(
            window,
            lambda w, r=rune_id: any(
                flash.rune_id == r for flash in w.puzzle_controller().flashes()
            ),
        )
        _capture(window, f"04-the-reading-stage-shown-{index + 1}-{rune_id}")

    # And all four of them together, at their own levels.
    _step_until(
        window,
        lambda w: len(w.puzzle_controller().flashes()) == 4,
    )
    _capture(window, "05-the-reading-stage-all-four-at-their-levels")

    # And the answer, from the dimmest to the brightest.
    for index, rune_id in enumerate(("jaw5", "jaw2", "jaw6", "jaw4")):
        window.puzzle_controller().press(rune_id)
        window._advance_puzzle(0.05)
        _capture(window, f"06-the-reading-stage-answered-{index + 1}-{rune_id}")

    window.puzzle_controller().cancel()

    # ---- The ColdSkul hint ---------------------------------------------
    for _ in range(3):
        _tap(window, "jaw3")
    _step_until(window, lambda w: w._cold_hint.strength() > 0.9)
    _capture(window, "07-the-coldskul-hint")

    after = hashlib.sha256(ARTWORK.read_bytes()).hexdigest()
    print(f"the artwork before: {before}")
    print(f"the artwork after:  {after}")
    assert before == after, "the artwork was changed"

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
