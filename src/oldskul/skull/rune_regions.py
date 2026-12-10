"""Where the relic's runes are, and which one is which.

The artwork carries nine runes: seven along the jaw and two on the
forehead.  They are the donor's own engraving, baked into the picture
that ships, and this module says where they are so that a pointer can
be turned into "the player touched *that* rune".

**The positions were measured from the production artwork**, not
assumed from the order the runes are named in.  The seven jaw runes
happen to run left to right in the same order as the word they spell -
Othala, Laguz, Dagaz, Sowilo, Kaunan, Uruz, Laguz - and the two
Laguz runes are told apart by their position, the left one being the
second rune of the word and the right one the last.

The boxes are in **source-image pixels**, like everything else in the
skull's geometry, so that they scale with the artwork and go through
the same transforms as the rest of the hit testing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

#: The kind of rune: one of the seven on the jaw, or one of the two
#: on the forehead.
KIND_JAW = "jaw"
KIND_FOREHEAD = "forehead"

#: How a rune is cut into the artwork: dark into bright bronze, or
#: bright into the dark of the crown.
DARK = "dark"
BRIGHT = "bright"


@dataclass(frozen=True)
class Rune:
    """One rune of the relic, where it is and what it is called."""

    #: A short identifier: "jaw1" .. "jaw7", "raidho", "dagaz".
    id: str

    #: The rune's name, in Elder Futhark transliteration.
    name: str

    #: Which group it belongs to.
    kind: str

    #: Its place in the word, counting from one.  The forehead runes
    #: have none.
    logical: int = 0

    #: The box it occupies: x0, y0, x1, y1, in source-image pixels.
    box: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)

    #: Whether the rune is cut dark into bright bronze, or drawn
    #: bright into the dark of the crown.  The seven jaw runes and the
    #: master's own forehead rune are cut; the donor's Dagaz, which was
    #: laid into the crown, is drawn in light.
    polarity: str = DARK

    @property
    def centre(self) -> tuple[float, float]:
        """The middle of the rune's box."""
        x0, y0, x1, y1 = self.box
        return (x0 + x1) / 2.0, (y0 + y1) / 2.0

    def contains(self, x: float, y: float) -> bool:
        """Whether a source-space point is on this rune."""
        x0, y0, x1, y1 = self.box
        return x0 <= x <= x1 and y0 <= y <= y1


#: The seven jaw runes, in the order of the word they spell.
#:
#: The boxes were measured from the artwork's own ink, and then given
#: a little room around it: a rune that is hard to hit is not a rune
#: that can be played with.
JAW_RUNES: tuple[Rune, ...] = (
    Rune("jaw1", "othala", KIND_JAW, 1, (356.0, 1022.0, 424.0, 1108.0)),
    Rune("jaw2", "laguz", KIND_JAW, 2, (447.0, 1038.0, 515.0, 1124.0)),
    Rune("jaw3", "dagaz", KIND_JAW, 3, (518.0, 1042.0, 586.0, 1132.0)),
    Rune("jaw4", "sowilo", KIND_JAW, 4, (623.0, 1044.0, 691.0, 1128.0)),
    Rune("jaw5", "kaunan", KIND_JAW, 5, (716.0, 1044.0, 784.0, 1136.0)),
    Rune("jaw6", "uruz", KIND_JAW, 6, (796.0, 1040.0, 864.0, 1126.0)),
    Rune("jaw7", "laguz", KIND_JAW, 7, (881.0, 1024.0, 949.0, 1110.0)),
)

#: The two runes on the forehead: Raidho on the upper **left** and
#: Dagaz on the upper **right** - the reverse initials, RD, either side
#: of the musical note between them.
#:
#: The crown is symmetric about that note: the note, then a pair of
#: strokes, then the rune.  The strokes are ornament and not a rune,
#: and they are where the Raidho was first looked for - which lit up
#: the ornament instead of the letter.
FOREHEAD_RUNES: tuple[Rune, ...] = (
    Rune("raidho", "raidho", KIND_FOREHEAD, 0, (368.0, 190.0, 428.0, 288.0)),
    Rune(
        "dagaz", "dagaz", KIND_FOREHEAD, 0, (889.0, 208.0, 944.0, 276.0),
        polarity=BRIGHT,
    ),
)

#: Every rune, jaw first.
ALL_RUNES: tuple[Rune, ...] = JAW_RUNES + FOREHEAD_RUNES


def by_id(rune_id: str) -> Optional[Rune]:
    """The rune with an id, if there is one."""
    for rune in ALL_RUNES:
        if rune.id == rune_id:
            return rune
    return None


def jaw_by_logical(position: int) -> Optional[Rune]:
    """The jaw rune at a place in the word, counting from one."""
    for rune in JAW_RUNES:
        if rune.logical == position:
            return rune
    return None


def rune_at(x: float, y: float) -> Optional[Rune]:
    """The rune at a source-space point, if there is one.

    The runes do not overlap, so the first one that contains the point
    is the one that was touched.
    """
    for rune in ALL_RUNES:
        if rune.contains(x, y):
            return rune
    return None
