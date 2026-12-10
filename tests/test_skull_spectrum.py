"""The relic's spectral palette: where the colours are, and how they read.

The eye is the one part of the relic that shows the music's *shape*
rather than its loudness, so the palette has two jobs at once: the
colours have to be the ones the design intended - crimson at the bass,
violet across the midrange, blue and cyan and teal at the top - and
they have to *read* as those colours against the letter's own bronze.

The second job is the harder one, and it is a property of the whole
rendering rather than of any one colour, so these tests render the eye
and measure the pixels.
"""

from __future__ import annotations

import math

import pytest

from PySide6.QtCore import QPoint, QRectF
from PySide6.QtGui import QColor, QImage, QPainter


#: How many bands the analyser produces.
BANDS = 32

#: The frequency range the bands cover, in Hz.
MIN_HZ = 30.0
MAX_HZ = 16000.0

#: The band levels the analyser produced for a real passage - a
#: bass-heavy orchestral recording, with the treble well down.
#:
#: These are the numbers the relic actually has to paint with, so
#: they are what the rendering tests use.
REAL_MUSIC = [
    0.626, 0.634, 0.666, 0.673, 0.680, 0.687, 0.764, 0.771,
    0.783, 0.855, 0.915, 0.965, 1.000, 0.825, 0.862, 1.000,
    0.716, 0.919, 0.728, 0.741, 0.829, 0.874, 0.755, 0.862,
    0.619, 0.569, 0.512, 0.333, 0.541, 0.500, 0.562, 0.416,
]

#: The loudness the relic runs at.
#:
#: The analyser's level sits near full while the music is playing - it
#: is the material's own loudness, scaled by the automatic gain - so
#: this is what the eye is painted at in normal use.
LEVEL = 0.9


def _position_of(frequency: float) -> float:
    """Where a frequency falls on the band-index ramp."""
    return math.log(frequency / MIN_HZ) / math.log(MAX_HZ / MIN_HZ)


def _frequency_of(position: float) -> float:
    return MIN_HZ * (MAX_HZ / MIN_HZ) ** position


def _hue(colour: QColor) -> float:
    """Qt's hue, or None for a colour with no hue."""
    hue = colour.hueF()
    return None if hue is None else hue * 360.0


# ---- Where the stops sit ---------------------------------------------------


def test_the_cool_colours_are_where_the_music_can_reach_them() -> None:
    """The cyan has to be at a frequency that music actually carries.

    The stops are placed by band, and the bands run to 16 kHz. A stop
    placed evenly over the band index puts the cyan at 9 kHz, where an
    ordinary recording has almost nothing - so the cyan is a colour
    the relic never shows.
    """
    from oldskul.skull.spectrum import PALETTE, STOP_FREQUENCIES

    frequencies = dict(zip(STOP_FREQUENCIES, PALETTE))
    assert frequencies[4000.0][0] > 0.5, (
        "the cyan is not at the top of the ramp"
    )
    # The cyan and the teal have to sit inside the range where a
    # recording has content.
    assert frequencies[4000.0][0] < _position_of(6000.0)
    assert frequencies[16000.0][0] == pytest.approx(1.0, abs=1e-3)


def test_the_midrange_is_where_the_music_is() -> None:
    """The violet has to be across the middle of the spectrum.

    A recording carries most of its energy between 100 Hz and 2 kHz,
    and that is where the letter's violet and blue have to be.
    """
    from oldskul.skull.spectrum import PALETTE, STOP_FREQUENCIES

    positions = dict(zip(STOP_FREQUENCIES, PALETTE))
    violet = next(
        position for frequency, position in positions.items()
        if 400.0 <= frequency <= 900.0
    )
    assert violet[0] > _position_of(400.0)
    assert violet[0] < _position_of(900.0)


def test_the_bass_is_crimson_and_the_top_is_cool() -> None:
    """The ends of the ramp are the ends of the spectrum."""
    from oldskul.skull.spectrum import PALETTE

    low = QColor(*PALETTE[0][2])
    high = QColor(*PALETTE[-1][2])
    assert low.red() > low.blue()
    assert high.blue() > high.red()
    assert high.green() > high.red()


# ---- The colours themselves ------------------------------------------------


def test_the_rose_is_deep_and_not_a_bright_pink() -> None:
    """The rose that bridges the reds to the violet must be deep.

    A bright rose is what turns every passage's midrange into
    magenta, because the interpolation from a pink to a violet passes
    through the magentas.
    """
    from oldskul.skull.spectrum import PALETTE

    rose = next(
        (rest, bright) for position, rest, bright in PALETTE
        if 0.3 < position < 0.45
    )
    rest, bright = rose
    assert max(bright) < 170, "the rose is too bright"
    assert bright[2] < 90, "the rose has too much blue in it"
    assert rest[2] < 60


def test_the_midrange_band_is_violet_and_not_magenta() -> None:
    """A band in the middle of the music reads as violet.

    This is the band that carries most of a recording's energy, and
    it is the one that decided whether the eye read as crimson or as
    the wider palette.
    """
    from oldskul.skull.spectrum import band_colour

    position = _position_of(600.0)
    colour = band_colour(position, 1.0)
    degrees = _hue(colour)
    assert degrees is not None
    # Violet: past the magentas, before the blues.
    assert 250.0 <= degrees <= 290.0, (
        f"the midrange reads as {degrees:.0f} degrees, not as violet"
    )


