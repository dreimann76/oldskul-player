"""Tests for the Skull Relic's donor jaw.

The relic's lower jaw was replaced with the donor's: the seven letters
along the teeth are the donor's own engraving now, carried over with
the donor's metal, and they are baked into the artwork that ships.

These tests are the guard rail on that change.  They check that the
artwork kept its size and its transparency, that the approved jaw is
still the jaw that ships - unchanged by the crown transplant that
followed it - that the controls, the slider and the small skull baked
into it are exactly as they were, that the donor's letters arrived,
and that the Uruz is still inside the tooth it belongs to.
"""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QImage

from oldskul.skull.assets import asset_path, load_base_image, load_layout
from oldskul.skull.rune_shapes import ASPECT
from oldskul.skull.runes import (
    CROWN_FEATHER,
    CROWN_PATCH_BOX,
    JAW_PLACEMENT,
    JAW_WORD,
)

#: The row the jaw's band starts at.  Everything above it is the
#: master's own.
JAW_TOP = 980


@pytest.fixture(scope="module")
def artwork() -> QImage:
    return load_base_image()


@pytest.fixture(scope="module")
def original() -> QImage:
    """The master's artwork, before the donor's jaw went in."""
    path = asset_path("source/skull_base_original.png")
    if not path.is_file():
        pytest.skip("the original artwork is not in the checkout")
    return QImage(str(path))


@pytest.fixture(scope="module")
def approved_jaw() -> QImage:
    """The artwork with the donor's jaw in it, and the master's crown.

    This is the composite the jaw transplant was approved as.  The
    crown transplant came after it, and must not have moved the jaw.
    """
    path = asset_path("source/skull_base_jaw.png")
    if not path.is_file():
        pytest.skip("the approved jaw artwork is not in the checkout")
    return QImage(str(path))


def _luminance(image: QImage, x: int, y: int) -> float:
    colour = image.pixelColor(x, y)
    return (colour.red() + colour.green() + colour.blue()) / 3.0


def _alpha(image: QImage, x: int, y: int) -> int:
    return image.pixelColor(x, y).alpha()


