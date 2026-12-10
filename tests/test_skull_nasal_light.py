"""Tests for the nasal cavity's light.

The nasal cavity is not an emitter. It is a hole in the middle of the
face between the two eye chambers, and it is lit by the light that
comes down the sinuses from the eyes - the O's light down the left
passage and the S's down the right one.

These tests check that the cavity follows the two eyes, that the two
keep their own sides, that the bridge of the nose stays dark, and
that the cavity never gets brighter than the letters that light it.
"""

from __future__ import annotations

import pytest

from oldskul.skull.awakened import EyeLight


def _renderer(qapp):
    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.renderer import SkullRenderer

    return SkullRenderer(SkullArtwork(load_base_image(), load_layout()))


def _nasal_light(renderer, scale, left, right):
    """The nasal light on its own, and the cavity it lights.

    The nasal layer is painted by itself so that what is measured is
    the cavity's own light and not the eyes' light that happens to
    fall near it.
    """
    from PySide6.QtGui import QImage, QPainter

    layer = renderer._nasal_layer(scale)
    assert layer is not None, "there is no nasal cavity"
    mask, offset, cavity = layer
    image = QImage(mask.size(), QImage.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    painter.translate(-offset.x(), -offset.y())
    renderer._paint_nasal_light(painter, scale, left, right, 1.0)
    painter.end()
    return image, mask, cavity


def _cavity_sides(image, cavity, scale):
    """The light on each side of the cavity, and its colour.

    The cavity is split where the septum is, so that the left eye's
    light and the right eye's can be looked at separately.
    """
    if cavity.septum:
        middle = sum(
            (first + last) / 2.0 for _row, first, last in cavity.septum
        ) / len(cavity.septum)
    else:
        middle = (cavity.left[0] + cavity.right[0]) / 2.0
    offset_x = cavity.box[0]
    left = []
    right = []
    for y in range(image.height()):
        for x in range(image.width()):
            colour = image.pixelColor(x, y)
            if colour.alpha() < 4:
                continue
            if offset_x + x / scale < middle:
                left.append(colour)
            else:
                right.append(colour)
    return left, right


def _strength(colours) -> int:
    """How much light a side of the cavity is showing."""
    return sum(colour.alpha() for colour in colours)


def _total(image) -> int:
    """How much light the whole layer is showing."""
    return sum(
        image.pixelColor(x, y).alpha()
        for y in range(image.height())
        for x in range(image.width())
    )


BASS = [0.95] + [0.02] * 31
TREBLE = [0.02] * 24 + [0.95] * 8
QUIET = [0.0] * 32


def test_the_cavity_is_there_and_is_a_hole(qapp) -> None:
    """The nasal cavity has to be found in the artwork.

    It is the dark hole in the middle of the face, and it is worked
    out by growing through the artwork's own dark pixels, so that it
    follows the artwork's shape rather than a shape of our own.
    """
    renderer = _renderer(qapp)
    cavity = renderer._nasal_cavity()
    assert cavity is not None, "no nasal cavity was found"

    data = bytes(cavity.mask.constBits())
    assert any(data), "the cavity's mask is empty"
    # The mask is the inside of the opening and the lip around it.
    strong = sum(1 for value in data if value >= 255)
    assert strong > 500, "the opening was not found"


def test_the_cavity_is_below_the_nose_bridge(qapp) -> None:
    """The cavity is in the face, not in the forehead.

    The bridge of the nose is solid bronze above it, and the cavity
    is below: that is what lets the light be said to come down the
    sinuses rather than out of the middle of the forehead.
    """
    from oldskul.skull.assets import load_layout

    renderer = _renderer(qapp)
    cavity = renderer._nasal_cavity()
    assert cavity is not None
    layout = load_layout()
    (ax, ay), _radii = layout.regions["nasal_aperture"].points
    assert cavity.box[1] > 0
    # The cavity's own centre is below the aperture's centre, which is
    # where the nose is.
    assert cavity.left[1] > ay
    assert cavity.right[1] > ay


def test_the_left_eye_lights_the_left_of_the_cavity(qapp) -> None:
    """The light comes down the left sinus, so it fills the left side."""
    renderer = _renderer(qapp)
    image, _mask, cavity = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 1.0), EyeLight(QUIET, 0.0),
    )
    left, right = _cavity_sides(image, cavity, 0.5)
    assert left, "the cavity was not lit at all"
    assert _strength(left) > _strength(right), (
        "the left eye did not light the left of the cavity"
    )
    # And it is the left eye's own colour.
    brightest = max(left, key=lambda c: c.alpha())
    assert brightest.red() > brightest.blue(), (
        f"the cavity is not the left eye's colour: {brightest.getRgb()}"
    )


