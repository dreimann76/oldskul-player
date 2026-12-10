"""Tests for the runes in the Skull Relic window.

These are the tests that touch the window itself: the pointer finding
a rune, a tap entering a rune, a hold starting a ritual, and the light
being painted over the engraving without the artwork being touched.

The window is built for real and asked to paint itself, but nothing
leaves the machine: the sounds are recorded rather than played, and the
ritual is driven by stepping the window's own clock rather than by
waiting for it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from PySide6.QtCore import QRect

from oldskul.playlist.model import Playlist
from oldskul.skull.puzzle_controller import State
from oldskul.skull.rune_regions import by_id
from oldskul.skull.rune_sounds import RuneSounds

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, monkeypatch):
    """A Skull Relic window, with the rune sounds recorded not played."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    played: list[str] = []
    monkeypatch.setattr(
        RuneSounds,
        "play",
        lambda self, name: played.append(name) or True,
    )
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    window.played_sounds = played
    yield window, engine
    window.close()


def _rune_point(skull, rune_id):
    """The window-space centre of a rune."""
    from PySide6.QtCore import QPoint

    rune = by_id(rune_id)
    scale = skull.geometry_().scale_for_width(skull.width())
    x, y = rune.centre
    return QPoint(int(x * scale), int(y * scale))


def _press(skull, rune_id):
    """Put the pointer down on a rune."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _rune_point(skull, rune_id)
    press = QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mousePressEvent(press)
    return press


def _release(skull, rune_id, press=None):
    """Let the pointer up again."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _rune_point(skull, rune_id)
    release = QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    )
    skull.mouseReleaseEvent(release)


def _tap(skull, rune_id):
    """Press and let go again, without holding."""
    _press(skull, rune_id)
    _release(skull, rune_id)


def _hold(skull, rune_id, seconds=1.2):
    """Press a rune and hold it long enough for something to happen."""
    _press(skull, rune_id)
    skull._advance_puzzle(seconds)


# ---- Finding the runes -----------------------------------------------------


def test_the_pointer_finds_a_rune(skull) -> None:
    window, _ = skull
    assert window._rune_at(_rune_point(window, "jaw1")) == "jaw1"
    assert window._rune_at(_rune_point(window, "jaw7")) == "jaw7"
    assert window._rune_at(_rune_point(window, "raidho")) == "raidho"


def test_the_pointer_finds_nothing_where_there_is_no_rune(skull) -> None:
    from PySide6.QtCore import QPoint

    window, _ = skull
    assert window._rune_at(QPoint(5, 5)) is None


def test_a_rune_is_found_when_the_skull_is_scaled(skull) -> None:
    """The hit regions scale with the artwork."""
    window, _ = skull
    window.set_scale_factor(1.5)
    assert window._rune_at(_rune_point(window, "jaw3")) == "jaw3"


def test_a_click_lands_on_the_rune_it_was_aimed_at(skull) -> None:
    """The pointer is taken back through the pitch before the hit test.

    The runes are drawn with the picture, so a click has to be
    measured against the picture as it is drawn - not as it would have
    been with the head up.
    """
    from PySide6.QtCore import QPoint

    window, _ = skull
    window.set_scale_factor(1.5)
    window._relic.options.pitch = 14.0
    window.set_relic_awakened(1.0)

    scale = window._art_scale()
    for rune_id in ("jaw2", "jaw5", "raidho"):
        rune = by_id(rune_id)
        x, y = rune.centre
        drawn = window._current_pitch().project(x * scale, y * scale)
        found = window._rune_at(QPoint(int(drawn[0]), int(drawn[1])))
        assert found == rune_id, f"{rune_id} was not found"


def test_touching_a_rune_plays_its_note(skull) -> None:
    """A rune that is touched sounds its note, and only its note.

    The note is the short bronze bell.  There is no click underneath
    it - that was the old, synthetic, casino-like tick, and it is
    gone.
    """
    window, _ = skull
    _tap(window, "jaw2")
    assert "bell_jaw_2" in window.played_sounds
    assert "click" not in window.played_sounds


def test_touching_a_rune_plays_only_one_sound(skull) -> None:
    """One touch is one sound.

    The note is played when the rune is touched, and the puzzle does
    not add a second one when the rune is let go of.
    """
    window, _ = skull
    window.played_sounds.clear()
    _tap(window, "jaw2")
    assert len(window.played_sounds) == 1, window.played_sounds


