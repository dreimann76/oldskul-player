"""The Final Transmission: the reward for winning the conversation.

These are the tests for the second increment of the Third Encounter:
the soundtrack that plays when the conversation is won, the sight that
goes with it, the AlienSkul look the relic keeps afterwards, and the
music that comes back at the end of it all.

The window is built for real and driven through its own clock, but
nothing leaves the machine: the soundtrack's player is a mock, so the
test says where the music is rather than waiting for it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from oldskul.playlist.model import Playlist
from oldskul.skull.encounter import RECOGNITION, State
from oldskul.skull.final_transmission import (
    PHASE_ACCELERATING,
    PHASE_CACOPHONY,
    PHASE_DECLARATION,
    PHASE_RECOGNITION,
    PHASE_SILENCE,
    PHASES,
    TABLE_SECONDS,
)
from oldskul.skull.palette import ALIEN, ALIEN_PALETTE
from oldskul.skull.rune_regions import by_id
from oldskul.skull.rune_sounds import RuneSounds

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"

#: The mark of the soundtrack that was approved.  It is the file that
#: was made for the audition, unchanged.
APPROVED_MARK = "0200a9ae9442b37827100b0de531cce5"


class StubPlayer:
    """The soundtrack's player, stood in for.

    The transmission reads its position from this, so a test says
    where the music is rather than waiting for it.  It is a player of
    its own: the mock every ``QMediaPlayer`` shares would have the
    transmission's playing and stopping showing up in the *music's*
    state, which is not what happens in the player.
    """

    def __init__(self, duration: float = TABLE_SECONDS) -> None:
        self._duration = int(duration * 1000)
        self._position = 0
        self.calls: list[str] = []
        self.mediaStatusChanged = MagicMock()

    def setSource(self, _source) -> None:
        self.calls.append("source")

    def setPosition(self, position: int) -> None:
        self._position = int(position)

    def position(self) -> int:
        return self._position

    def duration(self) -> int:
        return self._duration

    def play(self) -> None:
        self.calls.append("play")

    def stop(self) -> None:
        self.calls.append("stop")

    def at(self, seconds: float) -> None:
        """Say that the soundtrack is at this point."""
        self._position = int(seconds * 1000)


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, monkeypatch):
    """A Skull Relic window, with a music that is playing.

    The player is a mock with a state that follows what it is told to
    do, so that the encounter's stopping of the music is visible.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _fake_audio = fake_qt
    state = {"value": 1}          # 1 is playing
    fake_player.playbackState.side_effect = lambda: state["value"]
    fake_player.play.side_effect = lambda: state.__setitem__("value", 1)
    fake_player.pause.side_effect = lambda: state.__setitem__("value", 0)
    fake_player.stop.side_effect = lambda: state.__setitem__("value", 2)
    fake_player.source.return_value.isEmpty.return_value = False

    monkeypatch.setattr(
        RuneSounds, "play", lambda self, name: True
    )
    engine = AudioEngine()
    engine.load(str(FIXTURE))
    engine.play()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    stub = StubPlayer()
    window._final._player = stub
    window._final._output = None
    yield window, engine, stub
    window.close()


# ---- Helpers ---------------------------------------------------------------


def _rune_id(position: int) -> str:
    """The rune at a jaw position."""
    from oldskul.skull.rune_regions import jaw_by_logical

    rune = jaw_by_logical(position)
    assert rune is not None
    return rune.id


