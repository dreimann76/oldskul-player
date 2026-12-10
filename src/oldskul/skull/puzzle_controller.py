"""The puzzle controller: what the ritual is doing, and what it wants.

This is the whole of the puzzle's behaviour, and it is **not** about
pictures or sounds.  It is told when a rune is pressed, when one is
held and released, and how much time has passed; it says what should
be lit and what should be played.  The window draws and plays what it
is told.

That separation is what makes the rituals testable: a test can hold a
rune, step the clock forward and watch the state change, with no
window, no artwork and no sound card.

The states are:

* **idle** - nothing is happening.  Holding the initiating rune of a
  puzzle starts it.
* **initiating** - the sweep across the jaw.
* **clue** - the skull is demonstrating the pattern.
* **awaiting** - the player is entering it.
* **correct** - a right answer, briefly.
* **wrong** - a wrong answer, briefly.  Only the current sequence is
  reset; the stage and the stages before it are not.
* **stage_complete** - the stage is done.
* **puzzle_complete** - the whole ritual is done.

The clock is the controller's own: :meth:`update` is given the seconds
that have passed.  A test can therefore finish a demonstration in one
call, and nothing in here waits for real time.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional

from .rune_regions import JAW_RUNES
from .rune_sounds import (
    PURPOSE_CLUE,
    PURPOSE_COMPLETE,
    PURPOSE_CORRECT,
    PURPOSE_INIT,
    PURPOSE_WRONG,
)
from .puzzles import (
    BURN,
    COLD,
    CLUE_GAP_SECONDS,
    CLUE_STEP_SECONDS,
    CLUE_TAIL_SECONDS,
    COMPARE_SECONDS,
    COMPLETE_SECONDS,
    CORRECT_FLASH_SECONDS,
    FLAME_RANKS,
    FLAME_BLOOM,
    HINT_SWEEP_SECONDS,
    HOLD_SECONDS,
    SWEEP_SECONDS,
    WRONG_FLASH_SECONDS,
    Puzzle,
    Stage,
    puzzle_for,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PuzzleTimings:
    """How long the parts of a ritual take.

    They are numbers and not rules, so that a developer can make a
    ritual quicker or slower while it is played.  The defaults are
    the ones the game was made with.
    """

    #: How long a rune has to be held to start the ritual.
    hold_seconds: float = HOLD_SECONDS

    #: How long the sweep across the jaw is.
    sweep_seconds: float = SWEEP_SECONDS

    #: How long each rune of a clue is lit for.
    clue_step_seconds: float = CLUE_STEP_SECONDS

    #: How long the gap between two runes of a clue is.
    clue_gap_seconds: float = CLUE_GAP_SECONDS

    #: How much longer the last rune of a clue is lit for.
    clue_tail_seconds: float = CLUE_TAIL_SECONDS

    #: How long a right rune is lit for.
    correct_flash_seconds: float = CORRECT_FLASH_SECONDS

    #: How long a wrong rune is lit for.
    wrong_flash_seconds: float = WRONG_FLASH_SECONDS

    #: How long the end of a ritual is lit for.
    complete_seconds: float = COMPLETE_SECONDS


#: The timings each ritual is played at, by the ritual's key.
#:
#: They are here rather than inside the controller so that a
#: developer can change them while a ritual is being played.
TIMINGS: dict[str, PuzzleTimings] = {
    COLD: PuzzleTimings(),
    BURN: PuzzleTimings(),
}


class State(Enum):
    """Where a ritual is."""

    IDLE = "idle"
    INITIATING = "initiating"
    CLUE = "clue"
    AWAITING = "awaiting"
    CORRECT = "correct"
    WRONG = "wrong"
    STAGE_COMPLETE = "stage_complete"
    PUZZLE_COMPLETE = "puzzle_complete"


#: What the controller tells the world about.
@dataclass
class Flash:
    """A rune that is lit, and for how long.

    ``remaining`` counts down; when it reaches zero the rune goes out.
    ``total`` is how long the light was asked for, so that the painter
    can fade it out rather than switching it off.

    ``strength`` is how brightly the rune burns, and ``bloom`` is how
    far the light spills around it: a stage that is read by its light
    wants the runes to be told apart, so its brightest rune does not
    want a halo that reaches its neighbours.
    """

    rune_id: str
    colour: tuple[float, float, float]
    remaining: float = 0.0
    strength: float = 1.0
    total: float = 0.0
    bloom: float = 1.0


@dataclass
class Step:
    """One moment in a demonstration: a rune lit, or a pause.

    Most steps light one rune.  Three kinds do something else:

    * a step with ``together`` lights several runes at once, which is
      how the reading stage shows its four runes so that they can be
      compared with one another;
    * a step with ``sweep`` runs the band of light right to left across
      the stage's runes — the way this ritual's own opening sweep runs,
      and the other way round from the other ritual's — which is the
      sign that the answer is not in the order the runes were shown in;
    * a step with no rune is a pause.
    """

    rune_id: Optional[str]
    duration: float
    tone: bool = True
    together: tuple[str, ...] = ()
    sweep: bool = False


class PuzzleController:
    """The state of one ritual at a time.

    Parameters
    ----------
    on_flashes
        Called with the runes that are lit, whenever that changes.
        The list is empty when everything has gone out.
    on_tone
        Called with a rune id and the reason it should sound.  The
        reason is one of ``"note"``, ``"clue"``, ``"correct"``,
        ``"wrong"`` or ``"complete"``: a rune the player has selected,
        a rune the skull is demonstrating, and the three moments of
        feedback that are not a rune.

        The reason is what makes the same rune sound different in
        different places - and it is what lets the sound table be
        changed in one place.
    on_stage
        Called with the stage that has just been completed.
    on_complete
        Called when the whole ritual has been completed.
    """

    def __init__(
        self,
        on_flashes: Optional[Callable[[list], None]] = None,
        on_tone: Optional[Callable[[str, str], None]] = None,
        on_stage: Optional[Callable[[Stage], None]] = None,
        on_complete: Optional[Callable[[Puzzle], None]] = None,
    ) -> None:
        self._on_flashes = on_flashes
        self._on_tone = on_tone
        self._on_stage = on_stage
        self._on_complete = on_complete
        self._state = State.IDLE
        self._puzzle: Optional[Puzzle] = None
        self._stage_index = 0
        self._input: list[str] = []
        self._steps: list[Step] = []
        self._step_index = 0
        self._step_remaining = 0.0
        # How far the band of light has run backwards across the
        # stage's runes, when it is running.
        self._hint_sweep: Optional[float] = None
        self._hold_rune: Optional[str] = None
        self._hold_time = 0.0
        # The runes that have been entered, so that holding one of
        # them is not taken for a request to see the clue again.
        self._entered_runes: set[str] = set()
        self._flashes: list[Flash] = []
        self._elapsed = 0.0
        self._unlocked: set[str] = set()
        # How long the parts of the ritual being played take.
        self._timings = PuzzleTimings()

    # ---- What is going on --------------------------------------------------

    def state(self) -> State:
        """Where the ritual is."""
        return self._state

    def puzzle(self) -> Optional[Puzzle]:
        """The ritual being played, if there is one."""
        return self._puzzle

    def stage(self) -> Optional[Stage]:
        """The stage being played, if there is one."""
        if self._puzzle is None:
            return None
        index = min(self._stage_index, len(self._puzzle.stages) - 1)
        return self._puzzle.stages[index]

    def stage_index(self) -> int:
        """Which stage is being played, counting from zero."""
        return self._stage_index

    def is_busy(self) -> bool:
        """Whether a ritual is under way.

        A ritual that is waiting for the player is busy, and so is one
        that has just been finished and is showing its last light.
        """
        return self._state != State.IDLE

    def is_awaiting_input(self) -> bool:
        """Whether the player is expected to enter something."""
        return self._state == State.AWAITING

    def expected(self) -> tuple[str, ...]:
        """What the player has to enter, rune for rune."""
        stage = self.stage()
        return stage.expected if stage is not None else ()

    def entered(self) -> tuple[str, ...]:
        """What the player has entered so far."""
        return tuple(self._input)

    def next_expected(self) -> Optional[str]:
        """The rune the player is being asked for next.

        ``None`` when the whole pattern has been entered, or when there
        is nothing to enter.
        """
        stage = self.stage()
        if stage is None:
            return None
        expected = stage.expected
        index = len(self._input)
        if index < len(expected):
            return expected[index]
        return None

    def sweep_progress(self) -> Optional[float]:
        """How far the opening sweep has gone, from 0 to 1.

        ``None`` when no sweep is running.
        """
        if self._state != State.INITIATING:
            return None
        if SWEEP_SECONDS <= 0.0:
            return 1.0
        return max(
            0.0, min(1.0, 1.0 - (self._step_remaining / SWEEP_SECONDS))
        )

    def hint_sweep(self) -> Optional[tuple[float, tuple[str, ...]]]:
        """The band that runs backwards across a stage's runes.

        It is the progress of the band and the runes it runs across.
        ``None`` when it is not running.
        """
        if self._hint_sweep is None:
            return None
        stage = self.stage()
        if stage is None:
            return None
        return self._hint_sweep, stage.clue

    def describe(self) -> str:
        """A readable account of where the ritual is.

        This is for the developer tools: it is a line of text, not a
        picture, so that it can be written into a log.
        """
        parts = [f"state: {self._state.value}"]
        puzzle = self.puzzle()
        if puzzle is not None:
            parts.append(f"ritual: {puzzle.name}")
        stage = self.stage()
        if stage is not None:
            parts.append(f"stage {self._stage_index + 1}: {stage.name}")
            parts.append(f"expected: {' '.join(stage.expected) or '-'}")
        parts.append(f"entered: {' '.join(self._input) or '-'}")
        found = ", ".join(sorted(self._unlocked)) or "none"
        parts.append(f"found: {found}")
        return "; ".join(parts)

    def preview_completion(self) -> bool:
        """Show the end of a ritual without playing it.

        This is for the developer tools: the last light and its sound,
        and nothing else - the ritual is not marked as found.
        """
        puzzle = self._puzzle
        if puzzle is None:
            return False
        for rune in JAW_RUNES:
            self._flash_rune(rune.id, puzzle.colour, COMPLETE_SECONDS, 0.85)
        self._play("complete", PURPOSE_COMPLETE)
        return True

    def unlocked(self) -> frozenset:
        """The rituals that have been completed."""
        return frozenset(self._unlocked)

    def is_unlocked(self, key: str) -> bool:
        """Whether a ritual has been completed."""
        return key in self._unlocked

    def mark_unlocked(self, key: str) -> None:
        """Say that a ritual has been completed.

        Used by the options, when a ritual is replayed: the reward it
        gave is not taken away.
        """
        self._unlocked.add(key)

    def reset_progress(self) -> None:
        """Forget that any ritual was ever completed.

        The player is asked before this happens: it takes away
        something they found, and there is no way back.
        """
        self._unlocked.clear()

    # ---- The clock ---------------------------------------------------------

    def update(self, seconds: float) -> None:
        """Move the ritual on by the given number of seconds."""
        if seconds <= 0.0:
            return
        self._elapsed += seconds

        if self._hold_rune is not None:
            self._hold_time += seconds
            if self._hold_time >= HOLD_SECONDS:
                rune = self._hold_rune
                self._hold_rune = None
                self._hold_time = 0.0
                self._held(rune)

        if self._flashes:
            for flash in self._flashes:
                flash.remaining -= seconds
            still = [f for f in self._flashes if f.remaining > 0.0]
            if len(still) != len(self._flashes):
                self._flashes = still
                self._notify_flashes()

        if self._state == State.INITIATING:
            self._update_initiating(seconds)
        elif self._state == State.CLUE:
            self._update_clue(seconds)
        elif self._state in (State.CORRECT, State.WRONG):
            self._update_feedback(seconds)
        elif self._state == State.STAGE_COMPLETE:
            self._update_stage_complete(seconds)
        elif self._state == State.PUZZLE_COMPLETE:
            self._update_puzzle_complete(seconds)

    # ---- The player's hands ------------------------------------------------

    def press(self, rune_id: str) -> None:
        """The player pressed a rune.

        A press during a demonstration is ignored: the skull is
        showing something, and the player is not expected to answer
        yet.
        """
        if self._state != State.AWAITING:
            return
        stage = self.stage()
        if stage is None:
            return
        expected = stage.expected
        index = len(self._input)
        if index >= len(expected):
            return
        if rune_id != expected[index]:
            self._wrong()
            return
        self._input.append(rune_id)
        self._entered_runes.add(rune_id)
        self._flash_rune(rune_id, self._puzzle.colour, CORRECT_FLASH_SECONDS)
        # The rune sounds as it is selected - not here.  The sound of
        # a rune being touched is made when the rune is touched, so
        # that it answers at once; by the time the player lets go,
        # the note has already been heard.
        if len(self._input) == len(expected):
            self._correct()

    def hold_start(self, rune_id: str) -> None:
        """The player started holding a rune."""
        if self._hold_rune == rune_id:
            return
        self._hold_rune = rune_id
        self._hold_time = 0.0

    def hold_end(self, rune_id: str) -> None:
        """The player let go of a rune."""
        if self._hold_rune != rune_id:
            return
        self._hold_rune = None
        self._hold_time = 0.0

    def holding(self) -> Optional[str]:
        """The rune being held, if there is one."""
        return self._hold_rune

    def cancel(self) -> None:
        """Give up on the ritual and go back to nothing.

        Nothing is left lit, and the stages that were finished stay
        finished - but the ritual itself is over, and the player starts
        it again from the beginning.
        """
        if self._state == State.IDLE:
            return
        logger.info("The ritual was given up on")
        self._clear_lights()
        self._state = State.IDLE
        self._puzzle = None
        self._stage_index = 0
        self._input = []
        self._steps = []
        self._step_index = 0
        self._step_remaining = 0.0
        self._hint_sweep = None

    def replay_clue(self) -> bool:
        """Show the current stage's clue again.

        The stages that have been finished are not undone, and the
        input the player has already given is not thrown away either -
        a replay is a reminder, not a restart.
        """
        if self._puzzle is None or self._state in (
            State.IDLE,
            State.PUZZLE_COMPLETE,
        ):
            return False
        self._begin_clue()
        return True

    # ---- Starting and stopping ----------------------------------------------

    def start_puzzle(self, key: str) -> bool:
        """Start a ritual by name.

        This is how the developer tools start one, and how a puzzle
        that has been discovered is begun again.
        """
        from .puzzles import PUZZLES

        puzzle = PUZZLES.get(key)
        if puzzle is None:
            return False
        # The timings this ritual is played at: the ones the
        # developer has set for it, or the ones the game was made
        # with.
        self._timings = TIMINGS.get(key, PuzzleTimings())
        self._begin_puzzle(puzzle)
        return True

    def set_timings(self, timings: PuzzleTimings) -> None:
        """How long the parts of the ritual being played take.

        A developer can change them while a ritual is under way.
        """
        self._timings = timings

    def jump_to_stage(self, index: int) -> bool:
        """Go straight to a stage, for the developer tools."""
        if self._puzzle is None:
            return False
        stages = self._puzzle.stages
        if not (0 <= index < len(stages)):
            return False
        self._stage_index = index
        self._input = []
        self._begin_clue()
        return True

    # ---- What the world should be doing --------------------------------------

    def flashes(self) -> list[Flash]:
        """The runes that are lit at this moment."""
        return list(self._flashes)

    def lit_runes(self) -> list[str]:
        """The ids of the runes that are lit."""
        return [f.rune_id for f in self.flashes()]

    # ---- Internal ------------------------------------------------------------

    def _begin_puzzle(self, puzzle: Puzzle) -> None:
        """Start a ritual from its beginning."""
        logger.info("The ritual %s begins", puzzle.name)
        self._puzzle = puzzle
        self._stage_index = 0
        self._input = []
        self._clear_lights()
        self._state = State.INITIATING
        self._step_remaining = SWEEP_SECONDS
        # The ritual's own chime, once.  It is heard over the sweep
        # across the jaw, and it is over before the first note of the
        # demonstration - the sweep is SWEEP_SECONDS long and the
        # chime is shorter than that.
        self._play("init", PURPOSE_INIT)

    def _held(self, rune_id: str) -> None:
        """A rune was held long enough for something to happen.

        Holding the initiating rune of a ritual that is already under
        way asks for the clue again - it does not start the ritual
        over, and it does not undo the stages that have been finished.
        Holding a rune that was part of the answer is just a long
        press, and is left alone.
        """
        puzzle = self._puzzle
        if puzzle is not None and rune_id == puzzle.initiator:
            if self._wants_replay(rune_id):
                self.replay_clue()
            return
        self._start_puzzle(rune_id)

    def _wants_replay(self, rune_id: str) -> bool:
        """Whether holding this rune should show the clue again.

        A rune that has already been given is not a request for a
        reminder, and neither is the rune the player is being asked for
        next: a long press on either of those is left alone.
        """
        if rune_id in self._entered_runes:
            return False
        if self.next_expected() == rune_id:
            return False
        return True

    def _start_puzzle(self, rune_id: str) -> None:
        """A rune was held long enough to start something."""
        puzzle = puzzle_for(rune_id)
        if puzzle is None:
            return
        self._begin_puzzle(puzzle)

    def _update_initiating(self, seconds: float) -> None:
        """The sweep across the jaw."""
        self._step_remaining -= seconds
        if self._step_remaining > 0.0:
            return
        self._begin_clue()

    def _begin_clue(self) -> None:
        """Build the demonstration for the current stage and start it."""
        stage = self.stage()
        if stage is None:
            self._state = State.IDLE
            return
        self._steps = self._clue_steps(stage)
        self._step_index = 0
        self._step_remaining = 0.0
        self._hint_sweep = None
        self._state = State.CLUE
        self._advance_step()

    def _clue_steps(self, stage: Stage) -> list[Step]:
        """The moments of a demonstration.

        The runes are lit one at a time, with a gap between them, and
        the last one is held a little longer so that the pattern ends
        on something the player can read.

        Two stages add a moment of their own.  A stage that is read by
        its light shows its runes together as well, so that they can be
        compared with one another.  A stage that is answered the other
        way round runs the band of light right to left across its
        runes afterwards: the band is the sign that the answer is not
        in the order the runes were shown in.
        """
        steps: list[Step] = []
        for index, rune_id in enumerate(stage.clue):
            if index:
                steps.append(Step(None, CLUE_GAP_SECONDS, tone=False))
            last = index == len(stage.clue) - 1
            steps.append(
                Step(rune_id, CLUE_STEP_SECONDS + (CLUE_TAIL_SECONDS if last else 0.0))
            )
        if stage.is_read_by_light:
            steps.append(
                Step(None, COMPARE_SECONDS, tone=False, together=stage.clue)
            )
        elif stage.reverse:
            steps.append(Step(None, HINT_SWEEP_SECONDS, tone=False, sweep=True))
        return steps

    def _advance_step(self) -> None:
        """Move to the next moment of the demonstration."""
        if self._step_index >= len(self._steps):
            self._hint_sweep = None
            stage = self.stage()
            if stage is not None and stage.awaits_input:
                self._state = State.AWAITING
            else:
                # A stage that only demonstrates is a stage the player
                # watches: there is nothing to enter.
                self._stage_finished()
            return
        step = self._steps[self._step_index]
        self._step_index += 1
        self._step_remaining = step.duration
        self._hint_sweep = 0.0 if step.sweep else None
        if step.sweep:
            return
        if step.together:
            for rune_id in step.together:
                self._flash_rune(
                    rune_id,
                    self._demonstration_colour(rune_id),
                    step.duration,
                    self._demonstration_strength(rune_id),
                    FLAME_BLOOM,
                )
            return
        if step.rune_id is not None:
            self._flash_rune(
                step.rune_id,
                self._demonstration_colour(step.rune_id),
                step.duration,
                self._demonstration_strength(step.rune_id),
                self._demonstration_bloom(step.rune_id),
            )
            self._play(step.rune_id, PURPOSE_CLUE)

    def _demonstration_colour(self, rune_id: str) -> tuple[float, float, float]:
        """The colour a rune is lit in while the stage is shown.

        A stage that is read by its light gives every rune the colour
        of its own flame; every other stage is lit in the ritual's own
        colour.
        """
        stage = self.stage()
        if stage is not None and stage.is_read_by_light:
            rank = stage.intensity.get(rune_id)
            if rank is not None:
                return FLAME_RANKS[rank][0]
        return self._puzzle.colour

    def _demonstration_strength(self, rune_id: str) -> float:
        """How brightly a rune is lit while the stage is shown."""
        stage = self.stage()
        if stage is not None and stage.is_read_by_light:
            rank = stage.intensity.get(rune_id)
            if rank is not None:
                return FLAME_RANKS[rank][1]
        return 1.0

    def _demonstration_bloom(self, rune_id: str) -> float:
        """How far the light around a rune reaches while it is shown.

        A stage that is read by its light keeps its light close to the
        rune: the four levels have to be told apart, and a halo that
        reached the next rune along would blur them together.
        """
        stage = self.stage()
        if stage is not None and stage.is_read_by_light:
            if rune_id in stage.intensity:
                return FLAME_BLOOM
        return 1.0

    def _update_clue(self, seconds: float) -> None:
        """The demonstration is running."""
        self._step_remaining -= seconds
        if self._hint_sweep is not None:
            step = self._steps[self._step_index - 1]
            total = step.duration if step.duration > 0.0 else 1.0
            self._hint_sweep = min(1.0, self._hint_sweep + seconds / total)
        if self._step_remaining > 0.0:
            return
        self._advance_step()

    def _correct(self) -> None:
        """The player entered the pattern."""
        stage = self.stage()
        self._state = State.CORRECT
        self._step_remaining = CORRECT_FLASH_SECONDS
        # The confirmation is the note of the rune that was just
        # given: it was played when the rune was selected, and nothing
        # is stacked on top of it.
        self._play("correct", PURPOSE_CORRECT)

    def _wrong(self) -> None:
        """The player entered something wrong.

        Only the current sequence is reset.  The stage, and the stages
        before it, are not.
        """
        logger.info("The entry was wrong")
        self._input = []
        self._state = State.WRONG
        self._step_remaining = WRONG_FLASH_SECONDS
        self._play("wrong", PURPOSE_WRONG)

    def _update_feedback(self, seconds: float) -> None:
        """The right or wrong answer is being shown."""
        self._step_remaining -= seconds
        if self._step_remaining > 0.0:
            return
        if self._state == State.CORRECT:
            self._stage_finished()
        else:
            # The stage is still the stage it was, and the player is
            # asked again straight away - without waiting through the
            # whole introduction again.  The clue can be had again by
            # holding the rune that started the ritual.
            self._state = State.AWAITING

    def _stage_finished(self) -> None:
        """One stage is done."""
        self._entered_runes = set()
        stage = self.stage()
        if stage is not None:
            logger.info("The stage %r is done", stage.name)
            if self._on_stage is not None:
                self._on_stage(stage)
        self._state = State.STAGE_COMPLETE
        self._step_remaining = COMPLETE_SECONDS
        self._play("complete", PURPOSE_COMPLETE)

    def _update_stage_complete(self, seconds: float) -> None:
        """The stage is done; the next one is on its way."""
        self._step_remaining -= seconds
        if self._step_remaining > 0.0:
            return
        stages = self._puzzle.stages if self._puzzle else ()
        if self._stage_index + 1 < len(stages):
            self._stage_index += 1
            self._input = []
            self._begin_clue()
        else:
            self._puzzle_complete()

    def _puzzle_complete(self) -> None:
        """The whole ritual is done."""
        puzzle = self._puzzle
        if puzzle is not None:
            self._unlocked.add(puzzle.key)
            logger.info("The ritual %s is complete", puzzle.name)
            # The last light: the whole word comes up at once, and
            # goes out with the ritual.
            for rune in JAW_RUNES:
                self._flash_rune(rune.id, puzzle.colour, COMPLETE_SECONDS, 0.85)
            if self._on_complete is not None:
                self._on_complete(puzzle)
        self._state = State.PUZZLE_COMPLETE
        self._step_remaining = COMPLETE_SECONDS

    def _update_puzzle_complete(self, seconds: float) -> None:
        """The ritual is over; the light goes out."""
        self._step_remaining -= seconds
        if self._step_remaining > 0.0:
            return
        self._clear_lights()
        self._state = State.IDLE
        self._puzzle = None
        self._stage_index = 0
        self._input = []

    def _flash_rune(
        self,
        rune_id: str,
        colour: tuple[float, float, float],
        seconds: float,
        strength: float = 1.0,
        bloom: float = 1.0,
    ) -> None:
        """Light a rune for a while."""
        self._flashes = [f for f in self._flashes if f.rune_id != rune_id]
        self._flashes.append(
            Flash(rune_id, colour, seconds, strength, seconds, bloom)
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
