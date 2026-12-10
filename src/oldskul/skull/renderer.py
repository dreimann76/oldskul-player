"""Layered rendering for the Skull Relic interface.

The skull is drawn in layers, back to front:

1. the artwork, with its baked dynamic elements replaced
2. the live elements - the seek bar, the volume gauge
3. region feedback (hover / press / active glow)
4. the debug overlay, when enabled

The artwork is cached as a pixmap at the window's current size, so
repainting the interface does not resample a 1.6 megapixel image on
every frame.
"""

from __future__ import annotations

import logging
import math
from typing import Optional, Sequence

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygon,
    QRadialGradient,
    QRegion,
    QTransform,
)

from . import assets, gemstone, heart, receiving, spectrum
from .artwork import SkullArtwork
from .awakened import EyeLight
from .palette import STANDARD_PALETTE, RelicPalette
from .geometry import (
    KIND_ARC,
    KIND_ELLIPSE,
    KIND_POLYGON,
    KIND_POLYLINE,
    KIND_RECT,
    Region,
)

logger = logging.getLogger(__name__)

#: The amber the artwork's own lit elements use.
AMBER_CORE = QColor(255, 252, 205)
AMBER_BODY = QColor(255, 190, 40)
AMBER_EDGE = QColor(235, 105, 0)

#: How thick the played part of the seek bar is, in source-image
#: pixels. The groove in the artwork is much taller than the line that
#: runs along it, and the bar is drawn on that line.
SEEK_FILL_HEIGHT = 10.0

#: How a glyph that is switched off is drawn: a cold grey wash over
#: it, and a dark slash through it.
GLYPH_OFF_COLOUR = QColor(104, 108, 118, 225)
GLYPH_SLASH_COLOUR = QColor(28, 22, 18, 235)
GLYPH_SLASH_WIDTH = 5.0

#: How bright a pixel has to be to count as part of a baked glyph. The
#: halo around a glyph counts as part of it, so a greyed glyph does
#: not keep a ring of amber around it.
GLYPH_BRIGHTNESS = 100.0

#: How bright a pixel has to be to count as lit bronze - the bronze
#: that catches the light from within.
BRONZE_BRIGHTNESS = 120.0

#: The nasal cavity is lit less strongly than the eyes: it is a hole
#: in the middle of the face, filled by light that has come down the
#: sinuses, not a source in its own right.
NOSE_STRENGTH = 0.8

#: The colour of the light that comes out of the heart's recess. It is
#: a deep ruby, not a pink: the light is the colour of the metal
#: glowing, and it has to stay clear of the bronze it is coming out of.
HEART_CROMSON = QColor(198, 20, 40)

#: The colour the metal of the heart throws back.
HEART_REFLECTION = QColor(236, 138, 84)

#: The colour of the highlight along the heart's upper bevels.
HEART_BEVEL = QColor(240, 182, 104)

#: How much of the recess's light shows while the heart is not marked
#: as a favourite: enough to say that it is warm down there, and no
#: more.
HEART_EMISSION_DARK = 0.05

#: How much of it shows when it is marked.
HEART_EMISSION_LIT = 0.60

#: How much the confirmation pulse adds to the light.
HEART_PULSE_SHARE = 0.45

#: How much light the metal throws back, lit or not.
HEART_REFLECTION_SHARE = 0.30

#: How much of the upper bevel's highlight shows.
HEART_BEVEL_SHARE = 0.70

#: How dark the shadow the heart casts on the cavity is.
HEART_SHADOW_ALPHA = 0.5

#: How far below the heart its shadow falls, as a fraction of the
#: heart's own size. The relic's light comes from above, so the
#: shadow falls away from it.
HEART_SHADOW_DROP = 0.07

#: How much wider the shadow is than the heart when the heart is
#: fully out, as a fraction. A thing further from the surface throws
#: a wider and less certain shadow.
HEART_SHADOW_SPREAD = 0.16

#: How far the shadow's edge is softened, as a fraction of the
#: heart's size at the size it is drawn. A shadow's edge is never
#: sharp.
HEART_SHADOW_BLUR = 4

#: How far the light spills out of a letterform, in source-image
#: pixels. The socket's recess reaches well beyond the letter, so the
#: spill has to be wide enough to reach most of it.
RELIC_BLUR = 26

#: How far the scattered light spreads, in source-image pixels. It is
#: wider than the spill, because it is light bouncing about rather
#: than light falling on a surface.
RELIC_BLOOM = 54

#: How tall the repeat-one badge is, in the artwork's own pixels. The
#: hollow in the repeat loop is about nineteen pixels tall, so the '1'
#: fills most of it without spilling over the loop's stroke.
REPEAT_BADGE_HEIGHT = 16.0

#: How wide the '1's stem is, in the artwork's own pixels.
REPEAT_BADGE_STEM = 6.0

#: How far the '1's flag reaches out from its stem.
REPEAT_BADGE_FLAG = 7.5

#: How far the flag's outer corner sits below the top of the '1'.
REPEAT_BADGE_DROP = 4.5

#: The colours the eyes mix their spectrum into. The
#: palette itself lives in ``spectrum`` - it is a deliberate ramp from
#: a deep crimson through scarlet and violet and electric blue to
#: cyan, and not a sweep of the colour wheel.
LOW_COLOUR = QColor(255, 60, 140)
MID_COLOUR = QColor(110, 80, 255)
HIGH_COLOUR = QColor(60, 230, 220)

#: How much of the letterform's own colour the spectrum's light
#: replaces. The rest is the bronze, so the letter keeps its texture
#: and its bevel underneath the colour.
#:
#: The light that leaves a letterform is *light*, not a tint: it is
#: not the bronze showing through a coloured film, it is the colour
#: itself coming out of the metal. So the share can be raised, and
#: the bronze that shows through is the bevel and the grain of the
#: letter, which is what keeps it from looking like a sticker.
EMISSION_SHARE = 0.85

#: How far the light arriving in the socket reaches, as a fraction of
#: the socket's own size.
#:
#: It is the one layer that reaches the socket's whole interior, and
#: the bronze around the socket is not flat: the brow's own bevel is
#: a bright highlight in the artwork, and a wash that reaches it
#: turns that highlight into a broad coloured surface. So the light
#: can be kept to a little past the letterform, dying out well
#: before the socket's rim.
#:
#: At one it is what it has always been - the fill reaches the socket's
#: own rim, and the artwork's own shadow does the rest.
SOCKET_FILL_REACH = 1.0

#: How much of the emission a quiet band still puts out.
#:
#: The light in a socket reaches the whole letter, not only the parts
#: of it that happen to be playing, so the quiet bands keep a floor of
#: the light and the letter stays coloured all the way round.
#:
#: It has to be **high enough that the colour reads**. The emission
#: is laid over the letter's own bronze, and bronze is a warm gold:
#: a cool light that is only a tenth of the way up is not a dim cyan
#: over gold, it is a greenish grey. The greens are not in the
#: palette at all - on bronze they read as lime paint - so a floor
#: that lets the cool bands land at that strength puts a colour on
#: the relic that was never meant to be there. At 0.30 the lower-left
#: of the letter came out a pale lime; at 0.45 it comes out teal.
#:
#: It also has to be low enough that the levels still read, and they
#: do. A playing band is still more than twice as bright as a quiet
#: one, and the bright parts of the letter still move with the music:
#: a bass passage lights the crimson end and a treble passage the
#: cyan end. So this is a spectrum and not a permanent rainbow.
EMISSION_FLOOR = 0.30

#: How quickly the eye's colour follows the music, and how slowly it
#: lets go of a colour it has had.
#:
#: The eye glows with the colour of the music as a whole, and the
#: loudest band can change from one analysis to the next. A colour
#: that snapped to it would flicker, so it is followed instead: a
#: change is taken up quickly and a peak is let go of slowly.
EMISSION_ATTACK = 0.35
EMISSION_RELEASE = 0.12

#: How much of the light in a socket is the soft, scattered fill and
#: how much is the letterform itself. The fill is what keeps the
#: socket's hollow from going black, and it has to stay a minority or
#: the hollow fills in and stops reading as a hollow.
SOCKET_FILL_SHARE = 0.34

#: How much of the letterform's light is scattered around it as a soft
#: radiance. It is the emission itself, blurred - not a circle drawn
#: over the socket - and it is clipped so that it cannot cross the
#: brow.
BLOOM_SHARE = 0.45

#: The spectrum used to be pulled towards the colour of the music as a
#: whole before it was painted, so that the eye read as one colour
#: rather than as two arguing. That was right when the letter was
#: painted in a single colour and the spectrum only said how bright
#: each part of it was.
#:
#: The letter is now painted in the spectrum's own colours, and the
#: reflected light takes the same colours as the light that left the
#: letter, so there is nothing to pull towards: the bronze under the
#: bass end of the letter is crimson because the letter's bass end is.

#: How finely the dimming of the artwork is graded. Re-multiplying a
#: megapixel of artwork is not cheap, so the grade moves in steps -
#: a step is far below what the eye can see.
GRADE_STEP = 0.025

#: How strongly the light spills onto the bronze around an eye, and how
#: strongly it falls on the nose. These are the strengths the old
#: per-frame gradient used; the spill is now baked into an image and
#: laid down with an opacity, so the numbers are fractions of full.
SPILL_PEAK = 95.0 / 255.0

#: How far the breath can move the bronze either side of its resting
#: brightness, as a share of the resting grade.
#:
#: The pulse is the relic *breathing*: the music lifts the bronze out
#: of the dark and lets it sink back again. It is a movement around a
#: resting point, not a level - which is why the bronze is drawn
#: between two grades and the music says how far between them it
#: sits, rather than the artwork being brightened by a fixed amount.
#: A brightness control would have been a slider with the same name
#: and a different job: turning this one up makes the movement bigger,
#: and leaves the resting brightness where it was.
#:
#: At the default darkening the bronze rests at 71% of its dormant
#: brightness. A full-strength breath takes it from about 47% to
#: about 96% - most of the bronze's own light, which is plainly there
#: without the skull ever reading as a lit-up shell.
#:
#: The depth is what makes the slider worth moving: the breath has to
#: be big enough to see, and a couple of brightness points out of 255
#: is not a breath at all.
PULSE_DEPTH = 0.85

#: How strongly the light *reflects* off the bronze around an eye.
#:
#: The reflection is the light that bounces off the metal, and it is
#: weak on purpose. The bronze is lit metal, not a coloured panel: the
#: light catches its texture and its shadows and does not paint over
#: them. At the old strength - the same as the spill's - the bronze
#: around the eye was washed with the spectrum's colours and read as a
#: pink patch painted onto it.
REFLECTION_PEAK = 52.0 / 255.0
SPILL_MID = 45.0 / 95.0

#: How much of an eye's light gets down its sinus and into the nasal
#: cavity.
#:
#: The cavity is a long way from the eyes and the passages are narrow,
#: so what arrives is a fraction of what the eyes throw. It also has to
#: stay well behind the eyes themselves: the cavity is a hole in the
#: middle of the face, and the letters are the sources.
SINUS_TRANSMISSION = 0.30

#: How much of the far eye's light the septum stops, at its deepest.
#:
#: The septum is a blade of bone standing in the middle of the nasal
#: cavity, and the light does not come through it. It is not quite
#: opaque - the two chambers are open to each other at the top, and a
#: little light gets round the edges - so a little of the far eye's
#: light does reach across.
SEPTUM_SHADOW = 0.85

#: How far the septum's shadow takes to grow, in artwork pixels.
#:
#: The blade does not appear all at once: it starts a little way down
#: the cavity, where the opening is still one space, and its shadow
#: deepens as the cavity opens out below it.
SEPTUM_RAMP = 24.0

#: How much of the light a surface in full shadow still catches. A
#: surface the artist put in shadow is not in the dark: some of the
#: light bounces about inside the face, and the hollows have to be
#: lifted out of the dark rather than flattened.
SHADOW_FLOOR = 0.34

#: The luminance of the artwork's fully lit bronze, used to normalise
#: how much of the light a surface catches.
BRONZE_REFERENCE = 150.0