def _tap(window, rune_id) -> None:
    """Press a rune and let go again, without holding."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    rune = by_id(rune_id)
    scale = window.geometry_().scale_for_width(window.width())
    x, y = rune.centre
    point = QPoint(int(x * scale), int(y * scale))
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


def _win_the_conversation(window) -> None:
    """Play the secret and answer every round correctly."""
    _play_the_secret(window)
    _turn(window, 1.0)
    _until(window, State.DEMONSTRATING)
    for _ in range(400):
        state = window._encounter.state()
        if state is State.COMPLETE:
            return
        if state is State.AWAITING:
            for position in window._encounter.expected():
                _tap(window, _rune_id(position))
            _turn(window, 0.3)
            continue
        _turn(window, 0.2)


def _at(stub, seconds: float) -> None:
    """Say that the soundtrack is at this point."""
    stub.at(seconds)


# ---- The reward ------------------------------------------------------------


def test_winning_the_conversation_starts_the_transmission(skull) -> None:
    """The conversation won is the transmission."""
    window, _engine, _fake = skull
    _win_the_conversation(window)

    assert window._encounter.state() is State.COMPLETE
    assert window._final.is_busy(), "the transmission did not begin"


def test_the_transmission_plays_the_approved_soundtrack(skull) -> None:
    """The file that plays is the file that was approved."""
    window, _engine, _fake = skull
    _win_the_conversation(window)

    from oldskul.skull.rune_sounds import sample_file

    path = sample_file("final_transmission")
    assert path is not None, "the soundtrack is not in the package"
    mark = hashlib.md5(path.read_bytes()).hexdigest()
    assert mark == APPROVED_MARK, "the soundtrack is not the approved one"
    assert path.name == "final-transmission.wav"


def test_the_music_stays_stopped_while_the_transmission_plays(
    skull,
) -> None:
    """The transmission is played over the encounter's pause.

    The music must not be started between the last right answer and
    the end of the revelation: there is one pause, and it is the
    encounter's.
    """
    window, engine, _fake = skull
    _win_the_conversation(window)

    assert engine.playback_state() == "paused", (
        "the music was started again under the transmission"
    )
    assert window._final.is_busy()


def test_the_music_comes_back_when_the_transmission_is_over(skull) -> None:
    """The music goes back where it was, with the encounter's fade."""
    window, engine, fake = skull
    _win_the_conversation(window)
    assert engine.playback_state() == "paused"

    _at(fake, TABLE_SECONDS)
    _turn(window, 0.5)

    assert not window._final.is_busy(), "the transmission did not end"
    assert engine.playback_state() == "playing", "the music did not come back"


def test_music_that_was_already_paused_stays_paused(skull) -> None:
    """A player who had paused the music does not get it started."""
    window, engine, fake = skull
    engine.pause()
    assert engine.playback_state() == "paused"

    _win_the_conversation(window)
    _at(fake, TABLE_SECONDS)
    _turn(window, 0.5)

    assert engine.playback_state() == "paused", (
        "the music was started for a player who had paused it"
    )


def test_the_unlock_is_recorded_when_the_conversation_is_won(skull) -> None:
    """The reward is recorded before the transmission is even started.

    A transmission that cannot be played must not take the reward with
    it: the player won it.
    """
    window, _engine, _fake = skull
    _win_the_conversation(window)

    state = window.puzzle_state()
    assert state["alien_unlocked"] is True
    assert state["relic_mode"] == ALIEN


def test_the_relic_wears_the_alien_look_afterwards(skull) -> None:
    """AlienSkul is a look the relic keeps."""
    window, _engine, fake = skull
    _win_the_conversation(window)
    _at(fake, TABLE_SECONDS)
    _turn(window, 0.5)

    assert window.relic_mode() == ALIEN
    assert window._palette is ALIEN_PALETTE


def test_the_encounter_can_be_played_again(skull) -> None:
    """The revelation can be seen again.

    The conversation is over, and the secret starts another one: the
    player is not locked out of the reward they have earned.
    """
    window, _engine, fake = skull
    _win_the_conversation(window)
    _at(fake, TABLE_SECONDS)
    _turn(window, 0.5)

    _play_the_secret(window)

    assert window._encounter.state() is State.FIRST_CONTACT, (
        "the encounter did not start again"
    )


# ---- The sight -------------------------------------------------------------


def test_the_sight_follows_the_soundtracks_position(skull) -> None:
    """The transformation is built from the player's own position."""
    window, _engine, fake = skull
    _win_the_conversation(window)

    _at(fake, 0.5)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_RECOGNITION

    _at(fake, 4.0)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_ACCELERATING

    _at(fake, 8.5)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_CACOPHONY

    _at(fake, 10.8)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_SILENCE

    _at(fake, 15.0)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_DECLARATION


def test_the_silence_is_respected(skull) -> None:
    """In the silence the skull is still and the light has gone.

    This is the moment the whole piece is built around: 1.75 seconds
    of nothing, and the relic must not be moving through it.
    """
    window, _engine, fake = skull
    _win_the_conversation(window)

    _at(fake, 8.5)
    _turn(window, 0.1)
    loud = window._final.eye_level()
    assert loud > 0.8, "the cacophony is not loud"

    _at(fake, 11.6)
    _turn(window, 0.1)
    assert window._final.eye_level() < 0.2, (
        "the light did not go down in the silence"
    )
    assert window._final.rune_level() < 0.1, (
        "the runes did not go out in the silence"
    )
    assert all(
        level < 0.1 for _name, level in window._final.lit_runes()
    ), "the runes are still lit in the silence"


