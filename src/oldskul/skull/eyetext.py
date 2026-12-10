"""Live text for the Skull Relic's eyes.

The artwork carries no text of its own, so the interface draws it:

* a scrolling title follows a curve inside the O, clipped to the
  socket's dark recess so the text never bleeds onto the bronze;
* the playback readouts sit in the black pockets of the S - the slot
  between its arms and the cavity under its middle arm.

The look follows the reference artwork: saturated amber lettering with
a soft halo, on black. The artwork's own recesses are dark bronze
rather than black, so the readouts get a soft dark panel behind them
to give the same contrast.

Everything is sized in **source-image pixels** so the text scales with
the artwork, exactly like the geometry in ``skull_layout.json``.
"""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
    QRadialGradient,
)

#: Font sizes, in source-image pixels.
MARQUEE_FONT_PX = 34
TIME_FONT_PX = 34
FORMAT_FONT_PX = 30
STEREO_FONT_PX = 24

#: The reference's palette: saturated amber on black.
TEXT_AMBER = QColor(255, 172, 56)
TEXT_LABEL = QColor(255, 152, 40)
GLOW_AMBER = QColor(255, 126, 12, 170)

#: The halo's width, as a fraction of the font's pixel size. It has
#: to be wide enough to survive scaling down to the skull's smallest
#: window, or the lettering turns into a thin, hollow line.
GLOW_RATIO = 0.2

#: Typefaces, best first. The reference's lettering is a squarish
#: technical face; Bahnschrift is the closest thing Windows ships.
FONT_FAMILIES = ("Bahnschrift", "Consolas")

#: How fast the marquee scrolls, in source-image pixels per second.
MARQUEE_SPEED = 18.0

#: The dark eye-patch the title rides in: how far it reaches above the
#: text's baseline, and how far below it, in source-image pixels. The
#: reference has the title running along the bottom edge of a dark
#: strip that reaches well out past the socket's pupil.
MARQUEE_BAND_ABOVE = 46
MARQUEE_BAND_BELOW = 6

#: The eye-patch's colours.
MARQUEE_BACKING = QColor(12, 8, 5)
MARQUEE_BORDER = QColor(255, 168, 60)

_families: Optional[set[str]] = None

#: The interface's fonts, by pixel size. Building a QFont means asking
#: the font database for a family, which is not free, and the same few
#: sizes are asked for on every frame.
_font_cache: dict[tuple[int, bool], QFont] = {}

#: Glyph outlines, by (character, font). Turning a character into an
#: outline is the most expensive thing the interface does per frame, and
#: the same handful of characters are asked for over and over.
_glyph_cache: dict[tuple[str, str], QPainterPath] = {}

#: Whole lines of text, by (text, font). The readouts change once a
#: second, so their outlines are worth keeping - but not forever, so
#: the cache is emptied when it grows past a reasonable size.
_text_cache: dict[tuple[str, str], QPainterPath] = {}

#: How many lines of text to keep before starting again.
TEXT_CACHE_LIMIT = 64

#: The halo around an outline, by (outline, halo width).
#:
#: Stroking an outline is the most expensive thing the interface does
#: per frame. The marquee draws two dozen glyphs a frame, and each
#: one was having its halo stroked afresh - the stroke is a path
#: operation, not a fill, and it costs several times what a fill
#: does.
#:
#: The halo depends on nothing but the outline and the width of the
#: stroke, so it is worked out once and then filled like any other
#: shape. The result is the same halo, drawn several times faster.
_halo_cache: dict[tuple, QPainterPath] = {}

#: How many halos to keep before starting again.
HALO_CACHE_LIMIT = 512


def _available_families() -> set[str]:
    """The font families this machine has, cached."""
    global _families
    if _families is None:
        try:
            _families = set(QFontDatabase.families())
        except Exception:  # pragma: no cover - no font database
            _families = set()
    return _families


def pick_font(pixel_size: int, bold: bool = True) -> QFont:
    """The interface's typeface at a given pixel size."""
    key = (max(6, int(pixel_size)), bool(bold))
    cached = _font_cache.get(key)
    if cached is not None:
        return QFont(cached)

    families = _available_families()
    family = next(
        (name for name in FONT_FAMILIES if name in families), FONT_FAMILIES[-1]
    )
    font = QFont(family)
    font.setBold(bold)
    font.setPixelSize(key[0])
    _font_cache[key] = QFont(font)
    return font


