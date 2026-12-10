"""The bronze heart in the nasal cavity.

The relic hides a small bronze heart in the hole between the eyes: a
heart *frame*, lying upside down and deep down in the cavity, where
the light coming down the sinuses does not reach.

Resting the pointer on the cavity brings it out. It rises towards the
viewer, turns upright and settles, and it can then be clicked to mark
it as a favourite - which lights the recess inside it.

The state lives here rather than in the window, so that it can be
tested without a window at all, and so that the window keeps only one
animation clock: the relic's own 16 ms timer drives this too.

Everything in this module is in the artwork's own pixels, or in
seconds - the same units the rest of the Skull Relic uses.
"""

from __future__ import annotations

from .awakened import smoothstep

#: How long the heart takes to come out of the cavity, in seconds.
EMERGE_TIME = 0.5

#: How long the pointer has to rest on the cavity before the heart
#: comes out, in seconds. A pointer merely passing over the nose
#: should not set it in motion.
HOVER_DELAY = 0.18

#: How long the confirmation pulse lasts, in seconds.
PULSE_TIME = 0.45

#: How long the gem takes to change colour, in seconds.
GEM_TIME = 0.35

#: The heart's size in the artwork's own pixels.
HEART_SIZE = 150.0

#: Where the heart sits in the artwork's own pixels when it is out.
HEART_CENTRE = (653.0, 655.0)

#: Where the gem sits, in the artwork's own pixels, and how big it is.
#: It is the current track's status, and it is drawn over the heart.
#: It sits where the heart hides, so that the heart comes up out of it.
GEM_CENTRE = (653.0, 711.0)
GEM_RADIUS = 24.0

#: The shadow the heart casts is kept inside this, so that it cannot
#: leave a dark blotch on the face.
SHADOW_CENTRE = (653.0, 655.0)
SHADOW_RADII = (118.0, 100.0)

#: How far below its resting place the heart lies when it is hidden,
#: in artwork pixels. It is deeper down in the cavity, out of the
#: light, and it comes up as it turns over.
HIDDEN_DROP = 56.0

#: How much smaller the heart is when it is hidden. It has to be small
#: enough for the gem to cover it, because the gem is what is seen
#: when the heart is down in the cavity.
HIDDEN_SCALE = 0.30

#: The rotation the heart is hidden at, in degrees. It lies upside
#: down in the cavity and turns upright as it comes out.
HIDDEN_ROTATION = 180.0

#: The cavity's own extent, in the artwork's own pixels.
CAVITY_CENTRE = (653.0, 664.0)
CAVITY_RADII = (113.0, 100.0)

#: How much extra room the pointer is given around the cavity, in
#: artwork pixels. The cavity is a hole in the middle of the face and
#: the pointer has to find it, so it is given a margin.
HOVER_TOLERANCE = 24.0


# ---- Where the heart is ---------------------------------------------------


def heart_centre(emerge: float) -> tuple[float, float]:
    """Where the heart's centre is, in the artwork's own pixels.

    Hidden, it lies deeper down in the cavity; out, it has come up to
    its resting place.
    """
    cx, cy = HEART_CENTRE
    return (cx, cy + HIDDEN_DROP * (1.0 - emerge))


def heart_scale(emerge: float) -> float:
    """How big the heart is, as a fraction of its full size.

    Coming towards the viewer is a matter of growing, so the heart is
    smaller while it is still down in the cavity.
    """
    return HIDDEN_SCALE + (1.0 - HIDDEN_SCALE) * emerge


def heart_rotation(emerge: float) -> float:
    """How far the heart is turned, in degrees.

    It lies upside down and turns upright as it comes out.
    """
    return HIDDEN_ROTATION * (1.0 - emerge)


def gem_centre() -> tuple[float, float]:
    """Where the gem sits, in the artwork's own pixels."""
    return GEM_CENTRE


# ---- Where the pointer is -------------------------------------------------


def cavity_contains(x: float, y: float) -> bool:
    """Whether a source-image point is over the nasal cavity."""
    cx, cy = CAVITY_CENTRE
    rx, ry = CAVITY_RADII
    dx = (x - cx) / (rx + HOVER_TOLERANCE)
    dy = (y - cy) / (ry + HOVER_TOLERANCE)
    return dx * dx + dy * dy <= 1.0


def heart_contains(x: float, y: float, emerge: float) -> bool:
    """Whether a source-image point is over the heart itself.

    The heart is a heart rather than a box, so this is a generous box
    around it - a click just outside the bronze still counts.
    """
    cx, cy = heart_centre(emerge)
    half = HEART_SIZE * heart_scale(emerge) * 0.5
    return abs(x - cx) <= half and abs(y - cy) <= half


def over_heart_or_cavity(x: float, y: float, emerge: float) -> bool:
    """Whether a source-image point is over the cavity or the heart.

    The two are tested together, so that moving the pointer off the
    cavity and onto the heart it is hiding in does not flicker.
    """
    return cavity_contains(x, y) or heart_contains(x, y, emerge)


