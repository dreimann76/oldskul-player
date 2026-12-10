"""Tests for the Skull Relic's donor crown Dagaz.

The relic's crown carries the donor's own Dagaz now: the letter was
taken from the donor's forehead and laid into the master's plate, and
it is baked into the artwork that ships.

These tests are the guard rail on that change.  They check that the
patch stayed bounded - that nothing but the crown's own patch moved -
that the neighbours of the patch are exactly as they were, that the
crown now carries a Dagaz and not the master's A-like rune, and that
the player does not cut a second one on top of it at run time.
"""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QImage

from oldskul.skull.assets import asset_path, load_base_image, load_layout
from oldskul.skull.artwork import SkullArtwork
from oldskul.skull.runes import (
    CROWN_DAGAZ_BOX,
    CROWN_FEATHER,
    CROWN_PATCH_BOX,
)


@pytest.fixture(scope="module")
def artwork() -> QImage:
    return load_base_image()


@pytest.fixture(scope="module")
def master() -> QImage:
    """The master's own artwork, before either transplant went in."""
    path = asset_path("source/skull_base_original.png")
    if not path.is_file():
        pytest.skip("the original artwork is not in the checkout")
    return QImage(str(path))


def _pixels(image: QImage) -> np.ndarray:
    """Every pixel of a picture, as an RGBA array."""
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = rgba.width(), rgba.height()
    data = np.frombuffer(bytes(rgba.constBits()), dtype=np.uint8)
    return data.reshape(height, rgba.bytesPerLine() // 4, 4)[:, :width, :4]


def _luminance(image: QImage, x: int, y: int) -> float:
    colour = image.pixelColor(x, y)
    return (colour.red() + colour.green() + colour.blue()) / 3.0


def _ink(image: QImage, box, threshold: int = 45) -> np.ndarray:
    """The dark pixels of a window of the picture, as a mask."""
    x0, y0, x1, y1 = box
    return np.array(
        [
            [_luminance(image, x, y) < threshold for x in range(x0, x1)]
            for y in range(y0, y1)
        ]
    )


# ---- The patch -------------------------------------------------------------


def test_the_crown_patch_is_bounded(artwork, master) -> None:
    """Nothing outside the patch moved.

    The transplant may only replace the pixels of its own patch, and
    the seam's feather a few pixels round it.  Every other pixel of
    the artwork above the jaw is the master's, to the bit.
    """
    changed = np.any(_pixels(artwork)[:980] != _pixels(master)[:980], axis=2)
    rows, columns = np.where(changed)
    assert len(rows) > 0, "the crown was not transplanted at all"

    x0, y0, x1, y1 = CROWN_PATCH_BOX
    assert columns.min() >= x0 - CROWN_FEATHER, (
        "the patch reached left to x %d" % columns.min()
    )
    assert columns.max() <= x1 + CROWN_FEATHER, (
        "the patch reached right to x %d" % columns.max()
    )
    assert rows.min() >= y0 - CROWN_FEATHER, (
        "the patch reached up to y %d" % rows.min()
    )
    assert rows.max() <= y1 + CROWN_FEATHER, (
        "the patch reached down to y %d" % rows.max()
    )


def test_the_neighbours_of_the_patch_are_untouched(artwork, master) -> None:
    """The musical note, the rune beside the crown, the knotwork and the
    eyebrow are all exactly as they were.

    The donor's Dagaz was laid into the master's forehead, and the
    patch stops well short of every one of these.
    """
    for name, box in (
        ("the musical note", (600, 90, 720, 320)),
        ("the rune beside the crown", (770, 190, 862, 290)),
        ("the knotwork", (967, 90, 1160, 350)),
        ("the eyebrow", (710, 336, 1100, 456)),
    ):
        x0, y0, x1, y1 = box
        for y in range(y0, y1):
            for x in range(x0, x1):
                assert artwork.pixelColor(x, y) == master.pixelColor(x, y), (
                    "%s moved at %d,%d" % (name, x, y)
                )


def test_the_crown_keeps_its_raidho(artwork, master) -> None:
    """The crown's left-hand rune is left alone.

    The donor's Dagaz went in to the right of it, and the patch stops
    short of it.
    """
    x0, y0, x1, y1 = (770, 190, 862, 290)
    for y in range(y0, y1):
        for x in range(x0, x1):
            assert artwork.pixelColor(x, y) == master.pixelColor(x, y), (
                "the crown's left-hand rune moved at %d,%d" % (x, y)
            )


# ---- The letter ------------------------------------------------------------


def test_the_crown_carries_a_dagaz(artwork, master) -> None:
    """The crown's rune is a Dagaz now, not the master's A-like rune.

    A Dagaz is symmetric about its vertical axis; the A-like rune that
    was there before was not.  That is the shape of the letter, and it
    is what tells the two apart.
    """
    window = (884, 192, 948, 282)
    now = _ink(artwork, window)
    before = _ink(master, window)

    def mismatch(mask: np.ndarray) -> float:
        rows, columns = np.where(mask)
        if len(rows) == 0:
            return 1.0
        x0, x1 = columns.min(), columns.max()
        cropped = mask[rows.min():rows.max() + 1, x0:x1 + 1]
        return float((cropped != cropped[:, ::-1]).sum()) / cropped.size

    assert mismatch(now) < 0.10, (
        "the crown's rune is not symmetric - it is not a Dagaz"
    )
    assert mismatch(before) > 0.12, (
        "the master's rune is symmetric - the test cannot tell the two apart"
    )


def test_the_donors_dagaz_is_the_heavier_one(artwork, master) -> None:
    """The donor's stroke is bolder than the master's, which is the point.

    The master's own rune was a thin scratch; the donor's is cut wide.
    The heavier letter is the one that reads at the size the player
    draws the relic.
    """
    window = (884, 192, 948, 282)
    assert _ink(artwork, window).sum() > _ink(master, window).sum()


def test_the_dagaz_is_where_the_donor_put_it(artwork) -> None:
    """The Dagaz sits in the crown, in the box it was measured into."""
    x0, y0, x1, y1 = CROWN_DAGAZ_BOX
    ink = _ink(artwork, (x0, y0, x1, y1))
    assert ink.sum() > 500, "the crown's box carries no letter"
    assert ink.any(axis=0).all(), "the letter does not fill its box"


# ---- No second engraving ---------------------------------------------------


def test_the_crown_is_not_cut_again_at_run_time(artwork) -> None:
    """Preparing the artwork leaves the crown exactly as it is.

    The Dagaz is baked into the artwork.  If the player carved one
    again on top of it, the donor's letter would be cut away and
    replaced by the application's own thin one - the double engraving
    that the transplant was made to end.
    """
    prepared = SkullArtwork(artwork, load_layout())
    x0, y0, x1, y1 = CROWN_PATCH_BOX
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            assert prepared.source().pixelColor(x, y) == artwork.pixelColor(
                x, y
            ), "the crown was cut again at %d,%d" % (x, y)


def test_nothing_in_the_artwork_is_cut_at_run_time(artwork) -> None:
    """The whole picture is prepared without being drawn on.

    The jaw's letters and the crown's Dagaz are both baked in now, so
    there is nothing left for the player to carve.
    """
    prepared = SkullArtwork(artwork, load_layout())
    source = prepared.source()
    assert source is artwork
    assert source.pixelColor(916, 236) == artwork.pixelColor(916, 236)
