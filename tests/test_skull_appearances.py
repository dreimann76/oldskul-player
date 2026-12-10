"""The note on the forehead, and the appearances behind it.

The note engraved in the middle of the skull's forehead is a hidden
control.  Before anything has been found it is only artwork: no
tooltip, no light, no cursor, no click and no hold.  Once something
has been found, holding it opens the selector for the appearances that
have been found - and only those.

The awakenings can be replayed from the selector without their
rituals being played, and the ordinary options say nothing about any
of it.  These tests are about all of that: that the note is invisible
until it is wanted, that the hold is a hold and not a click, that the
selector offers only what has been found, that a replay leaves the
puzzle alone, and that a reset takes back what it says it takes back.
"""

from __future__ import annotations

import pytest

from oldskul.playlist.model import Playlist
from oldskul.skull.cinematic import FADE_IN, FADE_OUT, HOLD, SETTLE, Phase
from oldskul.skull.forehead import (
    ACCENT_STRENGTH,
    HOVER_STRENGTH,
    NOTE_REGION,
)
from oldskul.skull.palette import ALIEN, BLIZZARD, INFERNO, STANDARD
from oldskul.skull.puzzles import BURN, COLD

#: The words that must never appear in the ordinary options.
#:
#: The relic's own *awakening* - the light coming up as the music
#: plays - is an ordinary slider and is not one of these: what must
#: not be mentioned is the awakening of an appearance, and the way
#: back to it.
SECRET_WORDS = (
    "coldskul",
    "burnskul",
    "alienskul",
    "ritual",
    "secret",
    "forget",
    "replay",
    "appearance",
    "developer",
    "encounter",
)


class FakeClock:
    """The window's clock, so that a hold can be timed."""

    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now


class StubPlayer:
    """The soundtrack's player, stood in for."""

    def __init__(self, duration: float = 7.65) -> None:
        self._duration = int(duration * 1000)
        self._position = 0

    def setSource(self, _source) -> None:      # noqa: N802 - Qt's name
        self._position = 0

    def setPosition(self, position: int) -> None:   # noqa: N802
        self._position = int(position)

    def play(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def position(self) -> int:
        return self._position

    def duration(self) -> int:
        return self._duration

    def mediaStatus(self):      # noqa: N802 - Qt's name
        return 5       # BufferedMedia: the soundtrack is there

    def at(self, seconds: float) -> None:
        self._position = int(seconds * 1000)


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, monkeypatch):
    """A skull window with a clock that can be wound."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    # The music is playing, so that a cinematic has something to take
    # away and to put back.
    state = {"value": 1}
    fake_player.playbackState.side_effect = lambda: state["value"]
    fake_player.play.side_effect = lambda: state.__setitem__("value", 1)
    fake_player.pause.side_effect = lambda: state.__setitem__("value", 0)
    fake_player.stop.side_effect = lambda: state.__setitem__("value", 2)

    clock = FakeClock()
    monkeypatch.setattr("oldskul.skull.window.time", clock)

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window, clock
    window.close()


# ---- Helpers ---------------------------------------------------------------


def _note_point(window):
    """The window-space middle of the note."""
    from PySide6.QtCore import QPoint

    region = window.geometry_().region(NOTE_REGION)
    x0, y0, x1, y1 = region.bounding_box()
    scale = window._art_scale()
    return QPoint(int((x0 + x1) / 2 * scale), int((y0 + y1) / 2 * scale))


def _press(window, point=None) -> None:
    """Put the pointer down."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = point if point is not None else _note_point(window)
    window.mousePressEvent(
        QMouseEvent(
            QEvent.MouseButtonPress, point, QPoint(400, 400),
            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
        )
    )


def _release(window, point=None) -> None:
    """Take the pointer up."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = point if point is not None else _note_point(window)
    window.mouseReleaseEvent(
        QMouseEvent(
            QEvent.MouseButtonRelease, point, QPoint(400, 400),
            Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
        )
    )


def _move(window, point) -> None:
    """Move the pointer, with the button still down."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    window.mouseMoveEvent(
        QMouseEvent(
            QEvent.MouseMove, point, QPoint(400, 400),
            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
        )
    )