def test_nothing_travels_in_the_silence(skull) -> None:
    """The lights stop where they are while nothing is sounding."""
    window, _engine, fake = skull
    _win_the_conversation(window)

    _at(fake, 10.2)
    _turn(window, 0.1)
    first = [name for name, _level in window._final.lit_runes()]

    _at(fake, 10.9)
    _turn(window, 0.1)
    second = [name for name, _level in window._final.lit_runes()]

    assert first == second, "the lights were travelling in the silence"


def test_the_eyes_get_brighter_as_the_voices_come_in(skull) -> None:
    """The light grows with the music and does not strobe."""
    window, _engine, fake = skull
    _win_the_conversation(window)

    levels = []
    for second in (0.5, 2.0, 4.0, 6.0, 8.0, 9.5, 12.0, 15.0, 18.0):
        _at(fake, second)
        _turn(window, 0.1)
        levels.append(window._final.eye_level())

    assert levels[0] < levels[4], "the light did not grow"
    assert max(levels) <= 1.0, "the light is over the top"


def test_the_runes_are_lit_while_the_music_is(skull) -> None:
    """The lights travel along the motif, in the jaw and the forehead."""
    window, _engine, fake = skull
    _win_the_conversation(window)

    _at(fake, 4.0)
    _turn(window, 0.1)
    lit = dict(window._final.lit_runes())
    assert lit, "no rune is lit"
    assert any(name.startswith("jaw") for name in lit)
    assert any(name in ("raidho", "dagaz") for name in lit)


def test_the_grade_is_finished_by_the_end(skull) -> None:
    """The metal is black, and the green comes out of it.

    The encounter wears the alien look only part of the way; the
    transmission is where the rest of the way is.
    """
    window, _engine, fake = skull
    _play_the_secret(window)
    _turn(window, 1.0)
    assert window._encounter.is_busy()
    during = window._active_palette()
    assert during.bronze_grade != ALIEN_PALETTE.bronze_grade, (
        "the encounter is already wearing the finished look"
    )

    _win_the_conversation(window)
    _at(fake, 18.0)
    _turn(window, 0.1)
    assert window._active_palette().bronze_grade == pytest.approx(
        ALIEN_PALETTE.bronze_grade, abs=0.02
    ), "the grade is not finished"


def test_the_darkening_follows_the_phases(skull) -> None:
    """The relic goes darker as the music builds, and comes back."""
    window, _engine, fake = skull
    _win_the_conversation(window)

    _at(fake, 0.5)
    _turn(window, 0.1)
    first = window._final.darkening()

    _at(fake, 10.0)
    _turn(window, 0.1)
    deepest = window._final.darkening()

    _at(fake, 18.0)
    _turn(window, 0.1)
    last = window._final.darkening()

    assert first < deepest, "the relic did not go darker"
    assert last == deepest, (
        "the relic did not settle into the look it keeps"
    )


# ---- The player's own commands ---------------------------------------------


def test_the_player_can_stop_the_transmission(skull) -> None:
    """A stop is the player saying no, and the transmission ends."""
    window, engine, _fake = skull
    _win_the_conversation(window)
    assert window._final.is_busy()

    window._on_playback_command("stop")

    assert not window._final.is_busy(), "the transmission went on"
    assert window.puzzle_state()["alien_unlocked"] is True, (
        "the reward was taken away"
    )


def test_a_stopped_transmission_leaves_the_music_alone(skull) -> None:
    """The player's own command comes first: the music is not resumed."""
    window, engine, _fake = skull
    _win_the_conversation(window)

    window._on_playback_command("pause")

    assert engine.playback_state() == "paused", (
        "the music was started again under the player's own pause"
    )


def test_asking_for_the_music_stops_the_transmission(skull) -> None:
    """A player who asks for the music gets it, and the transmission ends.

    The transmission is the encounter's reward and the player's own
    command comes first.  What has been earned is not taken back.
    """
    window, engine, _fake = skull
    _win_the_conversation(window)

    window._on_playback_command("play")

    assert not window._final.is_busy(), "the transmission went on"
    assert window.puzzle_state()["alien_unlocked"] is True
    assert engine.gain() == 1.0, "the music cannot be heard"


