"""The Third Encounter: the secret, the first contact, and the game.

These are the controller's tests.  The controller is told when a rune
is pressed and how much time has passed, and it says what should be
lit and what should be played - so the whole of the encounter can be
tested here with no window, no artwork and no sound card.
"""

from __future__ import annotations

import random
from contextlib import contextmanager

import pytest

from oldskul.skull.cinematic import FADE_IN
from oldskul.skull.encounter import (
    ALIEN_EMERALD,
    INTER_ROUND_SECONDS,
    EMERALD,
    FAILURES_ALLOWED,
    INPUT_TIMEOUT,
    RECOGNITION,
    RECOGNITION_TIMEOUT,
    ROUND_LENGTHS,
    State,
    EncounterController,
    make_sequence,
    rune_colour,
)

#: How long the First Contact voice is.  The window tells the
#: encounter this when the voice starts, and the watcher does the same.
VOICE_SECONDS = 7.1


class FakeEngine:
    """An engine that says what it is told to say, and remembers."""

    def __init__(self, state: str = "playing", position: float = 12.0):
        self.state = state
        self.position_seconds = position
        self.gain_value = 1.0
        self.calls: list[tuple] = []

    def playback_state(self) -> str:
        return self.state

    def position(self) -> float:
        return self.position_seconds

    def set_gain(self, gain: float) -> None:
        self.gain_value = gain
        self.calls.append(("gain", gain))

    def gain(self) -> float:
        return self.gain_value

    def pause(self) -> None:
        self.state = "paused"
        self.calls.append(("pause",))

    def play(self) -> None:
        self.state = "playing"
        self.calls.append(("play",))

    def seek(self, seconds: float) -> None:
        self.position_seconds = seconds
        self.calls.append(("seek", seconds))

    @contextmanager
    def internal(self):
        self.calls.append(("internal",))
        yield


class Watcher:
    """Watches what the controller asks for."""

    def __init__(self) -> None:
        self.flashes: list = []
        self.flash_sets: list[list] = []
        self.tones: list[tuple[str, str]] = []
        self.first_contacts = 0
        self.lost_contacts = 0
        self.completes = 0
        self.fades: list[float] = []
        self.pauses = 0
        self.resumes: list[tuple[float, float]] = []
        self._controller: EncounterController | None = None

    def controller(self, engine: FakeEngine, rng=None) -> EncounterController:
        """A controller that this watcher is watching."""
        controller = EncounterController(
            engine=engine,
            on_flashes=self._flashes,
            on_tone=lambda tone, purpose: self.tones.append((tone, purpose)),
            on_first_contact=self._first_contact,
            on_lost_contact=self._lost_contact,
            on_complete=self._complete,
            rng=rng if rng is not None else random.Random(1),
        )
        self._controller = controller
        return controller

    def _flashes(self, flashes) -> None:
        """The runes that are lit now, and the ones that were."""
        self.flash_sets.append(list(flashes))
        self.flashes = list(flashes)

    def _first_contact(self) -> None:
        """The relic is answering.

        The **window** tells the encounter how long the voice is, and
        it tells it only when the voice starts.  Nothing else does, so
        the watcher does the same: a controller that asked for the
        voice twice would be told twice, and one that never asked
        would never be told - which is exactly what happens when the
        voice's own flag is left behind from an earlier attempt.
        """
        self.first_contacts += 1
        if self._controller is not None:
            self._controller.first_contact_started(VOICE_SECONDS)

    def _lost_contact(self) -> None:
        self.lost_contacts += 1

    def _complete(self) -> None:
        self.completes += 1

    def tones_for(self, purpose: str) -> list[str]:
        """The tones asked for with a given reason."""
        return [tone for tone, why in self.tones if why == purpose]


@pytest.fixture
def watcher():
    """A watcher, an engine and a controller."""
    engine = FakeEngine()
    watch = Watcher()
    controller = watch.controller(engine)
    return watch, engine, controller


def _play(controller: EncounterController, positions) -> None:
    """Play a run of jaw positions, as taps."""
    from oldskul.skull.encounter import _rune_id

    for position in positions:
        controller.press(_rune_id(position))