#: How much light gets under the brow, where the brow is in the way.
#: The light comes out of the socket, and the brow overhangs it.
#:
#: Nothing gets past: the brow's mass is between the eye and the
#: bronze above the crease. The shadow itself is worked out in
#: ``receiving``, and the same shadow is used by the reflected light,
#: the scattered light and the fill, so that all three agree about
#: where the brow's shade begins.
CREASE_DEPTH = receiving.SHADOW_DEPTH
SHADOW_CURVE = receiving.SHADOW_CURVE

#: The resolution the light's soft layers are worked at, as a fraction
#: of the window's.
#:
#: The fill inside the socket, the radiance around it and the light on
#: the bronze are all soft, so they do not need the window's full
#: resolution. Their colours are put in with a conical gradient, and
#: working one out for every pixel of every layer is the single most
#: expensive thing the lighting does. The letterform itself is left at
#: the window's resolution, because its edges are sharp.
#:
#: Two fifths is low enough to be worth having and high enough not to
#: be seen: at this scale the softest edge the light has differs from
#: the window's own by less than one part in fifty.
LIGHT_RESOLUTION = 0.22


def _alpha(colour: QColor, alpha: int) -> QColor:
    """A colour with its alpha set."""
    out = QColor(colour)
    out.setAlpha(max(0, min(255, int(alpha))))
    return out


def band_colour(
    bands: Sequence[float], palette: Optional[RelicPalette] = None
) -> QColor:
    """The colour a spectrum mixes into.

    The palette is the relic's own: a deep crimson at the bottom of
    the range, through scarlet and ruby and violet and electric blue,
    to cyan and a quiet teal at the top. The bands are averaged in
    colour and weighted by their level, so a quiet band contributes
    little - what the eye shows is the music and not a permanent
    rainbow.
    """
    colour = spectrum.mixed_colour(bands)
    if palette is None:
        return colour
    return palette.tint(colour)


def _dim(
    image: QImage,
    factor: float,
    factors: Optional[tuple[float, float, float]] = None,
) -> QImage:
    """The artwork darkened, with its transparency and its colour kept.

    The image is premultiplied, so its colour and its weight are in one
    number: scaling the three colour bytes scales the colour and leaves
    the alpha alone.  A blend mode cannot do this - multiplying with an
    opaque shade adds the shade to every pixel, including the ones that
    are almost transparent, and the edge of the skull comes out a pale
    grey ring.
    """
    if image.isNull():
        return image
    if image.format() != QImage.Format_ARGB32_Premultiplied:
        image = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    tables = []
    for channel in range(3):
        # A palette may grade the three channels differently - the
        # bronze going cold takes the red out of it - and the artwork's
        # texture and shading are kept either way.
        share = factor if factors is None else factors[channel]
        tables.append(bytes(
            min(255, int(value * share + 0.5)) for value in range(256)
        ))
    raw = bytearray(image.constBits())
    # The bytes of a 32-bit image are in memory order - blue, green,
    # red, alpha - while the shares above are written in red, green,
    # blue order, so the red and the blue are put the other way round
    # here.  Getting it wrong tints the bronze the wrong colour
    # entirely, and quietly.
    for offset, table in ((2, tables[0]), (1, tables[1]), (0, tables[2])):
        raw[offset::4] = bytes(raw[offset::4]).translate(table)
    return QImage(
        bytes(raw),
        image.width(),
        image.height(),
        image.bytesPerLine(),
        QImage.Format_ARGB32_Premultiplied,
    ).copy()


def region_path(region: Region, scale: float) -> QPainterPath:
    """Build a painter path for a region, in window coordinates.

    One function serves painting, hit-test visualisation and the debug
    overlay, so the overlay can never disagree with the interface.
    """
    path = QPainterPath()

    if region.kind == KIND_RECT:
        (x0, y0), (x1, y1) = region.points
        path.addRect(
            QRectF(
                min(x0, x1) * scale,
                min(y0, y1) * scale,
                abs(x1 - x0) * scale,
                abs(y1 - y0) * scale,
            )
        )
        return path

    if region.kind == KIND_ELLIPSE:
        (cx, cy), (rx, ry) = region.points
        path.addEllipse(
            QPointF(cx * scale, cy * scale), rx * scale, ry * scale
        )
        return path

    if region.kind == KIND_ARC:
        (cx, cy), (rx, ry), (start, span) = region.points
        rect = QRectF(
            (cx - rx) * scale,
            (cy - ry) * scale,
            rx * 2 * scale,
            ry * 2 * scale,
        )
        # Qt measures angles counter-clockwise from 3 o'clock; the layout
        # file measures them clockwise in a y-down space.
        path.arcMoveTo(rect, -start)
        path.arcTo(rect, -start, -span)
        return path

    if region.kind in (KIND_POLYGON, KIND_POLYLINE):
        points = region.points
        if not points:
            return path
        path.moveTo(points[0][0] * scale, points[0][1] * scale)
        for px, py in points[1:]:
            path.lineTo(px * scale, py * scale)
        if region.kind == KIND_POLYGON:
            path.closeSubpath()
        return path

    return path


def source_region(region: Region) -> QRegion:
    """A layout region, as a region in source-image pixels."""
    path = region_path(region, 1.0)
    if path.isEmpty():
        return QRegion()
    return QRegion(path.toFillPolygon().toPolygon())


