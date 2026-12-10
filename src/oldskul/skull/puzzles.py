"""The puzzles: what they are, and what the player has to do.

Everything here is **data**.  The sequences, the timings and the
colours are in tables, so that they can be changed while the puzzle is
being played with, without touching the controller that runs them.

Two puzzles are defined:

* **ColdSkul, the Frost Ritual** - a beginning.  It shows a pattern
  of runes, asks for it back, and then asks for a pattern of the
  forehead runes.
* **BurnSkul, the Ember Ritual** - the same shape, but the pattern
  is shown backwards, the second stage is read by how brightly the
  runes burn, and the last stage asks for one thing in terms of
  another: the forehead runes stand for runes of the jaw.

The Third Encounter is not here.  It is a later increment.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

#: The puzzles, by name.
COLD = "coldskul"
BURN = "burnskul"

#: The puzzles' colours.  Cold is the blue of frost, and Burn the
#: red of a coal that has been trodden on.
COLD_COLOUR = (0.50, 0.74, 1.00)
BURN_COLOUR = (1.00, 0.28, 0.18)

#: How a rune burns, for each of the four ranks of the reading stage.
#:
#: The rank is what the stage is judged on: 1 is the dimmest and 4 the
#: brightest.  Each rank has a colour and a strength, and the two
#: together are what makes the four levels tellable apart - the colour
#: runs from a deep crimson through to an amber, and the strength from
#: a faint glow to a full one.
#:
#: These are the ranks of **BurnSkul's reading stage**, and they are
#: fixed: the same four runes burn at the same four levels every time
#: the stage is played.
FLAME_RANKS: dict[int, tuple[tuple[float, float, float], float]] = {
    1: ((0.72, 0.05, 0.04), 0.45),
    2: ((0.95, 0.11, 0.05), 0.65),
    3: ((1.00, 0.34, 0.08), 0.85),
    4: ((1.00, 0.70, 0.26), 1.00),
}

#: How far the light around a rune of the reading stage reaches.
#:
#: It is shorter than the light of an ordinary rune, because the four
#: levels have to be told apart from one another and a halo that
#: reached the next rune along would blur them together.
FLAME_BLOOM = 0.7


@dataclass(frozen=True)
class Stage:
    """One stage of a puzzle.

    What the player has to enter is worked out from what the skull
    demonstrates, so that the two cannot disagree:

    * ``mapping`` says that one rune stands for another - the
      forehead's Dagaz stands for a rune of the jaw, say;
    * ``reverse`` says that the player has to give the pattern back
      the other way round;
    * ``intensity`` says that the stage is read by how brightly the
      runes burn, and the answer is the runes from the dimmest to the
      brightest.

    Everything else is the pattern itself.
    """

    #: What the stage is called.
    name: str

    #: The runes the skull demonstrates, in order.
    clue: tuple[str, ...]

    #: Which group the demonstrated runes belong to: "jaw" or
    #: "forehead".
    clue_kind: str = "jaw"

    #: Which group the player enters with.
    input_kind: str = "jaw"

    #: Whether the player has to give the pattern back backwards.
    reverse: bool = False

    #: How brightly each rune burns, when the stage is read by its
    #: light: 1 is the dimmest and 4 the brightest.  Empty for a stage
    #: that is not read that way.
    intensity: dict[str, int] = field(default_factory=dict)

    #: Whether the player is asked for anything at all.  A stage that
    #: only demonstrates is a stage the player watches.
    awaits_input: bool = True

    #: How a demonstrated rune becomes a rune the player enters, when
    #: they are not the same thing.  The keys are the demonstrated
    #: runes and the values the runes they stand for.
    mapping: dict[str, str] = field(default_factory=dict)

    @property
    def expected(self) -> tuple[str, ...]:
        """The runes the player has to enter, in order."""
        runes = tuple(self.mapping.get(rune, rune) for rune in self.clue)
        if self.intensity:
            # The stage is read by its light: the answer is the runes
            # from the dimmest to the brightest, whatever order they
            # were demonstrated in and wherever they sit on the jaw.
            return tuple(sorted(runes, key=lambda rune: self.intensity[rune]))
        return tuple(reversed(runes)) if self.reverse else runes

    @property
    def is_mapped(self) -> bool:
        """Whether the player has to translate what they are shown."""
        return bool(self.mapping)

    @property
    def is_read_by_light(self) -> bool:
        """Whether the stage is judged by how brightly the runes burn."""
        return bool(self.intensity)


@dataclass(frozen=True)
class Puzzle:
    """A puzzle: its stages, and what it takes to start it.

    ``initiator`` is the rune that has to be held to begin, and
    ``initiator_logical`` is that rune's place in the jaw's word - the
    two puzzles are told apart by it, so that holding the leftmost
    rune starts one and holding the rightmost starts the other.
    """

    #: The puzzle's key: "coldskul" or "burnskul".
    key: str

    #: The puzzle's name, as it is shown to the developer.
    name: str

    #: The rune that starts the puzzle.
    initiator: str

    #: That rune's place in the jaw's word.
    initiator_logical: int

    #: The puzzle's stages, in order.
    stages: tuple[Stage, ...] = ()

    #: The colour its light is.
    colour: tuple[float, float, float] = COLD_COLOUR

    #: Whether the sweep across the jaw runs left to right.
    sweep_left_to_right: bool = True


#: How long a rune has to be held to start a puzzle, in seconds.
HOLD_SECONDS = 1.0

#: How long each rune of a demonstration is lit, in seconds.
CLUE_STEP_SECONDS = 0.62

#: How long the gap between two runes of a demonstration is.
CLUE_GAP_SECONDS = 0.22

#: How long the whole jaw is lit for at the start of a puzzle.
SWEEP_SECONDS = 1.6

#: How long the last rune of a demonstration stays lit.
CLUE_TAIL_SECONDS = 0.5

#: How long the runes of a reading stage are all lit together, so that
#: they can be compared with one another.
COMPARE_SECONDS = 1.6

#: How long the band of light runs backwards across a stage that is
#: answered the other way round.
HINT_SWEEP_SECONDS = 1.2

#: How brightly that band burns.
#:
#: It is brighter than the sweep that opens a ritual, because by this
#: time the player is watching the runes rather than the whole jaw, and
#: a band that cannot be seen is not a sign.
HINT_SWEEP_STRENGTH = 1.5

#: How long a correct entry's light lasts.
CORRECT_FLASH_SECONDS = 0.45

#: How long a wrong entry's light lasts.
WRONG_FLASH_SECONDS = 0.40

#: How long the completion cascade lasts.
COMPLETE_SECONDS = 1.4


#: ColdSkul - the Frost Ritual.
#:
#: Stage one shows the middle of the word and asks for it back.
#: Stage two asks for three runes that are **not** the ones stage one
#: used, so that the second stage is a fresh set of runes rather than
#: the same one again.  Stage three moves to the forehead.
#:
#: The four jaw runes stage one leaves alone are jaw1, jaw3, jaw5 and
#: jaw7, and stage two takes three of them: jaw1, jaw3 and jaw5.
#: jaw7 is left out because holding it starts BurnSkul, and a stage
#: that asks for a rune which starts a different ritual is a trap.
COLD_SKUL = Puzzle(
    key=COLD,
    name="ColdSkul - The Frost Ritual",
    initiator="jaw1",
    initiator_logical=1,
    colour=COLD_COLOUR,
    sweep_left_to_right=True,
    stages=(
        Stage(
            name="Awakening",
            clue=("jaw2", "jaw4", "jaw6"),
            clue_kind="jaw",
            input_kind="jaw",
        ),
        Stage(
            name="The Echo",
            clue=("jaw1", "jaw3", "jaw5"),
            clue_kind="jaw",
            input_kind="jaw",
        ),
        Stage(
            name="The Frozen Seal",
            clue=("raidho", "dagaz", "raidho", "dagaz"),
            clue_kind="forehead",
            input_kind="forehead",
        ),
    ),
)


#: BurnSkul - The Ember Ritual.
#:
#: Stage one shows a pattern of four runes and asks for it **backwards**.
#: Stage two is read by its light: four runes burn at four different
#: intensities, and the player has to give them back from the dimmest
#: to the brightest.  Stage three asks for a forehead pattern in jaw
#: runes.
#:
#: The four runes of the reading stage are jaw2, jaw4, jaw5 and jaw6.
#: Neither ritual's initiating rune is among them, because a stage
#: that asks for a rune which starts a different ritual is a trap, and
#: jaw3 is left out so that the two rituals' second stages share only
#: one rune.  They are demonstrated in the order they sit on the jaw,
#: and they burn at four fixed levels:
#:
#: ==========  =====  ====================================================
#: rune        rank   how it burns
#: ==========  =====  ====================================================
#: jaw5        1      dim, deep crimson
#: jaw2        2      a stronger, darker red
#: jaw6        3      bright orange-red
#: jaw4        4      bright amber
#: ==========  =====  ====================================================
#:
#: So the ranks along the jaw, from the left, are 2, 4, 1 and 3 - which
#: is neither the order they are demonstrated in nor the order they are
#: answered in.  The answer is jaw5, jaw2, jaw6, jaw4.
BURN_SKUL = Puzzle(
    key=BURN,
    name="BurnSkul - The Ember Ritual",
    initiator="jaw7",
    initiator_logical=7,
    colour=BURN_COLOUR,
    sweep_left_to_right=False,
    stages=(
        Stage(
            name="The Reverse Flame",
            clue=("jaw6", "jaw3", "jaw5", "jaw2"),
            reverse=True,
            clue_kind="jaw",
            input_kind="jaw",
        ),
        Stage(
            name="The Reading Flames",
            clue=("jaw2", "jaw4", "jaw5", "jaw6"),
            clue_kind="jaw",
            input_kind="jaw",
            intensity={
                "jaw2": 2,
                "jaw4": 4,
                "jaw5": 1,
                "jaw6": 3,
            },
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


#: Every puzzle, by key.
PUZZLES: dict[str, Puzzle] = {
    COLD: COLD_SKUL,
    BURN: BURN_SKUL,
}


def puzzle_for(rune_id: str) -> Optional[Puzzle]:
    """The puzzle a rune starts, if it starts one.

    The leftmost rune of the jaw starts ColdSkul and the rightmost
    starts BurnSkul, so that the two rituals are told apart by where
    they are held.
    """
    for puzzle in PUZZLES.values():
        if puzzle.initiator == rune_id:
            return puzzle
    return None