def _run(controller: EncounterController, seconds: float, step: float = 0.05) -> None:
    """Turn the controller's clock."""
    for _ in range(int(seconds / step) + 1):
        controller.update(step)


def _run_until(
    controller: EncounterController, state: State, limit: float = 60.0
) -> None:
    """Turn the clock until the controller is in a state.

    The demonstration is a few seconds long and the player has three
    seconds to answer, so a test that simply turned the clock for half
    a minute would run the whole encounter out from under itself.
    """
    for _ in range(int(limit / 0.05)):
        controller.update(0.05)
        if controller.state() is state:
            return
    raise AssertionError(f"the encounter never reached {state.value}")


# ---- The secret ------------------------------------------------------------


def test_the_secret_is_five_notes(watcher) -> None:
    """The secret is the five notes, in order."""
    assert RECOGNITION == (3, 4, 5, 2, 1)


def test_the_first_two_notes_are_ordinary(watcher) -> None:
    """The first two notes of the secret look like any other rune.

    Nothing is announced until three notes have been right: a player
    who has found three by accident should not be sure of anything.

    Nothing is *played* either.  A rune that is touched makes the bell
    the window always makes it make, and the encounter must not ask
    for it as well - or every note of the secret would sound twice.
    """
    watch, _engine, controller = watcher
    _play(controller, (3, 4))

    assert watch.flashes == [], "a rune was lit for the first two notes"
    assert watch.tones == [], "the encounter played a sound of its own"


def test_the_third_note_is_a_faint_green(watcher) -> None:
    """The third note is the first green, and it is faint."""
    watch, _engine, controller = watcher
    _play(controller, (3, 4, 5))

    assert watch.flashes, "the third note was not lit"
    flash = watch.flashes[-1]
    assert flash.colour == EMERALD
    assert flash.strength < 0.5, "the green was not faint"


def test_the_fourth_note_is_a_stronger_green(watcher) -> None:
    """The fourth note is brighter than the third."""
    watch, _engine, controller = watcher
    _play(controller, (3, 4, 5))
    faint = watch.flashes[-1].strength
    _play(controller, (2,))

    assert watch.flashes[-1].strength > faint, "the green did not grow"


def test_the_fifth_note_begins_the_encounter(watcher) -> None:
    """The fifth note is the recognition, and the encounter starts."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)

    assert controller.state() is State.FIRST_CONTACT
    assert watch.flashes[-1].strength >= 1.0, "the pulse was not full"


def test_a_wrong_note_breaks_the_recognition(watcher) -> None:
    """A note that is not the next one breaks the fragment.

    Nothing is said about it: there is no error sound, and the relic
    goes back to listening.
    """
    watch, _engine, controller = watcher
    _play(controller, (3, 4, 7))

    assert controller.state() is State.LISTENING
    assert "wrong" not in [why for _tone, why in watch.tones], (
        "an error sound was played while the secret was being looked for"
    )


def test_a_valid_overlapping_prefix_is_kept(watcher) -> None:
    """A note that could begin the secret is kept.

    A player who stumbles through the melody and puts one note in the
    wrong place should not have to start again from the beginning.
    """
    _watch, _engine, controller = watcher
    _play(controller, (3, 4, 5, 3))

    assert controller.state() is State.RECOGNISING
    # The three is the start of the secret again, so the fourth note
    # would be the second of it.
    _play(controller, (4,))
    assert controller.state() is State.RECOGNISING


def test_the_recognition_goes_stale(watcher) -> None:
    """A fragment that is not finished goes stale."""
    _watch, _engine, controller = watcher
    _play(controller, (3, 4))
    assert controller.state() is State.RECOGNISING

    _run(controller, RECOGNITION_TIMEOUT + 0.5)
    assert controller.state() is State.LISTENING


def test_the_encounter_does_not_start_on_its_own(watcher) -> None:
    """Nothing but the five notes begins the encounter."""
    _watch, _engine, controller = watcher
    _play(controller, (1, 2, 3, 4, 5, 6, 7))

    assert controller.state() is State.LISTENING


# ---- The music -------------------------------------------------------------


def test_the_music_is_faded_out_and_stopped(watcher) -> None:
    """The music goes quiet and is stopped when the encounter begins."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    assert engine.gain() == 1.0, "the gain was moved at once"

    _run(controller, 0.5)
    assert engine.gain() == 0.0, "the music is still audible"
    assert engine.state == "paused", "the music was not stopped"


