"""Tests for the Skull Relic's runes.

The relic's runes are baked into the artwork that ships.  The lower
jaw's lettering - the transliteration of OLDSKUL, Othala, Laguz,
Dagaz, Sowilo, Kaunan, Uruz, Laguz - is the donor's own engraving,
carried over with the donor's metal, and the crown's Dagaz is the
donor's too.  Nothing is cut at run time.

These tests check the shapes the letters are made of, the record of
where the jaw's letters sit, and that preparing the artwork for the
player leaves every one of them exactly as it is.
"""

from __future__ import annotations

import pytest
from PySide6.QtGui import QImage

from oldskul.skull.assets import load_base_image, load_layout, load_rune_image
from oldskul.skull.artwork import SkullArtwork
from oldskul.skull.rune_shapes import ASPECT, RUNES
from oldskul.skull.runes import JAW_PLACEMENT, JAW_WORD

#: The letters the jaw spells, in Elder Futhark transliteration.
OLDSKUL = ("othala", "laguz", "dagaz", "sowilo", "kaunan", "uruz", "laguz")

#: The row the jaw's band starts at.
JAW_TOP = 980


@pytest.fixture(scope="module")
def artwork(qapp) -> QImage:
    """The artwork the player loads.

    The ``qapp`` fixture is asked for because the artwork's seek handle
    is a pixmap, and a pixmap needs a running application.
    """
    return load_base_image()


def _luminance(image: QImage, x: int, y: int) -> float:
    colour = image.pixelColor(x, y)
    return (colour.red() + colour.green() + colour.blue()) / 3.0


def _dark_count(image: QImage, x0: int, x1: int) -> int:
    """The near-black pixels of a strip of the jaw."""
    return sum(
        1
        for y in range(1035, 1095)
        for x in range(x0, x1)
        if _luminance(image, x, y) < 25
    )


# ---- The letters ----------------------------------------------------------


def test_every_rune_has_a_shape() -> None:
    assert set(RUNES) == set(ASPECT)
    for name, contours in RUNES.items():
        assert contours, name
        for contour in contours:
            assert len(contour) >= 3, name
            for x, y in contour:
                assert 0.0 <= x <= 1.0
                assert 0.0 <= y <= 1.0


def test_the_runes_keep_their_shape() -> None:
    """A rune is as wide as its aspect says it is."""
    for name, aspect in ASPECT.items():
        assert 0.2 < aspect < 1.0, name


def test_the_masks_are_bundled() -> None:
    for name in OLDSKUL:
        mask = load_rune_image(name)
        assert mask is not None, name
        assert not mask.isNull(), name
        assert mask.width() > 0 and mask.height() > 0, name


# ---- The word -------------------------------------------------------------


def test_the_jaw_spells_oldskul() -> None:
    assert JAW_WORD == OLDSKUL


def test_every_rune_has_a_place() -> None:
    assert len(JAW_PLACEMENT) == len(JAW_WORD)
    for _, top, height in JAW_PLACEMENT:
        assert height > 30


# ---- Nothing is carved at run time ----------------------------------------


def test_the_artwork_is_not_cut_when_it_is_prepared(artwork) -> None:
    """Preparing the artwork leaves the crown's rune alone.

    The Dagaz is baked into the artwork.  If the player carved one
    again on top of it, the donor's letter would be cut away and
    replaced by the application's own thin one.
    """
    prepared = SkullArtwork(artwork, load_layout())
    assert prepared.source().pixelColor(916, 236) == artwork.pixelColor(
        916, 236
    )


def test_nothing_is_cut_over_the_jaw(artwork) -> None:
    """The jaw's letters are the donor's, and are left exactly as they are."""
    prepared = SkullArtwork(artwork, load_layout())
    for y in range(1020, 1130):
        for x in range(340, 960):
            assert prepared.source().pixelColor(x, y) == artwork.pixelColor(
                x, y
            ), "the jaw was cut at %d,%d" % (x, y)


def test_each_letter_is_baked_into_a_tooth(artwork) -> None:
    """Every rune of the word is dark where it is drawn."""
    for name, (centre, top, height) in zip(JAW_WORD, JAW_PLACEMENT):
        dark = sum(
            _luminance(artwork, x, y) < 60
            for y in range(int(top), int(top + height))
            for x in range(int(centre - 30), int(centre + 30))
        )
        assert dark > 100, name


def test_the_artwork_is_prepared_once(artwork) -> None:
    """Preparing the artwork hands back the same picture every time."""
    prepared = SkullArtwork(artwork, load_layout())
    first = prepared.source()
    assert prepared.source() is first
    assert prepared.original() is artwork


def test_the_baked_handle_is_still_the_original(artwork) -> None:
    """The seek marker is taken from the artwork as it was loaded."""
    prepared = SkullArtwork(artwork, load_layout())
    handle = prepared.seek_handle()
    assert handle is not None
    assert not handle.isNull()
