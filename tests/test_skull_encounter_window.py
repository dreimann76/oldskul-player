"""The Third Encounter in the Skull Relic window.

These are the tests that touch the window itself: the tap that starts
the encounter, the tap that gives the sequence back, the player's own
command that cancels it, and the window that goes away in the middle
of it.

The window is built for real and driven through its own pointer
events and its own clock, but nothing leaves the machine: the sounds
are recorded rather than played, and the encounter is driven by
stepping the window's clock rather than by waiting for it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.playlist.model import Playlist
from oldskul.skull.encounter import FAILURES_ALLOWED, RECOGNITION, State
from oldskul.skull.rune_regions import by_id
from oldskul.skull.rune_sounds import RuneSounds

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, monkeypatch):
    """A Skull Relic window, with the rune sounds recorded not played.

    A track is loaded and playing, because the encounter stops the
    music and has to give it back - and a music that was never playing
    is left alone.

    The player is a mock, so it is given a state that follows what it
    is told to do: a mock that always says "playing" would make the
    encounter's stopping of the music invisible.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _fake_audio = fake_qt
    state = {"value": 1}          # 1 is playing
    fake_player.playbackState.side_effect = lambda: state["value"]
    fake_player.play.side_effect = lambda: state.__setitem__("value", 1)
    fake_player.pause.side_effect = lambda: state.__setitem__("value", 0)
    fake_player.stop.side_effect = lambda: state.__setitem__("value", 2)
    # The player has a source: a mock that said it had none would
    # swallow every play request, and the music could never be given
    # back.
    fake_player.source.return_value.isEmpty.return_value = False

    played: list[str] = []
    monkeypatch.setattr(
        RuneSounds,
        "play",
        lambda self, name: played.append(name) or True,
    )
    engine = AudioEngine()
    engine.load(str(FIXTURE))
    engine.play()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    window.played_sounds = played
    yield window, engine
    window.close()


def _rune_id(position: int) -> str:
    """The rune at a jaw position."""
    from oldskul.skull.rune_regions import jaw_by_logical

    rune = jaw_by_logical(position)
    assert rune is not None
    return rune.id


def _rune_point(window, rune_id):
    """The window-space centre of a rune."""
    from PySide6.QtCore import QPoint

    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x, y = rune.centre
    return QPoint(int(x * scale), int(y * scale))


def _tap(window, rune_id) -> None:
    """Press a rune and let go again, without holding."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _rune_point(window, rune_id)
    window.mousePressEvent(
        QMouseEvent(
            QEvent.MouseButtonPress, point, QPoint(400, 400),
            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
        )
    )
    window.mouseReleaseEvent(
        QMouseEvent(
            QEvent.MouseButtonRelease, point, QPoint(400, 400),
            Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
        )
    )


def _play_the_secret(window) -> None:
    """Tap the five notes of the secret, as a player would."""
    for position in RECOGNITION:
        _tap(window, _rune_id(position))


def _turn(window, seconds: float, step: float = 0.05) -> None:
    """Turn the window's own clock."""
    for _ in range(int(seconds / step)):
        window._advance_puzzle(step)


def _until(window, state, limit: float = 60.0) -> bool:
    """Turn the window's clock until the encounter is in a state."""
    for _ in range(int(limit / 0.05)):
        window._advance_puzzle(0.05)
        if window._encounter.state() is state:
            return True
    return False


def _lose_the_conversation(window) -> None:
    """Get into the conversation and lose it."""
    _play_the_secret(window)
    _turn(window, 1.0)
    # The voice is sounding; the window told the encounter how long it
    # is, so the conversation begins when it ends.
    _until(window, State.DEMONSTRATING)
    for _ in range(FAILURES_ALLOWED):
        _until(window, State.AWAITING)
        expected = window._encounter.expected()
        wrong = next(
            position for position in range(1, 8) if position != expected[0]
        )
        _tap(window, _rune_id(wrong))
        _turn(window, 1.0)
    _turn(window, 3.0)


# ---- The tap ---------------------------------------------------------------


def test_tapping_the_secret_starts_the_encounter(skull) -> None:
    """The five notes, tapped on the jaw, start the encounter."""
    window, _engine = skull
    _play_the_secret(window)

    assert window._encounter.state() is State.FIRST_CONTACT
    assert window._encounter.is_busy()


def test_the_secret_is_heard_again_after_the_encounter_is_lost(skull) -> None:
    """The reported failure, through the window.

    The encounter was lost, the secret was tapped again, and the
    encounter never started: the voice had already sounded once and
    the encounter was waiting for a voice that was never coming.
    """
    window, _engine = skull
    _lose_the_conversation(window)

    assert window._encounter.state() is State.LISTENING, (
        "the relic was not restored"
    )

    _play_the_secret(window)

    assert window._encounter.state() is State.FIRST_CONTACT, (
        "the encounter did not start again"
        f" (it is {window._encounter.state().value})"
    )
    # And the conversation begins.  The encounter entering the first
    # contact is not enough: the relic has to answer, and the answer
    # is what the conversation waits for.
    assert _until(window, State.DEMONSTRATING), (
        "the conversation never began: the encounter is "
        f"{window._encounter.state().value}"
    )