# ---- The recording ---------------------------------------------------------


def test_the_recorder_is_told_about_the_transmission(skull, tmp_path) -> None:
    """A recording has the transmission in it, at the right moment."""
    window, _engine, _fake = skull
    recorder = window._recorder
    recorder._output = tmp_path / "the-transmission.mp4"
    recorder.start()

    _win_the_conversation(window)

    events = [e for e in recorder.events() if e.name == "final_transmission"]
    assert len(events) == 1, "the transmission was not told about"
    assert events[0].duration == pytest.approx(TABLE_SECONDS, abs=0.2)
    assert events[0].time > 0.0


def test_a_stopped_transmission_is_cut_short_in_the_recording(
    skull, tmp_path
) -> None:
    """A transmission that is stopped stops in the recording too."""
    window, _engine, _fake = skull
    recorder = window._recorder
    recorder._output = tmp_path / "the-transmission.mp4"
    recorder.start()

    cuts: list[tuple[str, float]] = []
    recorder.cut_event = lambda name, at: cuts.append((name, at))

    _win_the_conversation(window)
    _turn(window, 1.0)
    window._on_playback_command("stop")

    assert cuts, "the recorder was not told that the sound was cut"
    assert cuts[0][0] == "final_transmission"


# ---- The shape of the piece ------------------------------------------------


def test_the_phases_cover_the_whole_soundtrack() -> None:
    """The table is a table of the file, and it has no gaps."""
    assert PHASES[0].start == 0.0
    assert PHASES[-1].end == pytest.approx(TABLE_SECONDS)
    for before, after in zip(PHASES, PHASES[1:]):
        assert before.end == after.start, "there is a gap in the table"
        assert before.end > before.start, "a phase has no length"


def test_the_silence_is_in_the_table(skull) -> None:
    """The silence is 1.75 seconds, and it is not shortened."""
    window, _engine, fake = skull
    _win_the_conversation(window)

    _at(fake, 10.0)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_SILENCE
    _at(fake, 11.7)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_SILENCE
    _at(fake, 11.8)
    _turn(window, 0.1)
    assert window._final.phase() == PHASE_DECLARATION


# ---- The unlock, across a restart -----------------------------------------


def test_the_unlock_is_remembered_by_the_settings(tmp_path) -> None:
    """The reward is written out and read back."""
    from oldskul.settings.manager import SettingsManager

    manager = SettingsManager(tmp_path / "config.json")
    settings = manager.load()
    settings.alien_unlocked = True
    settings.relic_mode = ALIEN
    manager.save(settings)

    again = SettingsManager(tmp_path / "config.json").load()

    assert again.alien_unlocked is True, "the reward was forgotten"
    assert again.relic_mode == ALIEN, "the look was forgotten"


def test_the_relic_is_still_wearing_the_alien_look_after_a_restart(
    qapp, fake_qt, classic_theme
) -> None:
    """A player who earned it finds it still on when they come back."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=classic_theme, alien_unlocked=True,
    )
    try:
        window.restore_state({"relic_mode": ALIEN})
        assert window.relic_mode() == ALIEN, (
            "the relic came back in the wrong look"
        )
    finally:
        window.close()


def test_a_look_that_was_never_earned_is_not_put_on(
    qapp, fake_qt, classic_theme
) -> None:
    """A settings file edited by hand does not give the player the look.

    The alien look is found by winning the conversation, not by
    editing a file.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    try:
        window.restore_state({"relic_mode": ALIEN})
        assert window.relic_mode() != ALIEN, (
            "the look was given without being earned"
        )
    finally:
        window.close()


def test_repeated_encounters_leave_the_same_behind(skull) -> None:
    """Two encounters leave as much behind as one.

    The transmission is played again, and the second one is played by
    the same player and with the same voices: nothing is piled up.
    """
    window, _engine, stub = skull
    _win_the_conversation(window)
    _at(stub, TABLE_SECONDS)
    _turn(window, 0.5)
    player = window._final._player
    voices = dict(window._encounter_voices)

    _win_the_conversation(window)

    assert window._final.is_busy(), "the second transmission did not begin"
    assert window._final._player is player, "a new player was made"
    assert set(window._encounter_voices) == set(voices), (
        "a new voice was made"
    )
