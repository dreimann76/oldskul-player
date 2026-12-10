"""Tests for the hint that draws the eye to ColdSkul's rune.

Before ColdSkul has been found, the leftmost rune of the jaw is
ordinary bronze.  The hint is the relic's way of saying that one of
them is different: after a few taps on the jaw it flashes in an icy
cyan, and it keeps doing so until the ritual has been found.

These are the tests for the hint itself and for the window's use of
it.  Nothing is played and nothing is shown: the window is built for
real and asked to paint itself, and the light is read back from the
window rather than looked at.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from oldskul.playlist.model import Playlist
from oldskul.skull.discovery import (
    CLICKS_BEFORE_HINT,
    CLICKS_BEFORE_HINT_AGAIN,
    FADE_SECONDS,
    HOLD_SECONDS,
    ICE_CYAN,
    RISE_SECONDS,
    ColdSkulHint,
    hint_enabled,
)
from oldskul.skull.puzzle_controller import State
from oldskul.skull.puzzles import COLD, COLD_SKUL
from oldskul.skull.rune_regions import by_id

ARTWORK = (
    Path(__file__).resolve().parents[1]
    / "src" / "oldskul" / "skull" / "assets" / "skull_relic" / "skull_base.png"
)


# ---- The hint on its own ---------------------------------------------------


def test_the_hint_waits_for_three_clicks() -> None:
    """It is not given at once: the player has to look a little."""
    hint = ColdSkulHint()
    assert hint.clicked() is False
    assert hint.clicked() is False
    assert hint.clicked() is True, "the hint was not given"


def test_the_hint_is_shown_on_the_rune_that_starts_coldskul() -> None:
    hint = ColdSkulHint()
    assert hint.rune_id == COLD_SKUL.initiator == "jaw1"


def test_the_hint_comes_back_after_a_few_more_clicks() -> None:
    """It is a reminder, and not a nag."""
    hint = ColdSkulHint()
    for _ in range(CLICKS_BEFORE_HINT):
        hint.clicked()
    assert hint.showing

    given = 0
    for _ in range(CLICKS_BEFORE_HINT_AGAIN):
        if hint.clicked():
            given += 1
    assert given == 1, "the hint came back too often or not at all"


def test_the_light_comes_up_is_held_and_goes_out() -> None:
    """Two hundred milliseconds up, a second at its brightest, then out."""
    hint = ColdSkulHint()
    for _ in range(CLICKS_BEFORE_HINT):
        hint.clicked()

    assert hint.strength() == 0.0, "the light was already on"
    hint.update(RISE_SECONDS / 2.0)
    middle = hint.strength()
    assert 0.0 < middle < 1.0, "the light did not come up gradually"

    hint.update(RISE_SECONDS / 2.0)
    assert hint.strength() == 1.0, "the light is not at its brightest"

    hint.update(HOLD_SECONDS)
    assert hint.strength() == 1.0, "the light was not held"

    hint.update(FADE_SECONDS / 2.0)
    fading = hint.strength()
    assert 0.0 < fading < 1.0, "the light did not fade gradually"

    hint.update(FADE_SECONDS / 2.0)
    assert hint.strength() == 0.0, "the light is still on"
    assert not hint.showing


def test_the_light_is_cyan() -> None:
    hint = ColdSkulHint()
    hint.clicked()
    hint.update(RISE_SECONDS)
    blue = ICE_CYAN[2]
    red = ICE_CYAN[0]
    assert blue > red, "the hint is not an icy cyan"


def test_the_hint_can_be_switched_off(monkeypatch) -> None:
    monkeypatch.delenv("OLDSKUL_HINT", raising=False)
    assert hint_enabled() is True
    monkeypatch.setenv("OLDSKUL_HINT", "0")
    assert hint_enabled() is False


# ---- The window ------------------------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, monkeypatch):
    """A Skull Relic window, with the rune sounds recorded not played."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.rune_sounds import RuneSounds
    from oldskul.skull.window import SkullPlayerWindow

    played: list[str] = []
    monkeypatch.setattr(
        RuneSounds,
        "play",
        lambda self, name: played.append(name) or True,
    )
    monkeypatch.delenv("OLDSKUL_HINT", raising=False)
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    window.played_sounds = played
    yield window, engine
    window.close()