def test_the_music_is_not_started_if_it_was_not_playing(watcher) -> None:
    """An encounter begun with the music stopped does not start it."""
    watch = Watcher()
    engine = FakeEngine(state="stopped")
    controller = watch.controller(engine)
    _play(controller, RECOGNITION)
    _run(controller, 2.0)

    assert engine.state == "stopped", "the music was started"
    assert ("play",) not in engine.calls


def test_the_music_comes_back_where_it_left_off(watcher) -> None:
    """The music is put back at the place it was stopped."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _run(controller, 1.0)
    controller.cancel()

    assert engine.state == "playing", "the music was not put back"
    assert ("seek", 12.0) in engine.calls, "the music went back to the wrong place"


def test_a_cancellation_the_player_asked_for_leaves_the_music_alone(watcher) -> None:
    """A player who paused the music does not get it started again.

    The player's own command comes first.  The relic may give the
    music back when the *encounter* ends, but it must not start the
    music that the player has just paused.
    """
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _run(controller, 1.0)
    assert engine.state == "paused", "the music was not stopped"

    controller.cancel(put_the_music_back=False)

    assert engine.state == "paused", "the music was started again"
    assert ("play",) not in engine.calls, "the music was started again"


# ---- The conversation ------------------------------------------------------


def _to_the_conversation(controller: EncounterController) -> None:
    """Take the encounter as far as the first answer."""
    _run(controller, 1.0)              # the fade and the hold
    controller.first_contact_finished()


def test_the_rounds_are_the_given_lengths(watcher) -> None:
    """The four rounds are four, five, six and seven runes."""
    assert ROUND_LENGTHS == (4, 5, 6, 7)


def test_the_skull_demonstrates_the_sequence(watcher) -> None:
    """The sequence is shown, one rune at a time, in its own colour."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    assert controller.state() is State.DEMONSTRATING
    assert controller.expected(), "there is no sequence to give back"
    assert watch.tones_for("clue"), "the sequence did not sound"


def test_the_player_gives_the_sequence_back(watcher) -> None:
    """A right answer lights the rune in its colour and moves on."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)             # the demonstration finishes

    assert controller.state() is State.AWAITING
    expected = controller.expected()
    _play(controller, expected[:2])
    assert controller.entered() == expected[:2]
    assert watch.flashes[-1].colour == rune_colour(expected[1])


def test_an_answer_makes_no_sound_of_its_own(watcher) -> None:
    """The bell the rune made is the confirmation, and it is the only one.

    A rune that is touched makes the bell the window always makes it
    make.  The encounter must not ask for it as well, or every answer
    would sound twice.
    """
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    watch.tones.clear()

    _play(controller, controller.expected()[:1])

    assert watch.tones_for("note") == [], "the answer sounded a second time"


def test_a_wrong_answer_shows_the_sequence_again(watcher) -> None:
    """A wrong answer is a failure, and the same sequence is shown."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    expected = controller.expected()

    _play(controller, (7 if expected[0] != 7 else 6,))
    _run(controller, 1.0)

    assert controller.failures() == 1
    assert controller.expected() == expected, "the sequence was changed"
    assert watch.tones_for("wrong"), "there was no sound for the mistake"


def test_running_out_of_time_is_a_failure(watcher) -> None:
    """The player has a few seconds between runes."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    assert controller.state() is State.AWAITING

    _run(controller, INPUT_TIMEOUT + 0.5)
    assert controller.failures() == 1


def test_the_failures_end_the_encounter(watcher) -> None:
    """As many mistakes as are allowed, and the link is lost."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    for _ in range(FAILURES_ALLOWED):
        _run_until(controller, State.AWAITING)
        _play(controller, (7,))
        _run(controller, 1.0)

    assert controller.failures() == FAILURES_ALLOWED
    assert watch.lost_contacts == 1, "the link was not lost"


