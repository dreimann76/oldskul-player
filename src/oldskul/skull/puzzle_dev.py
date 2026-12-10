"""The developer's tools for the rituals.

These are for working on the puzzles: starting one, jumping to a
stage, showing the clue again, looking at where the ritual has got
to, and pretending a ritual has been finished so that the last light
can be seen without playing the whole thing.

They are **not** part of the ordinary interface.  The only door to
them is the developer's panel, which is opened by a key and is not
advertised anywhere.

The environment variable is how the *headless* tests ask for the
tools, and nothing else: the panel does not need it, and there is
nothing to set before the player is started.

The tools are a thin skin over the controller: they do not decide
anything, they only ask the controller to do what it already knows how
to do.
"""

from __future__ import annotations

import os
from typing import Optional

#: The environment variable that says that a developer is at the
#: keyboard.  It is how the *headless* tests ask for the tools, and
#: nothing else: the developer's panel is opened by its key, and does
#: not need it.
DEV_ENV_VAR = "OLDSKUL_RITUAL_DEV"

#: The values that mean "yes".
_TRUTHY = ("1", "true", "yes", "on")


def dev_mode() -> bool:
    """Whether the environment says that there is a developer.

    Nothing in the player asks this before opening the panel; it is
    here for the headless tests, and for a script that wants to know.
    """
    return os.environ.get(DEV_ENV_VAR, "").strip().lower() in _TRUTHY


def set_dev_mode(on: bool) -> bool:
    """Turn the developer's tools on or off, in this run.

    The environment variable is read afresh every time, so setting it
    from inside the running player has the same effect as setting it
    before the player was started.

    Nothing is written out: the tools are for this run only, and the
    next run is as it was.
    """
    if on:
        os.environ[DEV_ENV_VAR] = "1"
    else:
        os.environ.pop(DEV_ENV_VAR, None)
    return dev_mode()


class RitualTools:
    """The developer's tools, over one controller.

    The encounter's controller is here too, so that the Third
    Encounter can be started without the five notes being found first.
    """

    def __init__(self, controller, encounter=None) -> None:
        self._controller = controller
        self._encounter = encounter

    # ---- Doing things -----------------------------------------------------

    def start(self, key: str) -> bool:
        """Start a ritual by name, from its first stage."""
        return self._controller.start_puzzle(key)

    def start_encounter(self) -> bool:
        """Begin the Third Encounter, without the five notes.

        The secret is a secret, and it is found by playing; a
        developer does not have to find it every time.
        """
        if self._encounter is None:
            return False
        return self._encounter.start_encounter()

    # ---- The encounter's difficulty ----------------------------------------

    def round_lengths(self) -> tuple[int, ...]:
        """How many runes each round of the encounter has."""
        if self._encounter is None:
            return ()
        return self._encounter.round_lengths

    def set_round_lengths(self, text: str) -> tuple[int, ...]:
        """Set how many runes each round has, from a piece of text.

        ``"4, 5, 6, 7"`` is four rounds of four, five, six and seven
        runes.  The rounds that have not been reached yet are played
        at the new lengths; the one being played is left alone.

        Raises :class:`ValueError` when the text is not a set of round
        lengths.
        """
        if self._encounter is None:
            raise ValueError("there is no encounter")
        self._encounter.round_lengths = text
        return self._encounter.round_lengths

    def failures_allowed(self) -> int:
        """How many wrong answers the encounter forgives."""
        if self._encounter is None:
            return 0
        return self._encounter.failures_allowed

    def set_failures_allowed(self, text: str) -> int:
        """Set how many wrong answers the encounter forgives.

        It takes effect at once: a conversation that is one mistake
        from being lost can be given another.

        Raises :class:`ValueError` when the text is not a number.
        """
        if self._encounter is None:
            raise ValueError("there is no encounter")
        self._encounter.failures_allowed = text
        return self._encounter.failures_allowed

    def jump(self, index: int) -> bool:
        """Go straight to a stage, counting from one."""
        return self._controller.jump_to_stage(max(0, index - 1))

    def replay(self) -> bool:
        """Show the current stage's clue again."""
        return self._controller.replay_clue()

    def reset(self) -> None:
        """Give up on the ritual, and forget what was found."""
        self._controller.cancel()
        self._controller.reset_progress()

    def complete(self) -> bool:
        """Show the end of a ritual, without playing it."""
        return self._controller.preview_completion()

    # ---- Looking ----------------------------------------------------------

    def state(self) -> str:
        """Where the ritual has got to."""
        return self._controller.describe()

    def stages(self) -> int:
        """How many stages the current ritual has."""
        puzzle = self._controller.puzzle()
        return len(puzzle.stages) if puzzle is not None else 0

    def controller(self):
        """The controller the tools are working on."""
        return self._controller

    def describe(self) -> str:
        """A readable account of the tools themselves."""
        return (
            f"ritual tools over {type(self._controller).__name__}; "
            f"state: {self.state()}"
        )


def tools_for(controller, encounter=None) -> Optional[RitualTools]:
    """The tools.

    They are the developer's, and the developer's panel is the only
    door to them, so they are here whenever they are asked for.  The
    environment variable is how the *headless* tests say that they
    are wanted, and it is not needed to open the panel.
    """
    return RitualTools(controller, encounter)