def glyph_path(character: str, font: QFont) -> QPainterPath:
    """A character's outline, with its baseline at the origin.

    The outline is cached, because building one from a font is far more
    expensive than drawing it.
    """
    key = (character, font.key())
    cached = _glyph_cache.get(key)
    if cached is not None:
        return QPainterPath(cached)

    path = QPainterPath()
    path.addText(QPointF(0.0, 0.0), font, character)
    _glyph_cache[key] = QPainterPath(path)
    return path


def text_path(text: str, font: QFont) -> QPainterPath:
    """A line of text as an outline, with its baseline at the origin."""
    key = (text, font.key())
    cached = _text_cache.get(key)
    if cached is not None:
        return QPainterPath(cached)

    path = QPainterPath()
    path.addText(QPointF(0.0, 0.0), font, text)
    if len(_text_cache) >= TEXT_CACHE_LIMIT:
        _text_cache.clear()
    _text_cache[key] = QPainterPath(path)
    return path


def halo_path(
    path: QPainterPath, key: tuple, glow_width: float
) -> QPainterPath:
    """The halo around an outline, worked out once and then kept.

    ``key`` says which outline this is - the character and its font for
    a glyph - so that the same outline always finds the same halo.

    The halo is the outline stroked with a round pen, and it is filled
    rather than stroked: the fill of a shape is several times cheaper
    than the stroke of one, and this happens for every glyph on the
    marquee on every frame.
    """
    cache_key = (key, round(glow_width, 3))
    cached = _halo_cache.get(cache_key)
    if cached is not None:
        return cached

    stroker = QPainterPathStroker()
    stroker.setWidth(glow_width)
    stroker.setCapStyle(Qt.RoundCap)
    stroker.setJoinStyle(Qt.RoundJoin)
    halo = stroker.createStroke(path)

    if len(_halo_cache) >= HALO_CACHE_LIMIT:
        _halo_cache.clear()
    _halo_cache[cache_key] = halo
    return halo


class ArcPath:
    """An elliptical arc, addressed by distance travelled along it.

    The arc runs from ``start_deg`` for ``span_deg``; a negative span
    sweeps clockwise in the image's y-down space, which is how the
    marquee reads left to right along the bottom of a curve.
    """

    def __init__(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        start_deg: float,
        span_deg: float,
        samples: int = 720,
    ) -> None:
        self.cx = float(cx)
        self.cy = float(cy)
        self.rx = float(rx)
        self.ry = float(ry)
        self.start_deg = float(start_deg)
        self.span_deg = float(span_deg)

        self._angles: list[float] = []
        self._lengths: list[float] = []
        step = self.span_deg / max(1, samples)
        total = 0.0
        x, y = self._point(self.start_deg)
        self._angles.append(self.start_deg)
        self._lengths.append(0.0)
        for index in range(1, samples + 1):
            angle = self.start_deg + step * index
            nx, ny = self._point(angle)
            total += math.hypot(nx - x, ny - y)
            self._angles.append(angle)
            self._lengths.append(total)
            x, y = nx, ny
        self.length = total

    def _point(self, angle_deg: float) -> tuple[float, float]:
        angle = math.radians(angle_deg)
        return (
            self.cx + self.rx * math.cos(angle),
            self.cy + self.ry * math.sin(angle),
        )

    def _scaled_point(
        self, angle_deg: float, rx: float, ry: float
    ) -> QPointF:
        angle = math.radians(angle_deg)
        return QPointF(
            self.cx + rx * math.cos(angle),
            self.cy + ry * math.sin(angle),
        )

    def band_polygon(
        self, above: float, below: float, steps: int = 48
    ) -> "QPolygonF":
        """A ribbon around the arc.

        ``above`` is how far the ribbon reaches towards the curve's
        centre and ``below`` how far it reaches away from it, in the
        same units as the arc. It is the dark shape the title rides
        in.
        """
        points = []
        for index in range(steps + 1):
            angle = self.start_deg + self.span_deg * index / steps
            points.append(
                self._scaled_point(angle, self.rx - above, self.ry - above)
            )
        for index in range(steps + 1):
            angle = self.start_deg + self.span_deg * (1 - index / steps)
            points.append(
                self._scaled_point(angle, self.rx + below, self.ry + below)
            )
        return QPolygonF(points)

    def at(self, distance: float) -> Optional[tuple[float, float, float]]:
        """``(x, y, tangent_degrees)`` at ``distance`` along the arc.

        ``None`` outside the arc - the caller simply skips the glyph.
        """
        if distance < 0.0 or distance > self.length:
            return None

        low, high = 0, len(self._lengths) - 1
        while low < high:
            mid = (low + high) // 2
            if self._lengths[mid] < distance:
                low = mid + 1
            else:
                high = mid

        if low == 0:
            angle = self._angles[0]
        else:
            before, after = self._lengths[low - 1], self._lengths[low]
            span = after - before
            fraction = 0.0 if span <= 0 else (distance - before) / span
            angle = self._angles[low - 1] + fraction * (
                self._angles[low] - self._angles[low - 1]
            )

        x, y = self._point(angle)
        sign = 1.0 if self.span_deg >= 0 else -1.0
        radians = math.radians(angle)
        tangent_x = -self.rx * math.sin(radians) * sign
        tangent_y = self.ry * math.cos(radians) * sign
        return (x, y, math.degrees(math.atan2(tangent_y, tangent_x)))

    def extended_at(
        self, distance: float
    ) -> Optional[tuple[float, float, float]]:
        """A point on the arc, continued backwards past its start.

        :meth:`at` refuses a distance outside the arc. This one keeps
        going backwards, which is what a lead-in needs: the strip then
        follows the curve all the way to its end instead of cutting
        across it.
        """
        if distance > self.length:
            return None
        if distance >= 0.0:
            return self.at(distance)
        radius = (self.rx + self.ry) / 2.0
        # A negative distance is *before* the start. The arc may sweep
        # in either direction, so the sign of the travel decides which
        # way "before" is.
        direction = 1.0 if self.span_deg >= 0 else -1.0
        angle = self.start_deg + direction * math.degrees(
            distance / max(radius, 1.0)
        )
        x, y = self._point(angle)
        sign = 1.0 if self.span_deg >= 0 else -1.0
        radians = math.radians(angle)
        tangent_x = -self.rx * math.sin(radians) * sign
        tangent_y = self.ry * math.cos(radians) * sign
        return (x, y, math.degrees(math.atan2(tangent_y, tangent_x)))


