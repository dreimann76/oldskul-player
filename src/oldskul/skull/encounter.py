"""The Third Encounter: a secret, a first contact, and a conversation.

This is the third ritual, and it is not like the other two.  ColdSkul
and BurnSkul are started by **holding** a rune; the Third Encounter is
started by **playing** five notes in a row, in an order nothing tells
the player about.  It is a secret that has to be found, and the only
sign that anything is happening is the relic itself.

The encounter is in three parts:

* **recognition** - the five notes, and the green that grows as they
  are played right;
* **first contact** - the music stops, the skull goes dark and green,
  and the relic answers with a voice;
* **the conversation** - the skull shows a sequence of runes, and the
  player has to give it back.  Four rounds, and two mistakes are the
  end of it.

**Nothing here is announced to the player.**  There is no tooltip, no
cursor, no sound for a wrong guess and nothing in the ordinary
interface.  The relic's own light is the only sign, and it is a sign
that only shows up once three notes have been right.

The controller is told when a rune is pressed and how much time has
passed, and it says what should be lit and what should be played - the
same bargain the puzzle controller keeps, so that the whole of the
encounter can be tested with no window, no artwork and no sound card.
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional

from PySide6.QtCore import QObject, Signal

from .cinematic import FADE_IN, FADE_OUT, ease
from .rune_regions import jaw_by_logical

logger = logging.getLogger(__name__)

#: The ritual's key, for the unlock model.
THIRD = "thirdencounter"

#: The secret: the jaw positions, in the order they have to be played.
#:
#: The five notes are the ones the First Contact voice answers with,
#: an octave below the runes: D, E, C, low C, G.
RECOGNITION = (3, 4, 5, 2, 1)

#: How long the recognition lasts without a note, in seconds.
#:
#: Long enough to play five notes slowly and not long enough that a
#: forgotten fragment is still there hours later.
RECOGNITION_TIMEOUT = 3.5

#: How long the music takes to fade out, in seconds.
FADE_SECONDS = FADE_OUT

#: How long the skull is held dark and silent before the voice, in
#: seconds.
HOLD_SECONDS = 0.25

#: The rounds: how many runes each one has.
#:
#: The first is long enough to be a pattern and short enough to be
#: held in the head; the last is not.
#:
#: This is the **default** difficulty.  It is the encounter's
#: ``round_lengths`` until somebody changes it, and it is the only
#: place the numbers are written down.
#:
#: These are the numbers the release ships with: four runes, then
#: five, six and seven.
ROUND_LENGTHS = (4, 5, 6, 7)

#: The longest a round may be.
#:
#: The jaw has seven runes, so a round longer than this is not a
#: round anybody can hold in their head - but the difficulty is
#: adjustable, and somebody adjusting it is allowed to try.
MAX_ROUND_LENGTH = 30

#: How long the player has between runes, in seconds.
INPUT_TIMEOUT = 3.0

#: The moment between two rounds, in seconds.
#:
#: The relic acknowledges the answer before it shows the next clue,
#: and the player is given that moment to be ready for it.  It is a
#: number and not a rule, so that it can be tuned.
INTER_ROUND_SECONDS = 2.0

#: How far the head comes down in that moment, in degrees.
#:
#: It is a small movement: the skull dips as it acknowledges the
#: answer and comes back up for the next clue.
INTER_ROUND_PITCH = 2.5

#: The emerald the acknowledgement is lit in.
#:
#: It is the alien look's own key, so that the moment belongs to the
#: same light the eyes are in.
ALIEN_EMERALD = (0.20, 0.95, 0.55)

#: How many wrong answers end the encounter by default.
#:
#: Like the round lengths, this is the **default**: it is the
#: encounter's ``failures_allowed`` until somebody changes it.
#:
#: Five mistakes are forgiven, which is enough that a wrong answer is
#: an accident rather than the end of the conversation.
FAILURES_ALLOWED = 5

#: The most mistakes a conversation may forgive.
MAX_FAILURES_ALLOWED = 20

#: How long a rune is lit during a demonstration, in seconds.
DEMO_STEP_SECONDS = 0.62

#: The gap between two runes of a demonstration, in seconds.
DEMO_GAP_SECONDS = 0.22

#: How long a rune is lit when the player gives it, in seconds.
ANSWER_FLASH_SECONDS = 0.45

#: How long the eyes flicker when the player gets it wrong, in
#: seconds.
ERROR_FLASH_SECONDS = 0.40

#: The colour the encounter's own light is: an eerie emerald.
EMERALD = (0.18, 0.86, 0.48)

#: The colour each jaw rune has in the conversation.
#:
#: Seven colours that can be told apart at a glance, in a row, and
#: against a skull that is almost black.  They are the rune's
#: identity and not the encounter's: a rune keeps its place, its
#: symbol and its note whatever colour it is lit.
RUNE_COLOURS: dict[int, tuple[float, float, float]] = {
    1: (1.00, 0.70, 0.29),   # amber
    2: (0.22, 0.85, 0.96),   # cyan
    3: (0.67, 0.51, 1.00),   # violet
    4: (0.77, 0.95, 0.30),   # lime
    5: (1.00, 0.44, 0.68),   # rose
    6: (0.33, 0.56, 1.00),   # cobalt
    7: (1.00, 0.47, 0.32),   # orange-red
}


def rune_colour(position: int) -> tuple[float, float, float]:
    """The colour a jaw position is lit in during the conversation."""
    return RUNE_COLOURS.get(int(position), EMERALD)


def colour_for_rune(rune_id: str) -> tuple[float, float, float]:
    """The colour a rune is lit in, from its id."""
    rune = jaw_by_logical(_position_of(rune_id))
    if rune is None:
        return EMERALD
    return rune_colour(rune.logical)


def _position_of(rune_id: str) -> int:
    """The jaw position a rune id holds, or zero."""
    for position in range(1, 8):
        rune = jaw_by_logical(position)
        if rune is not None and rune.id == rune_id:
            return position
    return 0


class State(Enum):
    """Where the encounter is."""

    #: Nothing is happening: the secret is being looked for.
    LISTENING = "listening"

    #: Some of the secret has been played right, and the rest is
    #: expected before the fragment goes stale.
    RECOGNISING = "recognising"

    #: The music has gone, the skull is dark, and the voice is coming.
    FIRST_CONTACT = "first_contact"

    #: The skull is showing a sequence.
    DEMONSTRATING = "demonstrating"

    #: The player is giving the sequence back.
    AWAITING = "awaiting"

    #: Something was wrong.  The sequence is shown again.
    FAILED = "failed"

    #: The link has been lost.  The relic goes back to what it was.
    LOST = "lost"

    #: A round has been given back, and the next one is a moment away.
    BETWEEN = "between"

    #: The conversation is over, and the encounter is won.
    COMPLETE = "complete"


@dataclass
class Flash:
    """A rune that is lit, and for how long.

    The same shape the puzzle controller uses, so that the relic's
    painter can be given either without knowing which is which.
    """

    #: The rune that is lit.
    rune_id: str

    #: The colour it is lit in.
    colour: tuple[float, float, float]

    #: How long it has left to burn.
    remaining: float = 0.0

    #: How brightly it is lit.
    strength: float = 1.0

    #: How long it was asked for, so that it can be faded out.
    total: float = 0.0


@dataclass
class Step:
    """One moment of a demonstration: a rune lit, or a pause."""

    rune_id: Optional[str]
    duration: float


def _checked_seconds(value, what: str) -> float:
    """A number of seconds, checked.

    It has to be a number, and it has to be a sensible one: a clock
    that is not running and a moment that lasts for ever are both
    worse than the number the developer meant.
    """
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be a number of seconds") from None
    if not (0.0 <= seconds <= 600.0):
        raise ValueError(f"{what} must be between 0 and 600 seconds")
    return seconds


def check_round_lengths(lengths) -> tuple[int, ...]:
    """The round lengths, checked.

    A round needs at least one rune, and there has to be at least one
    round.  The lengths are numbers of runes and nothing else.

    Raises :class:`ValueError` with a message that can be shown to
    whoever asked for them.
    """
    try:
        numbers = [int(length) for length in lengths]
    except (TypeError, ValueError):
        raise ValueError("the rounds must be numbers of runes") from None
    if not numbers:
        raise ValueError("there are no rounds")
    for number in numbers:
        if number < 1:
            raise ValueError("a round needs at least one rune")
        if number > MAX_ROUND_LENGTH:
            raise ValueError(
                f"a round of {number} runes is longer than "
                f"{MAX_ROUND_LENGTH}"
            )
    return tuple(numbers)


def parse_round_lengths(text: str) -> tuple[int, ...]:
    """The round lengths in a piece of text, as numbers.

    ``"4, 5, 6, 7"`` is four rounds of four, five, six and seven
    runes.  A comma, a space or nothing at all will do as a
    separator, and the text may be in any order.

    Raises :class:`ValueError` when the text is not a set of round
    lengths.
    """
    words = str(text).replace(",", " ").split()
    numbers = []
    for word in words:
        try:
            numbers.append(int(word))
        except ValueError:
            raise ValueError(f"{word!r} is not a number of runes") from None
    return check_round_lengths(numbers)


def check_failures_allowed(value) -> int:
    """The number of mistakes a conversation may forgive, checked.

    Zero is allowed: a conversation that ends at the first mistake is
    a conversation, and somebody tuning the difficulty is allowed to
    ask for it.
    """
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError("the mistakes must be a number") from None
    if number < 0:
        raise ValueError("a conversation cannot forgive fewer than nothing")
    if number > MAX_FAILURES_ALLOWED:
        raise ValueError(
            f"a conversation cannot forgive more than {MAX_FAILURES_ALLOWED}"
            " mistakes"
        )
    return number


def parse_failures_allowed(text: str) -> int:
    """The number of mistakes in a piece of text.

    Raises :class:`ValueError` when the text is not a number.
    """
    try:
        number = int(str(text).strip())
    except ValueError:
        raise ValueError(
            f"{text!r} is not a number of mistakes"
        ) from None
    return check_failures_allowed(number)


def make_sequence(length: int, rng: random.Random) -> tuple[int, ...]:
    """A sequence of jaw positions for the player to give back.

    The rules are all here, in one place:

    * the same note is never played three times in a row;
    * a jump across the jaw happens every few notes, so that the
      sequence cannot be guessed by sliding along it;
    * a note may be repeated, because the player has to be able to
      hear a repeat as a repeat.

    The random source is the caller's, so that a test can ask for the
    same sequence twice.
    """
    sequence: list[int] = []
    for index in range(length):
        choices = list(range(1, 8))
        if len(sequence) >= 2 and sequence[-1] == sequence[-2]:
            # Three of the same would be a drum, not a melody.
            choices = [p for p in choices if p != sequence[-1]]
        if sequence and index % 4 == 3:
            far = [p for p in choices if abs(p - sequence[-1]) >= 3]
            if far:
                choices = far
        sequence.append(rng.choice(choices))
    return tuple(sequence)


class EncounterController(QObject):
    """The Third Encounter, from the first note to the last.

    The controller owns the music's stopping and the game's rules,
    and it says what should be lit and what should be played.  The
    window draws and plays what it is told.

    Parameters
    ----------
    engine
        The player.  The encounter pauses the music and puts it back,
        and does not touch the track, the queue, the position or the
        level the player chose.
    on_flashes
        Called with the runes that are lit, whenever that changes.
    on_tone
        Called with a rune id and the reason it should sound.
    on_first_contact
        Called when the voice is to be played.
    on_lost_contact
        Called when the link has been lost.
    on_complete
        Called when the conversation has been won.  It may say that the
        reward has taken the music over, by returning True: the
        Final Transmission is played over the pause the encounter made,
        and the music is put back when it is over - not by the
        encounter, which must not put it back twice.
    rng
        Where the sequences come from.  A test passes its own, so that
        the same game can be played twice.
    round_lengths
        How many runes each round has.  The default is
        :data:`ROUND_LENGTHS`; it may also be changed while the
        encounter is under way, and the rounds that have not been
        reached yet are played at the new lengths.
    failures_allowed
        How many wrong answers the conversation forgives.  The default
        is :data:`FAILURES_ALLOWED`, and it may be changed while the
        encounter is under way.
    """

    #: Emitted when the music begins to fade out, with the length of
    #: the fade.  A recorder has to be told: a fade that is only seen
    #: afterwards is a fade in the wrong place.
    music_fading_out = Signal(float)

    #: Emitted when the music has been faded out and stopped.
    music_paused = Signal()

    #: Emitted when the music has been put back, with the position in
    #: the track and the length of the fade in.
    music_resumed = Signal(float, float)

    #: Emitted when the encounter has begun.
    started = Signal()

    #: Emitted when the encounter is over: True when it was won.
    finished = Signal(bool)

    def __init__(
        self,
        engine=None,
        on_flashes: Optional[Callable[[list], None]] = None,
        on_tone: Optional[Callable[[str, str], None]] = None,
        on_first_contact: Optional[Callable[[], None]] = None,
        on_lost_contact: Optional[Callable[[], None]] = None,
        on_complete: Optional[Callable[[], bool]] = None,
        rng: Optional[random.Random] = None,
        round_lengths=None,
        failures_allowed=None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._on_flashes = on_flashes
        self._on_tone = on_tone
        self._on_first_contact = on_first_contact
        self._on_lost_contact = on_lost_contact
        self._on_complete = on_complete
        self._rng = rng if rng is not None else random.Random()

        self._state = State.LISTENING
        # The notes of the secret that have been played right.
        self._prefix: list[int] = []
        self._prefix_left = 0.0
        # The music, before the encounter touched it.
        self._was_playing = False
        self._resume_position = 0.0
        self._gain = 1.0
        # The fade out, and the hold.
        self._phase_left = 0.0
        self._fading = ""
        # Where the fade out starts from: the level the music is at
        # when the encounter takes it.
        self._fade_out_from = 1.0
        # The fade back in, when the music is put back.
        self._fade_in_left = 0.0
        # The voice, and how far into it the encounter is.
        self._voice_started = False
        self._voice_left = 0.0
        self._voice_position = 0.0
        # The conversation.
        self._round = 0
        self._sequences: list[tuple[int, ...]] = []
        self._input: list[int] = []
        self._failures = 0
        # The difficulty: how many runes each round has, and how many
        # mistakes the conversation forgives.  Both may be changed
        # while the encounter is under way.
        self._round_lengths = check_round_lengths(
            round_lengths if round_lengths is not None else ROUND_LENGTHS
        )
        self._failures_allowed = (
            check_failures_allowed(failures_allowed)
            if failures_allowed is not None
            else FAILURES_ALLOWED
        )
        self._steps: list[Step] = []
        self._step_index = 0
        self._step_left = 0.0
        self._input_left = 0.0
        self._interval_left = 0.0
        # How long the player has to answer, and how long the moment
        # between the rounds is.  They are numbers, and a developer
        # may change them.
        self._input_timeout = INPUT_TIMEOUT
        self._inter_round = INTER_ROUND_SECONDS
        self._flashes: list[Flash] = []
        # The eyes, and how they are behaving.
        self._eyes = "quiet"
        self._eyes_left = 0.0

    # ---- What is going on -------------------------------------------------

    def state(self) -> State:
        """Where the encounter is."""
        return self._state

    def is_busy(self) -> bool:
        """Whether the encounter is under way.

        The secret is not busy: the relic is doing what it always
        does, and listening.  Nor is a finished encounter: it is over,
        and the relic has gone back to what it was.
        """
        return self._state not in (
            State.LISTENING, State.RECOGNISING, State.COMPLETE,
        )

    def is_encounter(self) -> bool:
        """Whether the encounter itself has begun.

        The difference matters to the recorder: the secret is played
        with the music going on, and the encounter stops it.
        """
        return self.is_busy()

    def round_index(self) -> int:
        """Which round of the conversation is being played, from zero."""
        return self._round

    # ---- The difficulty ----------------------------------------------------

    @property
    def input_timeout(self) -> float:
        """How long the player has to give the sequence back.

        It is a number and not a rule, so that a developer can make
        the conversation easier or harder while it is played.
        """
        return self._input_timeout

    @input_timeout.setter
    def input_timeout(self, value) -> None:
        self._input_timeout = _checked_seconds(value, "the answer clock")

    @property
    def inter_round(self) -> float:
        """The moment between the rounds, in seconds."""
        return self._inter_round

    @inter_round.setter
    def inter_round(self, value) -> None:
        self._inter_round = _checked_seconds(value, "the moment between the rounds")

    @property
    def round_lengths(self) -> tuple[int, ...]:
        """How many runes each round has.

        The rounds that have not been reached yet are played at these
        lengths: a round's sequence is made when the round comes, and
        not all at once, so that a difficulty that is changed in the
        middle of a conversation is the difficulty the rest of the
        conversation is played at.

        The round being played is not changed: the player may be part
        way through it.
        """
        return self._round_lengths

    @round_lengths.setter
    def round_lengths(self, lengths) -> None:
        """Set how many runes each round has.

        The lengths may be given as a sequence of numbers or as a
        piece of text - ``"4, 5, 6, 7"`` - and they are checked
        before they are used.

        Raises :class:`ValueError` when the lengths are not lengths.
        """
        if isinstance(lengths, str):
            lengths = parse_round_lengths(lengths)
        self._round_lengths = check_round_lengths(lengths)

    @property
    def failures_allowed(self) -> int:
        """How many wrong answers the conversation forgives."""
        return self._failures_allowed

    @failures_allowed.setter
    def failures_allowed(self, value) -> None:
        """Set how many wrong answers the conversation forgives.

        The value may be given as a number or as a piece of text -
        ``"2"`` - and it is checked before it is used.  It takes
        effect at once: a conversation that is one mistake from being
        lost can be given another.

        Raises :class:`ValueError` when the value is not a number of
        mistakes.
        """
        if isinstance(value, str):
            value = parse_failures_allowed(value)
        self._failures_allowed = check_failures_allowed(value)

    def expected(self) -> tuple[int, ...]:
        """The positions the player has to give back."""
        if self._round >= len(self._round_lengths):
            return ()
        if self._round >= len(self._sequences):
            return ()
        return self._sequences[self._round]

    def entered(self) -> tuple[int, ...]:
        """The positions the player has given so far."""
        return tuple(self._input)

    def failures(self) -> int:
        """How many wrong answers there have been."""
        return self._failures

    def pitch(self) -> float:
        """How far the head comes down, in degrees.

        During the moment between the rounds the skull dips as it
        acknowledges the answer, and comes back up for the next clue.
        It is a small movement, and it is smooth.
        """
        if self._state is not State.BETWEEN:
            return 0.0
        if self._inter_round <= 0.0:
            return 0.0
        share = 1.0 - abs(
            2.0 * (self._interval_left / self._inter_round) - 1.0
        )
        return INTER_ROUND_PITCH * share

    def eyes(self) -> str:
        """How the eyes are behaving: quiet, asking, or startled."""
        return self._eyes

    def flashes(self) -> list[Flash]:
        """The runes that are lit at this moment."""
        return list(self._flashes)

    def lit_runes(self) -> list[str]:
        """The ids of the runes that are lit."""
        return [f.rune_id for f in self.flashes()]

    def describe(self) -> str:
        """A readable account of where the encounter is.

        This is for the developer tools: a line of text, not a
        picture, so that it can be written into a log.
        """
        parts = [f"state: {self._state.value}"]
        if self._prefix:
            parts.append(f"secret: {' '.join(str(p) for p in self._prefix)}")
        if self._sequences:
            parts.append(
                f"round {self._round + 1} of {len(self._round_lengths)}"
            )
            parts.append(
                f"expected: {' '.join(str(p) for p in self.expected()) or '-'}"
            )
            parts.append(
                f"entered: {' '.join(str(p) for p in self._input) or '-'}"
            )
        parts.append(f"failures: {self._failures}")
        # The difficulty, so that a log says what the conversation was
        # actually played at.
        parts.append(
            "difficulty: "
            + ", ".join(str(length) for length in self._round_lengths)
            + f"; mistakes allowed: {self._failures_allowed}"
        )
        return "; ".join(parts)

    # ---- The player's hands ------------------------------------------------

    def press(self, rune_id: str) -> None:
        """The player pressed a rune.

        While the conversation is under way this is an answer.  Before
        it, this is a note in the secret.
        """
        if self._state in (State.AWAITING, State.FAILED):
            self._answer(rune_id)
            return
        if self._state in (State.DEMONSTRATING, State.FIRST_CONTACT):
            # The skull is saying something.  The player is not
            # expected to answer yet, and a stray note is not taken for
            # a secret.
            return
        if self.is_busy():
            return
        self._heard(rune_id)

    def hold_start(self, rune_id: str) -> None:
        """The player started holding a rune.

        The encounter has no initiators, so a hold is nothing here.
        """
        return

    def hold_end(self, rune_id: str) -> None:
        """The player let go of a rune."""
        return

    # ---- The clock ---------------------------------------------------------

    def update(self, seconds: float) -> None:
        """Move the encounter on by the given number of seconds."""
        if seconds <= 0.0:
            return

        # The fade back in runs whatever the encounter is doing: it is
        # the music coming back, and the music does not care whether
        # the conversation was won or lost.
        if self._fade_in_left > 0.0:
            self._fade_in_left -= seconds
            fraction = max(0.0, min(1.0, 1.0 - self._fade_in_left / FADE_IN))
            self._set_gain(ease(fraction))
            if self._fade_in_left <= 0.0:
                self._set_gain(1.0)

        if self._flashes:
            for flash in self._flashes:
                flash.remaining -= seconds
            still = [f for f in self._flashes if f.remaining > 0.0]
            if len(still) != len(self._flashes):
                self._flashes = still
                self._notify_flashes()

        if self._eyes_left > 0.0:
            self._eyes_left -= seconds
            if self._eyes_left <= 0.0 and self._eyes != "quiet":
                self._eyes = "quiet"

        if self._state == State.RECOGNISING:
            self._prefix_left -= seconds
            if self._prefix_left <= 0.0:
                # The fragment has gone stale.  Nothing says so.
                self._prefix = []
                self._state = State.LISTENING

        elif self._state == State.FIRST_CONTACT:
            self._first_contact_step(seconds)

        elif self._state == State.DEMONSTRATING:
            self._demonstration_step(seconds)

        elif self._state == State.BETWEEN:
            self._between_step(seconds)

        elif self._state == State.AWAITING:
            self._input_left -= seconds
            if self._input_left <= 0.0:
                self._fail("the player ran out of time")

        elif self._state == State.FAILED:
            self._phase_left -= seconds
            if self._phase_left <= 0.0:
                self._show_the_sequence_again()

        elif self._state == State.LOST:
            self._phase_left -= seconds
            if self._phase_left <= 0.0:
                self._restore()

    # ---- The secret --------------------------------------------------------

    def _heard(self, rune_id: str) -> None:
        """A note was played while the relic was listening."""
        position = _position_of(rune_id)
        if position == 0:
            return
        wanted = RECOGNITION[len(self._prefix)] \
            if len(self._prefix) < len(RECOGNITION) else None
        if position == wanted:
            self._prefix.append(position)
            self._prefix_left = RECOGNITION_TIMEOUT
            self._state = State.RECOGNISING
            self._secret_note(rune_id, len(self._prefix))
            if len(self._prefix) == len(RECOGNITION):
                self._begin_encounter()
            return
        # The note was wrong.  Nothing is said about it, and the
        # fragment is broken - except that any part of what was just
        # played that could begin the secret is kept, so that a player
        # who stumbles through the melody twice is not stopped by one
        # wrong note in the middle of the first attempt.
        self._prefix = _longest_prefix_suffix(self._prefix + [position])
        self._prefix_left = RECOGNITION_TIMEOUT
        self._state = State.RECOGNISING if self._prefix else State.LISTENING
        self._secret_note(rune_id, len(self._prefix))

    def _secret_note(self, rune_id: str, count: int) -> None:
        """The light of a note of the secret.

        The first two notes are ordinary: the relic does what it
        always does with a rune that is touched.  The third is the
        first green, and it is faint, because a player who has found
        three notes by accident should not be sure of anything yet.

        **There is no sound of the encounter's own here.**  A rune
        that is touched makes the bell the window always makes it
        make, and the secret is five of those bells - which is exactly
        what the secret is.  Asking for the note as well would make
        every note of the secret sound twice.
        """
        if count <= 2:
            return
        if count == 3:
            self._flash(rune_id, EMERALD, 0.5, 0.35)
            return
        if count == 4:
            self._flash(rune_id, EMERALD, 0.7, 0.65)
            return
        # The fifth: the whole jaw, and the recognition.
        self._flash(rune_id, EMERALD, 1.0, 1.0)

    # ---- The encounter -----------------------------------------------------

    def _clear_the_attempt(self) -> None:
        """Put everything that belongs to one attempt back to nothing.

        An attempt is the secret, the first contact and the
        conversation.  Everything it leaves behind belongs to that
        attempt alone: the voice's flags, the failures, the round, the
        sequences, the steps, the timeouts and the eyes.

        **Nothing may be carried into the next attempt.**  A flag that
        is left behind is a flag that says something untrue about the
        attempt that follows - and the voice's flag is the one that
        matters most: a voice that has already sounded once would
        never sound again, and the encounter would wait for a voice
        that was never going to come.

        The secret is *not* touched: the fragment of the secret that
        has been played right belongs to the listening, not to an
        attempt.
        """
        self._voice_started = False
        self._voice_left = 0.0
        self._voice_position = 0.0
        self._failures = 0
        self._round = 0
        self._sequences = []
        self._input = []
        self._steps = []
        self._step_index = 0
        self._step_left = 0.0
        self._input_left = 0.0
        self._interval_left = 0.0
        self._eyes = "quiet"
        self._eyes_left = 0.0

    def _begin_encounter(self) -> None:
        """The secret has been played: the encounter begins."""
        logger.info("The Third Encounter begins")
        # A new attempt begins with nothing left over from the last
        # one.
        self._clear_the_attempt()
        self._state = State.FIRST_CONTACT
        self._was_playing = (
            self._engine is not None
            and self._engine.playback_state() == "playing"
        )
        self._resume_position = (
            self._engine.position() if self._engine is not None else 0.0
        )
        # A fade back in that is still running is abandoned: the music
        # is where it is, and the fade out starts from there rather
        # than from full level.  The ordinary case - the music at full
        # level - is the same fade it always is.
        self._fade_in_left = 0.0
        self._fading = "out"
        self._phase_left = FADE_SECONDS
        self._fade_out_from = (
            self._engine.gain() if self._engine is not None else 1.0
        )
        self._gain = self._fade_out_from
        self.music_fading_out.emit(FADE_SECONDS)
        self.started.emit()

    def _first_contact_step(self, seconds: float) -> None:
        """The music goes, the skull goes dark, and the voice comes."""
        if self._fading == "out":
            self._phase_left -= seconds
            remaining = max(0.0, self._phase_left)
            self._gain = self._fade_out_from * ease(remaining / FADE_SECONDS)
            self._set_gain(self._gain)
            if self._phase_left <= 0.0:
                self._gain = 0.0
                self._set_gain(0.0)
                self._pause_music()
                self._fading = ""
                self._phase_left = HOLD_SECONDS
            return
        if self._phase_left > 0.0:
            # The hold: the skull is dark and there is nothing to hear.
            self._phase_left -= seconds
            return
        if not self._voice_started:
            self._first_contact()
            return
        if self._voice_left > 0.0:
            # The voice is sounding.
            self._voice_left -= seconds
            self._voice_position += seconds
            if self._voice_left <= 0.0:
                self.first_contact_finished()
            return

    def _first_contact(self) -> None:
        """The relic answers."""
        logger.info("First contact")
        self._eyes = "asking"
        self._voice_started = True
        if self._on_first_contact is not None:
            self._on_first_contact()

    def first_contact_started(self, seconds: float) -> None:
        """The voice is sounding, and it is this long.

        The encounter keeps the count, because the encounter is what
        knows how far into the voice it is - and the eyes have to
        answer the voice that is sounding, not a clock of their own.
        """
        self._voice_left = max(0.0, float(seconds))

    def voice_position(self) -> float:
        """How far into the voice the encounter is, in seconds."""
        return self._voice_position

    def first_contact_finished(self) -> None:
        """The voice has finished: the conversation begins."""
        if self._state != State.FIRST_CONTACT:
            return
        self._eyes = "quiet"
        self._voice_left = 0.0
        self._voice_position = 0.0
        self._round = 0
        self._sequences = []
        self._failures = 0
        self._show_the_sequence()

    # ---- The conversation --------------------------------------------------

    def _make_the_round(self) -> tuple[int, ...]:
        """The round's sequence, made when the round is reached.

        The sequence is made when its round comes and not all at once,
        so that a difficulty that is changed in the middle of a
        conversation is the difficulty the rounds that are still to
        come are played at.

        A round that has been made is not made again: a mistake shows
        the same sequence once more, and it has to be the same one.
        """
        if self._round < len(self._sequences):
            return self._sequences[self._round]
        length = self._round_lengths[self._round]
        sequence = make_sequence(length, self._rng)
        self._sequences.append(sequence)
        return sequence

    def _show_the_sequence(self) -> None:
        """The skull shows the round's sequence."""
        self._input = []
        self._steps = []
        for index, position in enumerate(self._make_the_round()):
            if index:
                self._steps.append(Step(None, DEMO_GAP_SECONDS))
            self._steps.append(Step(_rune_id(position), DEMO_STEP_SECONDS))
        self._step_index = 0
        self._step_left = 0.0
        self._state = State.DEMONSTRATING
        self._advance_step()

    def _show_the_sequence_again(self) -> None:
        """The sequence is shown again after a mistake.

        The same sequence, and not a new one: the player is being
        asked the same thing twice, and a different pattern would be
        a different question.
        """
        logger.info("The sequence is shown again")
        self._show_the_sequence()

    def _advance_step(self) -> None:
        """Move to the next moment of the demonstration."""
        if self._step_index >= len(self._steps):
            self._state = State.AWAITING
            self._input = []
            self._input_left = self._input_timeout
            # The eyes say that it is the player's turn.  There is no
            # sign that anything is happening, because there is
            # nothing to announce.
            self._eyes = "asking"
            return
        step = self._steps[self._step_index]
        self._step_index += 1
        self._step_left = step.duration
        if step.rune_id is not None:
            self._flash(
                step.rune_id, colour_for_rune(step.rune_id),
                step.duration, 1.0,
            )
            self._play(step.rune_id, "clue")

    def _demonstration_step(self, seconds: float) -> None:
        """The demonstration is running."""
        self._step_left -= seconds
        if self._step_left > 0.0:
            return
        self._advance_step()

    def _answer(self, rune_id: str) -> None:
        """The player gave a rune while the conversation was under way."""
        if self._state != State.AWAITING:
            return
        position = _position_of(rune_id)
        expected = self.expected()
        index = len(self._input)
        if index >= len(expected) or position != expected[index]:
            self._fail("the answer was wrong")
            return
        self._input.append(position)
        self._flash(rune_id, colour_for_rune(rune_id), ANSWER_FLASH_SECONDS)
        # The bell the rune made when it was touched is the
        # confirmation that the answer was right - the same bargain
        # the rituals keep.  Nothing is stacked on it.
        #
        # Every right answer buys the player more time.
        self._input_left = self._input_timeout
        if len(self._input) == len(expected):
            self._round_finished()

    def _round_finished(self) -> None:
        """A round has been given back correctly."""
        logger.info("Round %d is done", self._round + 1)
        self._eyes = "quiet"
        self._round += 1
        if self._round >= len(self._round_lengths):
            # The last round goes straight on to the reward: there is
            # nothing to prepare for after it.
            self._won()
            return
        self._begin_the_interval()

    def _begin_the_interval(self) -> None:
        """The moment between two rounds.

        The relic acknowledges the answer before it shows the next
        clue, so that the player is given a moment to be ready for it.

        **The player's own input is not wanted here.**  A tap in this
        moment is not an answer to the round that has not begun, and
        the clock for that round is not running either: it starts when
        the clue is shown.
        """
        logger.info("The moment between the rounds")
        self._state = State.BETWEEN
        self._interval_left = self._inter_round
        self._eyes = "success"
        self._eyes_left = self._inter_round
        self._flash_the_round()

    def _flash_the_round(self) -> None:
        """Light the runes of the round that was given back.

        They are lit together, in the alien look's own emerald, and
        they fade: it is the relic saying that the answer was right.
        """
        for rune_id in self._sequence_runes():
            self._flash(
                rune_id, ALIEN_EMERALD, self._inter_round * 0.6, 0.7
            )

    def _sequence_runes(self) -> list[str]:
        """The runes of the round that was just given back.

        They are the runes of the demonstration that was shown: the
        player gave that sequence back, and these are the runes that
        were in it.
        """
        return [
            step.rune_id for step in self._steps if step.rune_id is not None
        ]

    def _between_step(self, seconds: float) -> None:
        """The moment between the rounds is running."""
        self._interval_left -= seconds
        if self._interval_left > 0.0:
            return
        self._show_the_sequence()

    def _fail(self, reason: str) -> None:
        """Something went wrong."""
        logger.info("The encounter failed: %s", reason)
        self._failures += 1
        self._input = []
        self._eyes = "startled"
        self._eyes_left = ERROR_FLASH_SECONDS
        self._play("", "wrong")
        self._state = State.FAILED
        self._phase_left = ERROR_FLASH_SECONDS
        if self._failures >= self._failures_allowed:
            self._lost()

    def _lost(self) -> None:
        """The link has been lost."""
        logger.info("The link has been lost")
        self._state = State.LOST
        self._eyes = "quiet"
        self._phase_left = 1.2
        if self._on_lost_contact is not None:
            self._on_lost_contact()
        self.finished.emit(False)

    def _won(self) -> None:
        """The conversation has been won.

        The reward is the Final Transmission, and the reward may want
        the music for itself: it is played over the pause the
        encounter made, and it puts the music back when it is over.
        The encounter therefore does not put the music back when the
        reward has taken it over - the music must not be started
        twice, and the fade must not be run twice.
        """
        logger.info("The conversation is won")
        self._state = State.COMPLETE
        self._eyes = "quiet"
        self._phase_left = 1.0
        taken_over = False
        if self._on_complete is not None:
            taken_over = bool(self._on_complete())
        if not taken_over:
            self._put_the_music_back()
        self.finished.emit(True)

    # ---- Putting it back ----------------------------------------------------

    def cancel(
        self, put_the_music_back: bool = True, with_a_fade: bool = True
    ) -> None:
        """Give up on the encounter.

        The relic goes back to the look it had, and nothing that was
        unlocked is taken away.

        ``put_the_music_back`` is False when the **player** has asked
        for something else - a pause, a stop, a change of track.  The
        player's own command comes first, and the music must not be
        started again underneath it: a player who paused the music does
        not expect the relic to un-pause it.

        ``with_a_fade`` is False when there is **no clock left to run
        the fade**: the window that owns the encounter is going away,
        and the music comes back at the level it was at rather than
        silent with nobody to bring it up.
        """
        if not self.is_busy():
            self._clear_lights()
            return
        logger.info("The encounter is cancelled")
        self._restore(
            put_the_music_back=put_the_music_back, with_a_fade=with_a_fade
        )

    def _restore(
        self, put_the_music_back: bool = True, with_a_fade: bool = True
    ) -> None:
        """Put the music and the relic back as they were."""
        self._clear_lights()
        self._prefix = []
        self._prefix_left = 0.0
        self._state = State.LISTENING
        self._flashes = []
        self._notify_flashes()
        # Nothing of the attempt is left over.
        self._clear_the_attempt()
        if put_the_music_back:
            self._put_the_music_back(with_a_fade=with_a_fade)
        else:
            # The gain is the encounter's, and it goes back even when
            # the music does not: the music is the player's now.
            self._fade_in_left = 0.0
            self._set_gain(1.0)

    def put_the_music_back(self, with_a_fade: bool = True) -> None:
        """Put the music back where the encounter left it.

        The encounter's own fade is used, so that there is one fade
        controller and not two: the music comes back over 0.4 seconds,
        at the level the player chose, which is never changed.
        """
        self._put_the_music_back(with_a_fade=with_a_fade)

    def _put_the_music_back(self, with_a_fade: bool = True) -> None:
        """The music comes back, if it was playing before.

        It comes back with a fade, the same shape the awakening's is:
        the gain is a multiplier on the level the player chose, so the
        level itself is never changed and never has to be put back.

        The recorder is told how long the fade is, so that the
        recording fades the music in exactly as the player heard it.
        """
        if self._engine is None:
            return
        if not self._was_playing:
            self._set_gain(1.0)
            return
        if self._engine.playback_state() != "paused":
            # The music is not where the encounter left it.  The player
            # has stopped it, a different track is playing, or the
            # player is shutting down.  The encounter put the music on
            # hold; it does not put it back when somebody else has
            # moved it since.
            self._set_gain(1.0)
            return
        with self._engine.internal():
            self._engine.seek(self._resume_position)
            self._engine.play()
        if not with_a_fade:
            # There is no clock left to run the fade, so the music is
            # put back at the level it was at.
            self._fade_in_left = 0.0
            self._set_gain(1.0)
            self.music_resumed.emit(float(self._resume_position), 0.0)
            return
        # The music is put back silent and faded in.
        self._fade_in_left = FADE_IN
        self._set_gain(0.0)
        self.music_resumed.emit(float(self._resume_position), FADE_IN)

    def _pause_music(self) -> None:
        """Stop the music, keeping its place.

        A music that was not playing is left alone: pausing a music
        that was stopped would change the state the player had chosen,
        and the player is not to have their own state changed by
        something that was not there.
        """
        if self._engine is None:
            return
        if not self._was_playing:
            return
        with self._engine.internal():
            self._engine.pause()
        # Where the music actually stopped - which is a little further
        # on than where it was when the fade began, because the fade
        # takes time and the music keeps playing through it.  Putting
        # the music back at the old place would play the last of the
        # fade a second time.
        self._resume_position = self._engine.position()
        self.music_paused.emit()

    def _set_gain(self, gain: float) -> None:
        """The music's gain, for the duration of the fade."""
        if self._engine is None:
            return
        self._engine.set_gain(gain)

    # ---- The lights --------------------------------------------------------

    def _flash(
        self,
        rune_id: str,
        colour: tuple[float, float, float],
        seconds: float,
        strength: float = 1.0,
    ) -> None:
        """Light a rune for a while."""
        self._flashes = [f for f in self._flashes if f.rune_id != rune_id]
        self._flashes.append(
            Flash(rune_id, colour, seconds, strength, seconds)
        )
        self._notify_flashes()

    def _clear_lights(self) -> None:
        """Put every light out."""
        self._flashes = []
        self._notify_flashes()

    def _notify_flashes(self) -> None:
        """Tell the world which runes are lit."""
        if self._on_flashes is not None:
            self._on_flashes(list(self._flashes))

    def _play(self, tone: str, purpose: str) -> None:
        """Ask for a sound, and say what it is for."""
        if self._on_tone is not None:
            self._on_tone(tone, purpose)

    # ---- The developer tools -----------------------------------------------

    def start_encounter(self) -> bool:
        """Begin the encounter without the secret.

        This is for the developer tools: the encounter can be seen
        without playing five notes to find it first.
        """
        if self.is_busy():
            return False
        self._prefix = list(RECOGNITION)
        self._begin_encounter()
        return True


def _rune_id(position: int) -> Optional[str]:
    """The rune at a jaw position."""
    rune = jaw_by_logical(int(position))
    return rune.id if rune is not None else None


def _longest_prefix_suffix(notes: list[int]) -> list[int]:
    """The longest tail of these notes that begins the secret.

    This is what keeps a player who stumbles into the melody from
    being stopped by one wrong note in the middle of it: the part
    that could still begin the secret is kept.
    """
    for length in range(min(len(notes), len(RECOGNITION)) - 1, 0, -1):
        if tuple(notes[-length:]) == RECOGNITION[:length]:
            return list(notes[-length:])
    return []