def test_the_relic_goes_back_to_what_it_was(watcher) -> None:
    """After the link is lost, the music is put back."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    for _ in range(FAILURES_ALLOWED):
        _run_until(controller, State.AWAITING)
        _play(controller, (7,))
        _run(controller, 1.0)
    _run(controller, 3.0)

    assert controller.state() is State.LISTENING
    assert engine.state == "playing", "the music was not put back"


def test_the_whole_conversation_can_be_won(watcher) -> None:
    """Four rounds given back correctly win the encounter."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    for _ in range(len(ROUND_LENGTHS)):
        _run_until(controller, State.AWAITING)   # the demonstration
        assert controller.state() is State.AWAITING
        _play(controller, controller.expected())
        _run(controller, 0.5)

    assert controller.state() is State.COMPLETE
    assert watch.completes == 1, "the encounter was not won"


def test_the_same_sequence_is_asked_again_after_a_mistake(watcher) -> None:
    """A retry is the same question, not a different one."""
    watch = Watcher()
    engine = FakeEngine()
    controller = watch.controller(engine, rng=random.Random(4))
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    expected = controller.expected()

    _play(controller, (7,))
    _run_until(controller, State.AWAITING)
    assert controller.expected() == expected


# ---- Starting again --------------------------------------------------------


def _wrong(controller: EncounterController) -> None:
    """Press a rune that is not the one that was asked for."""
    expected = controller.expected()
    wrong = next(
        position for position in range(1, 8) if position != expected[0]
    )
    _play(controller, (wrong,))


def _lose_the_conversation(
    controller: EncounterController, times: int = FAILURES_ALLOWED
) -> None:
    """Play the secret, and lose the conversation."""
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    for _ in range(times):
        _run_until(controller, State.AWAITING)
        _wrong(controller)
        _run(controller, 1.0)
    _run(controller, 3.0)     # the link is lost, and the relic restored


def _start_again(controller: EncounterController) -> None:
    """Play the secret again, and get as far as the conversation.

    This is the check that matters: the encounter has to **start**,
    not merely recognise the secret.  The green grows whether the
    encounter starts or not, so the green is not the test.
    """
    _play(controller, RECOGNITION)
    assert controller.state() is State.FIRST_CONTACT, (
        "the encounter did not start again"
        f" (it is {controller.state().value})"
    )
    _run_until(controller, State.DEMONSTRATING)
    assert controller.state() is State.DEMONSTRATING, (
        "the conversation did not begin"
        f" (it is {controller.state().value})"
    )


def test_the_encounter_can_be_started_again_after_it_is_lost(watcher) -> None:
    """The reported failure: a second attempt after a Lost Contact.

    The first attempt was lost, the secret was played again, the green
    grew - and the encounter never started, because the voice had
    already sounded once and the encounter was waiting for a voice
    that was never going to come.
    """
    watch, engine, controller = watcher
    _lose_the_conversation(controller)

    assert controller.state() is State.LISTENING, "the relic was not restored"

    _start_again(controller)

    assert watch.first_contacts == 2, "the relic did not answer a second time"


def test_three_failed_encounters_and_then_a_good_one(watcher) -> None:
    """The encounter can be failed and tried again as often as it takes."""
    watch, engine, controller = watcher

    for attempt in range(3):
        _lose_the_conversation(controller)
        assert controller.state() is State.LISTENING, (
            f"attempt {attempt + 1} did not end"
        )

    _start_again(controller)
    assert watch.first_contacts == 4, "the relic did not answer the fourth time"


def test_the_failures_are_counted_from_zero_in_every_attempt(watcher) -> None:
    """A new attempt is allowed the mistakes it is allowed.

    The failure count belongs to the attempt, and not to the player: a
    second attempt that had already spent its mistakes would be lost at
    the first one.
    """
    watch, engine, controller = watcher
    _lose_the_conversation(controller)
    assert controller.failures() == 0, "the failures were not reset"

    _start_again(controller)
    _run_until(controller, State.AWAITING)

    _wrong(controller)
    _run(controller, 1.0)
    assert controller.failures() == 1, "the failure was not counted"
    assert controller.state() is not State.LOST, (
        "the second attempt was lost at its first mistake"
    )