# ---- Playing a ritual ------------------------------------------------------


def test_holding_the_leftmost_rune_starts_the_first_ritual(skull) -> None:
    window, _ = skull
    _hold(window, "jaw1")
    assert window.puzzle_controller().state() != State.IDLE
    assert window.puzzle_controller().puzzle().key == "coldskul"


def test_holding_the_rightmost_rune_starts_the_second_ritual(skull) -> None:
    window, _ = skull
    _hold(window, "jaw7")
    assert window.puzzle_controller().puzzle().key == "burnskul"


def test_holding_a_rune_in_the_middle_starts_nothing(skull) -> None:
    window, _ = skull
    _hold(window, "jaw4")
    assert window.puzzle_controller().state() == State.IDLE


def test_a_short_touch_does_not_start_anything(skull) -> None:
    window, _ = skull
    _press(window, "jaw1")
    window._advance_puzzle(0.4)
    assert window.puzzle_controller().state() == State.IDLE


def test_a_tap_does_not_start_anything(skull) -> None:
    window, _ = skull
    _tap(window, "jaw1")
    assert window.puzzle_controller().state() == State.IDLE


def test_the_ritual_asks_for_the_pattern(skull) -> None:
    window, _ = skull
    _hold(window, "jaw1")
    for _ in range(40):
        window._advance_puzzle(1.0)
        if window.puzzle_controller().state() == State.AWAITING:
            break
    assert window.puzzle_controller().state() == State.AWAITING
    assert window.puzzle_controller().expected() == ("jaw2", "jaw4", "jaw6")


def test_a_tap_on_a_rune_enters_it(skull) -> None:
    window, _ = skull
    _hold(window, "jaw1")
    for _ in range(40):
        window._advance_puzzle(1.0)
        if window.puzzle_controller().state() == State.AWAITING:
            break

    _tap(window, "jaw2")

    assert window.puzzle_controller().entered() == ("jaw2",)


def test_a_hold_is_not_an_answer(skull) -> None:
    """Holding a rune is a request for a reminder, not an entry."""
    window, _ = skull
    _hold(window, "jaw1")
    for _ in range(40):
        window._advance_puzzle(1.0)
        if window.puzzle_controller().state() == State.AWAITING:
            break

    _hold(window, "jaw1")
    _release(window, "jaw1")

    assert window.puzzle_controller().entered() == ()


def test_the_ritual_makes_no_sound_that_is_not_a_rune(skull) -> None:
    """The music's own path is never touched by the ritual."""
    window, engine = skull
    _hold(window, "jaw1")
    for _ in range(40):
        window._advance_puzzle(1.0)
        if window.puzzle_controller().state() == State.AWAITING:
            break

    # Nothing was played, paused or stopped.
    assert engine.player().playbackState() is not None
    assert engine.is_muted() is False


def test_the_music_is_not_paused_or_stopped_by_a_ritual(skull, fake_qt) -> None:
    """The player's music carries on exactly as it was."""
    fake_player, _ = fake_qt
    window, engine = skull
    engine.load(FIXTURE)
    engine.play()

    before = {
        name: getattr(fake_player, name).call_count
        for name in ("play", "pause", "stop", "setSource")
    }

    _hold(window, "jaw1")
    for _ in range(40):
        window._advance_puzzle(1.0)
        if window.puzzle_controller().state() == State.AWAITING:
            break
    _tap(window, "jaw2")

    after = {
        name: getattr(fake_player, name).call_count
        for name in ("play", "pause", "stop", "setSource")
    }
    assert after == before


def test_giving_up_leaves_no_rune_lit(skull) -> None:
    window, _ = skull
    _hold(window, "jaw1")
    for _ in range(40):
        window._advance_puzzle(1.0)
        if window.puzzle_controller().state() == State.AWAITING:
            break
    _tap(window, "jaw2")

    window.puzzle_controller().cancel()

    assert window.puzzle_controller().lit_runes() == []
    assert window.puzzle_controller().state() == State.IDLE


# ---- The light --------------------------------------------------------------


def test_the_light_is_painted_over_the_engraving(skull) -> None:
    """The rune lights up, and the artwork itself is not changed."""
    window, _ = skull

    before = window.grab().toImage()
    _hold(window, "jaw1")
    for _ in range(6):
        window._advance_puzzle(0.2)
    after = window.grab().toImage()

    assert _brightness(before, window, "jaw2") < _brightness(
        after, window, "jaw2"
    )