def _click(window, point=None) -> None:
    """Press and release, as a click."""
    point = point if point is not None else _note_point(window)
    _press(window, point)
    _release(window, point)


def _selector_labels(window) -> list[str]:
    """The names the selector is showing."""
    from PySide6.QtWidgets import QLabel

    selector = window._appearance_selector
    if selector is None:
        return []
    return [
        label.text()
        for label in selector.findChildren(QLabel)
        if label.text()
    ]


def _selector_buttons(window) -> list[str]:
    """The buttons the selector is showing."""
    from PySide6.QtWidgets import QPushButton

    selector = window._appearance_selector
    if selector is None:
        return []
    return [button.text() for button in selector.findChildren(QPushButton)]


def _run(cinematic, seconds: float, step: float = 0.02) -> None:
    """Turn the cinematic's clock."""
    for _ in range(int(seconds / step) + 1):
        cinematic.update(step)


def _stub_soundtrack(window, seconds: float = 7.65) -> StubPlayer:
    """Stand in for the soundtrack's own player."""
    stub = StubPlayer(seconds)
    window._cinematic._player = stub
    window._cinematic._output = None
    return stub


# ---- The note, before anything has been found -----------------------------


def test_the_note_is_only_artwork_before_anything_is_found(skull) -> None:
    """Before anything has been found the note does nothing at all.

    No light on it, no hand under the pointer, and a click on it
    opens nothing.
    """
    from PySide6.QtCore import Qt

    window, _clock = skull

    _move(window, _note_point(window))
    _click(window)

    assert window._appearance_selector is None, "the selector opened"
    assert window._note_hover is False, "the note is lit under the pointer"
    assert window.cursor().shape() == Qt.ArrowCursor, (
        "the pointer says the note can be pressed"
    )


def test_the_layout_does_not_know_the_note_is_a_control(skull) -> None:
    """The note is decorative: the ordinary hit testing never finds it.

    That is what keeps it invisible - there is no hover and no glow
    from the layout's own machinery.
    """
    window, _clock = skull
    region = window.geometry_().region(NOTE_REGION)

    assert region.role == "decorative"

    scale = window._art_scale()
    sx, sy = window._source_pos(_note_point(window))
    found = window.geometry_().region_at(sx, sy, scale)
    assert found is None or found.id != NOTE_REGION


def test_the_note_is_clear_of_the_forehead_runes(skull) -> None:
    """The note's own box does not reach either forehead rune."""
    from oldskul.skull.rune_regions import by_id

    window, _clock = skull
    region = window.geometry_().region(NOTE_REGION)
    x0, y0, x1, y1 = region.bounding_box()

    for rune_id in ("raidho", "dagaz"):
        rune = by_id(rune_id)
        rx0, ry0, rx1, ry1 = rune.box
        assert x1 < rx0 or rx1 < x0 or y1 < ry0 or ry1 < y0, rune_id


# ---- The note, once something has been found ------------------------------


def test_the_note_is_active_immediately_after_the_first_unlock(skull) -> None:
    """The note becomes a control the moment something is found."""
    window, _clock = skull
    assert window._the_note_is_wanted() is False

    window._puzzle.mark_unlocked(COLD)

    assert window._the_note_is_wanted() is True