def test_the_relic_answers_a_second_time(skull) -> None:
    """The voice sounds again, and it is the same voice."""
    window, _engine = skull
    _lose_the_conversation(window)
    voices = dict(window._encounter_voices)

    _play_the_secret(window)
    _turn(window, 1.0)

    assert window._encounter.state() is State.FIRST_CONTACT
    # The same player is used: a new attempt must not make a new one.
    assert set(window._encounter_voices) == set(voices)
    for name, voice in voices.items():
        assert window._encounter_voices[name] is voice


def test_the_relic_goes_back_to_its_own_look_after_the_encounter(skull) -> None:
    """The encounter's look is a temporary one.

    The relic is part of the way to the alien look while the
    conversation lasts - the Final Transmission is where the rest of
    the way is - and it goes back to its own look when the encounter
    is over without being won.
    """
    from oldskul.skull.palette import ALIEN_PALETTE

    window, _engine = skull
    _play_the_secret(window)
    assert window._encounter.is_busy()
    worn = window._active_palette()
    assert worn is not ALIEN_PALETTE, (
        "the encounter's look is finished before the transmission"
    )
    assert worn.bronze_grade != window._palette.bronze_grade, (
        "the relic is not wearing the encounter's look"
    )

    _lose_the_conversation(window)

    assert not window._encounter.is_busy()
    assert window._active_palette() is window._palette, (
        "the relic is still wearing the encounter's look"
    )


# ---- The player's own commands ---------------------------------------------


def test_a_pause_during_the_encounter_cancels_it(skull) -> None:
    """A player who pauses the music ends the encounter."""
    window, engine = skull
    _play_the_secret(window)
    _turn(window, 1.0)

    engine.pause()

    assert window._encounter.state() is State.LISTENING
    assert engine.playback_state() != "playing", "the music was started again"


def test_the_encounter_does_not_cancel_itself(skull) -> None:
    """The encounter's own pausing and playing are not commands.

    The engine announces the player's commands and swallows its own,
    and the encounter's music is the engine's own doing.  If it were
    announced, the encounter would cancel itself the moment it
    stopped the music.
    """
    window, engine = skull
    _play_the_secret(window)
    _turn(window, 1.0)

    assert window._encounter.state() is State.FIRST_CONTACT, (
        "the encounter cancelled itself"
    )
    assert engine.playback_state() != "playing", "the music was not stopped"


# ---- What an encounter takes away ------------------------------------------


def test_a_lost_encounter_takes_nothing_away(skull) -> None:
    """The rituals that were found are still found afterwards.

    The Third Encounter is not a ritual: it unlocks nothing and it
    takes nothing away, and a player who has found ColdSkul has still
    found ColdSkul after a lost conversation.
    """
    window, _engine = skull
    window._puzzle.mark_unlocked("coldskul")
    window.set_relic_mode("coldskul")

    _lose_the_conversation(window)

    assert window._puzzle.is_unlocked("coldskul"), "a ritual was taken away"
    assert window.relic_mode() == "coldskul", "the look was taken away"


def test_the_level_the_player_chose_is_not_changed(skull) -> None:
    """The fade is a gain on top of the level, not a change of level.

    The encounter takes the music down and brings it back, and the
    level the player chose is neither changed nor left changed.
    """
    window, engine = skull
    engine.set_volume(40)
    before = engine.listening_level()

    _play_the_secret(window)
    _turn(window, 1.0)
    assert engine.gain() < 1.0, "the music was not taken down"

    _lose_the_conversation(window)
    _turn(window, 1.0)

    assert engine.listening_level() == before, "the level was changed"
    assert engine.gain() == 1.0, "the music did not come back to full level"


# ---- The window going away -------------------------------------------------


def test_the_music_is_given_back_when_the_window_goes_away(skull) -> None:
    """A window that is closed in the middle of an encounter.

    The presentation swap closes the old window and brings up a new
    one.  The encounter that stopped the music is going away with the
    window, so the music has to be given back - otherwise it would
    stay stopped for good.
    """
    window, engine = skull
    assert engine.playback_state() == "playing", "the music was not playing"
    _play_the_secret(window)
    _turn(window, 1.0)
    assert engine.playback_state() != "playing", "the music was not stopped"

    window.close()

    assert window._encounter.state() is State.LISTENING
    assert engine.playback_state() == "playing", "the music was not given back"
    # And it is audible: there is no clock left to run a fade in, so
    # the music must not be left silent.
    assert engine.gain() == 1.0, "the music was left silent"
