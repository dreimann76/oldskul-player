"""The relic's runes, and where they sit in the artwork.

Both sets of runes are baked into the artwork that ships:

- the lower jaw carries the seven letters of the donor's own engraving,
  because the jaw was replaced with the donor's;
- the crown's Dagaz is the donor's too, taken from the donor's
  forehead and laid into the master's plate.

Nothing is cut at run time any more, so the artwork is drawn as it is
loaded.  What is left here is the *record* of what the artwork carries:
the word the jaw spells, and where each of its letters sits.

The carving itself - the code that cuts a rune into a picture - is
development tooling now, and lives beside the transplant scripts in
``scripts/rune_engraving.py``.
"""

from __future__ import annotations

#: The word the jaw spells, in Elder Futhark transliteration:
#: Othala, Laguz, Dagaz, Sowilo, Kaunan, Uruz, Laguz - O L D S K U L.
#: This is a transliteration of the modern name, not a claim that the
#: word is historic Old Norse.
JAW_WORD = ("othala", "laguz", "dagaz", "sowilo", "kaunan", "uruz", "laguz")

#: Where each rune of the word is cut: x centre, top edge, height.
#: The teeth the jaw is built from are unevenly spaced, so each rune
#: sits on its own tooth and follows the jaw's curve.
JAW_PLACEMENT = (
    (390.0, 1032.0, 62.0),
    (481.0, 1048.0, 62.0),
    (552.0, 1052.0, 66.0),
    (657.0, 1054.0, 60.0),
    (750.0, 1054.0, 68.0),
    (830.0, 1050.0, 62.0),
    (915.0, 1034.0, 62.0),
)

#: The box the crown's Dagaz occupies in the artwork: x0, y0, x1, y1.
#: It is the donor's own Dagaz, taken from the donor's forehead and
#: laid into the master's plate, and it is the same letter the master
#: carried - drawn heavier, so that it reads at the size the player
#: draws the relic.
CROWN_DAGAZ_BOX = (890, 192, 943, 274)

#: The patch of the forehead the donor's Dagaz was laid into: x0, y0,
#: x1, y1.  It is the only part of the artwork above the jaw that the
#: transplant touched.
CROWN_PATCH_BOX = (875, 186, 958, 289)

#: How far the seam's feather reaches past the patch.  The pixels in
#: that band are blended, so they change a little; nothing beyond it
#: does.
CROWN_FEATHER = 8