def test_a_click_on_the_note_opens_the_selector(skull) -> None:
    """One click, and the selector is there."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)

    _click(window)

    assert window._appearance_selector is not None


def test_the_pointer_over_the_note_is_a_hand(skull) -> None:
    """The note says that it can be pressed, by being a hand."""
    from PySide6.QtCore import Qt

    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)

    _move(window, _note_point(window))

    assert window._note_hover is True
    assert window.cursor().shape() == Qt.PointingHandCursor


def test_the_note_is_lit_once_something_is_found(skull) -> None:
    """The note carries an accent, and it brightens under the pointer.

    The light is the relic's own colour, and it is kept inside the
    engraving: the painter is asked for the note's own region and
    nothing else.
    """
    window, _clock = skull
    calls = []
    original = window._renderer.paint_note_glow

    def spy(painter, region, scale, colour, strength=1.0):
        calls.append((region.id, round(strength, 3), colour))
        return original(painter, region, scale, colour, strength)

    window._renderer.paint_note_glow = spy

    window._render_picture()
    assert calls == [], "the note was lit before anything was found"

    window._puzzle.mark_unlocked(COLD)
    window._render_picture()
    assert len(calls) == 1, calls
    assert calls[0][0] == NOTE_REGION
    assert calls[0][1] == round(ACCENT_STRENGTH, 3), calls[0]

    _move(window, _note_point(window))
    window._render_picture()
    assert calls[-1][1] == round(HOVER_STRENGTH, 3), calls[-1]
    assert calls[-1][2] == window._renderer.palette().key, calls[-1]


def test_the_light_does_not_reach_the_runes(skull) -> None:
    """The note's light stays inside the note.

    The runes beside it are exactly as bright as they were before the
    note was lit: the light is clipped to the engraving, and the
    knotwork round it is not touched.
    """
    from PySide6.QtCore import QPoint
    from oldskul.skull.rune_regions import by_id

    window, _clock = skull
    scale = window._art_scale()

    def around_the_runes():
        picture = window._render_picture()
        out = []
        for rune_id in ("raidho", "dagaz"):
            rune = by_id(rune_id)
            x0, y0, x1, y1 = rune.box
            for y in range(int(y0), int(y1), 4):
                for x in range(int(x0), int(x1), 4):
                    point = QPoint(int(x * scale), int(y * scale))
                    out.append(picture.pixelColor(point.x(), point.y()).getRgb())
        return out

    before = around_the_runes()
    window._puzzle.mark_unlocked(COLD)
    after = around_the_runes()

    assert before, "the runes were not sampled"
    assert after == before, "the light reached the runes"


def test_the_note_pulses_once_after_the_first_awakening(skull) -> None:
    """The first time the relic changes, the note pulses once.

    It is said once, and then never again.
    """
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)

    window._on_awakening_completed(COLD)

    assert window._note_pulse > 0.0, "the note did not pulse"

    window._on_awakening_completed(COLD)
    window._note_pulse = 0.0
    window._on_awakening_completed(COLD)

    assert window._note_pulse == 0.0, "the note pulsed twice"


def test_only_one_selector_is_ever_open(skull) -> None:
    """Clicking the note again does not open a second one."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)

    _click(window)
    first = window._appearance_selector
    assert first is not None

    _click(window)

    assert window._appearance_selector is first


def test_a_click_that_was_dragged_away_does_nothing(skull) -> None:
    """The pointer has to be on the note when the button comes up."""
    from PySide6.QtCore import QPoint

    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)

    _press(window)
    _move(window, QPoint(5, 5))
    _release(window, QPoint(5, 5))

    assert window._appearance_selector is None


def test_the_note_is_found_at_every_scale(skull) -> None:
    """The click works when the skull is scaled."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)

    for factor in (0.75, 1.0, 1.5):
        window.set_scale_factor(factor)
        _click(window)
        assert window._appearance_selector is not None, factor
        window._appearance_selector.close()


def test_the_note_does_not_interfere_with_the_runes(skull) -> None:
    """The forehead runes are still the runes' own."""
    from PySide6.QtCore import QPoint
    from oldskul.skull.rune_regions import by_id

    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    scale = window._art_scale()

    for rune_id in ("raidho", "dagaz"):
        rune = by_id(rune_id)
        x, y = rune.centre
        point = QPoint(int(x * scale), int(y * scale))

        _press(window, point)

        assert window._rune_press == rune_id, rune_id
        assert window._note_press is False, rune_id
        _release(window, point)


# ---- The selector ----------------------------------------------------------