def test_the_palette_still_has_no_lime_in_it() -> None:
    """The greens are out of the palette on purpose.

    On bronze they read as lime paint rather than as light.
    """
    from oldskul.skull.spectrum import PALETTE

    for _position, rest, bright in PALETTE:
        for colour in (rest, bright):
            degrees = _hue(QColor(*colour))
            if degrees is None:
                continue
            assert not (55.0 <= degrees <= 165.0), f"{colour} is a green"


# ---- How the colours read --------------------------------------------------


def _letterform_pixels(qapp, bands, level: float = LEVEL):
    """The pixels of the eye's letterform, as the relic paints them.

    The lighting is the relic's own - its shipped options, not the
    renderer's neutral defaults - because that is what the user sees.
    """
    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.awakened import EyeLight, RelicOptions
    from oldskul.skull.renderer import SkullRenderer

    geometry = load_layout()
    renderer = SkullRenderer(SkullArtwork(load_base_image(), geometry))
    scale = geometry.scale_for_width(500)
    height = int(geometry.source_height * scale)
    options = RelicOptions()

    image = QImage(500, height, QImage.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    renderer.paint_base(
        painter, QRectF(0, 0, 500, height),
        show_play=False, muted=False,
        darken=options.darkening, pulse=options.pulse, depth=options.pulse,
    )
    light = EyeLight(bands=list(bands), level=level)
    renderer.paint_relic_light(
        painter, scale, light, light,
        glow=options.glow,
        spill=options.spill,
        bloom=options.bloom,
        emission=options.emission,
        emission_floor=options.emission_floor,
        socket_fill=options.socket_fill,
        nasal=options.nasal_glow,
    )
    painter.end()

    region = renderer._letterform_region("left", scale)
    bounds = region.boundingRect()
    pixels = []
    for y in range(bounds.top(), bounds.bottom()):
        for x in range(bounds.left(), bounds.right()):
            if region.contains(QPoint(x, y)):
                pixels.append(image.pixelColor(x, y))
    return pixels


def _shares(pixels) -> tuple[float, float]:
    """The cool and lime shares of the letter's *coloured* pixels.

    Only the saturated pixels count. A pixel that is half bronze and
    half light is not a colour the relic put there - it is the metal
    showing through - and counting it would say more about the bronze
    than about the palette.
    """
    cool = lime = total = 0.0
    for colour in pixels:
        if colour.saturationF() < 0.40:
            continue
        weight = colour.valueF()
        total += weight
        degrees = _hue(colour)
        if degrees is None:
            continue
        if 150.0 <= degrees <= 309.0:      # cyan, blue, violet
            cool += weight
        elif 60.0 <= degrees < 140.0:      # the limes
            lime += weight
    if not total:
        return 0.0, 0.0
    return cool / total, lime / total


def test_the_cool_colours_are_visible_on_a_real_spectrum(qapp) -> None:
    """The wider palette is what the eye shows.

    This is the whole point of the letter carrying the spectrum: a
    passage that has treble in it should show the treble's colour.
    """
    pixels = _letterform_pixels(qapp, REAL_MUSIC)
    cool, lime = _shares(pixels)
    assert cool > 0.15, (
        f"only a fifth of the letter's colours are cool ({cool:.1%})"
    )
    assert lime < 0.03, f"the letter has a lime cast on it ({lime:.1%})"


def test_a_bass_heavy_spectrum_still_shows_the_cool_end(qapp) -> None:
    """Even a passage that is all bass shows the width of the ramp.

    The bands that are playing decide how *bright* each part of the
    letter is; they do not decide which colours are on it.
    """
    bands = [1.0] * 16 + [0.35] * (BANDS - 16)
    pixels = _letterform_pixels(qapp, bands)
    cool, lime = _shares(pixels)
    assert cool > 0.10, (
        f"the cool end of the ramp is not showing ({cool:.1%})"
    )
    assert lime < 0.03, f"the letter has a lime cast on it ({lime:.1%})"


def test_a_treble_heavy_spectrum_puts_cool_colours_on_the_letter(qapp) -> None:
    """A treble-heavy passage shows the cool end of the ramp."""
    bands = [0.4] * 24 + [1.0] * 8
    pixels = _letterform_pixels(qapp, bands)
    cool, lime = _shares(pixels)
    assert cool > 0.45, f"the cool colours are not visible enough ({cool:.1%})"
    assert lime < 0.03, f"the letter has a lime cast on it ({lime:.1%})"


def test_the_letter_still_reads_the_music(qapp) -> None:
    """The levels still decide how bright each part of the letter is.

    The floor that keeps the cool colours visible must not flatten the
    spectrum into a permanent rainbow: a bass passage still lights
    the crimson end and a treble passage the cyan end.
    """
    from oldskul.skull.spectrum import band_level

    bass = [1.0] * 16 + [0.35] * (BANDS - 16)
    treble = [0.35] * 16 + [1.0] * (BANDS - 16)

    # The crimson end of the ramp is at the bottom of the band index
    # and the cyan end at the top.
    crimson = band_level(bass[4]) - band_level(treble[4])
    cyan = band_level(treble[28]) - band_level(bass[28])
    assert crimson > 0.1, "the bass does not light the crimson end"
    assert cyan > 0.1, "the treble does not light the cyan end"