def eye_patch_path(
    path: ArcPath,
    thickness: float,
    bulge: float = 10.0,
    lead: float = 0.0,
    below: float = 6.0,
) -> QPainterPath:
    """The dark strip the title rides in.

    The strip follows the curve the title runs along: its lower edge is
    the curve itself, and its upper edge is the same curve offset
    towards the curve's centre, so the band is the same width all the
    way along.

    The strip reaches out past the socket's pupil on both sides, so it
    reads as an eye-patch laid across the eye rather than as text in a
    hole - and because it is a strip and not a filled shape, the upper
    part of the pupil is still visible above it.

    ``below`` is how far the strip extends past the curve, so the
    glyphs' feet are not clipped by its lower edge.
    """
    start = path.extended_at(-lead)
    end = path.at(path.length)
    if start is None or end is None:
        return QPainterPath()

    steps = 48
    samples: list[tuple[float, float]] = []

    # The strip reaches a little before the curve's start, following
    # the curve to get there. The first glyph is tilted with the curve,
    # so its corner stands out past the baseline - without the lead-in
    # it would be clipped.
    for index in range(steps + 1):
        spot = path.extended_at(-lead + (path.length + lead) * index / steps)
        if spot is not None:
            samples.append((spot[0], spot[1]))

    def offset(point: tuple[float, float], amount: float):
        """Move a point towards the curve's centre by ``amount``."""
        dx = path.cx - point[0]
        dy = path.cy - point[1]
        length = math.hypot(dx, dy) or 1.0
        return (
            point[0] + dx / length * amount,
            point[1] + dy / length * amount,
        )

    lower = [offset(point, -below) for point in samples]
    upper = [offset(point, thickness) for point in samples]

    def cap_control(point: tuple[float, float], tangent_deg: float):
        """The control point that rounds a cap off.

        The cap is pushed *along* the curve, not outwards from it, so
        it carries on from the edge it starts on and turns smoothly
        into the other one. A cap that bulged outwards instead would
        leave a sharp corner where it meets the upper edge.
        """
        return (
            point[0] + math.cos(math.radians(tangent_deg)) * bulge,
            point[1] + math.sin(math.radians(tangent_deg)) * bulge,
        )

    out = QPainterPath()
    out.moveTo(lower[0][0], lower[0][1])
    for point in lower[1:]:
        out.lineTo(point[0], point[1])

    # The two ends are rounded off, so the strip reads as a shape
    # rather than a cut-out.
    right = cap_control(lower[-1], end[2])
    out.quadTo(right[0], right[1], upper[-1][0], upper[-1][1])
    for point in reversed(upper[:-1]):
        out.lineTo(point[0], point[1])
    left = cap_control(lower[0], start[2] + 180.0)
    # ``start`` is the lead-in's point, whose tangent points along the
    # curve; the cap has to reach back past it.
    out.quadTo(left[0], left[1], lower[0][0], lower[0][1])
    out.closeSubpath()
    return out