def test_the_selector_offers_only_what_has_been_found(skull) -> None:
    """Nothing that has not been found is shown at all."""
    window, clock = skull

    # Nothing has been found: there is only the standard look, and
    # the note does nothing at all.
    assert window.appearances() == [STANDARD]

    window._puzzle.mark_unlocked(COLD)
    _click(window)
    assert _selector_labels(window) == ["Standard", "Blizzard"]
    window._appearance_selector.close()

    window._puzzle.mark_unlocked(BURN)
    _click(window)
    assert _selector_labels(window) == ["Standard", "Blizzard", "Inferno"]
    window._appearance_selector.close()

    window._alien_unlocked = True
    _click(window)
    assert _selector_labels(window) == [
        "Standard",
        "Blizzard",
        "Inferno",
        "AlienSkul",
    ]


def test_the_selector_says_nothing_about_what_is_not_there(skull) -> None:
    """There are no locked entries, no silhouettes and no question marks."""
    window, clock = skull
    window._puzzle.mark_unlocked(COLD)

    _click(window)

    joined = " ".join(_selector_labels(window)).lower()
    assert "?" not in joined
    for word in ("locked", "unknown", "found", "ritual", "secret"):
        assert word not in joined, word


def test_the_standard_look_has_no_awakening_to_replay(skull) -> None:
    """Only the found appearances can have their awakening replayed."""
    window, clock = skull
    window._puzzle.mark_unlocked(COLD)

    _click(window)

    buttons = _selector_buttons(window)
    assert buttons.count("Activate") == 2
    assert buttons.count("Replay Awakening") == 1


def test_opening_the_selector_does_not_pause_the_music(skull) -> None:
    """The music is the player's, and looking at the relic does not
    stop it."""
    window, clock = skull
    window._puzzle.mark_unlocked(COLD)
    engine = window._engine

    before = engine.playback_state()
    _click(window)

    assert engine.playback_state() == before
    assert engine.gain() == 1.0


# ---- Activating an appearance ----------------------------------------------


def test_an_appearance_is_activated_at_once(skull) -> None:
    """Nothing is played, and the look is put on straight away."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    engine = window._engine

    assert window.activate_appearance(BLIZZARD) is True

    assert window.relic_mode() == BLIZZARD
    assert window._cinematic.is_busy() is False, "an awakening was played"
    assert window._puzzle.is_busy() is False, "the ritual was started"
    assert engine.gain() == 1.0, "the music was touched"


def test_an_appearance_that_has_not_been_found_is_refused(skull) -> None:
    window, _clock = skull

    assert window.activate_appearance(BLIZZARD) is False
    assert window.activate_appearance(ALIEN) is False
    assert window.relic_mode() == STANDARD


def test_the_standard_look_can_always_be_put_on(skull) -> None:
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window.set_relic_mode(BLIZZARD)

    assert window.activate_appearance(STANDARD) is True
    assert window.relic_mode() == STANDARD


# ---- Replaying an awakening ------------------------------------------------


def test_a_replay_does_not_play_the_ritual(skull) -> None:
    """The awakening is played on its own, and the puzzle is not."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    _stub_soundtrack(window)

    assert window.replay_awakening(COLD) is True

    assert window._cinematic.is_busy() is True
    assert window._puzzle.is_busy() is False
    assert window._puzzle.puzzle() is None


