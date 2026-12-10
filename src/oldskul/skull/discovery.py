"""The hint that ColdSkul's rune is there.

Before ColdSkul has been found, its initiating rune - the leftmost of
the jaw's seven - is ordinary bronze like the rest of them.  Nothing
says where to hold, and the player is left to find it for themselves.

So the relic offers a nudge.  After the player has touched a few of
the jaw's runes, the leftmost one flashes in an icy cyan.  It is a
hint and not a lesson: nothing is written down anywhere, and the hold
that starts the ritual is the same hold it has always been.

**What is counted.**  Deliberate taps on a jaw rune - a press and a
release, not a hold, and not while a ritual, the encounter or a
cinematic is under way.  A tap that is really a hold, a click that is
part of a ritual's own demonstration, and a click made by the
developer's tools are none of them counted.

**How often.**  The first time after three clicks, and again after
every seven more clicks, until ColdSkul has been found.  Then never
again: the hint is for finding the rune, not for nagging.

The hint can be switched off altogether with the ``OLDSKUL_HINT``
environment variable, which is how the scripts that click the runes
for their own reasons keep it out of their pictures.
"""

from __future__ import annotations

import os

#: How many exploratory clicks it takes before the hint is given.
CLICKS_BEFORE_HINT = 3

#: How many more exploratory clicks it takes before the hint is given
#: again.
CLICKS_BEFORE_HINT_AGAIN = 7

#: How long the light takes to come up, in seconds.
RISE_SECONDS = 0.2

#: How long the light is held at its brightest, in seconds.
HOLD_SECONDS = 1.0

#: How long the light takes to go out, in seconds.
FADE_SECONDS = 0.6

#: The colour of the hint: a bright, icy cyan.
ICE_CYAN = (0.30, 0.85, 1.00)

#: How far the light around the rune reaches.  It is short, so that the
#: light stays on the rune and does not wash over its neighbours.
BLOOM = 0.55

#: The environment variable that switches the hint off.
ENV_VAR = "OLDSKUL_HINT"

#: The values that mean "yes".
_TRUTHY = ("1", "true", "yes", "on")


def hint_enabled() -> bool:
    """Whether the discovery hint is wanted.

    It is on unless the environment says otherwise.  The scripts that
    click the runes for their own reasons turn it off, so that their
    pictures do not have a cyan flash in them.
    """
    return os.environ.get(ENV_VAR, "").strip().lower() not in ("0", "false", "no", "off")


def _smooth(t: float) -> float:
    """A curve that starts and ends gently.

    The light comes up and goes out on this, so that neither end of it
    is a step.
    """
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class ColdSkulHint:
    """The light that draws the eye to ColdSkul's rune.

    It counts the clicks, it decides when the light is shown, and it
    says how bright the light is at this moment.  It draws nothing: the
    window puts the light on the rune with the same machinery every
    other light in the relic uses.
    """

    def __init__(self, rune_id: str = "jaw1") -> None:
        self._rune_id = rune_id
        self._clicks = 0
        self._next_at = CLICKS_BEFORE_HINT
        self._running = False
        self._phase = 0.0

    # ---- What it is -------------------------------------------------------

    @property
    def rune_id(self) -> str:
        """The rune the hint is shown on."""
        return self._rune_id

    @property
    def clicks(self) -> int:
        """How many exploratory clicks have been counted."""
        return self._clicks

    @property
    def showing(self) -> bool:
        """Whether the light is showing at this moment."""
        return self._running

    # ---- The clock --------------------------------------------------------

    def clicked(self) -> bool:
        """An exploratory click on a rune.

        Returns whether the hint should be given now.
        """
        self._clicks += 1
        if self._clicks < self._next_at:
            return False
        self._next_at = self._clicks + CLICKS_BEFORE_HINT_AGAIN
        self._running = True
        self._phase = 0.0
        return True

    def update(self, seconds: float) -> bool:
        """Move the light on.

        Returns whether anything is showing, so that the window knows
        whether it has to repaint.
        """
        if not self._running:
            return False
        self._phase += seconds
        if self._phase >= RISE_SECONDS + HOLD_SECONDS + FADE_SECONDS:
            self._running = False
            self._phase = 0.0
        return True

    def stop(self) -> None:
        """Put the light out."""
        self._running = False
        self._phase = 0.0

    # ---- How bright it is -------------------------------------------------

    def strength(self) -> float:
        """How bright the light is at this moment, from 0 to 1."""
        if not self._running:
            return 0.0
        if self._phase < RISE_SECONDS:
            return _smooth(self._phase / RISE_SECONDS)
        if self._phase < RISE_SECONDS + HOLD_SECONDS:
            return 1.0
        fading = self._phase - (RISE_SECONDS + HOLD_SECONDS)
        return 1.0 - _smooth(fading / FADE_SECONDS)

    def describe(self) -> str:
        """A readable account of the hint, for the log."""
        return (
            f"the ColdSkul hint: {self._clicks} clicks, "
            f"{'showing' if self._running else 'still'}, "
            f"next at {self._next_at}"
        )