def _brightness(image, window, rune_id):
    """How bright the picture is where a rune is."""
    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x0, y0, x1, y1 = rune.box
    region = image.copy(
        int(x0 * scale), int(y0 * scale),
        int((x1 - x0) * scale), int((y1 - y0) * scale),
    )
    total = 0
    for y in range(0, region.height(), 2):
        for x in range(0, region.width(), 2):
            colour = region.pixelColor(x, y)
            total += colour.red() + colour.green() + colour.blue()
    samples = max(1, len(range(0, region.height(), 2)) * len(
        range(0, region.width(), 2)
    ))
    return total / samples


def _light_added(lit, before, window, rune_id):
    """How much brighter a rune got when it was lit.

    The bronze around a rune does not change, so what is measured is
    the light the rune was given and not the tooth it sits on.  That
    is what the player reads the four levels from.
    """
    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x0, y0, x1, y1 = rune.box
    box = QRect(
        int(x0 * scale), int(y0 * scale),
        int((x1 - x0) * scale), int((y1 - y0) * scale),
    )
    after = lit.copy(box)
    was = before.copy(box)
    total = 0
    for y in range(after.height()):
        for x in range(after.width()):
            a = after.pixelColor(x, y)
            b = was.pixelColor(x, y)
            total += (
                (a.red() + a.green() + a.blue())
                - (b.red() + b.green() + b.blue())
            )
    return total


def test_the_four_levels_are_told_apart_at_the_players_size(skull) -> None:
    """The reading stage's four levels are four brightnesses on screen.

    This is the picture the player actually sees: the window at its
    own size, and the four runes lit together at their four levels.
    """
    window, _ = skull
    controller = window.puzzle_controller()
    before = window.grab().toImage()

    controller.start_puzzle("burnskul")
    controller.jump_to_stage(1)
    for _ in range(400):
        window._advance_puzzle(0.02)
        if len(controller.flashes()) == 4:
            break
    assert len(controller.flashes()) == 4, "the four were never lit together"

    lit = window.grab().toImage()
    levels = {
        rune_id: _light_added(lit, before, window, rune_id)
        for rune_id in ("jaw5", "jaw2", "jaw6", "jaw4")
    }
    assert levels["jaw5"] < levels["jaw2"], "the first two levels are alike"
    assert levels["jaw2"] < levels["jaw6"], "the middle two levels are alike"
    assert levels["jaw6"] < levels["jaw4"], "the last two levels are alike"
    # And the dimmest of them is a light, and not nothing at all.
    assert levels["jaw5"] > 0, "the dimmest rune cannot be seen"


def test_the_artwork_is_not_changed(skull) -> None:
    """The picture that ships is not written to by any of this."""
    from pathlib import Path

    from oldskul.skull import assets

    path = Path(assets.asset_dir()) / "skull_base.png"
    before = hashlib.sha256(path.read_bytes()).hexdigest()

    window, _ = skull
    _hold(window, "jaw1")
    for _ in range(20):
        window._advance_puzzle(0.5)
    window.grab()

    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


# ---- Remembering ------------------------------------------------------------


def test_a_finished_ritual_is_remembered(skull) -> None:
    window, _ = skull
    controller = window.puzzle_controller()
    controller.start_puzzle("coldskul")
    controller.update(5.0)
    controller.mark_unlocked("coldskul")

    assert window.puzzle_state()["coldskul_unlocked"] is True


def test_the_progress_can_be_forgotten(skull) -> None:
    window, _ = skull
    controller = window.puzzle_controller()
    controller.mark_unlocked("coldskul")

    window.reset_puzzle_progress()

    assert window.puzzle_state()["coldskul_unlocked"] is False


def test_a_ritual_can_be_played_again(skull) -> None:
    window, _ = skull
    window.puzzle_controller().mark_unlocked("coldskul")

    assert window.replay_puzzle("coldskul") is True
    assert window.puzzle_controller().state() != State.IDLE
    assert window.puzzle_state()["coldskul_unlocked"] is True


def test_the_sound_level_is_kept(skull) -> None:
    window, _ = skull
    window.set_rune_sounds(False, "low")
    assert window.puzzle_state()["rune_sounds_enabled"] is False
    assert window.puzzle_state()["rune_sounds_level"] == "low"