def test_the_right_eye_lights_the_right_of_the_cavity(qapp) -> None:
    """And the right eye the right, in the cool end of the palette."""
    renderer = _renderer(qapp)
    image, _mask, cavity = _nasal_light(
        renderer, 0.5, EyeLight(QUIET, 0.0), EyeLight(TREBLE, 1.0),
    )
    left, right = _cavity_sides(image, cavity, 0.5)
    assert right, "the cavity was not lit at all"
    assert _strength(right) > _strength(left), (
        "the right eye did not light the right of the cavity"
    )
    brightest = max(right, key=lambda c: c.alpha())
    assert brightest.blue() > brightest.red(), (
        f"the cavity is not the right eye's colour: {brightest.getRgb()}"
    )


def test_the_two_channels_stay_apart_in_the_cavity(qapp) -> None:
    """The two eyes' light is kept apart rather than averaged.

    The brief allows for the cavity to mix the two, but the mixing
    has to be spatial: the left side of the cavity is the left
    channel's and the right side is the right channel's, and they meet
    in the middle. A cavity that showed one averaged colour would not
    be carrying the two channels at all.
    """
    renderer = _renderer(qapp)
    image, _mask, cavity = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 1.0), EyeLight(TREBLE, 1.0),
    )
    left, right = _cavity_sides(image, cavity, 0.5)
    assert left and right, "the cavity was not lit at all"

    warm = max(left, key=lambda c: c.alpha())
    cool = max(right, key=lambda c: c.alpha())
    assert warm.red() > warm.blue(), "the left of the cavity is not warm"
    assert cool.blue() > cool.red(), "the right of the cavity is not cool"


def test_a_silent_cavity_is_a_dark_cavity(qapp) -> None:
    """Silence lights nothing, in the cavity as anywhere else."""
    renderer = _renderer(qapp)
    image, _mask, _cavity = _nasal_light(
        renderer, 0.5, EyeLight(QUIET, 0.0), EyeLight(QUIET, 0.0),
    )
    assert _total(image) == 0


def test_no_light_gets_through_the_nose_bridge(qapp) -> None:
    """The bridge of the nose is solid bronze, and stays dark.

    The light is inside the cavity and cannot come out through the
    metal, so the mask is the only thing that lets any through: a
    pixel the mask does not cover cannot be lit at all.
    """
    renderer = _renderer(qapp)
    image, mask, _cavity = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 1.0), EyeLight(TREBLE, 1.0),
    )
    data = bytes(mask.constBits())
    outside = 0
    for y in range(image.height()):
        for x in range(image.width()):
            if data[y * mask.bytesPerLine() + x] > 0:
                continue
            outside += 1
            assert image.pixelColor(x, y).alpha() == 0, (
                "light is coming through the bronze"
            )
    assert outside > 0, "the mask covered everything"


def test_the_cavity_is_dimmer_than_the_letters(qapp) -> None:
    """The cavity is a hole in the face, not a source.

    The letters are the sources, and the cavity is lit by what comes
    down the sinuses, so it has to stay well behind them.
    """
    from oldskul.skull import spectrum
    from oldskul.skull.renderer import EMISSION_FLOOR

    renderer = _renderer(qapp)
    image, _mask, _cavity = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 1.0), EyeLight(TREBLE, 1.0),
    )
    nasal = max(
        image.pixelColor(x, y).alpha()
        for y in range(image.height())
        for x in range(image.width())
    )
    stops = spectrum.pattern(BASS, EMISSION_FLOOR)
    letters = max(stop.alpha() for stop in stops)
    assert nasal < letters * 0.6, (
        f"the cavity is as bright as the letters: {nasal} of {letters}"
    )


def test_the_cavity_follows_the_eyes_without_a_delay(qapp) -> None:
    """What the cavity shows is what the eyes are throwing now.

    There is no propagation of its own: the cavity's light is worked
    out from the eyes' own levels, so a quieter passage is a dimmer
    cavity at once and not a moment later.
    """
    renderer = _renderer(qapp)
    loud, _m, _c = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 1.0), EyeLight(QUIET, 0.0),
    )
    quiet, _m, _c = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 0.2), EyeLight(QUIET, 0.0),
    )
    assert _total(loud) > _total(quiet) * 3, (
        "the cavity is not following the eye's level"
    )