def _rune_point(window, rune_id):
    from PySide6.QtCore import QPoint

    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x, y = rune.centre
    return QPoint(int(x * scale), int(y * scale))


def _tap(window, rune_id) -> None:
    """Press a rune and let go again, without holding it."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _rune_point(window, rune_id)
    window.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    ))
    window.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    ))


def _hold(window, rune_id, seconds: float = 1.2) -> None:
    """Press a rune and hold it long enough for something to happen."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _rune_point(window, rune_id)
    window.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    ))
    window._advance_puzzle(seconds)
    window.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    ))


def test_the_hint_is_not_given_before_the_third_click(skull) -> None:
    window, _ = skull
    _tap(window, "jaw3")
    _tap(window, "jaw5")
    assert not window._cold_hint.showing, "the hint was given too early"

    _tap(window, "jaw2")
    assert window._cold_hint.showing, "the hint was not given"


def test_the_hint_is_a_cyan_light_on_the_leftmost_rune(skull) -> None:
    window, _ = skull
    for _ in range(CLICKS_BEFORE_HINT):
        _tap(window, "jaw3")

    # The light comes up over a fifth of a second.
    window._advance_puzzle(0.3)
    flashes = window._cold_hint_flashes()
    assert flashes, "there is no light"
    flash = flashes[0]
    assert flash.rune_id == "jaw1"
    assert flash.colour == ICE_CYAN
    assert flash.strength > 0.0
    assert flash.bloom < 1.0, "the light would reach the rune beside it"


def test_the_hint_stops_when_coldskul_has_been_found(skull) -> None:
    window, _ = skull
    window._puzzle.mark_unlocked(COLD)
    for _ in range(CLICKS_BEFORE_HINT + 2):
        _tap(window, "jaw3")
    assert not window._cold_hint.showing, "the hint was given after all"


def test_a_hold_is_not_an_exploratory_click(skull) -> None:
    """A hold is the player starting a ritual, and not exploring."""
    window, _ = skull
    _hold(window, "jaw3")
    assert window._cold_hint.clicks == 0, "a hold was counted"


def test_a_tap_on_the_forehead_is_not_an_exploratory_click(skull) -> None:
    window, _ = skull
    for _ in range(CLICKS_BEFORE_HINT + 2):
        _tap(window, "raidho")
    assert window._cold_hint.clicks == 0, "a forehead tap was counted"


def test_the_hint_does_not_start_the_ritual(skull) -> None:
    """The hint is a light, and it is not an answer."""
    window, _ = skull
    for _ in range(CLICKS_BEFORE_HINT):
        _tap(window, "jaw3")

    controller = window._puzzle
    assert controller.state() is State.IDLE
    assert controller.puzzle() is None
    assert controller.entered() == ()


def test_the_hint_does_not_disturb_burnskul(skull) -> None:
    """The hint is on ColdSkul's rune, and BurnSkul's is untouched."""
    window, _ = skull
    for _ in range(CLICKS_BEFORE_HINT):
        _tap(window, "jaw3")

    window._puzzle.start_puzzle("burnskul")
    flashes = window._cold_hint_flashes()
    lit = {flash.rune_id for flash in flashes}
    assert "jaw7" not in lit, "the other ritual's rune was lit"


def test_the_hold_is_answered_with_a_faint_cyan(skull) -> None:
    """While the rune is held there is a light on it."""
    window, _ = skull
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _rune_point(window, "jaw1")
    window.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    ))
    flashes = window._cold_hint_flashes()
    assert flashes, "there is no light on the rune that is being held"
    assert flashes[0].rune_id == "jaw1"
    assert flashes[0].colour == ICE_CYAN
    assert flashes[0].strength < 0.5, "the light is not a subtle one"


def test_the_production_artwork_is_untouched(skull) -> None:
    """The hint is a light over the artwork, and not a change to it."""
    window, _ = skull
    before = hashlib.sha256(ARTWORK.read_bytes()).hexdigest()
    for _ in range(CLICKS_BEFORE_HINT):
        _tap(window, "jaw3")
    window._advance_puzzle(0.5)
    after = hashlib.sha256(ARTWORK.read_bytes()).hexdigest()
    assert before == after, "the artwork was changed"