# ---- Drawing --------------------------------------------------------------


def _paint_path(
    painter: QPainter,
    path: QPainterPath,
    colour: QColor,
    glow: QColor,
    glow_width: float,
    halo: Optional[QPainterPath] = None,
) -> None:
    """Fill a glyph outline in ``colour`` over a soft ``glow`` halo.

    ``halo`` is the halo already worked out - see :func:`halo_path`. It
    is filled rather than stroked, which is several times cheaper and
    looks the same.
    """
    painter.save()
    if halo is not None:
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawPath(halo)
    else:
        painter.setPen(
            QPen(glow, glow_width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        )
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(colour))
    painter.drawPath(path)
    painter.restore()


def draw_glowing_text(
    painter: QPainter,
    text: str,
    x: float,
    baseline: float,
    font: QFont,
    colour: QColor = TEXT_AMBER,
    glow: QColor = GLOW_AMBER,
    glow_width: float = 1.3,
) -> None:
    """Draw one line of text with a soft amber halo."""
    if not text:
        return
    path = text_path(text, font)
    if path.isEmpty():
        return
    painter.save()
    painter.translate(x, baseline)
    _paint_path(
        painter,
        path,
        colour,
        glow,
        glow_width,
        halo_path(path, (text, font.key()), glow_width),
    )
    painter.restore()


def draw_backing(painter: QPainter, box: QRectF, padding: float = 4.0) -> None:
    """A soft dark recess behind a readout.

    The reference's eyes are black behind the amber lettering; the
    artwork's own letterforms are bright bronze. A soft-edged pool of
    darkness gives the same contrast without a visible box - and it
    has to be nearly opaque at its centre, or the bronze shows
    through as a grey smear.
    """
    if box.isEmpty():
        return
    centre = box.center()
    radius = max(box.width(), box.height()) * 0.5 + padding * 2.0
    gradient = QRadialGradient(centre, max(radius, 1.0))
    gradient.setColorAt(0.0, QColor(0, 0, 0, 248))
    gradient.setColorAt(0.55, QColor(0, 0, 0, 210))
    gradient.setColorAt(1.0, QColor(0, 0, 0, 0))
    painter.save()
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(gradient))
    painter.drawEllipse(box.adjusted(-padding * 2.0, -padding * 1.4,
                                    padding * 2.0, padding * 1.4))
    painter.restore()


class TextRun:
    """A title, ready to be drawn.

    A title's advances, outlines and halos do not change while it
    scrolls, so they are worked out once and then used on every frame.
    Without this, every frame asked the font for the width of every
    character, looked every character up in the glyph cache and looked
    every halo up again - and the marquee puts two dozen characters on
    the arc at a time.
    """

    __slots__ = (
        "text", "advance", "period", "glow_width", "advances", "glyphs",
        "halos",
    )

    def __init__(
        self,
        text: str,
        font: QFont,
        glow_width: float,
        gap: float,
    ) -> None:
        metrics = QFontMetricsF(font)
        self.text = text
        self.advance = metrics.horizontalAdvance(text)
        self.period = self.advance + gap
        self.glow_width = glow_width
        self.advances = [metrics.horizontalAdvance(c) for c in text]
        self.glyphs = [glyph_path(c, font) for c in text]
        key = font.key()
        self.halos = [
            halo_path(glyph, (character, key), glow_width)
            for character, glyph in zip(text, self.glyphs)
        ]


#: Ready-to-draw titles, by (text, font, halo width, gap).
#:
#: A title is asked for once a track, and its run is kept so that the
#: frames that follow only have to draw it. The cache is emptied when
#: it grows past a reasonable size.
_run_cache: dict[tuple, TextRun] = {}

#: How many titles to keep before starting again.
RUN_CACHE_LIMIT = 8


def text_run(
    text: str, font: QFont, glow_width: float, gap: float
) -> TextRun:
    """A title, ready to be drawn."""
    key = (text, font.key(), round(glow_width, 3), round(gap, 3))
    cached = _run_cache.get(key)
    if cached is not None:
        return cached

    run = TextRun(text, font, glow_width, gap)
    if len(_run_cache) >= RUN_CACHE_LIMIT:
        _run_cache.clear()
    _run_cache[key] = run
    return run


