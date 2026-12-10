"""Reproduce the reported failure: a second attempt after a Lost Contact.

    .venv/Scripts/python.exe experiments/third-encounter/reproduce_the_retry.py

This is the controller alone: no window, no artwork, no sound card.  It
plays the secret, loses the conversation twice, lets the Lost Contact
finish, plays the secret again, and says what the encounter did.
"""

from __future__ import annotations

import random
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from oldskul.skull.encounter import (  # noqa: E402
    RECOGNITION,
    EncounterController,
    _rune_id,
)


class Engine:
    """An engine that says what it is told to say."""

    def __init__(self) -> None:
        self.state = "playing"
        self.position_seconds = 12.0
        self.gain_value = 1.0

    def playback_state(self) -> str:
        return self.state

    def position(self) -> float:
        return self.position_seconds

    def set_gain(self, gain: float) -> None:
        self.gain_value = gain

    def gain(self) -> float:
        return self.gain_value

    def pause(self) -> None:
        self.state = "paused"

    def play(self) -> None:
        self.state = "playing"

    def seek(self, seconds: float) -> None:
        self.position_seconds = seconds

    @contextmanager
    def internal(self):
        yield


def make() -> EncounterController:
    controller = EncounterController(
        engine=Engine(),
        on_tone=lambda tone, purpose: None,
        on_lost_contact=lambda: print("   the link is lost"),
        on_complete=lambda: print("   the conversation is won"),
        rng=random.Random(7),
    )

    # The window tells the encounter how long the voice is, when the
    # voice starts.  It is told nothing else, and it is told it
    # **only** when the encounter asks for the voice - so the two are
    # coupled exactly as they are in the window.
    def first_contact() -> None:
        print("   the relic answers")
        controller.first_contact_started(7.1)

    controller._on_first_contact = first_contact
    return controller


def play(controller: EncounterController, sequence) -> None:
    for position in sequence:
        controller.press(_rune_id(position))


def run(controller: EncounterController, seconds: float, step: float = 0.05) -> None:
    for _ in range(int(seconds / step)):
        controller.update(step)


def run_until(controller: EncounterController, state, limit: float = 60.0) -> bool:
    for _ in range(int(limit / 0.05)):
        controller.update(0.05)
        if controller.state() is state:
            return True
    return False


def attempt(controller: EncounterController) -> None:
    """One whole attempt: the secret, then a lost conversation."""
    print("   playing the secret")
    play(controller, RECOGNITION)
    run_until(controller, _awaiting(controller))
    for _ in range(2):
        wrong = next(
            position for position in range(1, 8)
            if position != controller.expected()[0]
        )
        controller.press(_rune_id(wrong))
        run(controller, 0.5)
        run_until(controller, _awaiting(controller))
    run(controller, 4.0)


def _awaiting(controller: EncounterController):
    from oldskul.skull.encounter import State

    return State.AWAITING


def main() -> int:
    controller = make()
    print("--- the first attempt")
    attempt(controller)
    print("   the encounter is now:", controller.state().value)
    print("   failures:", controller.failures())

    print("--- the second attempt")
    play(controller, RECOGNITION)
    print("   the state after the secret:", controller.state().value)
    run(controller, 12.0)
    print("   the encounter is now:", controller.state().value)
    print("   the round:", controller.round_index())
    if controller.state().value == "first_contact":
        print("")
        print("   >>> THE BUG: the second attempt hangs in the first contact")
        print("   >>> The relic is dark and green and nothing ever happens.")
        return 1
    print("")
    print("   the second attempt started")
    return 0


if __name__ == "__main__":
    sys.exit(main())
