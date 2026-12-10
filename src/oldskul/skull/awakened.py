"""The Awakened Relic: the skull's state while the music plays.

The skull starts as a bright, upright *dormant* relic. When the music
starts it *awakens*: the bronze darkens, the brow seems to lower, and
the eyes and the nose fill with light. Pausing holds the awakened
posture as a waiting state; stopping reverses it.

Everything here is driven by one number - ``value``, from 0 (dormant)
to 1 (fully awakened) - so the visual layers never have to know which
transport event caused the change, and a reversal can start from
wherever the transition got to.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Optional

from PySide6.QtGui import QColor

#: How long the awakening takes, in seconds.
#:
#: The specification puts it between 250 and 500 ms.  The value here is
#: longer than that, and was settled by ear: the relic takes its time
#: to wake, and a shorter awakening reads as a flicker rather than a
#: thing coming to life.
AWAKEN_TIME = 0.85

#: How long the reversal back to dormant takes. A little quicker than
#: the awakening, so stopping feels decisive.
SLEEP_TIME = 0.35

#: How long the head takes to come down, in seconds.
#:
#: The head has its own clock, and it is the slower of the two: the
#: light wakes first and the posture settles after it, so that a head
#: coming down reads as a movement rather than as a jump.
#:
#: The margin is small at the default awakening duration - the light
#: takes 0.85 s and the head 0.95 s - so the two are close to
#: simultaneous now.  The head's clock is the one to lengthen if the
#: sequence is to open up again.
#:
#: Both movements are interrupted the same way: the head reverses from
#: wherever it had got to, so stopping half way through the descent
#: brings it back up from there rather than from the top.
PITCH_TIME = 0.95


def smoothstep(value: float) -> float:
    """Ease a 0..1 value with a smooth curve.

    Linear interpolation between two states reads as mechanical; this
    starts and ends slowly, which is what the eye expects of something
    that is waking up.
    """
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


@dataclass
class RelicOptions:
    """The tunable preferences for the Awakened Relic.

    The specification's percentages are planning placeholders, so they
    are held here as plain 0.0-1.0 floats and mapped to whatever the
    rendering needs. They are calibrated by eye, not asserted to be
    physical units.
    """

    #: How much the bronze darkens while the music plays.
    darkening: float = 0.60

    #: How bright the eyes and the nose glow. This is the "Dramatic"
    #: setting the lighting study settled on.
    glow: float = 1.28

    #: How far the coloured light spills onto the bronze around them.
    spill: float = 2.00

    #: How big the relic's breath is, from 0 - the bronze holds its
    #: resting brightness whatever the music is doing - to 1, where
    #: the bronze swells as far out of the dark and as far back
    #: towards its resting brightness as it can.
    #:
    #: This is the *depth* of the breath and not its level: the bronze
    #: is drawn between the two ends of the breath and the music says
    #: how far between them it sits, so the resting brightness does
    #: not move when this is turned up. Only the movement does.
    #:
    #: It has to be big enough to see: the bronze is dark to begin
    #: with, so a breath of a couple of brightness points is nothing
    #: at all. The default is set so that the swell is plainly there
    #: without the skull ever reading as a lit-up shell.
    pulse: float = 0.35

    #: How sharply the light follows the audio. It sets how quickly
    #: the pulse takes a beat up and how slowly it lets one go, so
    #: that the bronze breathes with the music rather than flickering
    #: with it.
    sensitivity: float = 0.75

    #: The strength of the forward-pitch illusion, 0 to 1. Zero
    #: leaves the posture alone but keeps the light.
    tilt: float = 0.70

    #: How much of the letterform's light is scattered around it as a
    #: soft radiance, rather than a circle drawn over the socket.
    bloom: float = 1.40

    #: How far the head comes down, in degrees, while the relic is
    #: awake. Zero leaves the posture alone and keeps the light.
    pitch: float = 11.5

    #: How much of the **drawn brow shadow** is laid over the socket.
    #:
    #: It is the shadow the brow casts into its own socket, traced
    #: along the brow's crease rather than cut straight across it, so
    #: it follows the brow and is warm rather than black. The head's
    #: own pitch deepens it as the head comes down, which is what
    #: makes the eye read as glaring from under the brow.
    #:
    #: It was off while the pitch did the job on its own. Now that the
    #: head comes down over the socket, the shadow has to come with it.
    hooding: float = 0.55

    #: How much of the letterform's own bronze the light replaces.
    #:
    #: The light that leaves a letterform is *light*, not a tint: it
    #: is not the bronze showing through a coloured film, it is the
    #: colour itself coming out of the metal. So the share can be
    #: high, and the bronze that shows through is the bevel and the
    #: grain of the letter - which is what keeps it from looking like
    #: a sticker.
    #:
    #: The value itself was settled by ear, against real music.
    emission: float = 0.85

    #: How much of the emission a quiet band still puts out.
    #:
    #: The light in a socket reaches the whole letter, not only the
    #: parts of it that happen to be playing, so a quiet band keeps a
    #: little of the light and its part of the letter stays coloured.
    #:
    #: It has to be high enough that the colour reads: the emission
    #: is laid over the letter's own bronze, and a cool light that is
    #: only a tenth of the way up is a greenish grey over warm gold,
    #: not a dim cyan. The greens are not in the relic's palette, so
    #: a floor that lets the cool bands land at that strength puts a
    #: colour on the relic that was never meant to be there.
    #:
    #: It also has to be low enough that the levels still read, and
    #: they do: a playing band is more than twice as bright as a
    #: quiet one, and the bright parts of the letter still move with
    #: the music.
    #:
    #: The value itself is set by ear, against real music: it is low
    #: enough that the cool bands do not tint the whole letter, and
    #: high enough that a quiet band still shows some colour.
    emission_floor: float = 0.30

    #: How far the light arriving in the socket reaches, as a fraction
    #: of the socket's own size.
    #:
    #: It is the one layer that reaches the socket's whole interior,
    #: and the bronze around the socket is not flat: the brow's own
    #: bevel is a bright highlight in the artwork, and a wash that
    #: reaches it turns that highlight into a broad coloured surface.
    socket_fill: float = 1.0

    #: How bright the nasal cavity is, as a multiple of the light the
    #: eyes throw down the sinuses.
    #:
    #: The cavity is not an emitter of its own, so this is not a
    #: separate light - it is how much of the eyes' light reaches the
    #: hole. Zero puts the cavity out entirely, and the nose goes back
    #: to being a dark hole in the face.
    nasal_glow: float = 1.0

    #: How long the awakening takes, in seconds.
    awaken_time: float = AWAKEN_TIME

    # ---- Persistence ------------------------------------------------------

    def to_dict(self) -> dict[str, float]:
        """The options as a plain dictionary, for the settings file."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> "RelicOptions":
        """Build the options from a stored dictionary.

        Anything unknown, missing or malformed is left at its default:
        a settings file must never be able to break the renderer.
        """
        options = cls()
        if not isinstance(data, dict):
            return options
        for field in fields(cls):
            name = field.name
            if name not in data:
                continue
            try:
                value = float(data[name])
            except (TypeError, ValueError):
                continue
            setattr(options, name, value)
        return options