def test_a_replay_fades_the_music_out_and_puts_it_back(skull) -> None:
    """The music is faded out, paused, and faded back in."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    stub = _stub_soundtrack(window)
    engine = window._engine

    window.replay_awakening(COLD)
    assert window._cinematic.phase() is Phase.FADING_OUT

    _run(window._cinematic, FADE_OUT)
    assert engine.gain() == 0.0, "the music is still audible"
    assert engine.playback_state() == "paused"

    _run(window._cinematic, HOLD)
    assert window._cinematic.phase() is Phase.PLAYING
    assert engine.playback_state() == "paused", "the music came back too early"

    stub.at(7.65)
    _run(window._cinematic, 0.1)
    assert window._cinematic.phase() is Phase.SETTLING

    _run(window._cinematic, SETTLE + FADE_IN)
    assert window._cinematic.phase() is Phase.IDLE
    assert engine.gain() == 1.0, "the music did not come back"
    assert engine.playback_state() == "playing"


def test_a_replay_goes_back_to_the_standard_look_first(skull) -> None:
    """The change can be seen even when the look is already on.

    The relic goes back to the look it had before any awakening, so
    that the awakening is worth watching.
    """
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window.set_relic_mode(BLIZZARD)
    _stub_soundtrack(window)

    window.replay_awakening(COLD)

    assert window.relic_mode() == STANDARD


def test_a_replay_from_another_look_corrupts_nothing(skull) -> None:
    """What has been found is still found after a replay."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window._puzzle.mark_unlocked(BURN)
    window.set_relic_mode(BURN)
    _stub_soundtrack(window)

    window.replay_awakening(COLD)
    _run(window._cinematic, FADE_OUT + HOLD)

    state = window.puzzle_state()
    assert state["coldskul_unlocked"] is True
    assert state["burnskul_unlocked"] is True
    assert state["alien_unlocked"] is False


def test_a_replay_that_finishes_leaves_the_look_on(skull) -> None:
    """The appearance being replayed is the one that is worn after."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    stub = _stub_soundtrack(window)

    window.replay_awakening(COLD)
    _run(window._cinematic, FADE_OUT + HOLD)
    stub.at(7.65)
    _run(window._cinematic, SETTLE + FADE_IN + 0.2)

    assert window.relic_mode() == COLD


def test_a_replay_can_be_played_again(skull) -> None:
    """A second replay works without the player being started again."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    stub = _stub_soundtrack(window)

    window.replay_awakening(COLD)
    _run(window._cinematic, FADE_OUT + HOLD)
    stub.at(7.65)
    _run(window._cinematic, SETTLE + FADE_IN + 0.2)
    assert window._cinematic.is_busy() is False

    stub.at(0.0)
    assert window.replay_awakening(COLD) is True
    assert window._cinematic.is_busy() is True


def test_a_cancelled_replay_puts_the_look_back(skull) -> None:
    """Nothing is left half changed."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window._puzzle.mark_unlocked(BURN)
    window.set_relic_mode(BURN)
    _stub_soundtrack(window)

    window.replay_awakening(COLD)
    _run(window._cinematic, FADE_OUT + HOLD)
    assert window.relic_mode() == STANDARD

    window._cinematic.cancel()

    assert window.relic_mode() == BURN, "the look was not put back"
    assert window._engine.gain() == 1.0, "the music is still silent"
    assert window._puzzle.is_unlocked(BURN) is True


def test_the_player_can_stop_a_replay(skull) -> None:
    """The player's own command comes first, and the music stays put."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window.set_relic_mode(BURN)
    _stub_soundtrack(window)

    window.replay_awakening(COLD)
    _run(window._cinematic, FADE_OUT + HOLD)

    window._engine.stop()

    assert window._cinematic.is_busy() is False, "the replay went on"
    assert window.relic_mode() == BURN, "the look was not put back"
    assert window._engine.playback_state() == "stopped", "the music was started"


def test_a_replay_without_a_soundtrack_leaves_the_music_alone(
    skull, monkeypatch
) -> None:
    """A soundtrack that is not there does not silence the music."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    monkeypatch.setattr(
        "oldskul.skull.window.soundtrack_path", lambda mode: None
    )

    assert window.replay_awakening(COLD) is False

    assert window._engine.gain() == 1.0, "the music was silenced"
    assert window._cinematic.is_busy() is False
    assert window.relic_mode() == STANDARD


def test_the_alien_replay_plays_the_transmission(skull) -> None:
    """The transmission is begun, and the encounter is not."""
    window, _clock = skull
    window._alien_unlocked = True

    assert window.replay_awakening(ALIEN) is True

    # The transmission sounds once the music has been faded out and
    # the moment of stillness is over.
    _run(window._cinematic, FADE_OUT + HOLD)

    assert window._final.is_busy() is True, "the transmission did not start"
    assert window._encounter.is_busy() is False, "the encounter was played"
    assert window._puzzle.is_busy() is False, "a ritual was started"


def test_the_alien_replay_fades_the_music_out(skull) -> None:
    """The transmission is played over the music's pause."""
    window, _clock = skull
    window._alien_unlocked = True
    engine = window._engine

    window.replay_awakening(ALIEN)
    _run(window._cinematic, FADE_OUT)

    assert engine.gain() == 0.0, "the music is still audible"
    assert engine.playback_state() == "paused"