def test_the_encounter_can_be_started_again_after_a_timeout(watcher) -> None:
    """Two run-outs of time end the encounter, and the next one starts."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    for _ in range(FAILURES_ALLOWED):
        _run_until(controller, State.AWAITING)
        _run(controller, INPUT_TIMEOUT + 0.5)

    _run(controller, 3.0)
    assert controller.state() is State.LISTENING

    _start_again(controller)


def test_the_encounter_can_be_started_again_after_a_mistake_and_a_timeout(
    watcher,
) -> None:
    """A mistake and a run-out of time end it, and the next one starts."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    # A mistake and a timeout, and then the rest of them.
    _run_until(controller, State.AWAITING)
    _wrong(controller)
    _run(controller, 1.0)
    for _ in range(FAILURES_ALLOWED - 1):
        _run_until(controller, State.AWAITING)
        _run(controller, INPUT_TIMEOUT + 0.5)

    _run(controller, 3.0)
    assert controller.state() is State.LISTENING

    _start_again(controller)


def test_the_encounter_can_be_started_again_after_it_is_cancelled(
    watcher,
) -> None:
    """A cancellation ends the encounter, and the next one starts."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)

    controller.cancel()

    assert controller.state() is State.LISTENING
    _start_again(controller)


def test_the_encounter_can_be_started_again_after_it_is_won(watcher) -> None:
    """A won encounter is over, and the next one starts."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    for _ in range(len(ROUND_LENGTHS)):
        _run_until(controller, State.AWAITING)
        _play(controller, controller.expected())
        _run(controller, 0.5)

    assert controller.state() is State.COMPLETE

    _start_again(controller)


def test_the_music_fades_back_in(watcher) -> None:
    """The music comes back with a fade, the way the recording does.

    The recording fades the music in over the same 0.4 s, and a
    recording that fades the music in while the player hears it come
    back at full level is not a recording of what was heard.
    """
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _run(controller, 1.0)

    assert engine.gain_value == 0.0, "the music was not faded out"

    controller.cancel()
    assert engine.gain_value == 0.0, "the music came back at full level"

    _run(controller, FADE_IN / 2.0)
    assert 0.0 < engine.gain_value < 1.0, (
        f"the music did not fade in (it is at {engine.gain_value})"
    )

    _run(controller, FADE_IN)
    assert engine.gain_value == 1.0, (
        f"the music did not come back to full level ({engine.gain_value})"
    )


def test_the_music_that_was_paused_stays_paused(watcher) -> None:
    """A music that was not playing is not started."""
    engine = FakeEngine(state="stopped")
    watch = Watcher()
    controller = watch.controller(engine)
    _play(controller, RECOGNITION)
    _run(controller, 2.0)

    assert engine.state == "stopped", "the music was started"
    assert ("play",) not in engine.calls


def test_a_music_the_player_stopped_is_not_started_again(watcher) -> None:
    """The encounter puts its own music back, and nobody else's.

    The player stopped the music while the encounter was under way.
    The encounter is over, and the music stays stopped: the relic may
    give back the music *it* stopped, and not music that has been
    stopped since.
    """
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _run(controller, 1.0)
    assert engine.state == "paused", "the music was not stopped"

    engine.state = "stopped"      # the player stopped it
    controller.cancel()

    assert engine.state == "stopped", "the music was started again"
    assert ("play",) not in engine.calls


def test_a_cancellation_with_no_clock_left_leaves_the_music_at_level(
    watcher,
) -> None:
    """A window that is going away brings the music back at its level.

    There is no clock left to run a fade in, so the music must not be
    left silent: a player who swaps the presentation would otherwise
    find the music stopped for good.
    """
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _run(controller, 1.0)

    controller.cancel(with_a_fade=False)

    assert engine.state == "playing", "the music was not put back"
    assert engine.gain_value == 1.0, "the music was left silent"


# ---- The difficulty --------------------------------------------------------


def test_the_difficulty_is_the_rounds_that_are_played(watcher) -> None:
    """The rounds are as long as the difficulty says."""
    watch, engine, controller = watcher
    controller.round_lengths = (2, 3)

    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)

    assert len(controller.expected()) == 2, "the first round was the wrong length"