@dataclass
class EyeLight:
    """The light coming out of one emitter.

    ``bands`` is the spectrum the emitter is following - a list of
    values in ``[0.0, 1.0]`` - and ``level`` is how loud it is. The
    two are kept apart because the colour comes from the spectrum and
    the brightness from the level.

    ``colour`` is for when something other than the music is lighting
    the eye.  An awakening pauses the music, so the music's colour is
    gone and the eye would go dark in the middle of the thing that is
    waking it up; the awakening gives the eye a colour of its own
    instead.  ``None`` means the music's colour, as always.
    """

    bands: list[float]
    level: float = 0.0
    colour: Optional[QColor] = None


class AwakenedState:
    """The skull's posture and its transition between the two states.

    ``value`` is the current 0..1 blend of the *light*: the bronze's
    darkening and the eyes' ignition. ``pose`` is the blend of the
    *posture*: how far the head has come down. The two have their own
    clocks, so the light can wake while the head is still settling.

    ``set_awake`` moves the targets; :meth:`update` eases towards them,
    so an interruption - a stop half way through the awakening -
    simply reverses from wherever it had got to.
    """

    def __init__(self, options: RelicOptions | None = None) -> None:
        self.options = options or RelicOptions()
        self._value = 0.0
        self._target = 0.0
        self._rate = 0.0
        # The head's own clock.
        self._pose = 0.0
        self._pose_target = 0.0
        self._pose_rate = 0.0

    # ---- State -----------------------------------------------------------

    def value(self) -> float:
        """How awakened the relic is, from 0 (dormant) to 1."""
        return self._value

    def pose(self) -> float:
        """How far the head has come down, from 0 (up) to 1 (down)."""
        return self._pose

    def is_awake(self) -> bool:
        """Whether the relic is meant to be awakened."""
        return self._target > 0.5

    def set_awake(self, awake: bool) -> None:
        """Ask for the awakened or the dormant state."""
        target = 1.0 if awake else 0.0
        if target == self._target:
            return
        self._target = target
        seconds = (
            max(0.05, self.options.awaken_time) if awake else SLEEP_TIME
        )
        self._rate = 1.0 / seconds
        # The head is slower, in both directions, so that the posture
        # is never a jump.
        self._pose_target = target
        self._pose_rate = 1.0 / PITCH_TIME

    # ---- Animation -------------------------------------------------------

    def update(self, seconds: float) -> None:
        """Move the blends towards their targets.

        ``seconds`` is how long has passed since the last call. Each
        blend moves at a constant *rate*, and the easing is applied to
        the whole movement, so the transition always eases in and out
        rather than restarting when it is interrupted.
        """
        if seconds <= 0.0:
            return
        self._value = self._advance(
            self._value, self._target, self._rate, seconds
        )
        self._pose = self._advance(
            self._pose, self._pose_target, self._pose_rate, seconds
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

    def eased(self) -> float:
        """The light's blend, eased - what the painting should use."""
        return smoothstep(self._value)

    def pose_eased(self) -> float:
        """The posture's blend, eased - what the pitch should use."""
        return smoothstep(self._pose)

    def settled(self) -> bool:
        """Whether both the light and the head have come to rest."""
        return (
            abs(self._value - self._target) <= 1e-3
            and abs(self._pose - self._pose_target) <= 1e-3
        )