class SkullRenderer:
    """Paints the skull artwork and its live elements."""

    def __init__(self, artwork: SkullArtwork) -> None:
        self._artwork = artwork
        self._geometry = artwork.geometry()
        # The colours the relic is wearing.  One renderer serves every
        # mode: a mode is a palette, not a different painter.
        self._palette = STANDARD_PALETTE
        self._cache: dict[tuple[int, int, bool], QPixmap] = {}
        self._handle_cache: Optional[tuple[int, Optional[QPixmap]]] = None
        self._letterform: Optional[QRegion] = None
        self._recess_cache: dict[tuple, QRegion] = {}
        self._glyph_cache: dict[str, QRegion] = {}
        self._mask_cache: dict[tuple, QRegion] = {}
        self._emitter_cache: dict[tuple, object] = {}
        self._bloom_cache: dict[tuple, object] = {}
        self._tint_buffers: dict[str, QImage] = {}
        self._window_region_cache: dict[tuple, QRegion] = {}
        self._depth_cache: dict[tuple, object] = {}
        self._spill_cache: dict[tuple, object] = {}
        self._field_cache: dict[tuple, object] = {}
        self._graded: dict[tuple, tuple[QPixmap, float]] = {}
        # The two grades the bronze is drawn between while it breathes:
        # the dark end, its grade, the bright end and its grade.
        self._breath: dict[tuple, tuple] = {}
        # The nasal cavity, worked out from the artwork. False means
        # there is not one, and it is not looked for again.
        self._nasal: Optional[object] = None
        # Which frame the eye colours belong to. The eye's own light
        # and the cavity's want the same colour, and it is worked out
        # once for the frame.
        self._colour_token = 0
        # The colour each eye is currently glowing with, and the one it
        # is moving towards. The colour is followed rather than snapped
        # to, so that it does not flicker when the loudest band changes.
        self._emission_state: dict[str, list[float]] = {}
        # The heart's own layers, by size. False means there is no
        # heart, and it is not looked for again.
        self._heart_cache: dict[tuple, object] = {}

    # ---- Artwork ---------------------------------------------------------

    def palette(self) -> RelicPalette:
        """The colours the relic is wearing."""
        return self._palette

    def set_palette(self, palette: RelicPalette) -> None:
        """Put the relic in a different look.

        The bronze's grade is baked into the cached pixmaps, so those
        are thrown away and made again; everything else is drawn fresh
        each frame and needs nothing.
        """
        if palette is self._palette:
            return
        self._palette = palette
        self._graded.clear()
        self._breath.clear()
        self._cache.clear()
        self._tint_buffers.clear()

    def image(self) -> QImage:
        """The source artwork."""
        return self._artwork.source()

    def pixmap(
        self,
        width: int,
        height: int,
        show_play: bool = False,
        muted: bool = False,
    ) -> QPixmap:
        """The artwork scaled to ``width`` x ``height``, cached."""
        key = (width, height, show_play, muted)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        base = (
            self._artwork.paused(muted)
            if show_play
            else self._artwork.playing(muted)
        )
        pixmap = QPixmap.fromImage(base)
        pixmap = pixmap.scaled(
            width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self._cache[key] = pixmap
        return pixmap

    def paint_base(
        self,
        painter: QPainter,
        rect: QRectF,
        show_play: bool = False,
        muted: bool = False,
        darken: float = 0.0,
        pulse: float = 0.0,
        depth: float = 0.0,
    ) -> None:
        """Draw the artwork to fill ``rect``.

        ``darken`` dims the bronze while the relic is awake. The
        artwork is *multiplied*, so its texture survives - the grade is
        a change of light, not a grey card laid over the skull.

        ``pulse`` is the breath: where the music is now compared with
        where it has been, from ``-1`` (the music has fallen) through
        ``0`` (it is where it usually is) to ``1`` (it has risen).
        ``depth`` is how big the breath is.

        The two are kept apart on purpose. The bronze is drawn at the
        *ends* of the breath - the darkest it goes and the brightest -
        and the music says how far between them the bronze sits. So the
        breath is a movement around a resting point: turning the
        slider up makes the movement bigger and leaves the resting
        brightness where it was, which is what a breath is and is not
        what a brightness control does.
        """
        width = int(rect.width())
        height = int(rect.height())
        if depth <= 0.002:
            pixmap = self._graded_pixmap(width, height, show_play, muted, darken)
            painter.drawPixmap(rect.topLeft(), pixmap)
            return

        dark, bright, base_value, dark_value, bright_value = self._breath_ends(
            width, height, show_play, muted, darken, depth
        )
        if dark is bright:
            painter.drawPixmap(rect.topLeft(), bright)
            return
        painter.save()
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        # Where the bronze sits between the two ends. The music at its
        # lowest puts it at the dark end, at its highest at the bright
        # end, and where the music usually is it is at the resting
        # grade - which is the middle of the breath when there is room
        # on both sides, and the best the breath can do when there is
        # not.
        span = dark_value - bright_value
        if span <= 0.004:
            painter.restore()
            painter.drawPixmap(rect.topLeft(), bright)
            return
        rest = (dark_value - base_value) / span
        if pulse <= 0.0:
            place = (pulse + 1.0) * rest
        else:
            place = rest + pulse * (1.0 - rest)
        opacity = max(0.0, min(1.0, 1.0 - place))
        if opacity >= 0.999:
            # The bronze is at the dark end: it is drawn on its own,
            # rather than laid over the bright one, so that its
            # transparency is the artwork's own and nothing of the
            # other end shows through.
            painter.restore()
            painter.drawPixmap(rect.topLeft(), dark)
            return
        painter.drawPixmap(rect.topLeft(), bright)
        painter.setOpacity(opacity)
        painter.drawPixmap(rect.topLeft(), dark)
        painter.restore()

    def _breath_ends(
        self,
        width: int,
        height: int,
        show_play: bool,
        muted: bool,
        darken: float,
        depth: float,
    ) -> tuple[QPixmap, QPixmap, float, float, float]:
        """The two grades the bronze is drawn between while it breathes.

        The ends are the resting grade pulled apart by the depth of the
        breath: one is darker than the resting grade and one is
        lighter, and the resting grade is exactly half way between
        them. The music then says how far between the two the bronze
        sits.

        Both ends are quantised, because grading the artwork is not
        cheap and the ends only move while the relic is waking up or
        the slider is being moved.
        """
        key = (width, height, show_play, muted)
        span = min(1.0, max(0.0, depth) * PULSE_DEPTH)
        base_value = round(darken / GRADE_STEP) * GRADE_STEP
        dark_value = base_value * (1.0 + span)
        bright_value = base_value * (1.0 - span)
        if dark_value <= 1.0:
            # The two ends are pulled apart around the resting grade,
            # so that the middle of the breath is exactly where the
            # bronze rests: the strength decides how far the bronze
            # travels and cannot move where it rests.
            dark_value = round(dark_value / GRADE_STEP) * GRADE_STEP
            bright_value = max(0.0, 2.0 * base_value - dark_value)
        else:
            # There is no room below: the bronze is already as dark as
            # it goes, so the breath is given what room is left.
            dark_value = 1.0
            bright_value = round(bright_value / GRADE_STEP) * GRADE_STEP
        cached = self._breath.get(key)
        if (
            cached is not None
            and abs(cached[1] - dark_value) < 0.004
            and abs(cached[3] - bright_value) < 0.004
        ):
            return cached[0], cached[2], base_value, cached[1], cached[3]

        base = self.pixmap(width, height, show_play, muted)
        dark = self._grade(base, dark_value)
        bright = self._grade(base, bright_value)
        self._breath[key] = (dark, dark_value, bright, bright_value)
        return dark, bright, base_value, dark_value, bright_value

    def _grade(self, base: QPixmap, darken: float) -> QPixmap:
        """The artwork, dimmed by ``darken``, with its transparency kept.

        The palette's grade is applied as well, so that a mode changes
        the bronze's colour and not only its brightness.  The artwork
        itself is untouched: this is a grade over the same pixels.
        """
        if darken <= 0.002:
            return base
        factor = 1.0 - min(1.0, max(0.0, darken)) * 0.75
        grade = self._palette.bronze_grade
        factors = (
            factor * grade[0],
            factor * grade[1],
            factor * grade[2],
        )
        return QPixmap.fromImage(_dim(base.toImage(), factor, factors))

    def _graded_pixmap(
        self,
        width: int,
        height: int,
        show_play: bool,
        muted: bool,
        darken: float,
    ) -> QPixmap:
        """The artwork, dimmed, with its transparency intact.

        Dimming the artwork means re-multiplying a megapixel of it, so
        the grade is quantised: the difference between two neighbouring
        steps is far below what the eye can see, and it turns a
        transition from a rebuild on every frame into a rebuild every
        few frames.
        """
        base = self.pixmap(width, height, show_play, muted)
        if darken <= 0.002:
            return base
        darken = round(darken / GRADE_STEP) * GRADE_STEP
        key = (width, height, show_play, muted)
        cached = self._graded.get(key)
        if cached is not None and abs(cached[1] - darken) < 0.004:
            return cached[0]

        graded = self._grade(base, darken)
        self._graded[key] = (graded, darken)
        return graded

    def paint_socket_depth(
        self,
        painter: QPainter,
        scale: float,
        amount: float,
        hooding: float = 1.0,
    ) -> None:
        """Deepen the eye sockets, as though the brow had come down.

        Two shadows do the work. The first falls from the brow's own
        lower edge, down into the socket - that is the overhang, and it
        is what makes the eye look like it is glaring from under a
        heavy brow. The second is a general deepening of the socket,
        fading out towards the bottom.

        Both are clipped to the socket's recess, so they fall on the
        bronze the way a real shadow would, and the letterform is left
        alone.

        The shadows themselves do not change - only how deep they are -
        so they are painted once into a layer and then laid down with
        an opacity, rather than being rebuilt on every frame.

        ``hooding`` is the **B-style brow shadow**: the treatment that
        came out of the earlier pitch experiments, where nothing moved
        and the brow was given a deeper cast shadow instead. It is a
        lighting change standing in for a pose, and the pitch does that
        job properly now - so it can be turned down.

        The shadow's own upper boundary is a straight line across the
        brow's underside, because the gradient starts at the brow's
        lower edge. At twelve degrees that line reads as a hard bar
        across the brow rather than as an overhang, which is what the
        pitch experiments recorded at the time.
        """
        if amount <= 0.002 or hooding <= 0.002:
            return
        amount = max(0.0, min(1.0, amount)) * max(0.0, min(1.0, hooding))
        for eye in ("left", "right"):
            layer = self._depth_layer(eye, scale)
            if layer is None:
                continue
            image, offset = layer
            painter.save()
            painter.setOpacity(amount)
            painter.drawImage(offset, image)
            painter.restore()

    def _depth_layer(
        self, eye: str, scale: float
    ) -> Optional[tuple[QImage, QPointF]]:
        """The socket's shadows, painted once at full strength."""
        key = (eye, round(scale, 4))
        cached = self._depth_cache.get(key)
        if cached is not None:
            return None if cached is False else cached  # type: ignore[return-value]

        result = self._build_depth_layer(eye, scale)
        self._depth_cache[key] = False if result is None else result
        return result

    def _build_depth_layer(
        self, eye: str, scale: float
    ) -> Optional[tuple[QImage, QPointF]]:
        """Paint the socket's shadows into their own image."""
        recess = self._recess_source(eye)
        socket = self._geometry.regions.get(f"eye_{eye}_mask")
        brow = self._geometry.regions.get(f"brow_{eye}")
        if recess is None or socket is None:
            return None

        box = recess.boundingRect()
        if box.isEmpty():
            return None
        width = max(1, int(round(box.width() * scale)))
        height = max(1, int(round(box.height() * scale)))

        image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)

        painter = QPainter(image)
        # Work in source pixels, so the shadows are described by the
        # same numbers as the rest of the layout. The clip region is
        # given in the same logical coordinates, so it needs no
        # adjusting: the painter's transform maps them onto the layer.
        painter.scale(scale, scale)
        painter.translate(-box.left(), -box.top())
        # The shadow falls on the brow's own underside and on the
        # socket, so that the rim catches it too - which is what makes
        # the brow read as an overhang.
        clip = QRegion(recess)
        if brow is not None:
            brow_region = source_region(brow)
            if not brow_region.isEmpty():
                clip = clip.united(brow_region)
        painter.setClipRegion(clip)
        painter.setPen(Qt.NoPen)

        x0, y0, x1, y1 = socket.bounding_box()

        # The brow's cast shadow, falling into the socket. It starts
        # from the brow's own crease - traced from the artwork, column
        # by column - so that it follows the brow's curve instead of
        # cutting a straight line across the socket.
        #
        # Shadow on bronze is never black: it keeps a little of the warm
        # light bouncing around inside it, and a grey wash reads as dirt
        # where a warm dark reads as shadow.
        edges = assets.eye_brow_edges(eye)
        socket_height = y1 - y0
        if edges:
            for reach, peak, curve in (
                (0.52 * socket_height, 190, 1.6),
                (1.05 * socket_height, 62, 1.3),
            ):
                for x in sorted(edges):
                    edge = edges[x]
                    shadow = QLinearGradient(0, edge, 0, edge + reach)
                    shadow.setColorAt(0.0, QColor(*self._palette.shadow, peak))
                    shadow.setColorAt(0.35, QColor(*self._palette.shadow, int(peak * 0.6)))
                    shadow.setColorAt(0.7, QColor(*self._palette.shadow, int(peak * 0.22)))
                    shadow.setColorAt(1.0, QColor(*self._palette.shadow, 0))
                    painter.setBrush(QBrush(shadow))
                    painter.drawRect(QRectF(x, edge, 1.2, reach))

        # And the socket as a whole, deepening towards the top.
        top = y0
        bottom = y0 + (y1 - y0) * 0.7
        gradient = QLinearGradient(0, top, 0, bottom)
        gradient.setColorAt(0.0, QColor(20, 11, 5, 120))
        gradient.setColorAt(0.4, QColor(20, 11, 5, 55))
        gradient.setColorAt(1.0, QColor(*self._palette.shadow, 0))
        painter.setBrush(QBrush(gradient))
        painter.drawRect(QRectF(x0, top, x1 - x0, y1 - y0))
        painter.end()

        offset = QPointF(box.left() * scale, box.top() * scale)
        return image, offset

    # ---- Live elements ----------------------------------------------------

    def paint_seek(
        self,
        painter: QPainter,
        scale: float,
        fraction: float,
        enabled: bool = True,
    ) -> None:
        """Draw the live seek fill and move the skull marker along it."""
        track = self._geometry.regions.get("seek_track")
        if track is None:
            return
        x0, y0, x1, y1 = track.bounding_box()
        # The thumb's centre travels between the track's ends, inset by
        # half the thumb's width so it never hangs over the artwork.
        start_x, end_x = self._geometry.seek_travel()
        if end_x <= start_x:
            return

        fraction = max(0.0, min(1.0, fraction))
        pos_x = start_x + (end_x - start_x) * fraction

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        if enabled and fraction > 0.0:
            # The fill is a slim bar down the middle of the groove,
            # rather than the whole height of it - the artwork's own
            # track line is thin, and a thick slab of amber hides the
            # jaw it is drawn on.
            middle = (y0 + y1) / 2.0
            bar_top = (middle - SEEK_FILL_HEIGHT / 2.0) * scale
            bar_bottom = (middle + SEEK_FILL_HEIGHT / 2.0) * scale
            # The fill runs from the track's own left end to the
            # playhead, so the bar fills up as the track plays.
            width = (pos_x - x0) * scale
            if width > 1.0:
                path = QPainterPath()
                path.addRoundedRect(
                    QRectF(x0 * scale, bar_top, width, bar_bottom - bar_top),
                    5.0,
                    5.0,
                )
                # A soft halo, like the artwork's own lit elements.
                painter.setPen(Qt.NoPen)
                for grow, alpha in ((7.0, 26), (4.0, 46)):
                    painter.setBrush(QColor(255, 140, 0, alpha))
                    painter.drawPath(
                        _expanded(path, grow, bar_top, bar_bottom)
                    )
                # The bar itself: amber down its height, and fading out
                # at both ends so it blends into the groove instead of
                # cutting across the artwork.
                gradient = QLinearGradient(
                    x0 * scale, 0, x0 * scale + width, 0
                )
                gradient.setColorAt(0.0, QColor(255, 190, 40, 0))
                gradient.setColorAt(0.03, AMBER_BODY)
                gradient.setColorAt(0.97, AMBER_BODY)
                gradient.setColorAt(1.0, QColor(255, 190, 40, 0))
                painter.setBrush(QBrush(gradient))
                painter.drawPath(path)

        # The rune rides the bar.
        marker = self._geometry.regions.get("seek_handle")
        if marker is not None:
            mx0, my0, mx1, my1 = marker.bounding_box()
            # The region describes the hourglass itself, so it is drawn
            # at the region's own width and height - the hourglass is
            # taller than it is wide, and a square box would squash it.
            width = max(1, int(round((mx1 - mx0) * scale)))
            height = max(1, int(round((my1 - my0) * scale)))
            handle = self._handle_pixmap(width, height)
            if handle is not None:
                centre_x = (mx0 + mx1) / 2
                centre_y = (my0 + my1) / 2
                painter.drawPixmap(
                    QPointF(
                        pos_x * scale - width / 2.0,
                        centre_y * scale - height / 2.0,
                    ),
                    handle,
                )
        painter.restore()

    def _handle_pixmap(
        self, width: int, height: int
    ) -> Optional[QPixmap]:
        """The seek rune, rendered at the current size and cached."""
        cached = self._handle_cache
        if cached is not None and cached[0] == (width, height):
            return cached[1]
        pixmap = assets.load_svg_pixmap(assets.SEEK_HANDLE_SVG, width, height)
        self._handle_cache = ((width, height), pixmap)
        return pixmap

    def paint_volume(
        self, painter: QPainter, scale: float, level: float
    ) -> None:
        """Draw the volume level as a lit arc over the dial's scale."""
        gauge = self._geometry.regions.get("volume_scale")
        if gauge is None:
            return
        (cx, cy), (rx, ry), (start, span) = gauge.points

        level = max(0.0, min(1.0, level))
        if level <= 0.0:
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(
            (cx - rx) * scale,
            (cy - ry) * scale,
            rx * 2 * scale,
            ry * 2 * scale,
        )
        sweep = span * level
        # The layout measures clockwise in a y-down space; Qt counts
        # counter-clockwise from 3 o'clock.
        for width, colour in (
            (18.0, QColor(255, 130, 0, 46)),
            (11.0, QColor(255, 170, 20, 120)),
            (6.0, AMBER_BODY),
        ):
            pen = QPen(colour)
            pen.setWidthF(width * scale)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(rect, int(-start * 16), int(-sweep * 16))
        painter.restore()

    # ---- The toggles -----------------------------------------------------

    def paint_repeat_badge(self, painter: QPainter, scale: float) -> None:
        """The '1' that marks repeat-one.

        The repeat glyph is a loop, and repeat-one is the same loop
        with a 1 in the middle of it - the oldest convention there is.

        The hollow in the loop is about thirty pixels across in the
        artwork and nineteen tall, which is about eleven by seven on
        the screen at the default size. A typeface's digit at that
        size is a solid blob, so the 1 is drawn rather than set: a
        stem with a flag over it is still a 1. It is *filled* rather
        than stroked, because a stroked line that is a pixel wide on
        the screen antialiases down to almost nothing, while a filled
        shape keeps its weight. It is filled with the same pale-to-
        amber fall the lit loop has, so it reads as part of the loop
        rather than as something laid on top of it.

        The artwork's coordinates are multiplied by ``scale`` here, as
        everywhere else in this class: the artwork is drawn into the
        window as a scaled pixmap and the painter itself is never
        scaled.
        """
        region = self._geometry.regions.get("glyph_repeat")
        if region is None:
            return
        x0, y0, x1, y1 = region.bounding_box()
        centre_x = (x0 + x1) / 2.0 * scale
        centre_y = (y0 + y1) / 2.0 * scale

        height = REPEAT_BADGE_HEIGHT * scale
        stem = REPEAT_BADGE_STEM * scale
        flag = REPEAT_BADGE_FLAG * scale
        drop = REPEAT_BADGE_DROP * scale

        top = centre_y - height / 2.0
        bottom = centre_y + height / 2.0
        stem_left = centre_x - stem / 2.0
        stem_right = centre_x + stem / 2.0

        path = QPainterPath()
        path.moveTo(stem_left, top)
        path.lineTo(stem_right, top)
        path.lineTo(stem_right, bottom)
        path.lineTo(stem_left, bottom)
        path.lineTo(stem_left, top + drop)
        path.lineTo(stem_left - flag, top + drop)
        path.closeSubpath()

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        # The same pale-to-amber fall the lit loop has, so the '1' reads
        # as part of the glyph rather than as a separate mark.
        gradient = QLinearGradient(0.0, top, 0.0, bottom)
        gradient.setColorAt(0.0, AMBER_CORE)
        gradient.setColorAt(1.0, AMBER_BODY)
        painter.setBrush(QBrush(gradient))
        painter.drawPath(path)
        painter.restore()

    def paint_glyph_off(
        self,
        painter: QPainter,
        scale: float,
        region_id: str,
        slash: bool = True,
    ) -> None:
        """Grey a glyph out, and put a slash through it.

        The glyphs are baked into the artwork, so the shape of each one
        is read back from the pixels - which is what lets the disabled
        state be drawn over the glyph and nowhere else. The socket
        around it is left alone.

        The slash is drawn in the same clip, so it reads as a cut
        through the glyph rather than a line floating over the socket.
        ``slash=False`` greys the glyph on its own - which is what the
        mute glyph wants, since its own sound waves say what it means.
        """
        glyph = self._glyph_region(region_id)
        if glyph is None:
            return
        box = self._geometry.regions.get(region_id)
        if box is None:
            return

        transform = QTransform()
        transform.scale(scale, scale)
        mapped = transform.map(glyph)
        if mapped.isEmpty():
            return

        painter.save()
        painter.setClipRegion(mapped)
        painter.setPen(Qt.NoPen)

        # The wash: the amber goes to a cold, dead grey.
        painter.setBrush(QBrush(QColor(*self._palette.glyph_off, 225)))
        painter.drawRect(mapped.boundingRect())

        if slash:
            # The slash: a forward slash, from the lower left to the
            # upper right of the glyph.
            x0, y0, x1, y1 = box.bounding_box()
            painter.setBrush(Qt.NoBrush)
            pen = QPen(
                QColor(*self._palette.glyph_slash, 235),
                max(1.0, GLYPH_SLASH_WIDTH * scale),
            )
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(
                QPointF(x0 * scale, y1 * scale),
                QPointF(x1 * scale, y0 * scale),
            )
        painter.restore()

    def _glyph_region(self, region_id: str) -> Optional[QRegion]:
        """The glyph itself - the bright pixels inside a region.

        Read back from the artwork, because the glyphs are baked into
        it. Cached, since it never changes.
        """
        return self._bright_region(region_id, GLYPH_BRIGHTNESS)

    def _bright_region(
        self, region_id: str, threshold: float
    ) -> Optional[QRegion]:
        """The pixels inside a region that are brighter than a threshold.

        This is how the artwork's own shading is reused: the bronze
        that is already lit is the bronze that catches the light, and
        the bronze the artist put in shadow stays in shadow.
        """
        cached = self._mask_cache.get((region_id, threshold))
        if cached is not None:
            return None if cached.isEmpty() else cached

        result = self._mask_from_region(region_id, threshold, bright=True)
        self._mask_cache[(region_id, threshold)] = result
        return None if result.isEmpty() else result

    def _dark_region(self, region_id: str) -> Optional[QRegion]:
        """The pixels inside a region that are darker than a threshold."""
        cached = self._mask_cache.get((region_id, -BRONZE_BRIGHTNESS))
        if cached is not None:
            return None if cached.isEmpty() else cached

        result = self._mask_from_region(
            region_id, BRONZE_BRIGHTNESS, bright=False
        )
        self._mask_cache[(region_id, -BRONZE_BRIGHTNESS)] = result
        return None if result.isEmpty() else result

    def _mask_from_region(
        self, region_id: str, threshold: float, bright: bool
    ) -> QRegion:
        """The artwork's own pixels inside a region, split by brightness.

        The artwork is read straight out of its bytes rather than
        pixel by pixel through Qt, and only the region's own box is
        looked at - so building a mask costs a few milliseconds rather
        than a second.
        """
        region = self._geometry.regions.get(region_id)
        source = self._artwork.source()
        result = QRegion()
        if region is None:
            return result

        x0, y0, x1, y1 = region.bounding_box()
        left = max(0, int(x0))
        top = max(0, int(y0))
        right = min(source.width() - 1, int(x1))
        bottom = min(source.height() - 1, int(y1))
        if right < left or bottom < top:
            return result

        width = right - left + 1
        height = bottom - top + 1
        crop = source.copy(left, top, width, height)
        data = bytes(crop.constBits())
        stride = crop.bytesPerLine()

        limit = threshold * 3.0
        mask = bytearray(width * height)
        for row in range(height):
            line = data[row * stride: row * stride + width * 4]
            reds = line[0::4]
            greens = line[1::4]
            blues = line[2::4]
            start = row * width
            if bright:
                mask[start: start + width] = bytes(
                    255 if (r + g + b) > limit else 0
                    for r, g, b in zip(reds, greens, blues)
                )
            else:
                mask[start: start + width] = bytes(
                    255 if (r + g + b) <= limit else 0
                    for r, g, b in zip(reds, greens, blues)
                )

        # The mask is built for the region's own box, so its rows have
        # to be padded out to a whole number of words before an image
        # will hold them.
        padded_stride = (width + 3) // 4 * 4
        padded = bytearray(padded_stride * height)
        for row in range(height):
            padded[row * padded_stride: row * padded_stride + width] = (
                mask[row * width: (row + 1) * width]
            )

        alpha = QImage(
            bytes(padded), width, height, padded_stride, QImage.Format_Alpha8
        )
        # The mask is in the region's own coordinates; put it back into
        # the artwork's.
        return assets.silhouette_region(alpha).translated(left, top)

    def _window_region(
        self,
        region_id: str,
        threshold: float,
        bright: bool,
        scale: float,
    ) -> Optional[QRegion]:
        """A region of the artwork's own pixels, in window pixels.

        Mapping a region of a few thousand rectangles is not free, and
        the artwork does not move, so the mapped result is kept.
        """
        key = (region_id, threshold, bright, round(scale, 4))
        cached = self._window_region_cache.get(key)
        if cached is not None:
            return None if cached.isEmpty() else cached

        source = (
            self._bright_region(region_id, threshold)
            if bright
            else self._dark_region(region_id)
        )
        if source is None:
            self._window_region_cache[key] = QRegion()
            return None
        mapped = self._mapped(source, scale)
        self._window_region_cache[key] = mapped
        return None if mapped.isEmpty() else mapped

    def _mapped(self, region: QRegion, scale: float) -> QRegion:
        """A source-pixel region, in window pixels."""
        transform = QTransform()
        transform.scale(scale, scale)
        return transform.map(region)

    def _emitter_shape(
        self, eye: str, scale: float
    ) -> Optional[tuple[QImage, QPointF]]:
        """The eye's blurred letterform, scaled to the window.

        The shape does not change with the music - only the colour it
        is drawn in does - so it is built once per eye and scale and
        kept. Keying the cache on the colour instead would mean a new
        image for every colour the spectrum passes through, which is
        both slow and a great deal of memory.

        The whole shape is scaled to the window before it is cropped to
        the socket, so that the light lands on the artwork in exactly
        the same place as it always did.
        """
        key = (eye, round(scale, 4))
        cached = self._emitter_cache.get(key)
        if cached is not None:
            return None if cached is False else cached  # type: ignore[return-value]

        shape = assets.blur_eye_letterform(eye, RELIC_BLUR)
        if shape is None:
            self._emitter_cache[key] = False
            return None

        scaled = shape.scaled(
            max(1, int(shape.width() * scale)),
            max(1, int(shape.height() * scale)),
            Qt.IgnoreAspectRatio,
            Qt.SmoothTransformation,
        )

        # Only the socket can be seen, because the light is clipped to
        # the recess - so only the socket has to be carried around.
        recess = self._recess_source(eye)
        box = recess.boundingRect() if recess is not None else QRect()
        if box.isEmpty():
            box = QRect(0, 0, shape.width(), shape.height())
        sx = scaled.width() / shape.width()
        sy = scaled.height() / shape.height()
        left = int(box.left() * sx)
        top = int(box.top() * sy)
        right = min(scaled.width(), int(box.right() * sx) + 1)
        bottom = min(scaled.height(), int(box.bottom() * sy) + 1)
        if right <= left or bottom <= top:
            self._emitter_cache[key] = False
            return None

        cropped = scaled.copy(left, top, right - left, bottom - top)
        result = (cropped, QPointF(left, top))
        self._emitter_cache[key] = result
        return result

    def _tint(self, key: str, shape: QImage, colour: QColor) -> QImage:
        """The shape, in the given colour.

        The shape is the same every frame; only the colour changes with
        the music. So the colouring happens in a buffer that is kept
        and re-filled, rather than in a fresh image each time - which
        is what used to make the emitter cache grow without bound.
        """
        buffer = self._tint_buffers.get(key)
        if buffer is None or buffer.size() != shape.size():
            buffer = QImage(shape.size(), QImage.Format_ARGB32_Premultiplied)
            buffer.fill(Qt.transparent)
            self._tint_buffers[key] = buffer

        painter = QPainter(buffer)
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.fillRect(buffer.rect(), colour)
        # Keep the shape's alpha, and take the colour's pixels: the
        # light is the letter, in the colour of the music.
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, shape)
        painter.end()
        return buffer

    def _spill_field(self, spill_id: str) -> Optional[QImage]:
        """The light's reach over the spill's region, in artwork pixels.

        The field says how much of the light reaches each part of the
        region: how far it is from the emitter, how much of it the
        bronze there catches - taken from the artwork's own luminance,
        so the light follows the artist's shading instead of being
        painted over it - and whether the brow is in the way.

        It is built in the artwork's own pixels, so it does not depend
        on the size of the window, and it is built once.
        """
        key = ("field", spill_id)
        cached = self._field_cache.get(key)
        if cached is not None:
            return None if cached is False else cached  # type: ignore[return-value]

        result = self._build_spill_field(spill_id)
        self._field_cache[key] = False if result is None else result
        return result

    def _build_spill_field(self, spill_id: str) -> Optional[QImage]:
        """Build the field the light falls through."""
        region = self._geometry.regions.get(spill_id)
        if region is None:
            return None
        x0, y0, x1, y1 = region.bounding_box()
        left, top = int(x0), int(y0)
        width = max(1, int(round(x1 - x0)))
        height = max(1, int(round(y1 - y0)))

        brow = None
        mid = SPILL_MID
        eye = spill_id.split("_", 1)[1]
        socket = self._geometry.regions.get(f"eye_{eye}_mask")
        if socket is None:
            return None
        (cx, cy), (_rx, _ry) = socket.points
        radius = max(1.0, (x1 - x0) * 0.5)
        brow = receiving.Brow(eye)

        # The field is smooth, so it is built at a quarter of the
        # artwork's resolution and scaled up when it is used. The
        # bronze's own texture still comes through the light: the field
        # only says how much of it arrives.
        step = 4
        field_w = max(1, width // step)
        field_h = max(1, height // step)

        centre_x, centre_y = int(cx), int(cy)
        radius2 = int(radius * radius)

        # The fall-off, as a table on the squared distance, so that the
        # inner loop does no trigonometry at all.
        fall = []
        for d2 in range(0, radius2 + 1, 64):
            distance = math.sqrt(d2) / radius
            if distance <= 0.4:
                amount = 1.0 - distance / 0.4 * (1.0 - mid)
            else:
                amount = mid * (1.0 - (distance - 0.4) / 0.6)
            fall.append(max(0.0, amount))

        # How much of the light a surface of a given brightness catches.
        # A surface the artist put in shadow catches less, but it
        # catches some - which is what lifts the hollows out of the
        # dark instead of flattening them.
        face = [
            SHADOW_FLOOR + (1.0 - SHADOW_FLOOR) * min(
                1.0, value / BRONZE_REFERENCE
            )
            for value in range(256)
        ]

        # The brow's crease, per column, and the horizontal distance
        # from the emitter, per column.
        edges = []
        columns = []
        for fx in range(field_w):
            sx = left + fx * step + step // 2
            edges.append(brow.crease(sx) if brow is not None else None)
            columns.append((sx - centre_x) ** 2)

        source = self._artwork.source()
        crop = source.copy(left, top, width, height)
        data = bytes(crop.constBits())
        stride = crop.bytesPerLine()

        pixels = bytearray(field_w * field_h * 4)

        for fy in range(field_h):
            sy = top + fy * step + step // 2
            row = (sy - top) * stride
            line = data[row: row + width * 4]
            # The bronze's own luminance, taken a slice at a time.
            lightness = [
                face[min(255, (r + g + b) // 3)]
                for r, g, b in zip(
                    line[2::4][::step],
                    line[1::4][::step],
                    line[0::4][::step],
                )
            ]
            dy2 = (sy - centre_y) ** 2
            base = fy * field_w * 4
            for fx in range(field_w):
                d2 = columns[fx] + dy2
                if d2 >= radius2:
                    continue
                amount = fall[d2 >> 6]
                if amount <= 0.0:
                    continue

                occlusion = 1.0
                edge = edges[fx]
                if edge is not None:
                    # The brow overhangs the socket, so the light does
                    # not reach up under it. The crease is traced from
                    # the artwork, so the shadow follows the brow, and
                    # it is a shadow rather than a wash: the light
                    # simply is not there, and the bronze keeps its
                    # own light.
                    if sy <= edge:
                        occlusion = 0.0
                    else:
                        depth = (sy - edge) / CREASE_DEPTH
                        occlusion = (
                            1.0 if depth >= 1.0
                            else depth ** SHADOW_CURVE
                        )

                alpha = int(255.0 * amount * lightness[fx] * occlusion)
                if alpha <= 0:
                    continue
                offset = base + fx * 4
                pixels[offset] = 255
                pixels[offset + 1] = 255
                pixels[offset + 2] = 255
                pixels[offset + 3] = alpha

        return QImage(
            bytes(pixels), field_w, field_h, field_w * 4, QImage.Format_ARGB32
        ).copy()

    def _spill_layer(
        self, spill_id: str, scale: float
    ) -> Optional[tuple[QImage, QPointF, QPointF, float]]:
        """The field, scaled to the window.

        Neither the field nor its fall-off changes from one frame to the
        next - only the colour and the strength do - so the field is
        built once and each frame only has to fill it with the
        spectrum's colours and lay it down.

        Filling a gradient through a clip region of a couple of
        thousand rectangles, sixty times a second, is the single most
        expensive thing the interface used to do.

        The disc comes back with it: the circle the light reaches, in
        the layer's own coordinates, which is where the spectrum's
        colours have to be worked out.
        """
        key = (spill_id, round(scale, 4))
        cached = self._spill_cache.get(key)
        if cached is not None:
            return None if cached is False else cached  # type: ignore[return-value]

        field = self._spill_field(spill_id)
        region = self._geometry.regions.get(spill_id)
        if field is None or region is None:
            self._spill_cache[key] = False
            return None

        x0, y0, x1, y1 = region.bounding_box()
        width = max(1, int(round((x1 - x0) * scale)))
        height = max(1, int(round((y1 - y0) * scale)))

        image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)

        painter = QPainter(image)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.drawImage(0, 0, field)
        painter.end()

        # Where the emitter is, and how far its light reaches, in the
        # layer's own coordinates. Only the eyes spill: the cavity is
        # lit by the eyes' own light and does not spill of its own.
        eye = spill_id.split("_", 1)[1]
        source = self._geometry.regions.get(f"eye_{eye}_mask")
        radius = (x1 - x0) * 0.5
        if source is None:
            self._spill_cache[key] = False
            return None
        (sx, sy), (_rx, _ry) = source.points
        offset = QPointF(x0 * scale, y0 * scale)
        centre = QPointF(sx * scale - offset.x(), sy * scale - offset.y())
        disc = (centre, max(1.0, radius * scale))

        result = (image, offset, centre, disc[1])
        self._spill_cache[key] = result
        return result

    def _recess_source(self, eye: str) -> Optional[QRegion]:
        """The socket's recess, as a region in source-image pixels.

        The recess is the artwork's own dark pixels inside the socket -
        the space the light comes out of.
        """
        key = ("source", eye)
        cached = self._recess_cache.get(key)
        if cached is not None:
            return None if cached.isEmpty() else cached

        region = assets.eye_recess_region(eye)
        self._recess_cache[key] = region
        return None if region.isEmpty() else region

    def _recess_region(self, eye: str, scale: float) -> Optional[QRegion]:
        """The socket's recess, as a region in window pixels."""
        key = (eye, round(scale, 4))
        cached = self._recess_cache.get(key)
        if cached is not None:
            return None if cached.isEmpty() else cached

        region = self._recess_source(eye)
        if region is None:
            self._recess_cache[key] = QRegion()
            return None
        mapped = self._mapped(region, scale)
        self._recess_cache[key] = mapped
        return None if mapped.isEmpty() else mapped

    # ---- The light from within --------------------------------------------

    def paint_relic_light(
        self,
        painter: QPainter,
        scale: float,
        left: EyeLight,
        right: EyeLight,
        glow: float = 1.0,
        spill: float = 1.0,
        bloom: float = 1.0,
        emission: float = EMISSION_SHARE,
        emission_floor: float = EMISSION_FLOOR,
        socket_fill: float = SOCKET_FILL_REACH,
        nasal: float = 1.0,
    ) -> None:
        """Light the skull from within.

        Each emitter does two things: a soft core inside its own
        socket, and a coloured spill that falls on the bronze around
        it. The spill is clipped to the bronze that is *already lit* in
        the artwork, so the surfaces the artist put in shadow stay in
        shadow - the light lifts some shadows and preserves others.

        The eyes are separate emitters, each following its own
        channel. The nasal cavity is not an emitter at all: it is lit
        by both of them, down the sinuses, so it follows the eyes and
        not a moment behind them.

        ``emission`` is how much of the letterform's own colour the
        light replaces, ``emission_floor`` is how much of that light a
        quiet band keeps, and ``socket_fill`` is how far the light
        arriving in the socket reaches.

        ``nasal`` is how much of the eyes' light reaches the nasal
        cavity. The cavity is not an emitter of its own, so this
        cannot change its shape or its colours - only how much light
        it keeps.
        """
        self._colour_token += 1
        for eye, light, spill_id, socket_id in (
            ("left", left, "light_left", "eye_left_mask"),
            ("right", right, "light_right", "eye_right_mask"),
        ):
            self._paint_eye_light(
                painter, scale, eye, light, spill_id, socket_id,
                glow, spill, bloom, emission, emission_floor, socket_fill,
            )
        self._paint_nasal_light(painter, scale, left, right, glow, nasal)

    def _below_brow(self, eye: str) -> QRegion:
        """Everything below the brow's crease, in source-image pixels.

        The brow is bronze in front of the socket. Nothing that is
        part of the brow can be an emitter, and nothing that is part
        of the brow can be lit from inside the socket.
        """
        key = ("below-brow", eye)
        cached = self._recess_cache.get(key)
        if cached is not None:
            return cached

        brow = receiving.Brow(eye)
        if not brow.columns:
            self._recess_cache[key] = QRegion()
            return QRegion()

        columns = brow.columns
        points = [QPoint(x, int(brow.crease(x) or 0)) for x in columns]
        points.append(QPoint(columns[-1], 0))
        points.append(QPoint(columns[0], 0))
        blocked = QRegion(QPolygon(points))
        allowed = QRegion(
            QRect(0, 0, int(self.image().width()), int(self.image().height()))
        ).subtracted(blocked)
        self._recess_cache[key] = allowed
        return allowed

    def _letterform_region(
        self, eye: str, scale: float
    ) -> Optional[QRegion]:
        """The eye's letterform, as a region in window pixels.

        The letterform is where the light *leaves* the skull, so it is
        the one surface that is an emitter. The mask the layout names
        is the bright pixels inside the socket's ellipse - and the
        socket's ellipse reaches up into the brow, so the brow's own
        lit ridge is in there too. Painting the light over the brow
        would be painting it on a surface that is in front of the
        socket rather than in it, and the ridge would read as a broad
        patch of colour laid across the brow.

        So the brow is taken off: only what is below the brow's
        crease can be part of the letter.
        """
        key = ("letterform", eye, round(scale, 4))
        cached = self._mask_cache.get(key)
        if cached is not None:
            return None if cached.isEmpty() else cached

        region = assets.eye_letterform_region(eye)
        if not region.isEmpty():
            region = region.intersected(self._below_brow(eye))
        mapped = self._mapped(region, scale) if not region.isEmpty() else QRegion()
        self._mask_cache[key] = mapped
        return None if mapped.isEmpty() else mapped

    def _bloom_shape(
        self, eye: str, scale: float
    ) -> Optional[tuple[QImage, QPointF]]:
        """The letterform, blurred wide, for the scattered light.

        The bloom is the emission itself, spread out - so it takes the
        shape of the letterform it came from rather than being a
        circle drawn over the socket.
        """
        key = (eye, round(scale, 4))
        cached = self._bloom_cache.get(key)
        if cached is not None:
            return None if cached is False else cached  # type: ignore[return-value]

        shape = assets.blur_eye_letterform(eye, RELIC_BLOOM)
        if shape is None:
            self._bloom_cache[key] = False
            return None

        scaled = shape.scaled(
            max(1, int(shape.width() * scale)),
            max(1, int(shape.height() * scale)),
            Qt.IgnoreAspectRatio,
            Qt.SmoothTransformation,
        )

        # The bloom spreads past the socket, so it is cropped wider than
        # the recess.
        recess = self._recess_source(eye)
        box = recess.boundingRect() if recess is not None else QRect()
        if box.isEmpty():
            box = QRect(0, 0, shape.width(), shape.height())
        margin = int(RELIC_BLOOM * scale)
        sx = scaled.width() / shape.width()
        sy = scaled.height() / shape.height()
        left = max(0, int(box.left() * sx) - margin)
        top = max(0, int(box.top() * sy) - margin)
        right = min(scaled.width(), int(box.right() * sx) + 1 + margin)
        bottom = min(scaled.height(), int(box.bottom() * sy) + 1 + margin)
        if right <= left or bottom <= top:
            self._bloom_cache[key] = False
            return None

        cropped = scaled.copy(left, top, right - left, bottom - top)
        result = (cropped, QPointF(left, top))
        self._bloom_cache[key] = result
        return result

    def _spectrum_gradient(
        self,
        eye: str,
        scale: float,
        stops: Sequence[QColor],
        origin: Optional[QPointF] = None,
        resolution: float = 1.0,
    ) -> Optional[QConicalGradient]:
        """The colours of the spectrum, arranged round the socket.

        A conical gradient carries the colours round the socket in one
        fill, so the letterform can show a dozen of them at once
        without a pixel of it being painted by hand. Each stop's alpha
        carries that band's level, so a quiet band fades out of the
        picture rather than sitting there at a fixed dimness.

        ``origin`` is the corner of the layer the gradient is going to
        be used in, so that the cone is centred on the socket however
        the layer is cropped. ``resolution`` is the scale of that layer
        against the window.
        """
        socket = self._geometry.regions.get(f"eye_{eye}_mask")
        if socket is None or not stops:
            return None
        (cx, cy), (_rx, _ry) = socket.points
        offset_x = origin.x() * resolution if origin is not None else 0.0
        offset_y = origin.y() * resolution if origin is not None else 0.0
        gradient = QConicalGradient(
            QPointF(
                cx * scale * resolution - offset_x,
                cy * scale * resolution - offset_y,
            ),
            0.0,
        )
        count = len(stops)
        for step, colour in enumerate(stops):
            position = step / (count - 1) if count > 1 else 0.0
            # The gradient's angle runs anticlockwise from three o'clock;
            # the spectrum runs clockwise, so it starts at the brow's
            # side of the socket.
            gradient.setColorAt(
                ((180.0 - position * 360.0) % 360.0) / 360.0, colour
            )
        return gradient

    def _paint_gradient(
        self,
        key: str,
        shape: QImage,
        brush: QBrush,
        disc: Optional[tuple[QPointF, float]] = None,
        resolution: float = 1.0,
        mask: Optional[QImage] = None,
    ) -> QImage:
        """The shape, filled with the brush.

        The brush carries the colour of each band *and* that band's
        level, in its alpha - so the shape is lit in the local colour of
        the spectrum, and a quiet band puts out almost nothing at all.
        A flat brush fills the shape in one colour instead, which is
        what the light arriving in a socket wants.

        The shape does not change from one frame to the next; only the
        colours do. So the work happens in a buffer that is kept and
        re-filled, rather than in a fresh image each time.

        ``disc`` is the area the brush is needed in. Everything
        outside it is transparent in the shape anyway, and a conical
        gradient is expensive to work out - so the fill is limited to
        the disc rather than to the whole of the shape's box.

        ``resolution`` is the scale the layer is worked at. The result
        is drawn back up to the shape's own size.

        ``mask`` is an optional shape to keep the light inside, in the
        shape's own coordinates. It is how the bloom is kept out of the
        brow's shadow without a hard edge against it.
        """
        size = shape.size()
        width = max(1, int(round(size.width() * resolution)))
        height = max(1, int(round(size.height() * resolution)))
        buffer = self._tint_buffers.get(key)
        if buffer is None or buffer.size() != QSize(width, height):
            buffer = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
            self._tint_buffers[key] = buffer

        painter = QPainter(buffer)
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.setPen(Qt.NoPen)
        if disc is None:
            painter.fillRect(buffer.rect(), brush)
        else:
            centre, radius = disc
            painter.setBrush(brush)
            painter.drawEllipse(centre, radius, radius)
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.drawImage(QRectF(0, 0, width, height), shape)
        if mask is not None:
            painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            painter.drawImage(QRectF(0, 0, width, height), mask)
        painter.end()
        return buffer

    def _bloom_mask(
        self,
        eye: str,
        scale: float,
        offset: QPointF,
        size: QSize,
    ) -> Optional[QImage]:
        """The bloom's shadow under the brow, feathered.

        The scattered light is light bouncing about inside the face, so
        it must not cross the brow: the shadow the brow casts under
        itself is the one the whole treatment rests on.

        It is the *same* shadow the reflected light gets - the brow's
        own crease, followed down over the depth of the crease - so
        that the radiance and the reflected light agree about where
        the brow's shade begins and ends.

        It used to be kept out with a clip - a region of everything
        below the crease - and a clip has an edge, so the radiance
        stopped dead against the brow and left a hard line across it.
        """
        key = (
            "bloom-mask", eye, round(scale, 4),
            round(offset.x(), 1), round(offset.y(), 1),
            size.width(), size.height(),
        )
        cached = self._mask_cache.get(key)
        if cached is not None:
            return cached

        brow = receiving.Brow(eye)
        if not brow.columns:
            self._mask_cache[key] = None
            return None

        width = max(1, size.width())
        height = max(1, size.height())

        rows = []
        for x in range(width):
            # The column, in the artwork's own pixels.
            source_x = (offset.x() + x) / scale
            row = bytearray(height)
            for y in range(height):
                source_y = (offset.y() + y) / scale
                row[y] = int(255 * brow.shadow(source_x, source_y))
            rows.append(bytes(row))

        data = bytearray()
        for column in rows:
            data.extend(column[:height])
        mask = QImage(bytes(data), width, height, QImage.Format_Alpha8)
        self._mask_cache[key] = mask
        return mask

    def _paint_eye_light(
        self,
        painter: QPainter,
        scale: float,
        eye: str,
        light: EyeLight,
        spill_id: str,
        socket_id: str,
        glow: float,
        spill: float,
        bloom: float,
        emission: float,
        emission_floor: float,
        socket_fill: float,
    ) -> None:
        """One eye's light.

        Three things happen here, and they are three different
        things:

        * the **emission** is the light *leaving* the letter. It is
          one colour - the colour of the music as a whole - and the
          spectrum's levels are in its alpha, so the letter glows in
          the music's colour and is brighter where the music is loud.
        * the **reflection** is the light *bouncing off* the bronze
          around the socket. It is weak, it is local, and it carries
          the spectrum's local colour: the bronze under the bass end
          of the letter takes the bass's crimson and the bronze under
          the treble end takes the treble's cyan.
        * the **bloom** is the radiance in the air around the emitter.
          It is soft, it has no edge of its own, and it is in the
          music's colour.

        The three used to share one gradient, which put the whole
        spectrum's hue sweep across the letter itself: the eye read as
        a rainbow in every passage, and a bass-heavy passage came out
        looking like a red smear on one side of a bronze letter.
        """
        if light.level <= 0.002:
            return
        socket = self._geometry.regions.get(socket_id)
        if socket is None:
            return
        (cx, cy), (rx, ry) = socket.points
        strength = light.level * glow

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        # The colour of the music as a whole - what the eye glows with -
        # and the spectrum's own colours, which the reflection uses.
        overall = self._eye_colour(eye, light)
        # The reflected light carries the same colours as the light
        # that leaves the letter, so that the bronze under a band
        # takes that band's colour.
        stops = spectrum.stops(
            light.bands, self._palette.key_colour(),
            self._palette.key_amount,
        )
        # And the light that leaves the letter is the spectrum's own
        # colours, one for each band, at that band's level.
        emission_stops = spectrum.pattern(
            light.bands, emission_floor,
            self._palette.key_colour(), self._palette.key_amount,
        )

        # ---- the light arriving in the socket ------------------------
        #
        # The hollow the letter sits in is not black: light comes out
        # of the letter and into the hollow around it. It used to be a
        # flat wash of the music's colour, clipped to the recess -
        # and a flat wash stops dead at the clip, which is a hard
        # geometric edge and a broad pink patch on the bronze.
        #
        # It is a falloff now, centred on the socket, and it is the
        # *shape* that carries it: the falloff from the emitter,
        # times what the brow lets past, over the hollow. The shape
        # is built once and only its colour changes, so this costs
        # the same every frame.
        fill = self._fill_shape(eye, scale, socket_fill)
        if fill is not None:
            image, offset = fill
            painter.setOpacity(
                max(0.0, min(1.0, strength * SOCKET_FILL_SHARE))
            )
            painter.drawImage(
                offset, self._tint(f"fill-{eye}", image, overall)
            )
            painter.setOpacity(1.0)

        # ---- the reflection --------------------------------------------
        #
        # The light that falls on the bronze around the socket. It
        # falls through the field - how far it reaches, how much of it
        # the bronze catches, and whether the brow is in the way - and
        # it is lit in the *local* colour of the spectrum, so the
        # bronze under the bass end of the letter takes the bass's
        # crimson and the bronze under the treble end takes the
        # treble's cyan.
        #
        # It is weak on purpose. The bronze is lit metal, not a
        # coloured panel: the light catches its texture and its
        # shadows, and it does not paint over them.
        #
        # It does not reach into the socket's hollow either, and it
        # does not need to be kept out: the field is built from the
        # bronze's own brightness, and the hollow is the artwork's
        # darkest part, so it catches almost none of it.
        layer = self._spill_layer(spill_id, scale)
        if layer is not None:
            image, offset, centre, radius = layer
            gradient = self._spectrum_gradient(
                eye, scale, stops, offset, LIGHT_RESOLUTION
            )
            if gradient is not None:
                painter.setCompositionMode(QPainter.CompositionMode_Plus)
                painter.setOpacity(
                    max(0.0, min(1.0, REFLECTION_PEAK * strength * spill))
                )
                painter.drawImage(
                    QRectF(
                        offset.x(), offset.y(),
                        image.width(), image.height(),
                    ),
                    self._paint_gradient(
                        f"spill-{eye}", image, QBrush(gradient),
                        (
                            QPointF(
                                centre.x() * LIGHT_RESOLUTION,
                                centre.y() * LIGHT_RESOLUTION,
                            ),
                            radius * LIGHT_RESOLUTION,
                        ),
                        resolution=LIGHT_RESOLUTION,
                    ),
                )
                painter.setOpacity(1.0)
                painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

        # ---- the bloom --------------------------------------------------
        #
        # The radiance in the air around the emitter. It is the
        # letterform's own shape that spreads - not a circle drawn
        # over the socket - and it is in the music's colour, so it is
        # the same light as the emission, only scattered.
        #
        # It is kept out of the brow's shadow by a feathered mask
        # rather than by a clip, so that the radiance fades out as it
        # reaches the brow instead of stopping dead against it.
        bloom_shape = self._bloom_shape(eye, scale)
        if bloom_shape is not None:
            image, offset = bloom_shape
            mask = self._bloom_mask(eye, scale, offset, image.size())
            painter.setCompositionMode(QPainter.CompositionMode_Plus)
            painter.setOpacity(
                max(0.0, min(1.0, strength * BLOOM_SHARE * bloom))
            )
            painter.drawImage(
                QRectF(
                    offset.x(), offset.y(),
                    image.width(), image.height(),
                ),
                self._paint_gradient(
                    f"bloom-{eye}", image,
                    QBrush(self._spectrum_gradient(
                        eye, scale, emission_stops, offset, LIGHT_RESOLUTION
                    )),
                    resolution=LIGHT_RESOLUTION,
                    mask=mask,
                ),
            )
            painter.setOpacity(1.0)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

        # ---- the emission ------------------------------------------------
        #
        # The light leaving the letter. The bronze under it is bright,
        # so the light is laid *over* it rather than added to it:
        # added, it would simply clip against the metal's own
        # brightness and the colour would never show.
        #
        # It is one colour - the music's own - with the spectrum's
        # levels in its alpha, so the letter glows in the music's
        # colour and is brighter where the music is loud.
        gradient = self._spectrum_gradient(
            eye, scale, emission_stops
        )
        letter = self._letterform_region(eye, scale)
        if gradient is not None and letter is not None:
            painter.save()
            painter.setClipRegion(letter)
            painter.setOpacity(
                max(0.0, min(1.0, strength * emission))
            )
            painter.setPen(Qt.NoPen)
            painter.setBrush(gradient)
            painter.drawRect(
                QRectF(
                    (cx - rx) * scale, (cy - ry) * scale,
                    rx * 2.0 * scale, ry * 2.0 * scale,
                )
            )
            painter.restore()
            painter.setOpacity(1.0)

        painter.restore()

    def _eye_colour(self, eye: str, light: EyeLight) -> QColor:
        """The colour of the light the eye throws, and how smoothly it
        changes.

        The music's colour is what the eye glows with, so it has to
        follow the music - but not jump about with it. The loudest band
        can change from one analysis to the next, and a colour that
        snapped to it would flicker.

        So the colour is followed: it moves quickly towards a new one
        and lets go of an old one slowly, which is how light behaves
        and what the eye reads as a change rather than a flicker.

        Both the eye's own light and the cavity's want this colour,
        and working it out is not cheap - the music's colour is
        averaged out of every band. So it is worked out once for the
        frame and kept: the same colour, and the same amount of
        following, for both of them.

        An awakening that is lighting the eye brings its own colour,
        because the music it paused is not there to give one.
        """
        bands = light.bands
        override = light.colour
        state = self._emission_state.get(eye)
        if state is None:
            state = {
                "rgb": None,
                "token": None,
                "bands": None,
                "override": None,
                "colour": None,
            }
            self._emission_state[eye] = state

        token = self._colour_token
        if (
            state["colour"] is not None
            and state["token"] == token
            and state["bands"] is bands
            and state["override"] is override
        ):
            return state["colour"]

        target = (
            QColor(override) if override is not None
            else band_colour(bands, self._palette)
        )
        rgb = state["rgb"]
        if rgb is None:
            rgb = [target.red(), target.green(), target.blue()]
        else:
            # The attack is quicker than the release, so a change is
            # noticed straight away and a peak does not leave a stain.
            rising = (
                abs(target.red() - rgb[0])
                + abs(target.green() - rgb[1])
                + abs(target.blue() - rgb[2])
            )
            share = EMISSION_ATTACK if rising > 0 else EMISSION_RELEASE
            for index, value in enumerate((target.red(), target.green(),
                                           target.blue())):
                rgb[index] += (value - rgb[index]) * share

        state["rgb"] = rgb
        state["token"] = token
        state["bands"] = bands
        state["override"] = override
        state["colour"] = QColor(
            int(rgb[0] + 0.5), int(rgb[1] + 0.5), int(rgb[2] + 0.5)
        )
        return state["colour"]

    def _fill_shape(
        self, eye: str, scale: float, reach: float
    ) -> Optional[tuple[QImage, QPointF]]:
        """The light arriving in the socket, as a shape.

        The falloff from the emitter, times what the brow lets past,
        over the socket's own hollow. None of that changes from one
        frame to the next - only the colour does - so the shape is
        built once per eye and scale and tinted each frame.

        This is the layer that used to be a flat wash clipped to the
        recess, and then a radial gradient over the whole socket. Both
        of those reached the brow's own bevel, which is a bright
        highlight in the artwork, and turned it into a broad coloured
        surface. Here the light dies out inside the hollow and the
        brow keeps the light the artist gave it.
        """
        key = ("fill", eye, round(scale, 4))
        cached = self._mask_cache.get(key)
        if cached is not None:
            shape, offset, built = cached  # type: ignore[misc]
            if abs(built - reach) < 1e-4:
                return shape, offset

        socket = self._geometry.regions.get(f"eye_{eye}_mask")
        recess = self._recess_region(eye, scale)
        if socket is None or recess is None:
            self._mask_cache[key] = None
            return None
        (cx, cy), (rx, ry) = socket.points

        left = int((cx - rx) * scale) - 1
        top = int((cy - ry) * scale) - 1
        width = max(1, int(round(2.0 * rx * scale)) + 2)
        height = max(1, int(round(2.0 * ry * scale)) + 2)

        image = QImage(width, height, QImage.Format_ARGB32)
        image.fill(Qt.transparent)

        # The falloff, from the emitter outwards.
        radius = max(1.0, max(rx, ry) * max(0.05, reach) * scale)
        centre = QPointF(cx * scale - left, cy * scale - top)
        falloff = QRadialGradient(centre, radius)
        falloff.setColorAt(0.0, QColor(255, 255, 255, 255))
        falloff.setColorAt(0.55, QColor(255, 255, 255, 150))
        falloff.setColorAt(1.0, QColor(255, 255, 255, 0))

        painter = QPainter(image)
        # The hollow is the artwork's own dark pixels inside the
        # socket: the light belongs in there and not on the bronze.
        painter.setClipRegion(recess.translated(-left, -top))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(falloff))
        painter.drawEllipse(centre, rx * scale, ry * scale)
        painter.end()

        # The brow's shadow, multiplied into the shape's own alpha.
        # The shape is not premultiplied, so the colour can be left
        # alone and only the alpha moved.
        brow = receiving.Brow(eye)
        data = bytearray(image.constBits())
        stride = image.bytesPerLine()
        for y in range(height):
            source_y = (top + y) / scale
            row = y * stride
            for x in range(width):
                index = row + x * 4
                if data[index + 3] == 0:
                    continue
                shadow = brow.shadow((left + x) / scale, source_y)
                if shadow >= 1.0:
                    continue
                data[index + 3] = int(data[index + 3] * shadow)
        image = QImage(
            bytes(data), width, height, stride, QImage.Format_ARGB32
        ).copy()

        offset = QPointF(left, top)
        self._mask_cache[key] = (image, offset, reach)
        return image, offset


    def _nasal_cavity(self) -> Optional[receiving.Nasal]:
        """The nasal cavity, in the artwork's own pixels.

        The cavity is worked out from the artwork and kept as a derived
        asset, so this is a load rather than a calculation. The seed
        is the aperture's centre, which is inside the cavity.
        """
        if self._nasal is not None:
            return self._nasal or None

        aperture = self._geometry.regions.get("nasal_aperture")
        if aperture is None:
            self._nasal = False
            return None
        (cx, cy), (_rx, _ry) = aperture.points
        cavity = receiving.load_nasal_cavity(
            self.image(), (int(cx), int(cy))
        )
        self._nasal = cavity if cavity is not None else False
        return cavity

    def _nasal_layer(
        self, scale: float
    ) -> Optional[tuple[QImage, QPointF, receiving.Nasal]]:
        """The nasal cavity's own surfaces, at the window's size.

        The opening and the lip just inside it. The bridge of the nose
        above the opening is solid bronze, and it is not in the mask,
        so no light can get through it.
        """
        key = ("nasal", round(scale, 4))
        cached = self._mask_cache.get(key)
        if cached is not None:
            return cached

        cavity = self._nasal_cavity()
        if cavity is None:
            self._mask_cache[key] = None
            return None
        source = cavity.mask
        if source.isNull():
            self._mask_cache[key] = None
            return None
        width = max(1, int(round(source.width() * scale)))
        height = max(1, int(round(source.height() * scale)))
        mask = source.scaled(
            width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
        )
        x0, y0, _x1, _y1 = cavity.box
        offset = QPointF(x0 * scale, y0 * scale)
        self._mask_cache[key] = (mask, offset, cavity)
        return mask, offset, cavity

    def _nasal_reach(self, cavity: receiving.Nasal, scale: float) -> float:
        """How far the light reaches down the cavity.

        The light comes down the sinuses and pools in the cavity, so it
        does not carry as far as the eye's own light does - and a reach
        that was too long would have each eye filling the whole cavity,
        which is the same as averaging the two channels into one
        colour.

        It does have to be long enough to reach the bottom of the
        chamber it is filling, though: the nostrils are a long way
        down from where the sinus opens into the cavity, and a reach
        that stopped short of them left the lower half of the cavity
        dark and the two colours only in the top of it.
        """
        box = cavity.box
        span = max(box[2] - box[0], box[3] - box[1]) * scale
        return max(1.0, span * 0.85)

    def _nasal_chamber(
        self, eye: str, scale: float, mask: QImage, cavity: receiving.Nasal
    ) -> Optional[QImage]:
        """The chamber of the cavity that one eye can light.

        The septum is a blade of bone standing in the middle of the
        nasal cavity, and the light does not come through it. So what
        the left eye throws fills the left chamber and the right eye's
        fills the right one, and where the two can both reach - the
        open wedge above the blade - they mix.

        The blade is traced from the artwork: it is the gap in the
        cavity's opening, and the light is stopped across it. Its
        shadow deepens as it goes down the cavity, so the two chambers
        are clear of each other lower down and joined at the top.

        The chamber is worked out once per eye and size and kept: it
        does not change from one frame to the next.
        """
        key = ("nasal-chamber", eye, round(scale, 4))
        cached = self._mask_cache.get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        if not cavity.septum:
            self._mask_cache[key] = None
            return None

        rows = {row: (first, last) for row, first, last in cavity.septum}
        top = cavity.septum[0][0]
        last_blade = cavity.septum[-1][1:]

        width = mask.width()
        height = mask.height()
        box_left = cavity.box[0]
        alpha = bytearray(b"\xff" * (width * height))

        for wy in range(height):
            # The window row, back to the artwork's own row.
            ay = cavity.box[1] + (int(wy / scale) if scale else 0)
            blade = rows.get(ay)
            if blade is None:
                # Below the blade's trace it carries on into the
                # nostrils, so the last one traced is used.
                if ay <= top:
                    continue
                blade = last_blade
            strength = min(
                1.0, max(0.0, (ay - top) / SEPTUM_RAMP)
            ) * SEPTUM_SHADOW
            if strength <= 0.0:
                continue
            first = (blade[0] - box_left) * scale
            last = (blade[1] - box_left) * scale
            for wx in range(width):
                if eye == "left":
                    # The shadow falls on the far side of the blade.
                    if wx <= first:
                        share = 1.0
                    elif wx >= last:
                        share = 1.0 - strength
                    else:
                        span = (last - first) or 1.0
                        share = 1.0 - ((wx - first) / span) * strength
                else:
                    if wx <= first:
                        share = 1.0 - strength
                    elif wx >= last:
                        share = 1.0
                    else:
                        span = (last - first) or 1.0
                        share = (1.0 - strength) + ((wx - first) / span) * strength
                index = wy * width + wx
                alpha[index] = int(alpha[index] * share)

        chamber = QImage(
            bytes(alpha), width, height, width, QImage.Format_Alpha8
        ).copy()
        self._mask_cache[key] = chamber
        return chamber

    def _nasal_falloff(
        self, eye: str, scale: float
    ) -> Optional[tuple[QImage, QPointF]]:
        """How one eye's light falls through the cavity.

        The shape of the falloff does not change from one frame to the
        next - only the colour it is drawn in does - so it is worked
        out once per eye and size and kept. The falloff is the
        light's own reach, cut to the cavity's own surfaces and to the
        chamber the septum leaves it, so that nothing can be lit
        outside them.
        """
        key = ("nasal-falloff", eye, round(scale, 4))
        cached = self._mask_cache.get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        layer = self._nasal_layer(scale)
        if layer is None:
            self._mask_cache[key] = None
            return None
        mask, offset, cavity = layer
        source = cavity.left if eye == "left" else cavity.right

        image = QImage(mask.size(), QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        gradient = QRadialGradient(
            QPointF(source[0] * scale, source[1] * scale) - offset,
            self._nasal_reach(cavity, scale),
        )
        gradient.setColorAt(0.0, QColor(255, 255, 255, 255))
        gradient.setColorAt(0.45, QColor(255, 255, 255, 170))
        gradient.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter = QPainter(image)
        painter.fillRect(image.rect(), QBrush(gradient))
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, mask)
        chamber = self._nasal_chamber(eye, scale, mask, cavity)
        if chamber is not None:
            painter.drawImage(0, 0, chamber)
        painter.end()

        self._mask_cache[key] = (image, offset)
        return image, offset

    def _paint_nasal_light(
        self,
        painter: QPainter,
        scale: float,
        left: EyeLight,
        right: EyeLight,
        glow: float,
        nasal: float = 1.0,
    ) -> None:
        """The nasal cavity: lit by the two eyes, through the sinuses.

        The cavity is not an emitter. It is a hole in the skull between
        the two eye chambers, and the light that fills it comes down
        the sinuses from the eyes: the O's light down the left passage
        and the S's down the right one.

        So each eye's light arrives on its own side of the cavity, and
        where the two reach the same place they mix. Nothing comes out
        of the cavity into the bronze of the bridge: the light is
        inside the hole, and the mask keeps it there.

        The colours are the eyes' own - the colour of the light each
        one is throwing - and there is no nasal mapping of its own and
        no delay: what the cavity shows at any moment is what the eyes
        are throwing at that moment.

        ``nasal`` is how much of that light reaches the hole at all.
        It is not a light of its own, so it cannot change the cavity's
        shape or its colours - only how much of the eyes' light it
        keeps. Zero puts the cavity out, and the nose goes back to
        being a dark hole in the face.
        """
        if nasal <= 0.002:
            return
        layer = self._nasal_layer(scale)
        if layer is None:
            return
        _mask, offset, _cavity = layer

        painter.save()
        painter.setCompositionMode(QPainter.CompositionMode_Plus)

        for eye, light in (("left", left), ("right", right)):
            if light.level <= 0.002:
                continue
            colour = self._eye_colour(eye, light)
            strength = (
                light.level * glow * nasal * NOSE_STRENGTH * SINUS_TRANSMISSION
            )
            if strength <= 0.002:
                continue
            falloff = self._nasal_falloff(eye, scale)
            if falloff is None:
                continue
            shape, place = falloff
            painter.drawImage(
                place,
                self._tint(
                    f"nasal-{eye}", shape,
                    _alpha(colour, int(255 * strength)),
                ),
            )

        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        painter.restore()

    # ---- Feedback --------------------------------------------------------

    def paint_glow(
        self,
        painter: QPainter,
        region: Region,
        scale: float,
        strength: float = 1.0,
    ) -> None:
        """Paint a soft amber glow over a region.

        ``strength`` runs 0..1: a faint wash for hover, brighter for a
        pressed control.
        """
        if strength <= 0:
            return
        path = region_path(region, scale)
        box = path.boundingRect()
        if box.isEmpty():
            return

        radius = max(box.width(), box.height()) * 0.75
        centre = box.center()
        gradient = QRadialGradient(centre, max(radius, 1.0))
        alpha = int(min(1.0, strength) * 120)
        gradient.setColorAt(0.0, QColor(255, 186, 74, alpha))
        gradient.setColorAt(0.55, QColor(255, 150, 40, int(alpha * 0.45)))
        gradient.setColorAt(1.0, QColor(255, 140, 30, 0))

        painter.save()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawPath(path)
        painter.restore()

    def paint_note_glow(
        self,
        painter: QPainter,
        region: Region,
        scale: float,
        colour: tuple[float, float, float],
        strength: float = 1.0,
    ) -> None:
        """Paint a soft light over the forehead's note, and keep it in.

        The light is **clipped to the note's own engraving**, so that
        it cannot spill onto the forehead's runes or the knotwork
        around them: the note is lit, and nothing else is.

        The colour is the relic's own, so the accent is the colour of
        the look the relic is wearing.
        """
        if strength <= 0:
            return
        path = region_path(region, scale)
        box = path.boundingRect()
        if box.isEmpty():
            return

        red, green, blue = colour
        centre = box.center()
        radius = max(box.width(), box.height()) * 0.5
        gradient = QRadialGradient(centre, max(radius, 1.0))
        alpha = int(min(1.0, strength) * 150)

        def tint(opacity: int) -> QColor:
            return QColor(
                int(red * 255), int(green * 255), int(blue * 255), opacity
            )

        gradient.setColorAt(0.0, tint(alpha))
        gradient.setColorAt(0.6, tint(int(alpha * 0.35)))
        gradient.setColorAt(1.0, tint(0))

        painter.save()
        painter.setPen(Qt.NoPen)
        painter.setClipPath(path)
        painter.setBrush(QBrush(gradient))
        painter.drawPath(path)
        painter.restore()

    # ---- The heart --------------------------------------------------------

    def paint_heart(
        self,
        painter: QPainter,
        scale: float,
        emerge: float = 0.0,
        lit: float = 0.0,
        pulse: float = 0.0,
        darken: float = 0.0,
    ) -> None:
        """The bronze heart in the nasal cavity.

        ``emerge`` is how far the heart has come out of the cavity, from
        0 to 1.  ``lit`` is how far it has turned towards being marked
        - 0 is the unmarked heart and 1 the marked one - and ``pulse``
        is the confirmation pulse that follows marking it.  ``darken``
        is how much the skull itself is darkened, so that the heart
        sits in the same light as the rest of the face.

        The heart is painted the way the relic's light is painted: the
        shadow it casts, then the artwork, then the light coming out
        of its recess, the light the metal throws back, and the
        highlight along its upper bevels.  The gem goes on last: it is
        the current track's status, and it stays visible whichever
        state the heart is in.
        """
        layers = self._heart_layers(scale)
        if layers is None:
            return
        artwork, recess, metal, edge, shadow = layers

        size = heart.HEART_SIZE * scale
        centre_x, centre_y = heart.heart_centre(emerge)
        cx = centre_x * scale
        cy = centre_y * scale
        zoom = heart.heart_scale(emerge)
        rotation = heart.heart_rotation(emerge)

        # How much of the recess's light is showing.  The pulse swells
        # it for a moment when the heart is marked, and pulls it in
        # for a moment when it is unmarked, so that either way the
        # click is answered.  It only shows at all once the heart is
        # out of the cavity.
        strength = (
            HEART_EMISSION_LIT * lit + HEART_EMISSION_DARK * (1.0 - lit)
        )
        strength *= emerge
        strength += pulse * HEART_PULSE_SHARE * emerge

        # 1. The shadow the heart casts on the cavity.  It follows the
        #    heart, and it spreads and softens as the heart comes out,
        #    because a thing further from the surface throws a wider
        #    and less certain shadow.
        self._paint_heart_shadow(
            painter, scale, cx, cy, size, zoom, rotation, emerge, shadow
        )

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(rotation)
        painter.scale(zoom, zoom)

        # 2. The artwork.
        painter.drawImage(QPointF(-size / 2.0, -size / 2.0), artwork)

        # 3. The skull's own darkness, so that the heart is in the same
        #    light as the face it is hiding in.
        if darken > 0.002:
            painter.drawImage(
                QPointF(-size / 2.0, -size / 2.0),
                self._tint(
                    "heart-grade", artwork,
                    QColor(*self._palette.heart_darken, int(255 * min(1.0, darken))),
                ),
            )

        painter.setCompositionMode(QPainter.CompositionMode_Plus)

        # 4. The light coming out of the recess.  The mask keeps it in
        #    the recess, so the metal does not emit.
        if strength > 0.002:
            painter.drawImage(
                QPointF(-size / 2.0, -size / 2.0),
                self._tint(
                    "heart-emission", recess,
                    _alpha(
                        QColor(*self._palette.heart_core),
                        int(255 * min(1.0, strength)),
                    ),
                ),
            )

        # 5. The light the metal throws back.  A pulse going the other
        #    way takes it away for a moment, so that a click is
        #    answered either way.
        painter.drawImage(
            QPointF(-size / 2.0, -size / 2.0),
            self._tint(
                "heart-metal", metal,
                _alpha(
                    QColor(*self._palette.heart_reflection),
                    int(
                        255 * HEART_REFLECTION_SHARE
                        * (1.0 + max(0.0, pulse))
                    ),
                ),
            ),
        )

        # 6. The highlight along the upper bevels.  It is what tells
        #    the heart apart from the skull behind it.
        if edge is not None:
            painter.drawImage(
                QPointF(-size / 2.0, -size / 2.0),
                self._tint(
                    "heart-bevel", edge,
                    _alpha(
                        QColor(*self._palette.heart_bevel),
                        int(255 * HEART_BEVEL_SHARE),
                    ),
                ),
            )

        painter.restore()

        # 7. The gem, over everything.  It is small, and it is what
        #    says whether the track is a favourite.
        gem_x, gem_y = heart.gem_centre()
        gemstone.draw_gem(
            painter,
            QPointF(gem_x * scale, gem_y * scale),
            heart.GEM_RADIUS * scale,
            lit=lit,
            pulse=pulse,
        )

    def _paint_heart_shadow(
        self,
        painter: QPainter,
        scale: float,
        cx: float,
        cy: float,
        size: float,
        zoom: float,
        rotation: float,
        emerge: float,
        shadow: Optional[QImage],
    ) -> None:
        """The shadow the heart casts on the cavity.

        The shadow is the heart's own shape, softened and set a little
        below it, so that it reads as the shadow of that thing rather
        than as a disc drawn in the nose.  It is drawn on the same
        rotation as the heart, and it grows and fades in with the
        emergence, so that it arrives with the heart rather than
        appearing under it.

        It is kept inside the nose, so that it cannot leave a dark
        blotch on the face.
        """
        if shadow is None or emerge <= 0.002:
            return
        # A shadow that is cast further away is wider and fainter, so
        # it spreads as the heart comes out.
        spread = 1.0 + HEART_SHADOW_SPREAD * emerge
        alpha = int(
            HEART_SHADOW_ALPHA * 255 * emerge * (1.0 - 0.35 * emerge)
        )
        if alpha <= 2:
            return

        painter.save()
        # The nose, and no further.
        path = QPainterPath()
        path.addEllipse(
            QPointF(
                heart.SHADOW_CENTRE[0] * scale,
                heart.SHADOW_CENTRE[1] * scale,
            ),
            heart.SHADOW_RADII[0] * scale,
            heart.SHADOW_RADII[1] * scale,
        )
        painter.setClipPath(path)

        # The shadow sits under the heart, a little lower than it and
        # a little larger, so that it shows below the heart's edge.
        painter.translate(cx, cy + size * HEART_SHADOW_DROP * zoom)
        painter.rotate(rotation)
        painter.scale(zoom * spread, zoom * spread)
        painter.drawImage(
            QPointF(-size / 2.0, -size / 2.0),
            self._tint("heart-shadow", shadow, QColor(*self._palette.heart_shadow, alpha)),
        )
        painter.restore()

    def _heart_layers(self, scale: float) -> Optional[tuple]:
        """The heart's own layers, at the current size.

        The artwork, the mask of the light in its recess, the mask of
        the metal around it and the highlight along its upper edge are
        all built once for each size, and are only tinted afterwards.
        """
        key = ("heart", round(scale, 4))
        cached = self._heart_cache.get(key)
        if cached is not None:
            return None if cached is False else cached  # type: ignore[return-value]
        layers = self._build_heart_layers(scale)
        self._heart_cache[key] = False if layers is None else layers
        return layers

    def _build_heart_layers(self, scale: float) -> Optional[tuple]:
        """Build the heart's layers at the current size."""
        artwork = assets.load_heart_artwork()
        recess = assets.load_heart_emission()
        if artwork is None or recess is None:
            return None
        size = max(1, int(round(heart.HEART_SIZE * scale)))
        art = artwork.scaled(
            size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
        )
        glow = recess.scaled(
            size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
        )
        # The bevel is a nicety, not a necessity: a heart without it
        # still draws, it just has no highlight along its top.
        bevel = assets.load_heart_bevel()
        edge = None
        if bevel is not None:
            edge = bevel.scaled(
                size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
            )

        # The shadow: the heart's own outline, softened. It is a
        # nicety too - a heart without it still draws.
        #
        # The softening is done here, at the size the shadow is
        # actually drawn, rather than at the artwork's own size. A
        # blur applied to the artwork would be scaled away to nothing
        # by the time it reached the screen, and the shadow's edge
        # would be as sharp as the heart's.
        silhouette = assets.load_heart_silhouette()
        shadow = None
        if silhouette is not None:
            small = silhouette.scaled(
                max(1, size // HEART_SHADOW_BLUR),
                max(1, size // HEART_SHADOW_BLUR),
                Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
            )
            shadow = small.scaled(
                size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
            ).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

        # The metal: everything the heart has, less the recess in the
        # middle of it.  The light the metal throws back is only
        # reflected off the frame.
        metal = QImage(size, size, QImage.Format.Format_ARGB32)
        metal.fill(Qt.transparent)
        painter = QPainter(metal)
        painter.drawImage(0, 0, art)
        painter.setCompositionMode(QPainter.CompositionMode_DestinationOut)
        painter.drawImage(0, 0, glow)
        painter.end()

        return (art, glow, metal, edge, shadow)

    def paint_region_outline(
        self,
        painter: QPainter,
        region: Region,
        scale: float,
        color: QColor,
        width: float = 1.5,
        dashed: bool = False,
        label: Optional[str] = None,
    ) -> None:
        """Outline a region - used by the debug overlay."""
        path = region_path(region, scale)
        pen = QPen(color)
        pen.setWidthF(width)
        if dashed:
            pen.setStyle(Qt.DashLine)
            pen.setDashPattern([4, 3])
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

        if label:
            box = path.boundingRect()
            painter.setPen(QPen(color))
            painter.drawText(
                QRectF(box.left(), box.top() - 16, 220, 16),
                Qt.AlignLeft | Qt.AlignVCenter,
                label,
            )


def _expanded(
    path: QPainterPath, grow: float, top: float, bottom: float
) -> QPainterPath:
    """A path grown vertically and horizontally, for the glow halo."""
    box = path.boundingRect()
    out = QPainterPath()
    out.addRoundedRect(
        QRectF(
            box.left() - grow,
            max(box.top() - grow * 0.5, top - grow),
            box.width() + grow * 2,
            (bottom - top) + grow,
        ),
        6.0 + grow,
        6.0 + grow,
    )
    return out