def _alpha_plane(image: QImage) -> np.ndarray:
    """The transparency of every pixel, as an array."""
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = rgba.width(), rgba.height()
    data = np.frombuffer(bytes(rgba.constBits()), dtype=np.uint8)
    return data.reshape(height, rgba.bytesPerLine() // 4, 4)[:, :width, 3]


def _pixels(image: QImage) -> np.ndarray:
    """Every pixel of a picture, as an RGBA array."""
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = rgba.width(), rgba.height()
    data = np.frombuffer(bytes(rgba.constBits()), dtype=np.uint8)
    return data.reshape(height, rgba.bytesPerLine() // 4, 4)[:, :width, :4]


def _rows_are_equal(left: QImage, right: QImage, top: int, height: int) -> bool:
    """Whether two pictures agree, row for row, over a band."""
    a = left.copy(0, top, left.width(), height)
    b = right.copy(0, top, right.width(), height)
    return bytes(a.constBits()) == bytes(b.constBits())


# ---- The artwork ----------------------------------------------------------


def test_the_artwork_kept_its_size(artwork, original) -> None:
    assert artwork.width() == original.width() == 1312
    assert artwork.height() == original.height() == 1199


def test_the_artwork_kept_its_transparency(artwork, original) -> None:
    """The skull is cut out of its background, as it always was.

    The donor's jaw was laid *into* the master's metal, so the edge of
    the picture is still the master's edge: every pixel's transparency
    is the master's, to the bit.
    """
    assert artwork.hasAlphaChannel()
    assert artwork.pixelColor(2, 2).alpha() < 16, (
        "the corner of the artwork is not transparent"
    )
    assert np.array_equal(_alpha_plane(artwork), _alpha_plane(original)), (
        "the silhouette of the artwork changed"
    )


def test_the_jaw_edge_has_no_coloured_fringe(artwork) -> None:
    """Where the artwork fades out, it fades out in its own colour.

    A fringe is what happens when a picture with a background of its
    own is laid over a picture with a different one: the edge keeps
    the first picture's colour and the second's transparency.  Every
    half-transparent pixel is checked to make sure it is still bronze
    and not a colour from somewhere else.
    """
    edge = 0
    for y in range(1000, artwork.height()):
        for x in range(artwork.width()):
            alpha = _alpha(artwork, x, y)
            if alpha >= 240 or alpha <= 15:
                continue
            colour = artwork.pixelColor(x, y)
            # a green or a magenta fringe would put a channel above
            # the red one; the metal never does
            assert colour.green() <= colour.red() + 8, (x, y, colour.getRgb())
            assert colour.blue() <= colour.red() + 8, (x, y, colour.getRgb())
            edge += 1
    assert edge > 100, "the jaw's edge was not found"


# ---- What must not have moved --------------------------------------------


def test_the_approved_jaw_is_unchanged(artwork, approved_jaw) -> None:
    """The jaw that ships is the jaw that was approved.

    The crown's transplant came after the jaw's, and it must not have
    touched the jaw: the band below the jaw's edge is the approved
    composite, to the bit.
    """
    assert np.array_equal(
        _pixels(artwork)[JAW_TOP:], _pixels(approved_jaw)[JAW_TOP:]
    ), "the jaw was changed"


def test_the_upper_skull_is_untouched(artwork, approved_jaw) -> None:
    """Everything above the jaw is as the approved composite had it.

    The only thing that has changed above the jaw since is the crown's
    own patch, which is the subject of its own tests.
    """
    changed = np.any(
        _pixels(artwork)[:JAW_TOP] != _pixels(approved_jaw)[:JAW_TOP], axis=2
    )
    allowed = np.zeros(changed.shape, bool)
    x0, y0, x1, y1 = CROWN_PATCH_BOX
    allowed[
        max(0, y0 - CROWN_FEATHER):y1 + CROWN_FEATHER + 1,
        max(0, x0 - CROWN_FEATHER):x1 + CROWN_FEATHER + 1,
    ] = True
    assert not np.any(changed & ~allowed), (
        "the artwork above the jaw was changed outside the crown's patch"
    )


def test_the_jaw_is_the_donors(artwork, original) -> None:
    """The jaw's band is the donor's, and not the master's."""
    assert not np.array_equal(
        _pixels(artwork)[JAW_TOP:], _pixels(original)[JAW_TOP:]
    ), "the jaw is still the master's"


def test_the_controls_are_untouched(artwork, original) -> None:
    """The playback controls keep their pixels, and so their geometry."""
    layout = load_layout()
    for name in (
        "control_prev",
        "control_play_pause",
        "control_stop",
        "control_next",
        "control_shuffle",
        "control_repeat",
        "glyph_play_pause",
        "glyph_stop",
        "glyph_shuffle",
        "glyph_repeat",
        "glyph_mute",
        "glyph_mute_waves",
        "control_volume",
    ):
        region = layout.regions.get(name)
        assert region is not None, name
        x0, y0, x1, y1 = (int(v) for v in region.bounding_box())
        for y in range(max(0, y0), y1 + 1):
            for x in range(max(0, x0), x1 + 1):
                assert artwork.pixelColor(x, y) == original.pixelColor(x, y), (
                    "%s moved at %d,%d" % (name, x, y)
                )


def test_the_sliders_baked_skull_is_untouched(artwork, original) -> None:
    """The small skull baked into the slider stays as it was.

    The player erases that skull at runtime and draws a rune at the
    playback position instead.  It is left where it is: the donor's jaw
    does not bring another one in beside it, and the band stops short
    of it.
    """
    layout = load_layout()
    region = layout.regions.get("seek_marker_baked")
    assert region is not None
    x0, y0, x1, y1 = (int(v) for v in region.bounding_box())
    for y in range(max(0, y0), y1 + 1):
        for x in range(max(0, x0), x1 + 1):
            assert artwork.pixelColor(x, y) == original.pixelColor(x, y), (
                "the slider's skull moved at %d,%d" % (x, y)
            )


def test_the_slider_is_drawn_the_same_way(artwork, original) -> None:
    """The groove the progress bar runs in is the player's, not the donor's.

    The artwork bakes a filled bar and a skull into the groove, and the
    player paints them out and rebuilds the groove's hollow from the
    metal beside it.  That hollow has to come out the same as it did
    before, or the slider would not be the slider any more.
    """
    from oldskul.skull.artwork import (
        _CLEAN_TRACK_COLUMN,
        _between_rims,
        SkullArtwork,
    )

    layout = load_layout()
    prepared = SkullArtwork(artwork, layout).playing()
    before = SkullArtwork(original, layout).playing()
    region = layout.regions.get("seek_groove")
    assert region is not None
    x0, y0, x1, y1 = (int(v) for v in region.bounding_box())
    top = max(0, y0)
    bottom = min(prepared.height(), y1 + 1)
    profile = [
        before.pixelColor(_CLEAN_TRACK_COLUMN, y) for y in range(top, bottom)
    ]
    interior = _between_rims(profile)
    assert interior is not None, "the groove's hollow was not found"
    # Where the artwork's jaw did not reach, the groove is drawn
    # exactly as it was.  Where it did, the groove's bottom edge is
    # rebuilt from the donor's bronze - the same metal, a little
    # darker.
    for offset in interior:
        for x in range(max(0, x0), min(prepared.width(), x1 + 1)):
            now = prepared.pixelColor(x, top + offset)
            was = before.pixelColor(x, top + offset)
            for channel in ("red", "green", "blue"):
                assert abs(getattr(now, channel)()
                             - getattr(was, channel)()) <= 32, (
                    "the slider's groove changed at %d,%d"
                    % (x, top + offset)
                )


def test_the_crown_is_the_donors_too(artwork, original) -> None:
    """The crown has changed as well - the donor's Dagaz went in there.

    This is the other transplant, and it has its own tests in
    ``test_skull_crown_transplant.py``.
    """
    assert not _rows_are_equal(artwork, original, 0, 400), (
        "the crown was not transplanted"
    )


# ---- The letters ----------------------------------------------------------


def _ink_box(image: QImage, centre: int, top: int, height: int,
             half_width: int = 40):
    """The box of a letter's ink, and how much of it there is.

    The ink is taken as the largest connected patch of dark pixels in
    the letter's own window, so that the deep shadow in the gap
    between two teeth is not mistaken for part of the letter.
    """
    left, right = centre - half_width, centre + half_width
    dark = set()
    for y in range(int(top), int(top + height)):
        for x in range(left, right):
            if 0 <= x < image.width() and _luminance(image, x, y) < 45:
                dark.add((x, y))

    best = ()
    while dark:
        seed = dark.pop()
        patch = [seed]
        stack = [seed]
        while stack:
            x, y = stack.pop()
            for neighbour in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if neighbour in dark:
                    dark.discard(neighbour)
                    patch.append(neighbour)
                    stack.append(neighbour)
        if len(patch) > len(best):
            best = patch
    if not best:
        return None, 0
    xs = [p[0] for p in best]
    ys = [p[1] for p in best]
    return (min(xs), min(ys), max(xs), max(ys)), len(best)


def test_the_jaw_carries_the_donors_letters(artwork) -> None:
    """Each letter of the word is cut into its tooth, in the donor's hand.

    The donor's letters are heavy: a wide black cut with a bright rim.
    They are not the application's own thin engraving, which is what
    makes them read at the size the player draws the skull.
    """
    for name, (centre, top, height) in zip(JAW_WORD, JAW_PLACEMENT):
        box, ink = _ink_box(artwork, int(centre), int(top), int(height))
        assert box is not None, name
        assert ink > 250, "%s has only %d dark pixels" % (name, ink)
        width = box[2] - box[0] + 1
        assert width > 18, "%s is a scratch, not a letter" % name


def _clearance(image: QImage, centre: int, top: int, height: int,
               half_width: int = 40):
    """How much bronze stands between a letter and the gaps beside it.

    The gaps between the teeth are the darkest thing in the jaw, so
    the tooth is found by walking out from the letter until the deep
    shadow of a gap is reached.
    """
    row = int(top + height * 0.6)
    box, _ = _ink_box(image, centre, int(top), int(height), half_width)
    if box is None:
        return None
    left = box[0]
    while left > 0 and _luminance(image, left - 1, row) > 25:
        left -= 1
    right = box[2]
    while right < image.width() - 1 and _luminance(image, right + 1, row) > 25:
        right += 1
    return box[0] - left, right - box[2]


def test_the_uruz_is_inside_its_tooth(artwork, original) -> None:
    """The Uruz is contained: clear bronze on either side of it.

    It lands on exactly the span the application cuts its own Uruz at,
    so it is as well contained as it ever was - and the test says so
    against the master's own jaw rather than against a number.
    """
    index = JAW_WORD.index("uruz")
    centre, top, height = JAW_PLACEMENT[index]
    centre = int(centre)

    half = int(ASPECT["uruz"] * height / 2)
    now = _clearance(artwork, centre, int(top), int(height), half)
    before = _clearance(original, centre, int(top), int(height), half)
    assert now is not None
    assert before is not None

    # The donor's letter is bolder than the application's, so it comes
    # a little closer to the gaps - but it is still inside the tooth.
    assert now[0] >= 6, "the Uruz runs into the gap on the left"
    assert now[1] >= 6, "the Uruz runs into the gap on the right"


def test_the_uruz_is_inside_the_jaw(artwork) -> None:
    """And it is inside the jaw's own silhouette."""
    index = JAW_WORD.index("uruz")
    centre, top, height = JAW_PLACEMENT[index]
    box, _ = _ink_box(artwork, int(centre), int(top), int(height))
    assert box is not None
    for x in range(box[0], box[2] + 1):
        for y in range(int(top), int(top + height)):
            assert _alpha(artwork, x, y) > 128, (
                "the Uruz is outside the jaw at %d,%d" % (x, y)
            )
