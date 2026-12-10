"""The relic's colours: the bronze it is made of, and the light in it.

The skull has worn one look so far - warm bronze, with a light in it
that follows the music.  Two more are wanted: a **Blizzard** look for
ColdSkul and an **Inferno** look for BurnSkul, each of them a
permanent mode once its ritual has been found.

A palette is a set of colours and nothing else.  The renderer asks the
palette for the colour it wants at each point rather than deciding for
itself, so a mode is a different palette and not a different renderer.
That is what keeps one renderer serving all three looks.

**The light still follows the music.**  In every mode the eyes and the
runes take their colour from the spectrum, as they always have; the
palette pulls that colour towards its own key colour, so the music is
still there but the relic is unmistakably the mode it is in.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor

#: The three modes the relic can be in.
STANDARD = "standard"
BLIZZARD = "coldskul"
INFERNO = "burnskul"

#: **AlienSkul** - the Third Encounter's look.
#:
#: It is not offered in the ordinary options: the encounter is a
#: secret, and so is the look it gives, and the selector that offers
#: it is a later increment.  It is a **mode** all the same - the
#: relic wears it once the conversation has been won, and it wears it
#: for good.
ALIEN = "thirdencounter"

#: The mode keys, in the order the options offer them.
#:
#: AlienSkul is deliberately not among them.  The encounter's look is
#: earned by playing the game - not by finding a menu - and the menu
#: that offers it is a later increment.
MODES = (STANDARD, BLIZZARD, INFERNO)

#: The name of each mode, as the options show it.
MODE_LABELS = {
    STANDARD: "Standard Awakened Relic",
    BLIZZARD: "ColdSkul - Blizzard",
    INFERNO: "BurnSkul - Inferno",
    ALIEN: "AlienSkul",
}


@dataclass(frozen=True)
class RelicPalette:
    """One look of the relic."""

    #: The mode's key, as the options know it.
    name: str = STANDARD

    #: The colour the light is pulled towards, as red, green and blue
    #: from 0 to 1.
    key: tuple[float, float, float] = (1.0, 1.0, 1.0)

    #: How far the music's own colour is pulled towards the key.  Zero
    #: leaves the music's colour alone.
    key_amount: float = 0.0

    #: The shadow in the eye sockets and under the brow.
    shadow: tuple[int, int, int] = (20, 11, 5)

    #: The heart in the nasal cavity.
    heart_core: tuple[int, int, int] = (198, 20, 40)
    heart_glow: tuple[int, int, int] = (255, 186, 74)
    heart_reflection: tuple[int, int, int] = (236, 138, 84)
    heart_bevel: tuple[int, int, int] = (240, 182, 104)
    heart_darken: tuple[int, int, int] = (6, 4, 2)
    heart_shadow: tuple[int, int, int] = (8, 5, 4)

    #: The unlit engraving of a rune.
    glyph_off: tuple[int, int, int] = (104, 108, 118)
    glyph_slash: tuple[int, int, int] = (28, 22, 18)

    #: The bronze's own grade: a multiplier on each channel, so that
    #: the artwork's texture and shading are kept and only its colour
    #: is changed.  One on each channel leaves it exactly as it is.
    bronze_grade: tuple[float, float, float] = (1.0, 1.0, 1.0)

    # ---- Use --------------------------------------------------------------

    def tint(self, colour: QColor, amount: float | None = None) -> QColor:
        """A colour pulled towards this palette's key.

        The music's own colour is what the light has always been, and
        it stays what it is: the key only pulls it, and only as far as
        ``key_amount`` says.
        """
        if self.key_amount <= 0.0:
            return QColor(colour)
        share = self.key_amount if amount is None else amount
        out = QColor(colour)
        out.setRedF(
            out.redF() + (self.key[0] - out.redF()) * share
        )
        out.setGreenF(
            out.greenF() + (self.key[1] - out.greenF()) * share
        )
        out.setBlueF(
            out.blueF() + (self.key[2] - out.blueF()) * share
        )
        return out

    @classmethod
    def blend(cls, first: "RelicPalette", second: "RelicPalette",
              amount: float) -> "RelicPalette":
        """A palette part way between two others.

        This is what an awakening is: the relic is somewhere between
        the look it had and the look it is becoming, and every colour
        moves at its own rate across that distance.
        """
        amount = max(0.0, min(1.0, float(amount)))

        def mix(left, right):
            return tuple(
                left[i] + (right[i] - left[i]) * amount for i in range(len(left))
            )

        return cls(
            name=second.name if amount >= 0.5 else first.name,
            key=mix(first.key, second.key),
            key_amount=first.key_amount + (
                second.key_amount - first.key_amount
            ) * amount,
            shadow=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.shadow, second.shadow)
            ),
            heart_core=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.heart_core, second.heart_core)
            ),
            heart_glow=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.heart_glow, second.heart_glow)
            ),
            heart_reflection=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.heart_reflection, second.heart_reflection)
            ),
            heart_bevel=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.heart_bevel, second.heart_bevel)
            ),
            heart_darken=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.heart_darken, second.heart_darken)
            ),
            heart_shadow=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.heart_shadow, second.heart_shadow)
            ),
            glyph_off=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.glyph_off, second.glyph_off)
            ),
            glyph_slash=tuple(
                int(round(a + (b - a) * amount))
                for a, b in zip(first.glyph_slash, second.glyph_slash)
            ),
            bronze_grade=mix(first.bronze_grade, second.bronze_grade),
        )

    def rgb(self, colour: tuple[int, int, int]) -> QColor:
        """One of the palette's own colours."""
        return QColor(*colour)

    def key_colour(self) -> QColor:
        """The key, as a colour.

        The key is held as floats from 0 to 1, which is how a colour
        is mixed towards another, so it has to be turned into a colour
        rather than being handed over as three numbers.
        """
        return QColor.fromRgbF(*self.key)

    def rgb_f(self, colour: tuple[int, int, int]) -> tuple[float, float, float]:
        """One of the palette's own colours, as floats from 0 to 1."""
        return (
            colour[0] / 255.0,
            colour[1] / 255.0,
            colour[2] / 255.0,
        )

    def grade(self, red: int, green: int, blue: int) -> tuple[int, int, int]:
        """A colour put through the bronze's grade."""
        return (
            max(0, min(255, int(red * self.bronze_grade[0]))),
            max(0, min(255, int(green * self.bronze_grade[1]))),
            max(0, min(255, int(blue * self.bronze_grade[2]))),
        )


