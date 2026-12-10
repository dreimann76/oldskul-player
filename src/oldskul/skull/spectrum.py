"""The relic's spectral palette.

The colours the light takes, and how the music chooses between them.

The spectrum is not a sweep of the colour wheel. It is a deliberate
ramp, from a deep crimson at the bottom of the range through scarlet
and ruby and violet and electric blue to cyan and a quiet teal at the
top - and the yellows and the greens are not in it at all, because on
bronze they read as lime paint rather than as light.

Two things make the ramp work.

**The amplitudes decide what is seen.** A band that is quiet is cut
back hard, so it fades out of the picture rather than sitting there at
a fixed dimness. What the eye shows is therefore the music, and not a
permanent rainbow.

**A loud band is brighter, not just stronger.** Each stop in the ramp
has a colour at rest and a colour when the band is loud, and the loud
one is the brighter of the two. So a deep crimson at full volume is
scarlet - emissive - rather than a dark red that reads as paint.

The palette is worked in plain integers rather than in ``QColor``,
because this is on the path of every frame and a colour object per
band per frame is not free.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence

from PySide6.QtGui import QColor

#: The frequency range the bands cover, in Hz.
#:
#: The bands are spread logarithmically across this range, and the
#: palette's stops are placed by band - so a stop's frequency is
#: worked out from its place on the ramp.
MIN_FREQUENCY = 30.0
MAX_FREQUENCY = 16000.0

#: The colours of the ramp, from the bottom of the spectrum to the top.
#:
#: Each entry is the colour at rest and the colour when the band is
#: loud. The second colour is what makes a deep crimson read as light:
#: a loud bass is scarlet, not a dark red.
#:
#: The red family is **deep**: almost no blue in it, so that a
#: bass-heavy passage reads as crimson rather than as pink. The three
#: reds are a deep red at rest, a crimson, and a scarlet for the loud
#: bands.
_HUES = (
    ((0x8C, 0x00, 0x10), (0xB0, 0x00, 0x16)),   # deep red, crimson
    ((0xB0, 0x00, 0x16), (0xEB, 0x18, 0x20)),   # crimson, scarlet
    ((0xC4, 0x0A, 0x22), (0xEB, 0x30, 0x36)),   # a warm red
    ((0x6E, 0x08, 0x26), (0x9C, 0x14, 0x42)),   # deep rose
    ((0x81, 0x37, 0xD9), (0xB4, 0x78, 0xFF)),   # violet
    ((0x36, 0x5C, 0xEB), (0x78, 0x96, 0xFF)),   # electric blue
    ((0x16, 0xCD, 0xE5), (0x63, 0xE6, 0xF2)),   # cyan
    ((0x12, 0x96, 0xA8), (0x3C, 0xBC, 0xCB)),   # teal, a quiet accent
)

#: The frequency each stop sits at, in Hz.
#:
#: **Where the stops sit matters as much as what they are.** The stops
#: are placed by band, and the bands are spread logarithmically from
#: 30 Hz to 16 kHz, so a stop placed by eye on the ramp lands at a
#: frequency nobody chose. A ramp spread evenly over the band index
#: puts the cyan at 9 kHz - where an ordinary recording carries
#: almost nothing - and leaves the 400 Hz to 2 kHz, where a recording
#: carries most of its energy, in the middle of a red-to-violet
#: interpolation that renders as magenta.
#:
#: So the stops are placed by frequency instead: crimson at the bass,
#: violet across the midrange where the music's body is, and the cool
#: colours from 1.5 kHz up, where there is enough of them to be seen.
#:
#: The rose that bridges the reds to the violet is **deep**, not a
#: bright pink. A bright rose there is what turns every passage's
#: midrange into magenta.
STOP_FREQUENCIES = (30.0, 90.0, 190.0, 330.0, 560.0, 1500.0, 4000.0, 16000.0)


def _position_for(frequency: float) -> float:
    """Where a frequency falls on the ramp, from 0 to 1."""
    span = math.log(MAX_FREQUENCY / MIN_FREQUENCY)
    return math.log(frequency / MIN_FREQUENCY) / span


#: The palette the spectrum is painted with.
#:
#: Each entry is where in the range the stop sits (0 is the bottom of
#: the spectrum), the colour it has at rest, and the colour it takes
#: when the band is loud.
PALETTE = tuple(
    (round(_position_for(frequency), 3), rest, bright)
    for frequency, (rest, bright) in zip(STOP_FREQUENCIES, _HUES)
)

#: The smallest share of the light a band puts out, so that a quiet
#: band fades rather than vanishing.
QUIET_FLOOR = 0.04

#: The width of the analyser's window, in decibels.
#:
#: The analyser folds its bands onto a scale of 0..1 across this many
#: decibels, so a band fifteen decibels below the loudest one still
#: reads as three quarters of full scale. That is the right shape for
#: a spectrum display, and the wrong shape here: what the eye shows is
#: supposed to *be* the music, and a band fifteen decibels down has to
#: look like it. The value has to be turned back into decibels before
#: the light can be put out in proportion to them.
#:
#: This must match ``AudioAnalyzer.DB_FLOOR``.
ANALYSER_WINDOW_DB = 60.0

#: How many decibels of light one decibel of the signal is worth.
#:
#: A third of a decibel would leave the light almost as flat as the
#: analyser's scale, and a whole one would leave only the single
#: loudest band lit. Three quarters of a decibel puts a band fifteen
#: decibels down at about a quarter of the light: bands within a few
#: decibels of each other are lit together - so a chord shows several
#: colours at once - while a band well down the mix fades out of the
#: picture.
BAND_DECIBELS = 0.75

#: How sharply the loud bands outweigh the quiet ones when a whole
#: spectrum is mixed down to one colour.
#:
#: This is the difference between a crimson eye and a pink one. The
#: bands of a spectrum are averaged *weighted by their level*, and a
#: level is not a loudness: the analyser's noise floor leaves every
#: band of a real recording sitting at a fraction of full scale. So
#: thirty quiet bands outweigh a handful of loud ones, and the average
#: lands in the middle of the ramp - which is violet. A bass-heavy
#: recording came out pink.
#:
#: Raising the weight to a power puts the mix where the music is: the
#: loudest bands decide the colour, and the quiet ones only colour it
#: slightly. Six was not enough: the loudest band still lost to the
#: handful of middle bands that were only a little quieter, and the
#: colour came out a rose. Nine puts the bass where it belongs
#: without making the colour jump about as the music changes.
MIX_POWER = 9.0

#: How far below the loudest band a band may be and still count towards
#: the spectrum's own colour.
#:
#: A band that is far below the loudest one is not part of what the
#: music is doing, and averaging it in drags the colour towards the
#: middle of the ramp - which is where the pink came from.
MIX_RANGE_DB = 9.0

#: The palette at each point of the spectrum, worked out once.
_PALETTE_CACHE: dict[int, tuple[tuple[int, int, int], tuple[int, int, int]]] = {}


def band_level(level: float) -> float:
    """How much light a band of this level puts out.

    The level the analyser hands over is linear in decibels, so the
    decibels are recovered from it first and the light is then put out
    in proportion to them. A band that is fifteen decibels down puts
    out a fraction of the light, rather than the three quarters of it
    that the analyser's own scale would suggest.
    """
    level = max(0.0, min(1.0, level))
    decibels = (level - 1.0) * ANALYSER_WINDOW_DB
    light = 10.0 ** (BAND_DECIBELS * decibels / 20.0)
    return QUIET_FLOOR + (1.0 - QUIET_FLOOR) * light


def _mix(
    first: tuple[int, int, int],
    second: tuple[int, int, int],
    amount: float,
) -> tuple[int, int, int]:
    """Two colours mixed, as integers."""
    return (
        int(first[0] + (second[0] - first[0]) * amount),
        int(first[1] + (second[1] - first[1]) * amount),
        int(first[2] + (second[2] - first[2]) * amount),
    )


def _at(position: float) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """The resting and the bright colour at a point in the spectrum."""
    position = max(0.0, min(1.0, position))
    key = int(round(position * 1024))
    cached = _PALETTE_CACHE.get(key)
    if cached is not None:
        return cached

    rest = PALETTE[0][1]
    bright = PALETTE[0][2]
    for index in range(len(PALETTE) - 1):
        start, start_rest, start_bright = PALETTE[index]
        end, end_rest, end_bright = PALETTE[index + 1]
        if position <= end:
            span = end - start
            amount = 0.0 if span <= 0.0 else (position - start) / span
            rest = _mix(start_rest, end_rest, amount)
            bright = _mix(start_bright, end_bright, amount)
            break
    else:
        rest = PALETTE[-1][1]
        bright = PALETTE[-1][2]

    _PALETTE_CACHE[key] = (rest, bright)
    return rest, bright


#: The stop colours, kept between frames.
#:
#: A colour object is not cheap to make - a dozen of them for every
#: eye, sixty times a second, is a measurable part of a frame - and
#: the stops are the same objects with different values in them. So
#: they are made once and then filled in.
_STOP_CACHE: list[QColor] = []

#: The pattern stops, kept between frames.
#:
#: The same objects as the colour stops, but every one of them the
#: music's own colour with its band's level in its alpha. They are
#: kept apart because the two are used at once: the colour stops paint
#: the reflected light, and the pattern stops paint the emission.
_PATTERN_CACHE: list[QColor] = []

#: The palette at each band's place in the spectrum, by band count.
#:
#: Where a band sits in the spectrum depends on how many bands there
#: are and not on the music, so the colours of the palette at each
#: band's place are worked out once for each band count. Asking the
#: palette afresh for every band of every frame is a measurable part
#: of a frame, and it always gives the same answer.
_STOP_PALETTE: dict[
    int, list[tuple[tuple[int, int, int], tuple[int, int, int]]]
] = {}


def stops(
    bands: Sequence[float],
    bias: Optional[QColor] = None,
    share: float = 0.0,
) -> list[QColor]:
    """The colour of every band, at that band's level.

    The colours of a spectrum do not change unless the music does, so
    they are worked out once and then used to build as many gradients
    as the painting needs. Each colour carries its band's level in its
    alpha, so a quiet band fades out of the picture.

    ``bias`` is a colour to pull every band towards, and ``share`` is
    how far to pull it. The light that lands on the metal is a mix of
    the music's own colour and the band's, so a passage with a strong
    bass and a strong middle does not put a cold violet next to a cold
    crimson: the violet is pulled towards the crimson, and the crimson
    is left alone. The spectrum is still legible - the cooler bands
    keep their own hue, just a warmer one - but the light reads as one
    colour rather than as a fight between two.

    The colours are the same objects from one frame to the next, so a
    caller must use them at once and not hold on to them.
    """
    count = max(1, len(bands))
    while len(_STOP_CACHE) < count + 1:
        _STOP_CACHE.append(QColor())
    colours = _STOP_CACHE[: count + 1]
    bias_rgb = None
    if bias is not None and share > 0.0:
        amount = max(0.0, min(1.0, share))
        bias_rgb = (bias.red(), bias.green(), bias.blue())
    palette = _STOP_PALETTE.get(count)
    if palette is None:
        palette = [
            _at(index / (count - 1) if count > 1 else 0.0)
            for index in range(count)
        ]
        _STOP_PALETTE[count] = palette
    for index, colour in enumerate(colours):
        band = min(count - 1, index)
        # There may be no bands at all - the relic can be awake before
        # the first spectrum arrives - and then there is no level to
        # read, so the band is treated as silent.
        level = (
            max(0.0, min(1.0, bands[band])) if band < len(bands) else 0.0
        )
        rest, bright = palette[band]
        weight = band_level(level)
        red, green, blue = _mix(rest, bright, weight)
        if bias_rgb is not None:
            red, green, blue = _mix(
                (red, green, blue), bias_rgb, amount
            )
        colour.setRgb(red, green, blue, int(round(255 * weight)))
    return colours


def pattern(
    bands: Sequence[float],
    floor: float = 0.0,
    bias: Optional[QColor] = None,
    share: float = 0.0,
) -> list[QColor]:
    """Every band's own colour, at that band's level.

    The emission is the light *leaving* the letter, and the letter is
    lit in the colours of the spectrum: each part of it stands for a
    band, and it is that band's colour and that band's energy that
    decide what it looks like. So a bass-heavy passage puts the deep
    red of the bass on one part of the letter and leaves the rest of
    it dim, and a treble-heavy passage does the reverse.

    The colours are placed by band rather than spread out, so the
    bottom of the spectrum is the deep red and the top is the teal -
    the palette the relic has always used.

    ``floor`` is how much of the light a band puts out even when it is
    quiet. The light in a socket reaches the whole letter, not only
    the parts of it that happen to be playing, so the floor keeps the
    letter coloured all the way round instead of letting the bronze
    show through wherever the music is not.

    It has to be low enough, though: a floor that is high turns the
    letter into a rainbow whatever the music is doing.

    ``bias`` is a colour to pull every band towards, and ``share`` is
    how far to pull it - the relic's own look, when it has one.  The
    letter is the brightest thing in the picture, so it is the thing
    that carries the look: a ColdSkul letter is cold even when the
    music is not.

    The reflected light is painted from the colour stops instead, which
    carry the same hues without the floor.

    The colours are the same objects from one frame to the next, so a
    caller must use them at once and not hold on to them.
    """
    count = max(1, len(bands))
    while len(_PATTERN_CACHE) < count + 1:
        _PATTERN_CACHE.append(QColor())
    colours = _PATTERN_CACHE[: count + 1]
    palette = _STOP_PALETTE.get(count)
    if palette is None:
        palette = [
            _at(index / (count - 1) if count > 1 else 0.0)
            for index in range(count)
        ]
        _STOP_PALETTE[count] = palette
    bias_rgb = None
    if bias is not None and share > 0.0:
        amount = max(0.0, min(1.0, share))
        bias_rgb = (bias.red(), bias.green(), bias.blue())
    lowest = max(0.0, min(1.0, floor))
    for index, stop in enumerate(colours):
        band = min(count - 1, index)
        # As above: no bands means no level, so the band is silent.
        level = (
            max(0.0, min(1.0, bands[band])) if band < len(bands) else 0.0
        )
        rest, bright = palette[band]
        weight = lowest + (1.0 - lowest) * band_level(level)
        red, green, blue = _mix(rest, bright, weight)
        if bias_rgb is not None:
            red, green, blue = _mix(
                (red, green, blue), bias_rgb, amount
            )
        stop.setRgb(red, green, blue, int(round(255 * weight)))
    return colours


def band_colour(position: float, level: float) -> QColor:
    """The colour at a point in the spectrum, at a given level.

    ``position`` is 0 at the bottom of the range and 1 at the top. The
    colour is interpolated along the palette, and the level moves it
    from its resting colour towards the bright one - so the deep
    crimson becomes scarlet when the bass is loud.
    """
    rest, bright = _at(position)
    red, green, blue = _mix(rest, bright, band_level(level))
    return QColor(red, green, blue)


def spectrum_colours(bands: Sequence[float]) -> list[QColor]:
    """The colour of each band, at that band's level."""
    count = max(1, len(bands))
    colours = []
    for index, level in enumerate(bands):
        position = index / (count - 1) if count > 1 else 0.0
        colours.append(band_colour(position, level))
    return colours


def mixed_colour(bands: Sequence[float]) -> QColor:
    """The colour a whole spectrum mixes to.

    The bands are averaged in colour, weighted by their level raised to
    :data:`MIX_POWER`, so that the loudest bands decide the colour and
    the quiet ones barely touch it.

    This is the colour of the light as a whole - the socket's own fill
    and the fallback when there is no local hue to use.
    """
    if not bands:
        return QColor(*PALETTE[1][1])
    count = len(bands)
    levels = [max(0.0, min(1.0, level)) for level in bands]
    # Only the bands that are part of what the music is doing count.
    peak = max(levels) if levels else 0.0
    floor = peak * (10.0 ** (-MIX_RANGE_DB / 20.0))
    red = green = blue = 0.0
    total = 0.0
    for index, level in enumerate(levels):
        if level < floor:
            continue
        rest, bright = _at(index / (count - 1) if count > 1 else 0.0)
        colour = _mix(rest, bright, band_level(level))
        weight = level ** MIX_POWER
        red += colour[0] * weight
        green += colour[1] * weight
        blue += colour[2] * weight
        total += weight
    if total <= 0.0:
        return QColor(*PALETTE[1][1])
    return QColor(
        int(red / total), int(green / total), int(blue / total)
    )