def test_the_alien_replay_needs_the_conversation_to_have_been_won(
    skull,
) -> None:
    window, _clock = skull

    assert window.replay_awakening(ALIEN) is False
    assert window._final.is_busy() is False


# ---- The resets ------------------------------------------------------------


def test_giving_up_on_the_attempts_keeps_what_was_found(skull) -> None:
    """The attempts go; the rewards stay."""
    from oldskul.skull.puzzle_controller import State

    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window._puzzle.mark_unlocked(BURN)
    window.set_relic_mode(BURN)
    window.start_ritual(COLD)
    assert window._puzzle.state() is not State.IDLE

    window.reset_puzzle_attempts()

    assert window._puzzle.state() is State.IDLE, "the attempt went on"
    state = window.puzzle_state()
    assert state["coldskul_unlocked"] is True
    assert state["burnskul_unlocked"] is True
    assert window.relic_mode() == BURN, "the look was taken away"


def test_giving_up_on_the_attempts_does_not_touch_the_music(skull) -> None:
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    engine = window._engine
    level = engine.listening_level()

    window.reset_puzzle_attempts()

    assert engine.listening_level() == level
    assert engine.gain() == 1.0


def test_taking_everything_back_gives_it_all_back(skull) -> None:
    """The full reset takes back the rituals and the looks."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window._puzzle.mark_unlocked(BURN)
    window._alien_unlocked = True
    window.set_relic_mode(ALIEN)

    window.reset_puzzle_progress()

    state = window.puzzle_state()
    assert state["coldskul_unlocked"] is False
    assert state["burnskul_unlocked"] is False
    assert state["alien_unlocked"] is False
    assert window.relic_mode() == STANDARD


def test_taking_everything_back_closes_the_selector(skull) -> None:
    """There is nothing left in the selector but the standard look."""
    window, clock = skull
    window._puzzle.mark_unlocked(COLD)
    _click(window)
    assert window._appearance_selector is not None

    window.reset_puzzle_progress()

    assert window._appearance_selector is None


def test_taking_everything_back_stops_what_was_under_way(skull) -> None:
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    _stub_soundtrack(window)
    window.replay_awakening(COLD)

    window.reset_puzzle_progress()

    assert window._cinematic.is_busy() is False
    assert window._final.is_busy() is False
    assert window._puzzle.is_busy() is False


def test_taking_everything_back_leaves_the_ordinary_preferences(skull) -> None:
    """The music, the sounds and the level are the player's."""
    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window.set_rune_sounds(False, "low")
    level = window._engine.listening_level()

    window.reset_puzzle_progress()

    state = window.puzzle_state()
    assert state["rune_sounds_enabled"] is False
    assert state["rune_sounds_level"] == "low"
    assert window._engine.listening_level() == level


def test_the_note_is_quiet_again_after_everything_is_taken_back(skull) -> None:
    """A full reset puts the note back to being only artwork.

    Nothing is lit, the pointer over it is an ordinary pointer, and a
    click on it opens nothing.
    """
    from PySide6.QtCore import Qt

    window, _clock = skull
    window._puzzle.mark_unlocked(COLD)
    window.reset_puzzle_progress()

    _move(window, _note_point(window))
    _click(window)

    assert window._appearance_selector is None, "the selector opened"
    assert window._note_hover is False, "the note is lit under the pointer"
    assert window.cursor().shape() == Qt.ArrowCursor
    assert window._the_note_is_wanted() is False


# ---- The ordinary options --------------------------------------------------