def test_the_cavity_has_no_frequency_mapping_of_its_own(qapp) -> None:
    """The cavity is not given a spectrum of its own.

    It is lit by the eyes' own light, so it shows the eyes' own
    colour. A cavity with a mapping of its own would be a third
    emitter, which is exactly what it is not.
    """
    from oldskul.skull import spectrum

    renderer = _renderer(qapp)
    image, _mask, _cavity = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 1.0), EyeLight(QUIET, 0.0),
    )
    brightest = max(
        (image.pixelColor(x, y) for y in range(image.height())
         for x in range(image.width())),
        key=lambda c: c.alpha(),
    )
    eye_colour = spectrum.mixed_colour(BASS)
    assert brightest.red() == pytest.approx(eye_colour.red(), abs=12)
    assert brightest.green() == pytest.approx(eye_colour.green(), abs=12)
    assert brightest.blue() == pytest.approx(eye_colour.blue(), abs=12)


# ---- The septum ------------------------------------------------------------


def test_the_septum_is_found_in_the_cavity(qapp) -> None:
    """The blade in the middle of the cavity has to be traced.

    It is a blade of bone standing between the two chambers, and it is
    the artwork's own bright strip: the cavity was grown through the
    dark pixels, so the blade shows up as a gap in the opening's rows.
    """
    renderer = _renderer(qapp)
    cavity = renderer._nasal_cavity()
    assert cavity is not None
    assert cavity.septum, "no septum was found in the cavity"

    rows = [row for row, _first, _last in cavity.septum]
    assert rows == sorted(rows), "the septum is not traced in order"
    # The blade is a blade: it runs for a good many rows.
    assert len(rows) > 20, "the septum was only a few rows long"
    # And it stands in the middle of the face.
    centres = [
        (first + last) / 2.0 for _row, first, last in cavity.septum
    ]
    middle = (cavity.left[0] + cavity.right[0]) / 2.0
    assert all(abs(c - middle) < 20 for c in centres), (
        "the septum is not in the middle of the cavity"
    )


def test_the_septum_shadows_the_far_side_of_the_cavity(qapp) -> None:
    """The light does not come through the blade.

    The left eye's light fills the left chamber and stops at the
    septum; the right eye's fills the right one and stops at the same
    place. So the far side of the cavity is markedly darker than the
    near side.
    """
    renderer = _renderer(qapp)
    for bands, quiet, near in (
        (BASS, QUIET, "left"), (TREBLE, QUIET, "right"),
    ):
        image, _mask, cavity = _nasal_light(
            renderer, 0.5,
            EyeLight(bands, 1.0) if near == "left"
            else EyeLight(quiet, 0.0),
            EyeLight(bands, 1.0) if near == "right"
            else EyeLight(quiet, 0.0),
        )
        left, right = _cavity_sides(image, cavity, 0.5)
        near_side = left if near == "left" else right
        far_side = right if near == "left" else left
        assert near_side, "the cavity was not lit at all"
        assert _strength(near_side) > _strength(far_side) * 2.5, (
            f"the {near} eye does not dominate its own side of the cavity"
        )


def test_the_two_sides_are_even(qapp) -> None:
    """One channel lights its own side; the other lights its own.

    Neither eye has an advantage over the other, so a left-only signal
    and a right-only one have to give the same answer, only turned
    round.
    """
    renderer = _renderer(qapp)
    ratios = []
    for bands, near in ((BASS, "left"), (TREBLE, "right")):
        image, _mask, cavity = _nasal_light(
            renderer, 0.5,
            EyeLight(bands, 1.0) if near == "left"
            else EyeLight(QUIET, 0.0),
            EyeLight(bands, 1.0) if near == "right"
            else EyeLight(QUIET, 0.0),
        )
        left, right = _cavity_sides(image, cavity, 0.5)
        near_side = left if near == "left" else right
        far_side = right if near == "left" else left
        ratios.append(_strength(near_side) / max(_strength(far_side), 1))
    assert abs(ratios[0] - ratios[1]) < 0.9, (
        f"the two sides do not match: {ratios[0]:.2f} and {ratios[1]:.2f}"
    )


def test_both_channels_together_fill_both_sides(qapp) -> None:
    """With two channels the cavity carries both of them.

    The separation is spatial, not a matter of one side winning: the
    two chambers are lit by their own channel, so the two sides carry
    about the same light and different colours.
    """
    renderer = _renderer(qapp)
    image, _mask, cavity = _nasal_light(
        renderer, 0.5, EyeLight(BASS, 1.0), EyeLight(TREBLE, 1.0),
    )
    left, right = _cavity_sides(image, cavity, 0.5)
    assert left and right
    assert 0.6 < _strength(left) / _strength(right) < 1.7, (
        "the two sides are not evenly lit"
    )
    warm = max(left, key=lambda c: c.alpha())
    cool = max(right, key=lambda c: c.alpha())
    assert warm.red() > warm.blue(), "the left of the cavity is not warm"
    assert cool.blue() > cool.red(), "the right of the cavity is not cool"