def test_the_difficulty_can_be_changed_while_the_conversation_is_played(
    watcher,
) -> None:
    """The rounds that have not been reached yet are the new ones.

    The round being played is left alone: the player may be part way
    through it, and a round that changes under the player's hands is
    not a round.
    """
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    assert len(controller.expected()) == 4

    controller.round_lengths = (3, 4)

    assert len(controller.expected()) == 4, "the round being played changed"
    _play(controller, controller.expected())
    _run(controller, 0.5)
    _run_until(controller, State.AWAITING)
    # The round that comes next is the second one, and it is as long
    # as the second length: the difficulty is the list of the rounds.
    assert len(controller.expected()) == 4, "the next round was not the new one"


def test_the_mistakes_can_be_changed_while_the_conversation_is_played(
    watcher,
) -> None:
    """The number of mistakes the conversation forgives takes effect at once."""
    watch, engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    controller.failures_allowed = 5

    for _ in range(4):
        _run_until(controller, State.AWAITING)
        _wrong(controller)
        _run(controller, 1.0)

    assert controller.failures() == 4, "the mistakes were not counted"
    assert controller.state() is not State.LOST, "the conversation was lost"


def test_the_mistakes_are_two_by_default(watcher) -> None:
    """The default difficulty is the one the game was played at."""
    watch, engine, controller = watcher
    assert controller.round_lengths == ROUND_LENGTHS
    assert controller.failures_allowed == FAILURES_ALLOWED


def test_a_difficulty_that_is_not_a_difficulty_is_refused(watcher) -> None:
    """Nonsense is refused, and the difficulty is left as it was."""
    watch, engine, controller = watcher

    for nonsense in ("six", (0,), (), (0, 4), (4, 999)):
        with pytest.raises(ValueError):
            controller.round_lengths = nonsense
    assert controller.round_lengths == ROUND_LENGTHS, "it was changed anyway"

    for nonsense in ("two", -1, 999):
        with pytest.raises(ValueError):
            controller.failures_allowed = nonsense
    assert controller.failures_allowed == FAILURES_ALLOWED, (
        "it was changed anyway"
    )


def test_a_difficulty_can_be_given_as_text(watcher) -> None:
    """The difficulty may be written down, which is how it is typed."""
    watch, engine, controller = watcher

    controller.round_lengths = "6, 7 8 10"
    assert controller.round_lengths == (6, 7, 8, 10)

    controller.failures_allowed = "3"
    assert controller.failures_allowed == 3


def test_the_tools_set_the_difficulty(watcher) -> None:
    """The developer's tools are how the difficulty is changed."""
    from oldskul.skull.puzzle_dev import RitualTools

    watch, engine, controller = watcher
    tools = RitualTools(None, controller)

    assert tools.set_round_lengths("4, 5") == (4, 5)
    assert tools.round_lengths() == (4, 5)
    assert tools.set_failures_allowed("4") == 4
    assert tools.failures_allowed() == 4

    with pytest.raises(ValueError):
        tools.set_round_lengths("nonsense")
    with pytest.raises(ValueError):
        tools.set_failures_allowed("nonsense")
    assert tools.round_lengths() == (4, 5), "it was changed anyway"


# ---- The sequences ---------------------------------------------------------


def test_the_sequences_are_not_the_same_note_over_and_over() -> None:
    """No sequence plays the same note three times in a row."""
    rng = random.Random(11)
    for length in ROUND_LENGTHS:
        for _ in range(20):
            sequence = make_sequence(length, rng)
            assert len(sequence) == length
            for index in range(2, length):
                assert not (
                    sequence[index] == sequence[index - 1] == sequence[index - 2]
                ), f"{sequence} has three of the same in a row"


def test_the_sequences_jump_across_the_jaw() -> None:
    """A sequence moves about: it cannot be guessed by sliding along."""
    rng = random.Random(12)
    jumps = 0
    for _ in range(20):
        sequence = make_sequence(10, rng)
        jumps += sum(
            1 for index in range(1, len(sequence))
            if abs(sequence[index] - sequence[index - 1]) >= 3
        )
    assert jumps >= 20, f"only {jumps} jumps in twenty sequences"


def test_the_same_seed_gives_the_same_sequence() -> None:
    """The sequences can be made again, which is what the tests want."""
    first = make_sequence(8, random.Random(5))
    second = make_sequence(8, random.Random(5))
    assert first == second