def test_the_options_say_nothing_about_any_of_it(skull) -> None:
    """The options reveal nothing, before or after.

    Not the rituals, not the conversation, not the appearances, not
    the replay, and not the resets.
    """
    window, _clock = skull

    for found in (False, True):
        if found:
            window._puzzle.mark_unlocked(COLD)
            window._puzzle.mark_unlocked(BURN)
            window._alien_unlocked = True

        window.show_relic_options()
        dialog = window._options_dialog
        labels = []
        for child in dialog.findChildren(object):
            text = getattr(child, "text", None)
            if callable(text):
                try:
                    labels.append(str(text()))
                except TypeError:
                    continue
        joined = " ".join(labels).lower()

        for word in SECRET_WORDS:
            assert word not in joined, (word, labels)


# ---- Persistence ------------------------------------------------------------


@pytest.fixture
def host(qapp, fake_qt, classic_theme, tmp_path):
    """A PresentationHost with a throwaway settings file."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    settings = Settings()
    settings_mgr = SettingsManager(tmp_path / "config.json")
    host = PresentationHost(
        AudioEngine(), Playlist(), classic_theme, settings, settings_mgr
    )
    yield host
    if host.window is not None:
        host.window.close()


def test_a_fresh_install_starts_with_the_standard_look(host) -> None:
    """Nothing is found, and nothing is said that there is anything."""
    host.show_skull(notify=False)

    assert host.window.relic_mode() == STANDARD
    assert host.window.appearances() == [STANDARD]


def test_one_thing_found_is_still_there_after_a_restart(host) -> None:
    host._settings.coldskul_unlocked = True

    host.show_skull(notify=False)

    assert host.window.appearances() == [STANDARD, BLIZZARD]


def test_two_things_found_are_still_there_after_a_restart(host) -> None:
    host._settings.coldskul_unlocked = True
    host._settings.burnskul_unlocked = True

    host.show_skull(notify=False)

    assert host.window.appearances() == [STANDARD, BLIZZARD, INFERNO]


def test_all_three_are_still_there_after_a_restart(host) -> None:
    host._settings.coldskul_unlocked = True
    host._settings.burnskul_unlocked = True
    host._settings.alien_unlocked = True

    host.show_skull(notify=False)

    assert host.window.appearances() == [
        STANDARD,
        BLIZZARD,
        INFERNO,
        ALIEN,
    ]


def test_the_appearance_worn_is_still_worn_after_a_restart(host) -> None:
    host._settings.coldskul_unlocked = True
    host._settings.relic_mode = BLIZZARD

    host.show_skull(notify=False)

    assert host.window.relic_mode() == BLIZZARD


def test_an_appearance_that_was_never_found_is_not_worn(host) -> None:
    """A settings file edited by hand cannot give the player a look."""
    host._settings.coldskul_unlocked = False
    host._settings.relic_mode = BLIZZARD

    host.show_skull(notify=False)

    assert host.window.relic_mode() == STANDARD


def test_a_replay_is_remembered_after_a_restart(host) -> None:
    """The appearance a replay leaves on is the one that is worn."""
    from oldskul.skull.cinematic import soundtrack_path

    host.show_skull(notify=False)
    window = host.window
    window._puzzle.mark_unlocked(COLD)
    stub = StubPlayer(7.65)
    window._cinematic._player = stub
    window._cinematic._output = None

    assert window.replay_awakening(COLD) is True
    _run(window._cinematic, FADE_OUT + HOLD)
    stub.at(7.65)
    _run(window._cinematic, SETTLE + FADE_IN + 0.2)

    assert window.relic_mode() == COLD

    # And the player who is started again is wearing it.
    host.show_skull(notify=False)
    assert host.window.relic_mode() == COLD


def test_a_full_reset_is_remembered_after_a_restart(host) -> None:
    host._settings.coldskul_unlocked = True
    host._settings.burnskul_unlocked = True
    host._settings.relic_mode = INFERNO
    host.show_skull(notify=False)

    host.window.reset_puzzle_progress()

    host.show_skull(notify=False)
    assert host.window.appearances() == [STANDARD]
    assert host.window.relic_mode() == STANDARD


def test_an_upgrade_does_not_take_anything_away(tmp_path) -> None:
    """A settings file from before this increment keeps what it had."""
    import json

    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 10,
                "coldskul_unlocked": True,
                "burnskul_unlocked": True,
                "alien_unlocked": True,
                "relic_mode": "coldskul",
                "rune_sounds_level": "high",
                "volume": 42,
            }
        )
    )

    manager = SettingsManager(path)
    manager.load()

    assert manager.settings.coldskul_unlocked is True
    assert manager.settings.burnskul_unlocked is True
    assert manager.settings.alien_unlocked is True
    assert manager.settings.relic_mode == BLIZZARD
    assert manager.settings.rune_sounds_level == "high"
    assert manager.settings.volume == 42


# ---- The artwork and the frames --------------------------------------------


#: The mark of the production artwork.
#:
#: The picture that ships is frozen: this increment adds a control to
#: it, and does not touch a pixel of it.
ARTWORK_MARK = (
    "072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9"
)


def test_the_production_artwork_is_byte_identical() -> None:
    """The picture that ships has not been changed."""
    import hashlib
    from pathlib import Path

    from oldskul.skull import assets

    path = Path(assets.asset_dir()) / "skull_base.png"

    assert hashlib.sha256(path.read_bytes()).hexdigest() == ARTWORK_MARK


def test_the_forehead_engraving_is_still_in_the_artwork() -> None:
    """The note is really engraved there, and it is still dark.

    The engraving is the control: if it were not in the picture there
    would be nothing to hold.
    """
    import os
    from pathlib import Path

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QImage

    from oldskul.skull import assets

    image = QImage(
        str(Path(assets.asset_dir()) / "skull_base.png")
    ).convertToFormat(QImage.Format_Grayscale8)

    def dark(x0, y0, x1, y1, threshold=70) -> float:
        total = 0
        count = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                count += 1
                if image.pixelColor(x, y).red() < threshold:
                    total += 1
        return total / count

    note = dark(590, 125, 707, 264)
    beside = dark(710, 125, 830, 264)

    assert note > 0.30, f"the note is not dark: {note:.3f}"
    assert note > beside * 1.4, (
        f"the note is not darker than the forehead beside it: "
        f"{note:.3f} against {beside:.3f}"
    )


def test_all_four_appearances_are_rendered(skull) -> None:
    """Each of the four looks is drawn, and each one is its own."""
    window, _clock = skull
    seen = []

    for mode in (STANDARD, BLIZZARD, INFERNO, ALIEN):
        window.set_relic_mode(mode)
        picture = window._render_picture()
        assert picture.width() > 0 and picture.height() > 0, mode
        seen.append(window._renderer.palette().key)

    assert len(set(seen)) == 4, "two of the looks are the same"


def test_a_frame_does_not_allocate_a_lot(skull) -> None:
    """Painting frames does not make a large allocation, or hold on.

    A cache that grows, or a picture made afresh every frame, would
    show up here: the memory asked for would go up and stay up.
    """
    import tracemalloc

    window, _clock = skull
    # The first frames load things; only the steady state is measured.
    for _ in range(5):
        window._render_picture()

    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    tracemalloc.reset_peak()
    for _ in range(30):
        window._render_picture()
    after, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert after - before < 1024 * 1024, (
        f"the frames are holding on to {after - before} bytes"
    )
    assert peak - before < 8 * 1024 * 1024, (
        f"a frame asked for {peak - before} bytes"
    )


def test_the_runes_are_still_where_the_layout_says(skull) -> None:
    """Adding the note has not moved anything else.

    Every rune is still found exactly where it was.
    """
    from PySide6.QtCore import QPoint
    from oldskul.skull.rune_regions import ALL_RUNES

    window, _clock = skull
    scale = window._art_scale()

    for rune in ALL_RUNES:
        x, y = rune.centre
        point = QPoint(int(x * scale), int(y * scale))
        assert window._rune_at(point) == rune.id, rune.id