def draw_text_along_path(
    painter: QPainter,
    text: str,
    path: ArcPath,
    offset: float,
    font: QFont,
    colour: QColor = TEXT_AMBER,
    glow: QColor = GLOW_AMBER,
    glow_width: float = 1.3,
) -> None:
    """Draw ``text`` along ``path``, its first glyph at ``offset``.

    Each glyph is rotated to the curve's tangent and sits on the path
    as its baseline, so the text follows the curve rather than being
    bent into it.
    """
    if not text:
        return
    run = text_run(text, font, glow_width, 0.0)
    _draw_run(painter, run, path, offset, colour, glow)


def _draw_run(
    painter: QPainter,
    run: TextRun,
    path: ArcPath,
    offset: float,
    colour: QColor,
    glow: QColor,
) -> None:
    """Draw one copy of a title, its first glyph at ``offset``."""
    travelled = 0.0
    for index, advance in enumerate(run.advances):
        spot = path.at(offset + travelled + advance / 2.0)
        if spot is not None:
            x, y, tangent = spot
            glyph = run.glyphs[index]
            if not glyph.isEmpty():
                painter.save()
                painter.translate(x - advance / 2.0, y)
                painter.rotate(tangent)
                _paint_path(
                    painter,
                    glyph,
                    colour,
                    glow,
                    run.glow_width,
                    run.halos[index],
                )
                painter.restore()
        travelled += advance


def draw_marquee(
    painter: QPainter,
    text: str,
    path: ArcPath,
    offset: float,
    font: QFont,
    colour: QColor = TEXT_AMBER,
    glow: QColor = GLOW_AMBER,
    glow_width: float = 1.3,
    gap: float = 0.0,
) -> None:
    """Draw ``text`` sliding along ``path``, repeating as it scrolls.

    Copies of the text tile the whole arc, so the title enters at one
    end and leaves at the other without a visible jump.

    Only the copies that actually reach the arc are drawn. A copy that
    starts before the arc's beginning and one that starts after its end
    have nothing on it, and drawing them anyway costs a look at every
    character of every copy.
    """
    if not text:
        return
    run = text_run(text, font, glow_width, gap)
    period = run.period
    if period <= 0:
        return

    first = math.ceil((0.0 - offset - run.advance) / period)
    last = math.floor((path.length - offset) / period)
    for index in range(first, last + 1):
        _draw_run(
            painter,
            run,
            path,
            offset + index * period,
            colour,
            glow,
        )


def draw_text_in_zone(
    painter: QPainter,
    text: str,
    zone: QRectF,
    font: QFont,
    colour: QColor = TEXT_AMBER,
    glow: QColor = GLOW_AMBER,
    glow_width: float = 1.3,
    align: "Qt.AlignmentFlag" = Qt.AlignCenter,
    padding: float = 0.0,
    backing: bool = True,
) -> None:
    """Draw one line of text inside ``zone``, on a dark recess."""
    if not text:
        return
    metrics = QFontMetricsF(font)
    advance = metrics.horizontalAdvance(text)
    if advance <= 0:
        return

    if align & Qt.AlignHCenter:
        x = zone.center().x() - advance / 2.0
    elif align & Qt.AlignRight:
        x = zone.right() - advance - padding
    else:
        x = zone.left() + padding
    ascent = metrics.ascent()
    descent = metrics.descent()
    baseline = zone.center().y() + (ascent - descent) / 2.0

    if backing:
        draw_backing(
            painter,
            QRectF(
                x - padding,
                baseline - ascent - padding * 0.4,
                advance + 2 * padding,
                ascent + descent + padding * 0.8,
            ),
            padding=max(2.0, padding * 0.6),
        )

    draw_glowing_text(
        painter, text, x, baseline, font, colour, glow, glow_width
    )


# ---- Helpers --------------------------------------------------------------


def fit_font(text: str, font: QFont, width: float, minimum_px: int) -> QFont:
    """Shrink ``font`` until ``text`` fits ``width``.

    Returns the font unchanged when it already fits, or one scaled down
    to ``minimum_px`` - never smaller, because unreadable text is worse
    than clipped text.
    """
    if not text:
        return font
    metrics = QFontMetricsF(font)
    advance = metrics.horizontalAdvance(text)
    if advance <= width or advance <= 0:
        return font
    size = font.pixelSize()
    if size <= 0:
        return font
    scaled = max(minimum_px, int(size * width / advance))
    if scaled >= size:
        return font
    smaller = QFont(font)
    smaller.setPixelSize(scaled)
    return smaller


def format_time(seconds: float) -> str:
    """Seconds as ``m:ss`` or ``h:mm:ss``."""
    if seconds < 0:
        seconds = 0.0
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
