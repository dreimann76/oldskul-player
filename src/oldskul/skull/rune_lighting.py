"""The light the runes give off.

The relic's artwork never changes: it is the picture that ships, and
the runes are already engraved into it.  So the light is **painted over
the picture** rather than cut into it - a soft glow over the rune that
is lit, a faint glimmer where the pointer is, and the band that runs
along the jaw when a ritual begins.

Nothing here draws a button, and nothing here changes the artwork.  A
rune is lit by light falling on the engraving that is already there.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Sequence

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QRadialGradient, QRegion

from .rune_regions import BRIGHT, DARK, Rune, by_id

#: The warm white of the pointer's glimmer.  It is the colour of the
#: relic's own light, so a rune under the pointer looks like it is
#: catching the relic rather than like it has been marked.
HOVER_COLOUR = (0.95, 0.88, 0.72)

#: How dark a pixel has to be before it counts as a cut into the
#: bronze.  The bronze is bright and the cut is nearly black; between
#: the two there is the texture of the metal, and it is not engraving.
#: The value is measured from the picture that ships: the cut runs
#: from black up to about thirty, and the bronze starts again around
#: fifty.
INK_THRESHOLD = 42.0

#: How bright a pixel has to be before it counts as a rune drawn in
#: light - the donor's Dagaz on the crown, which is the one rune the
#: artwork draws bright rather than cutting.
GLOW_THRESHOLD = 130.0


def _luma(colour: QColor) -> float:
    """How bright a pixel is."""
    return (
        0.299 * colour.red() + 0.587 * colour.green() + 0.114 * colour.blue()
    )


def _ink_alpha(colour: QColor, polarity: str) -> float:
    """How much of a pixel is the rune.

    A rune cut into the bronze is dark, and a rune drawn in light on
    the crown is bright; the artwork is the only thing that says which
    is which, so the polarity is asked of the data rather than guessed.
    """
    luma = _luma(colour)
    if polarity == BRIGHT:
        if luma <= GLOW_THRESHOLD:
            return 0.0
        return min(1.0, (luma - GLOW_THRESHOLD) / (255.0 - GLOW_THRESHOLD))
    if luma >= INK_THRESHOLD:
        return 0.0
    return min(1.0, (INK_THRESHOLD - luma) / INK_THRESHOLD)


def build_ink_mask(image: QImage, box, polarity: str = DARK) -> QImage:
    """The rune inside its box, as a mask.

    The runes are cut into the picture that ships, so the picture
    already knows what they look like: the cut is dark and the bronze
    around it is bright.  The light is therefore shaped from the
    artwork's own ink, and it falls on the engraving exactly - rather
    than on a box drawn around it.

    Only the glyph itself is taken.  The box around a rune is generous
    - it has to be, for the pointer - and a generous box reaches past
    the tooth into the dark behind it.  So the ink is broken into the
    separate shapes it makes, and the shapes that run off the edge of
    the box are thrown away: those are the background, and a glyph is
    never cut off at the edge of its own box.  A rune drawn in light
    needs no such rule, because the dark around it is not ink at all.

    The mask is white where there is engraving and clear where there
    is not, so that it can be given any colour.
    """
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    width = max(1, x1 - x0)
    height = max(1, y1 - y0)
    region = image.copy(x0, y0, width, height)
    if region.isNull():
        return QImage()
    ink = [[0.0] * width for _ in range(height)]
    for y in range(height):
        for x in range(width):
            pixel = region.pixelColor(x, y)
            if pixel.alpha() < 40:
                continue
            ink[y][x] = _ink_alpha(pixel, polarity)
    glyph = _glyph_shapes(ink, width, height, polarity)
    if glyph is None:
        return QImage()
    mask = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    mask.fill(Qt.transparent)
    for y in range(height):
        for x in range(width):
            if not glyph[y][x]:
                continue
            alpha = ink[y][x]
            if alpha <= 0.0:
                continue
            mask.setPixelColor(x, y, QColor(255, 255, 255, int(alpha * 255)))
    return mask


def _glyph_shapes(
    ink: list[list[float]], width: int, height: int, polarity: str
) -> Optional[list[list[bool]]]:
    """The ink that makes up the glyph, and not the background.

    The ink is broken into the separate shapes it makes.  A shape that
    reaches the edge of the box has run out of the glyph and into the
    dark behind it, and is dropped; the rest is the rune itself.  A
    rune drawn in light keeps every shape, because the dark around it
    is not ink and there is nothing to confuse it with.
    """
    seen = [[False] * width for _ in range(height)]
    kept = [[False] * width for _ in range(height)]
    found = False
    for start_y in range(height):
        for start_x in range(width):
            if seen[start_y][start_x] or ink[start_y][start_x] <= 0.0:
                continue
            shape = _grow(ink, width, height, (start_x, start_y), seen)
            if _touches_edge(shape, width, height):
                continue
            found = True
            for y in range(height):
                for x in range(width):
                    if shape[y][x]:
                        kept[y][x] = True
    if not found:
        return None
    return kept


def _touches_edge(
    shape: list[list[bool]], width: int, height: int
) -> bool:
    """Whether a shape runs off the edge of the box."""
    for x in range(width):
        if shape[0][x] or shape[height - 1][x]:
            return True
    for y in range(height):
        if shape[y][0] or shape[y][width - 1]:
            return True
    return False


def _grow(
    ink: list[list[float]],
    width: int,
    height: int,
    seed: tuple[int, int],
    seen: list[list[bool]],
) -> list[list[bool]]:
    """The shape the ink grows into, from a starting pixel.

    The cut is joined to the shadow beside it and to the dark behind
    the tooth, but a bright rim of bronze separates the glyph from
    both, so the shape stops at the rim.
    """
    grown = [[False] * width for _ in range(height)]
    stack = [seed]
    grown[seed[1]][seed[0]] = True
    seen[seed[1]][seed[0]] = True
    while stack:
        x, y = stack.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if grown[ny][nx] or ink[ny][nx] <= 0.0:
                continue
            grown[ny][nx] = True
            seen[ny][nx] = True
            stack.append((nx, ny))
    return grown


def tint(mask: QImage, colour: tuple[float, float, float]) -> QImage:
    """A mask in a given colour."""
    if mask.isNull():
        return mask
    tinted = QImage(mask.size(), QImage.Format_ARGB32_Premultiplied)
    tinted.fill(
        QColor.fromRgbF(
            max(0.0, min(1.0, colour[0])),
            max(0.0, min(1.0, colour[1])),
            max(0.0, min(1.0, colour[2])),
        )
    )
    tinted.setAlphaChannel(mask)
    return tinted


@dataclass(frozen=True)
class Sweep:
    """The band of light that runs along the jaw when a ritual starts.

    ``position`` is how far along the jaw the band is, from 0 to 1.

    ``span`` is the stretch of the jaw the band runs across, in
    source-image pixels: ``None`` means the whole jaw, and a pair of
    numbers means only that part of it, which is what the band that
    runs backwards across a stage's own runes uses.
    """

    colour: tuple[float, float, float]
    position: float
    strength: float = 1.0
    span: Optional[tuple[float, float]] = None


def _colour(colour: tuple[float, float, float], alpha: float) -> QColor:
    """A colour with an alpha, as Qt wants it."""
    result = QColor.fromRgbF(
        max(0.0, min(1.0, colour[0])),
        max(0.0, min(1.0, colour[1])),
        max(0.0, min(1.0, colour[2])),
    )
    result.setAlphaF(max(0.0, min(1.0, alpha)))
    return result


def _glow(
    painter: QPainter,
    centre: QPointF,
    radius_x: float,
    radius_y: float,
    colour: tuple[float, float, float],
    alpha: float,
) -> None:
    """A soft patch of light.

    The light is added to what is already there rather than laid over
    it, so that it brightens the bronze instead of covering it.
    """
    if alpha <= 0.002 or radius_x <= 0.0 or radius_y <= 0.0:
        return
    painter.save()
    painter.setPen(Qt.NoPen)
    painter.setCompositionMode(QPainter.CompositionMode_Screen)
    if radius_y > 0.0:
        painter.translate(centre)
        painter.scale(radius_x / radius_y, 1.0)
        centre = QPointF(0.0, 0.0)
    gradient = QRadialGradient(centre, radius_y)
    gradient.setColorAt(0.0, _colour(colour, alpha))
    gradient.setColorAt(0.35, _colour(colour, alpha * 0.55))
    gradient.setColorAt(0.70, _colour(colour, alpha * 0.18))
    gradient.setColorAt(1.0, _colour(colour, 0.0))
    painter.setBrush(gradient)
    painter.drawEllipse(centre, radius_y, radius_y)
    painter.restore()


def rune_light_box(rune: Rune, scale: float) -> tuple[QPointF, float, float]:
    """Where a rune's light goes, in window pixels.

    The centre is the middle of the rune and the radii are how far the
    light reaches: a little past the ink in each direction.
    """
    x0, y0, x1, y1 = rune.box
    centre = QPointF((x0 + x1) / 2.0 * scale, (y0 + y1) / 2.0 * scale)
    width = (x1 - x0) * scale
    height = (y1 - y0) * scale
    return centre, width * 0.85, height * 0.85


class RuneLighting:
    """The runes' light, and where the pointer is.

    The pointer's glimmer is held here rather than being worked out
    from the pointer's position at paint time, because the relic is
    painted into a picture that is then warped, and the warp means the
    pointer is not where the picture is.

    The light itself is shaped from the artwork's own ink, so that it
    falls on the engraving rather than on a box drawn around it.
    """

    def __init__(self, artwork: Optional[QImage] = None) -> None:
        self._artwork = artwork
        self._masks: dict[str, QImage] = {}
        self._tinted: dict[tuple, QImage] = {}
        self._hover: Optional[str] = None
        self._hover_amount = 0.0
        # The light is kept inside the skull: a halo that fell off
        # the edge of the picture would be light in the air, and there
        # is no air here.
        self._clip: Optional[QRegion] = None

    # ---- The artwork ------------------------------------------------------

    def set_artwork(self, image: Optional[QImage]) -> None:
        """Give the lighting the picture the runes are cut into."""
        self._artwork = image
        self._masks.clear()
        self._tinted.clear()

    def set_clip(self, region: Optional[QRegion]) -> None:
        """Keep the light inside the skull's silhouette."""
        self._clip = region

    def _mask(self, rune_id: str) -> QImage:
        """The engraving of a rune, as a mask."""
        cached = self._masks.get(rune_id)
        if cached is not None:
            return cached
        rune = by_id(rune_id)
        if rune is None or self._artwork is None:
            return QImage()
        mask = build_ink_mask(self._artwork, rune.box, rune.polarity)
        self._masks[rune_id] = mask
        return mask

    def _tinted_mask(
        self, rune_id: str, colour: tuple[float, float, float]
    ) -> QImage:
        """The engraving of a rune, in a given colour."""
        key = (rune_id, colour)
        cached = self._tinted.get(key)
        if cached is not None:
            return cached
        tinted = tint(self._mask(rune_id), colour)
        self._tinted[key] = tinted
        return tinted

    # ---- The pointer ------------------------------------------------------

    def set_hover(self, rune_id: Optional[str]) -> bool:
        """Say which rune the pointer is over.

        Returns whether the glimmer has to be redrawn.
        """
        if rune_id == self._hover:
            return False
        self._hover = rune_id
        return True

    def hover(self) -> Optional[str]:
        """The rune the pointer is over."""
        return self._hover

    # ---- Painting ---------------------------------------------------------

    def paint(
        self,
        painter: QPainter,
        scale: float,
        flashes: Sequence = (),
        sweep: Optional[Sweep] = None,
        elapsed: float = 0.0,
    ) -> None:
        """Draw the runes' light.

        ``flashes`` are the lit runes, as the controller describes them;
        ``sweep`` is the band running along the jaw, if there is one;
        ``elapsed`` is the time in seconds, which is what makes the
        light breathe rather than sit still.
        """
        painter.save()
        if self._clip is not None and not self._clip.isEmpty():
            painter.setClipRegion(self._clip)
        if sweep is not None:
            # The sweep is inside the clip like everything else.  It is
            # a band of light along the jaw, and the jaw tapers, so a
            # band that is not clipped reaches out past the teeth and
            # hangs in the air beside them.
            self._paint_sweep(painter, scale, sweep)
        self._paint_hover(painter, scale, elapsed)
        for flash in flashes:
            self._paint_flash(painter, scale, flash, elapsed)
        painter.restore()

    # ---- The parts ---------------------------------------------------------

    def _paint_sweep(
        self, painter: QPainter, scale: float, sweep: Sweep
    ) -> None:
        """The band that runs along the jaw when a ritual begins."""
        from .rune_regions import JAW_RUNES

        if not JAW_RUNES:
            return
        if sweep.span is None:
            left = JAW_RUNES[0].box[0]
            right = JAW_RUNES[-1].box[2]
            margin = 90.0
        else:
            left, right = sweep.span
            margin = 40.0
        top = min(rune.box[1] for rune in JAW_RUNES)
        bottom = max(rune.box[3] for rune in JAW_RUNES)
        # The band runs a little past the ends of the word, so that it
        # comes in from off the jaw and leaves by the other end.
        start = left - margin
        end = right + margin
        position = max(0.0, min(1.0, sweep.position))
        x = start + (end - start) * position
        centre = QPointF(x * scale, ((top + bottom) / 2.0) * scale)
        # The band is brightest in the middle of its run and fades at
        # either end, so that it does not pop into being.
        fade = math.sin(math.pi * position) ** 0.5
        alpha = 0.42 * max(0.0, sweep.strength) * fade
        _glow(
            painter,
            centre,
            190.0 * scale,
            78.0 * scale,
            sweep.colour,
            alpha,
        )

    def _paint_hover(
        self, painter: QPainter, scale: float, elapsed: float
    ) -> None:
        """The faint glimmer under the pointer."""
        rune_id = self._hover
        if rune_id is None:
            self._hover_amount = 0.0
            return
        rune = by_id(rune_id)
        if rune is None:
            return
        # The glimmer comes up and goes down slowly, so that it reads
        # as light rather than as a highlight.
        shimmer = 0.5 + 0.5 * math.sin(elapsed * 2.2)
        centre, radius_x, radius_y = rune_light_box(rune, scale)
        _glow(
            painter,
            centre,
            radius_x * 1.05,
            radius_y * 1.05,
            HOVER_COLOUR,
            0.10 + 0.05 * shimmer,
        )
        self._paint_engraving(
            painter, scale, rune, HOVER_COLOUR, 0.22 + 0.10 * shimmer
        )

    def _paint_engraving(
        self,
        painter: QPainter,
        scale: float,
        rune: Rune,
        colour: tuple[float, float, float],
        strength: float,
    ) -> None:
        """The light in a rune.

        The shape of the light is the shape of the rune, taken from the
        artwork itself, so the rune lights up rather than the box
        around it.

        A rune cut into the bronze is dark, and light is *added* to it.
        A rune drawn in light on the crown is already bright, and
        there is nothing to add: it is *tinted* instead, so that it
        takes the colour of the ritual that is showing it.
        """
        mask = self._tinted_mask(rune.id, colour)
        if mask.isNull() or strength <= 0.0:
            return
        x0, y0, x1, y1 = rune.box
        target = QRectF(
            x0 * scale, y0 * scale, (x1 - x0) * scale, (y1 - y0) * scale
        )
        painter.save()
        if rune.polarity == BRIGHT:
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        else:
            painter.setCompositionMode(QPainter.CompositionMode_Plus)
        painter.setOpacity(max(0.0, min(1.0, strength)))
        painter.drawImage(target, mask)
        painter.restore()

    def _paint_flash(
        self, painter: QPainter, scale: float, flash, elapsed: float
    ) -> None:
        """One rune, lit."""
        rune = by_id(getattr(flash, "rune_id", ""))
        if rune is None:
            return
        remaining = float(getattr(flash, "remaining", 0.0))
        if remaining <= 0.0:
            return
        strength = float(getattr(flash, "strength", 1.0))
        colour = tuple(getattr(flash, "colour", (1.0, 1.0, 1.0)))
        bloom = float(getattr(flash, "bloom", 1.0))
        centre, radius_x, radius_y = rune_light_box(rune, scale)
        # The light fades as its time runs out, so that a rune does not
        # go out abruptly.
        total = float(getattr(flash, "total", 0.0) or 0.0)
        if total > 0.0:
            fade = max(0.0, min(1.0, remaining / total))
        else:
            fade = 1.0
        pulse = 0.92 + 0.08 * math.sin(elapsed * 6.0)
        alpha = strength * fade * pulse
        # A little light spills onto the tooth around the cut.
        _glow(
            painter,
            centre,
            radius_x * 1.5 * bloom,
            radius_y * 1.5 * bloom,
            colour,
            0.16 * alpha,
        )
        # And the cut itself takes the colour.
        self._paint_engraving(painter, scale, rune, colour, 0.85 * alpha)