class HeartState:
    """Where the heart is, and whether it is lit.

    The heart keeps its own clock, in seconds, like the relic's.  It is
    driven from the relic's timer, so that there is only ever one
    animation loop.
    """

    def __init__(self) -> None:
        self._emerge = 0.0
        self._target = 0.0
        self._rate = 0.0
        self._wait = 0.0
        self._pulse = 0.0
        self._hovered = False
        self._favorite = False
        # The gem's own colour, which follows the marking rather than
        # snapping to it.
        self._gem = 0.0
        self._gem_target = 0.0
        self._gem_rate = 0.0

    # ---- State ------------------------------------------------------------

    def hovered(self) -> bool:
        """Whether the pointer is over the cavity."""
        return self._hovered

    def favorite(self) -> bool:
        """Whether the heart is marked as a favourite.

        The marking itself is kept by the favourites controller - it
        is the player's own list, and it is written to disk.  What is
        held here is only how the heart *shows* that marking.
        """
        return self._favorite

    def emerge(self) -> float:
        """How far the heart has come out, eased - what to draw."""
        return smoothstep(self._emerge)

    def gem_lit(self) -> float:
        """How far the gem has turned towards the ruby, from 0 to 1.

        The gem is the current track's status, and it is the only part
        of the heart that shows it while the heart is still down in
        the cavity.
        """
        return smoothstep(self._gem)

    def pulse(self) -> float:
        """How strong the confirmation pulse is, from 0 to 1."""
        return self._pulse

    def is_out(self) -> bool:
        """Whether the heart is out of the cavity, and can be clicked."""
        return self._emerge > 0.5

    # ---- Events -----------------------------------------------------------

    def set_hovered(self, hovered: bool) -> None:
        """The pointer has come to the cavity, or left it.

        Coming to the cavity starts the wait; the heart comes out when
        the wait is over.  Leaving it puts the heart back in.
        """
        if hovered == self._hovered:
            return
        self._hovered = hovered
        self._rate = 1.0 / EMERGE_TIME
        if hovered:
            self._wait = HOVER_DELAY
        else:
            self._wait = 0.0
        self._target = 0.0

    def toggle(self) -> bool:
        """Mark the heart as a favourite, or unmark it.

        The heart has to be out of the cavity before it can be
        clicked, and clicking it does not disturb its emergence.

        Either way the click is answered with a pulse: positive when
        the heart has been marked, so that the light swells, and
        negative when it has been unmarked, so that the light goes
        out.  A click that changes nothing visible is a click the
        player cannot tell they made.

        The heart does not decide anything here: it is told what the
        favourites say by :meth:`set_favorite`, and the click only
        decides what it looks like.
        """
        if not self.is_out():
            return self._favorite
        return self.set_favorite(not self._favorite)

    def set_favorite(self, favorite: bool, pulse: bool = True) -> bool:
        """Show the heart as marked, or unmarked.

        This is how the marking gets here: the favourites controller
        holds the truth, and the heart is told what it is, so that the
        gem and the light show the right thing.

        ``pulse`` is for a change the user made - the click that
        marked it, or unmarked it.  A change that came from somewhere
        else - another track becoming the current one - is shown
        without the pulse, because the user did not do it.
        """
        favorite = bool(favorite)
        changed = favorite != self._favorite
        self._favorite = favorite
        self._gem_target = 1.0 if favorite else 0.0
        self._gem_rate = 1.0 / GEM_TIME
        if pulse and changed:
            self._pulse = 1.0 if favorite else -1.0
        return self._favorite

    # ---- Animation --------------------------------------------------------

    def update(self, seconds: float) -> None:
        """Move the heart along.

        ``seconds`` is how long has passed since the last call.  The
        blend moves at a constant rate and the easing is applied to the
        whole movement, so an interruption reverses from wherever it
        had got to rather than starting again.
        """
        if seconds <= 0.0:
            return
        if self._wait > 0.0:
            self._wait -= seconds
            if self._wait <= 0.0:
                self._wait = 0.0
                self._target = 1.0
        self._emerge = self._advance(
            self._emerge, self._target, self._rate, seconds
        )
        self._gem = self._advance(
            self._gem, self._gem_target, self._gem_rate, seconds
        )
        if self._pulse > 0.0:
            self._pulse = max(0.0, self._pulse - seconds / PULSE_TIME)
        elif self._pulse < 0.0:
            self._pulse = min(0.0, self._pulse + seconds / PULSE_TIME)

    def settled(self) -> bool:
        """Whether the heart has come to rest."""
        return (
            self._wait <= 0.0
            and abs(self._emerge - self._target) <= 1e-3
            and abs(self._gem - self._gem_target) <= 1e-3
            and self._pulse == 0.0
        )

    @staticmethod
    def _advance(
        value: float, target: float, rate: float, seconds: float
    ) -> float:
        """One blend, moved towards its target."""
        remaining = abs(target - value)
        if remaining <= 1e-4:
            return target
        step = rate * seconds
        if step >= remaining:
            return target
        value += step if target > value else -step
        return max(0.0, min(1.0, value))