#: The look the relic has always had.
STANDARD_PALETTE = RelicPalette()

#: **Blizzard** - the Frost Ritual's look.
#:
#: Midnight blue, desaturated gunmetal and cold metallic highlights,
#: icy cyan and pale blue-white, with violet kept in reserve.  The
#: bronze is graded towards cold gunmetal rather than blue paint: the
#: metal is still metal, and it is still the same bronze.
BLIZZARD_PALETTE = RelicPalette(
    name=BLIZZARD,
    key=(0.55, 0.90, 1.0),
    key_amount=0.80,
    shadow=(9, 13, 26),
    heart_core=(206, 232, 248),
    heart_glow=(188, 226, 246),
    heart_reflection=(232, 246, 255),
    heart_bevel=(214, 238, 252),
    heart_darken=(5, 8, 18),
    heart_shadow=(6, 9, 20),
    glyph_off=(96, 116, 142),
    glyph_slash=(16, 22, 38),
    bronze_grade=(0.38, 0.66, 1.32),
)

#: **Inferno** - the Ember Ritual's look.
#:
#: Blackened bronze and charcoal, deep crimson and dark ember red,
#: with molten orange kept to the light and the flame.  The bronze is
#: graded down and towards charcoal: it is the same bronze, burnt.
#:
#: The grade is cut hard so that the metal is nearly black, and the
#: light is a deep blood-ember rather than an orange, so that the two
#: are far apart: a skull that is *all* red is a red wash, and what
#: reads as infernal is the light coming out of something that is
#: otherwise dark.
INFERNO_PALETTE = RelicPalette(
    name=INFERNO,
    key=(1.0, 0.26, 0.06),
    key_amount=0.80,
    shadow=(2, 1, 1),
    heart_core=(255, 58, 20),
    heart_glow=(255, 150, 46),
    heart_reflection=(255, 176, 74),
    heart_bevel=(255, 190, 96),
    heart_darken=(4, 2, 1),
    heart_shadow=(3, 1, 1),
    glyph_off=(92, 70, 62),
    glyph_slash=(18, 12, 10),
    bronze_grade=(0.44, 0.31, 0.25),
)

#: **AlienSkul** - the Third Encounter's look.
#:
#: Nearly black charcoal, deep emerald and rich phosphor green, with
#: the pale green kept for the highlights and the forest green for
#: the shadows.  The bronze is graded almost to nothing, so that the
#: light is coming out of something that is otherwise dark: a skull
#: that is *all* green is a green wash, and what reads as alien is the
#: colour of a thing that does not belong.
ALIEN_PALETTE = RelicPalette(
    name=ALIEN,
    key=(0.20, 0.95, 0.55),
    key_amount=0.85,
    shadow=(1, 3, 2),
    heart_core=(46, 196, 116),
    heart_glow=(120, 246, 168),
    heart_reflection=(168, 255, 198),
    heart_bevel=(140, 248, 182),
    heart_darken=(1, 4, 3),
    heart_shadow=(1, 5, 3),
    glyph_off=(52, 104, 76),
    glyph_slash=(6, 20, 14),
    bronze_grade=(0.26, 0.40, 0.34),
)


#: Every palette, by the mode it belongs to.
#:
#: The encounter's look **is** among them, because it is a mode the
#: relic wears for good once the conversation has been won.  It is
#: not in :data:`MODES`, so the ordinary options do not offer it: it
#: is found, not chosen.
PALETTES = {
    STANDARD: STANDARD_PALETTE,
    BLIZZARD: BLIZZARD_PALETTE,
    INFERNO: INFERNO_PALETTE,
    ALIEN: ALIEN_PALETTE,
}


def palette_for(mode: str) -> RelicPalette:
    """The palette for a mode.

    An unknown mode is the standard look, so that a settings file
    edited by hand cannot leave the relic in a look of its own.
    """
    return PALETTES.get(str(mode or ""), STANDARD_PALETTE)