# ---- The colours -----------------------------------------------------------


def test_every_jaw_position_has_its_own_colour() -> None:
    """Seven runes, seven colours."""
    colours = [rune_colour(position) for position in range(1, 8)]
    assert len(set(colours)) == 7, "two runes share a colour"


def test_the_colours_are_bright_enough_to_be_told_apart() -> None:
    """No colour is nearly black, and none is nearly white.

    The relic is almost black while the encounter lasts, so a colour
    that was dark would not be seen at all.
    """
    for position in range(1, 8):
        colour = rune_colour(position)
        assert max(colour) > 0.25, f"position {position} is too dark"
        assert min(colour) < 0.95, f"position {position} is too pale"


# ---- The moment between the rounds ------------------------------------------


def _answer_the_round(controller: EncounterController) -> None:
    """Give the round back, correctly."""
    _run_until(controller, State.AWAITING)
    _play(controller, controller.expected())


def test_a_moment_passes_between_the_rounds(watcher) -> None:
    """There is a moment after a round, before the next clue."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)

    _answer_the_round(controller)

    assert controller.state() is State.BETWEEN, (
        "the next clue started at once"
    )


def test_the_moment_lasts_the_given_time(watcher) -> None:
    """The moment is as long as it says it is."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)

    _run(controller, INTER_ROUND_SECONDS - 0.2)
    assert controller.state() is State.BETWEEN, "the moment was too short"

    _run(controller, 0.4)
    assert controller.state() is State.DEMONSTRATING, (
        "the moment was too long"
    )


def test_the_first_round_has_no_moment(watcher) -> None:
    """There is nothing before the first round to prepare for."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    assert controller.state() is State.DEMONSTRATING


def test_the_last_round_goes_straight_to_the_reward(watcher) -> None:
    """After the last round there is nothing to prepare for."""
    watch, _engine, controller = watcher
    controller.round_lengths = (2, 2)
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)

    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)
    assert controller.state() is State.BETWEEN, "there was a moment"

    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)
    assert controller.state() is State.COMPLETE, (
        "the last round did not go straight to the reward"
    )


def test_a_tap_in_the_moment_is_not_an_answer(watcher) -> None:
    """A tap while the relic is acknowledging is not an answer.

    The round that is coming has not started, and a tap must not be
    counted towards it.
    """
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)

    before = list(controller.entered())
    _play(controller, controller.expected())

    assert list(controller.entered()) == before, (
        "a tap was taken for an answer"
    )
    assert controller.state() is State.BETWEEN, (
        "a tap ended the moment"
    )


def test_the_clock_is_not_running_in_the_moment(watcher) -> None:
    """The player is not running out of time while the relic is busy."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)

    _run(controller, INPUT_TIMEOUT + 1.0)

    # The moment is over and the next clue is being shown, and the
    # player has not run out of time.
    assert controller.state() is State.DEMONSTRATING, (
        "the clock ran out in the moment"
    )
    assert controller.failures() == 0, "the clock ran out in the moment"


def test_the_moment_lights_the_runes_in_emerald(watcher) -> None:
    """The relic acknowledges the answer: a light, and a bright eye."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)

    assert controller.eyes() == "success"
    assert watch.flashes, "nothing was lit"
    assert watch.flashes[-1].colour == ALIEN_EMERALD


def test_the_moment_is_ended_with_the_encounter(watcher) -> None:
    """A cancellation in the moment ends the encounter."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)

    controller.cancel()

    assert not controller.is_busy(), "the encounter went on"
    assert controller.state() is State.LISTENING


def test_the_moment_dips_the_head(watcher) -> None:
    """The skull dips as it acknowledges the answer."""
    watch, _engine, controller = watcher
    _play(controller, RECOGNITION)
    _to_the_conversation(controller)
    _run_until(controller, State.AWAITING)
    _answer_the_round(controller)

    assert controller.pitch() == 0.0, "the head moved at once"
    _run(controller, INTER_ROUND_SECONDS / 2)
    assert controller.pitch() > 1.0, "the head did not dip"
    _run(controller, INTER_ROUND_SECONDS)
    assert controller.pitch() == 0.0, "the head did not come back up"
