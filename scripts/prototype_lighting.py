"""Developer command: prototype the relic's spectral lighting.

An offline study of how the awakened relic should be lit: the brow and
socket hooding from the awakening prototype, and then light coming out
of the eyes and the nose.

    .\\.venv\\Scripts\\python.exe scripts\\prototype_lighting.py

Several intensities are rendered so the choice can be made before
anything is built. Nothing here touches the player.

**The light is transported, not pasted on.** The eyes' letterforms are
the sources. Every pixel of the skull works out how much light reaches
it, from how far away the sources are, whether the bronze there is
facing the light, and whether the brow is in the way. That is why the
result is not a coloured circle over the artwork: the light has to
travel through the geometry to get anywhere.

**The sources are coloured by frequency.** Each socket is read as a
wheel: the colour runs around the letterform, from the amber of the
bottom of the spectrum through red and magenta and violet and blue to
the teal of the top. It is *interpolated*, not banded, so the socket
reads as a spectrum rather than as a pie chart.

**The amplitudes decide what you see.** A band that is quiet does not
merely get dimmer - it fades out of the picture almost entirely, so
what the eye shows is the music rather than a permanent rainbow. The
two eyes are lit by different spectra, so the left and right sockets do
not show the same colours.

**The spectrum is fixed.** The band levels below are hard-coded, so the
same images come out every time.

**The light sits in the bronze.** A reflection off metal is tinted by
the metal, so the light on the bronze is the spectral colour mixed with
the bronze's own colour. The letterform itself is the one place the
pure colour is used, because that is light leaving, not light arriving.
"""

from __future__ import annotations

import argparse
import math
import sys
from array import array
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QImage,
    QPainter,
    QPainterPath,
)

OUT_DIR = ROOT / "docs" / "images" / "lighting"

#: The width of the prototype, in pixels.
WIDTH = 760

#: The number of frequency bands the spectrum is divided into.
BAND_COUNT = 32

#: How many wedges each eye's letterform is cut into. The colour is
#: interpolated between them, so this is a sampling of the spectrum and
#: not a set of flat sectors.
SEGMENTS = 16

#: How many samples the colour wheel around a socket is resolved at.
WHEEL = 360

#: The fixed example spectrum: the left channel is bass-heavy, the right
#: is weighted to the middle and the top, so the two sockets show
#: visibly different colours.
LEFT_BANDS = (
    0.92, 0.88, 0.84, 0.78, 0.72, 0.66, 0.60, 0.55,
    0.50, 0.46, 0.52, 0.60, 0.68, 0.74, 0.70, 0.62,
    0.55, 0.50, 0.46, 0.44, 0.42, 0.40, 0.38, 0.35,
    0.32, 0.28, 0.24, 0.20, 0.16, 0.12, 0.08, 0.05,
)
RIGHT_BANDS = (
    0.70, 0.66, 0.62, 0.60, 0.58, 0.56, 0.54, 0.52,
    0.50, 0.50, 0.54, 0.58, 0.62, 0.66, 0.70, 0.74,
    0.78, 0.82, 0.80, 0.76, 0.72, 0.70, 0.68, 0.66,
    0.64, 0.62, 0.58, 0.54, 0.50, 0.44, 0.38, 0.30,
)

#: Two more fixed spectra, so that the claim that the amplitudes decide
#: what the eye shows can be looked at rather than taken on trust: one
#: weighted to the middle of the range, and one where only a few bands
#: are loud at all.
MIDDLE_LEFT = (
    0.18, 0.16, 0.15, 0.14, 0.16, 0.20, 0.28, 0.38,
    0.50, 0.60, 0.70, 0.80, 0.86, 0.90, 0.88, 0.84,
    0.78, 0.70, 0.62, 0.54, 0.46, 0.40, 0.34, 0.30,
    0.26, 0.22, 0.19, 0.16, 0.13, 0.10, 0.08, 0.06,
)
MIDDLE_RIGHT = (
    0.12, 0.11, 0.12, 0.14, 0.18, 0.24, 0.32, 0.42,
    0.54, 0.64, 0.74, 0.82, 0.88, 0.90, 0.88, 0.84,
    0.78, 0.72, 0.66, 0.60, 0.56, 0.54, 0.52, 0.50,
    0.48, 0.46, 0.44, 0.42, 0.40, 0.38, 0.34, 0.30,
)
SPARSE_LEFT = (
    0.04, 0.05, 0.86, 0.04, 0.04, 0.04, 0.04, 0.05,
    0.05, 0.04, 0.04, 0.04, 0.78, 0.04, 0.04, 0.05,
    0.04, 0.04, 0.05, 0.04, 0.04, 0.05, 0.04, 0.04,
    0.72, 0.04, 0.04, 0.05, 0.04, 0.04, 0.05, 0.04,
)
SPARSE_RIGHT = (
    0.05, 0.04, 0.04, 0.05, 0.04, 0.04, 0.04, 0.05,
    0.04, 0.05, 0.04, 0.80, 0.04, 0.04, 0.05, 0.04,
    0.04, 0.04, 0.05, 0.04, 0.04, 0.04, 0.74, 0.04,
    0.04, 0.05, 0.04, 0.04, 0.05, 0.04, 0.04, 0.68,
)

#: The named spectra, and which of them is which.
SPECTRA = {
    "bass": (LEFT_BANDS, RIGHT_BANDS),
    "middle": (MIDDLE_LEFT, MIDDLE_RIGHT),
    "sparse": (SPARSE_LEFT, SPARSE_RIGHT),
}

#: The intensities. The first is the one the relic would wake up at;
#: the last is the top of the range.
LEVELS = {
    "moderate": {"core": 1.00, "spill": 0.30, "reach": 1.00, "bloom": 0.30},
    "dramatic": {"core": 1.28, "spill": 0.50, "reach": 1.20, "bloom": 0.45},
    "intense": {"core": 1.50, "spill": 0.72, "reach": 1.40, "bloom": 0.60},
}

#: The panels the review sheet is made of: the intensity the relic
#: wakes at, with variations in the two things that are still open -
#: how dark the bronze baseline is, and how much scattered light there
#: is around the sockets.
PANELS = (
    ("dramatic", {}),
    ("dramatic, darker bronze", {"darken": 0.56}),
    ("dramatic, more bloom", {"bloom": 0.85}),
    ("intense", {}),
)

#: The awakened bronze is darker than the dormant artwork, so that the
#: light has somewhere to come from. The texture and the engravings are
#: kept - the darkening is a multiplication, so it takes the surface
#: down without taking the detail with it.
DARKEN = 0.74

# --- The light's own rules -------------------------------------------------

#: How much of the light's colour survives the bronze it lands on. The
#: rest is the bronze's own colour, which is what makes a reflection on
#: metal read as metal.
METAL_TINT = 0.40

#: How much of the light a surface in full shadow still receives. The
#: bronze in the brow's shadow and the hollows are lit a little, which
#: is what lifts them out of the dark without flattening them.
SHADOW_FLOOR = 0.34

#: The luminance of the artwork's fully lit bronze, used to normalise
#: how much a surface is facing the light.
BRONZE_REFERENCE = 150.0

#: The distance at which a wedge's light has fallen to half, as a
#: fraction of the artwork's width. The falloff is steep: the light has
#: to reach the socket's rim and the nose bridge and the upper cheeks,
#: and stop there. The forehead and the teeth have to stay the
#: artwork's own bronze.
REACH = 0.13

#: How sharply the light falls away. A plain inverse square leaves a
#: wash of light over the whole face; this keeps the light where the
#: eyes are.
FALLOFF_POWER = 1.8

#: How far the light's tail is carried, as a multiple of the reach.
#: The tail is what reaches the cheeks, and it has to be carried far
#: enough to get there at all.
TAIL = 2.2

#: The wedges of an eye overlap, so their light adds up. This divides
#: the sum back down, so that the number of wedges does not set how
#: bright the whole thing is.
NORMALISE = 0.25

#: How deeply the light of a quiet band is cut back, as a fraction of
#: the fully-lit level. The exponent is what makes the amplitudes
#: decide what is seen: a band at a fifth of the level puts out about a
#: twentieth of the light.
QUIET_POWER = 1.5

#: The same, for the letterform's own emission.
QUIET_EMISSION = 1.4

#: The smallest share of the light a band puts out, so that a quiet
#: band fades rather than vanishing - the letterform has to stay
#: legible.
QUIET_FLOOR = 0.10

#: How deep the brow's own shadow is measured, as a fraction of the
#: artwork's width. The light is cut back through this, so the crease
#: under the brow stays a crease.
CREASE_DEPTH = 0.0145

#: How far above the nose its light is faded out, as a fraction of the
#: artwork's width.
NOSE_RAMP = 0.034

#: How much light gets under the brow, where the brow is in the way.
BROW_BLOCK = 0.08

#: How much of the nasal light survives above the nose, where the
#: bridge of the nose is in the way.
NOSE_BLOCK = 0.22

#: How much of the light the socket's hollow catches. It sits behind
#: the letterform, so the letterform's own light is mostly stopped by
#: it - the hollow keeps its depth instead of filling in.
RECESS_LIGHT = 0.20

#: How the scattered light around the sockets is blurred. It is the
#: emission itself, blurred, and not a circle: the radiance takes the
#: shape of the letterform it came from.
BLOOM_BLUR = 16

#: The paper the review sheets are printed on.
PAPER = QColor(24, 22, 26)

#: The gold the nose is mixed towards, so that the combined signal
#: reads as light coming out of the skull rather than as a gel.
NOSE_GOLD = (255, 186, 92)

#: The nose is one source where the eyes are sixteen, so it is given
#: more to throw, or the cavity stays darker than the sockets.
NOSE_GAIN = 2.0


# --- The spectrum ----------------------------------------------------------


def band_hue(index: int) -> float:
    """The hue a band is given, as a fraction of a turn.

    The sweep runs from amber at the bottom of the spectrum, down
    through red and magenta and violet and blue, to the teal at the
    top. It never passes through the yellows and the greens: on bronze
    they read as lime paint rather than as light.

    Amber is at the very bottom, so it only shows when the bass is
    loud.
    """
    position = index / (BAND_COUNT - 1)
    return ((40.0 - position * 224.0) % 360.0) / 360.0


def band_colour(index: int, level: float) -> QColor:
    """A band's colour: its hue, at a saturation the level sets.

    The brightness is not set here - the level decides how much light
    the band puts out, and that is applied where the light is used.
    """
    return QColor.fromHsvF(
        band_hue(index),
        0.35 + 0.45 * level,
        1.0,
    )


def blend_colours(first: QColor, second: QColor, amount: float) -> QColor:
    """Two colours mixed."""
    return QColor(
        int(first.red() + (second.red() - first.red()) * amount),
        int(first.green() + (second.green() - first.green()) * amount),
        int(first.blue() + (second.blue() - first.blue()) * amount),
    )


def spectral_mix(bands, gold: float = 0.0) -> QColor:
    """The colour a whole spectrum mixes to.

    The bands are averaged in colour, weighted by their level, so a
    quiet band contributes little. The gold is mixed back in so that the
    light sits in the bronze rather than looking like a coloured gel
    laid over it.
    """
    red = green = blue = 0.0
    total = 0.0
    for index, level in enumerate(bands):
        colour = band_colour(index, level)
        red += colour.red() * level
        green += colour.green() * level
        blue += colour.blue() * level
        total += level
    if total <= 0.0:
        return QColor(255, 200, 140)
    # The average of colours that are already on the 0-255 scale is
    # found by dividing by the total weight - and by nothing else.
    red /= total
    green /= total
    blue /= total
    if gold > 0.0:
        red = red * (1.0 - gold) + NOSE_GOLD[0] * gold
        green = green * (1.0 - gold) + NOSE_GOLD[1] * gold
        blue = blue * (1.0 - gold) + NOSE_GOLD[2] * gold
    return QColor(
        int(max(0.0, min(255.0, red))),
        int(max(0.0, min(255.0, green))),
        int(max(0.0, min(255.0, blue))),
    )


def wheel_table(bands, band_offset: int) -> list[tuple[QColor, float]]:
    """The colour and level at every angle around a socket.

    The colour runs the whole way round, and it is interpolated, so the
    socket reads as a spectrum rather than as a pie chart of flat
    sectors.

    The level is the loudest band the wedge covers, so a peak anywhere
    in the wedge lights it.
    """
    step = max(1, BAND_COUNT // SEGMENTS)

    def band_of(segment: int) -> int:
        index = int(segment * (BAND_COUNT - 1) / (SEGMENTS - 1))
        return (index + band_offset) % BAND_COUNT

    wedge_band = [band_of(segment) for segment in range(SEGMENTS)]
    wedge_level = []
    for segment in range(SEGMENTS):
        band = wedge_band[segment]
        covered = [bands[(band + offset) % BAND_COUNT] for offset in range(step)]
        wedge_level.append(max(covered))

    table = []
    for position in range(WHEEL):
        place = position / WHEEL * (SEGMENTS - 1)
        first = int(place) % SEGMENTS
        amount = place - int(place)
        second = (first + 1) % SEGMENTS
        colour = blend_colours(
            band_colour(wedge_band[first], wedge_level[first]),
            band_colour(wedge_band[second], wedge_level[second]),
            amount,
        )
        level = (
            wedge_level[first] * (1.0 - amount)
            + wedge_level[second] * amount
        )
        table.append((colour, level))
    return table


# --- The skull -------------------------------------------------------------


def hooded_skull(width: int, darken: float = DARKEN):
    """The awakened skull: the artwork with the brow and socket hooding.

    The hooding is the one the awakening prototype settled on, so the
    lighting is judged against the appearance the relic will actually
    have. The bronze is then darkened, so that the light has somewhere
    to come from.
    """
    from PySide6.QtWidgets import QApplication

    from oldskul.skull.assets import load_base_image, load_layout
    import prototype_awakening as awakening

    QApplication.instance() or QApplication([])

    artwork, layout = load_base_image(), load_layout()
    source = artwork.scaled(
        width,
        int(round(artwork.height() * width / artwork.width())),
        Qt.IgnoreAspectRatio,
        Qt.SmoothTransformation,
    )
    scale = source.width() / artwork.width()

    skull = QImage(source.size(), QImage.Format_ARGB32)
    skull.fill(Qt.transparent)
    painter = QPainter(skull)
    painter.drawImage(0, 0, source)
    for eye in ("left", "right"):
        socket = awakening.scaled_box(layout, f"eye_{eye}_mask", scale)
        height = socket[3] - socket[1]
        near = awakening.shadow_ramp(
            source, layout, scale, eye, 0.52 * height,
            awakening.SHADE, 1.6, 1.0,
        )
        far = awakening.shadow_ramp(
            source, layout, scale, eye, 1.05 * height,
            awakening.DEEP_SHADE, 1.3, 0.45,
        )
        for image, opacity in ((near, 0.72), (far, 0.55)):
            if image is not None:
                painter.setOpacity(opacity)
                painter.drawImage(QPointF(socket[0], socket[1]), image)
    painter.setOpacity(1.0)
    painter.end()

    if darken < 1.0:
        # A multiplication, so the bronze's texture and its engravings
        # come down with it rather than being flattened out. The grey
        # carries the skull's own alpha, because a blend mode would
        # otherwise make the whole image opaque.
        level = int(round(255 * darken))
        shade = QImage(skull.size(), QImage.Format_ARGB32)
        shade.fill(QColor(level, level, level))
        painter = QPainter(shade)
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, skull)
        painter.end()
        painter = QPainter(skull)
        painter.setCompositionMode(QPainter.CompositionMode_Multiply)
        painter.drawImage(0, 0, shade)
        painter.end()

    out = QImage(source.size(), QImage.Format_ARGB32)
    out.fill(PAPER)
    painter = QPainter(out)
    painter.drawImage(0, 0, skull)
    painter.end()

    # The silhouette, so that the light knows where the skull is and
    # does not spill onto the paper behind it.
    silhouette = artwork.scaled(
        width,
        int(round(artwork.height() * width / artwork.width())),
        Qt.IgnoreAspectRatio,
        Qt.SmoothTransformation,
    ).convertToFormat(QImage.Format_Alpha8)
    mask = bytearray(silhouette.width() * silhouette.height())
    raw = bytes(silhouette.constBits())
    stride = silhouette.bytesPerLine()
    for y in range(silhouette.height()):
        mask[y * silhouette.width():(y + 1) * silhouette.width()] = \
            raw[y * stride: y * stride + silhouette.width()]

    return out, source, layout, scale, mask


def crease_rows(layout, scale, source, eye: str) -> tuple[int, list[float]]:
    """The brow's shadow line, per column, for one eye.

    This is where the light is cut back, so that the shadow the brow
    casts under itself survives the new light falling into the socket.
    """
    import prototype_awakening as awakening

    edges = awakening.brow_edge(source, layout, scale, eye)
    socket = awakening.scaled_box(layout, f"eye_{eye}_mask", scale)
    left = int(socket[0])
    right = int(socket[2])
    rows = [edges.get(x, socket[3]) for x in range(left, right + 1)]
    return left, rows


def bloom_path(creases: dict, width: int, height: int) -> QPainterPath:
    """The region the scattered light may reach.

    The radiance around the sockets is light bouncing about inside the
    face, so it must not cross the brow - that shadow is the one the
    whole treatment rests on.
    """
    path = QPainterPath()
    path.addRect(0.0, 0.0, float(width), float(height))
    for eye in ("left", "right"):
        if eye not in creases:
            continue
        left, rows = creases[eye]
        cut = QPainterPath()
        cut.moveTo(float(left), 0.0)
        for offset, row in enumerate(rows):
            cut.lineTo(float(left + offset), float(row))
        cut.lineTo(float(left + len(rows)), 0.0)
        cut.closeSubpath()
        path = path.subtracted(cut)
    return path


# --- The sources -----------------------------------------------------------


class Source:
    """One emitter: a place, a colour and how much light it throws."""

    __slots__ = ("x", "y", "colour", "power", "eye")

    def __init__(self, x, y, colour, power, eye):
        self.x = x
        self.y = y
        self.colour = colour
        self.power = power
        self.eye = eye


def eye_sources(
    letterform: QImage,
    centre: tuple[float, float],
    wheel: list[tuple[QColor, float]],
    eye: str,
) -> list[Source]:
    """The letterform, cut into wedges, each lit by its own colour."""
    width = letterform.width()
    height = letterform.height()
    raw = bytes(letterform.constBits())
    stride = letterform.bytesPerLine()

    counts = [0] * SEGMENTS
    sum_x = [0.0] * SEGMENTS
    sum_y = [0.0] * SEGMENTS

    for y in range(height):
        row = raw[y * stride: y * stride + width * 4]
        alphas = row[3::4]
        if not any(alphas):
            continue
        for x in range(width):
            if alphas[x] < 128:
                continue
            angle = math.atan2(y - centre[1], x - centre[0])
            index = int((angle + math.pi) / (2.0 * math.pi) * SEGMENTS)
            index = min(SEGMENTS - 1, max(0, index))
            counts[index] += 1
            sum_x[index] += x
            sum_y[index] += y

    sources = []
    for index in range(SEGMENTS):
        if counts[index] == 0:
            continue
        step = int((index + 0.5) / SEGMENTS * WHEEL) % WHEEL
        colour, level = wheel[step]
        # A quiet band is cut back hard, so that what the eye shows is
        # the music and not a permanent rainbow.
        power = (
            QUIET_FLOOR + (1.0 - QUIET_FLOOR) * (level ** QUIET_POWER)
        ) * NORMALISE
        sources.append(Source(
            sum_x[index] / counts[index],
            sum_y[index] / counts[index],
            colour,
            power,
            eye,
        ))
    return sources


def nose_source(region, scale: float) -> Optional[Source]:
    """The nasal aperture, lit by the two channels together."""
    if region is None:
        return None
    if region.kind == "ellipse":
        (cx, cy), (rx, ry) = region.points
        x = cx * scale
        y = cy * scale
    elif region.kind == "rect":
        (x0, y0), (x1, y1) = region.points
        x = (x0 + x1) / 2.0 * scale
        y = (y0 + y1) / 2.0 * scale
    else:
        return None
    combined = [
        (left + right) / 2.0 for left, right in zip(LEFT_BANDS, RIGHT_BANDS)
    ]
    colour = spectral_mix(combined, gold=0.55)
    power = (
        QUIET_FLOOR
        + (1.0 - QUIET_FLOOR)
        * ((sum(combined) / len(combined)) ** QUIET_POWER)
    ) * NOSE_GAIN
    return Source(x, y, colour, power, "nose")


# --- The transport ---------------------------------------------------------


def falloff_table(reach_scale: float, width: float) -> list[float]:
    """The falloff by squared distance, looked up rather than divided.

    The inner loop runs over every pixel within reach of every source,
    so the falloff is the one thing worth taking out of it.
    """
    reach = REACH * width * reach_scale
    limit = int((reach * TAIL) ** 2) + 2
    table = [0.0] * limit
    for distance2 in range(limit):
        table[distance2] = (1.0 + distance2 / (reach * reach)) ** -FALLOFF_POWER
    return table


def light_field(
    base: QImage,
    mask: bytearray,
    sources: list[Source],
    creases: dict[str, tuple[int, list[float]]],
    recess: QImage,
    strength: float,
    reach_scale: float,
    width: float,
) -> tuple[array, array, array]:
    """The light arriving at every pixel."""
    width, height = base.width(), base.height()
    count = width * height

    rgb = base.convertToFormat(QImage.Format_RGB888)
    raw = bytes(rgb.constBits())
    stride = rgb.bytesPerLine()
    red = bytearray()
    green = bytearray()
    blue = bytearray()
    for y in range(height):
        row = raw[y * stride: y * stride + width * 3]
        red += row[0::3]
        green += row[1::3]
        blue += row[2::3]

    alphas = mask

    # How much of the light each surface receives, from how lit it is
    # in the artwork. A surface in shadow still catches some.
    facing = array("f", bytes(4 * count))
    for index in range(count):
        if alphas[index] < 40:
            continue
        light = (red[index] + green[index] + blue[index]) / 3.0
        facing[index] = SHADOW_FLOOR + (1.0 - SHADOW_FLOOR) * min(
            1.0, light / BRONZE_REFERENCE
        )

    # The socket's recess is the artwork's own dark ground. It is dark
    # because it is in shadow, but it is where the light is. It does not
    # catch it fully, though: the hollow sits behind the letterform, so
    # most of the light is stopped by the letterform itself.
    rraw = bytes(recess.constBits())
    rstride = recess.bytesPerLine()
    for y in range(height):
        row = rraw[y * rstride: y * rstride + width * 4]
        alphas_row = row[3::4]
        for x in range(width):
            if alphas_row[x] >= 128:
                facing[y * width + x] = RECESS_LIGHT

    light_r = array("f", bytes(4 * count))
    light_g = array("f", bytes(4 * count))
    light_b = array("f", bytes(4 * count))

    falloff = falloff_table(reach_scale, width)
    limit = len(falloff)
    crease_depth = CREASE_DEPTH * width

    for source in sources:
        half = int(REACH * width * reach_scale * TAIL) + 1
        left = max(0, int(source.x) - half)
        right = min(width - 1, int(source.x) + half)
        top = max(0, int(source.y) - half)
        bottom = min(height - 1, int(source.y) + half)

        src_r = source.colour.red() / 255.0 * source.power * strength
        src_g = source.colour.green() / 255.0 * source.power * strength
        src_b = source.colour.blue() / 255.0 * source.power * strength

        crease = creases.get(source.eye)
        for y in range(top, bottom + 1):
            dy = y - source.y
            dy2 = dy * dy
            for x in range(left, right + 1):
                index = y * width + x
                if alphas[index] < 40:
                    continue
                dx = x - source.x
                distance2 = int(dx * dx + dy2)
                if distance2 >= limit:
                    continue
                fall = falloff[distance2]

                occlusion = 1.0
                if crease is not None:
                    crease_left, rows = crease
                    if crease_left <= x < crease_left + len(rows):
                        edge = rows[x - crease_left]
                        if y <= edge:
                            occlusion = BROW_BLOCK
                        elif y <= edge + crease_depth:
                            occlusion = BROW_BLOCK + (1.0 - BROW_BLOCK) * (
                                (y - edge) / crease_depth
                            )
                else:
                    # The nasal light mostly comes down out of the nose.
                    if y < source.y:
                        occlusion = NOSE_BLOCK + (1.0 - NOSE_BLOCK) * min(
                            1.0, (source.y - y) / (NOSE_RAMP * width)
                        )

                amount = fall * facing[index] * occlusion
                if amount <= 0.0:
                    continue
                light_r[index] += src_r * amount
                light_g[index] += src_g * amount
                light_b[index] += src_b * amount

    return light_r, light_g, light_b


# --- The composite ---------------------------------------------------------


def composite(
    base: QImage,
    light_r: array,
    light_g: array,
    light_b: array,
    letterforms: dict[str, QImage],
    centres: dict[str, tuple[float, float]],
    wheels: dict[str, list[tuple[QColor, float]]],
    creases: dict,
    mask: bytearray,
    params: dict,
) -> QImage:
    """Put the light on the skull.

    A reflection off metal is tinted by the metal, so what lands on the
    bronze is the light's own colour mixed with the bronze's. The
    letterform is the exception: that is light leaving, so it takes the
    pure colour.

    On top of that goes the *scattered* light: the emission itself,
    blurred, and clipped so that it cannot cross the brow.
    """
    width, height = base.width(), base.height()
    rgb = base.convertToFormat(QImage.Format_RGB888)
    raw = bytes(rgb.constBits())
    stride = rgb.bytesPerLine()
    red = bytearray()
    green = bytearray()
    blue = bytearray()
    for y in range(height):
        row = raw[y * stride: y * stride + width * 3]
        red += row[0::3]
        green += row[1::3]
        blue += row[2::3]

    out = bytearray(width * height * 3)
    tint = METAL_TINT
    for index in range(width * height):
        r = red[index]
        g = green[index]
        b = blue[index]
        lr = light_r[index]
        lg = light_g[index]
        lb = light_b[index]
        if lr or lg or lb:
            total = r + g + b
            if total > 0:
                # The metal's own colour, as a chromaticity.
                lr *= tint + (1.0 - tint) * (r / total)
                lg *= tint + (1.0 - tint) * (g / total)
                lb *= tint + (1.0 - tint) * (b / total)
            # The light is carried in the same 0-255 scale as the
            # artwork's own colours.
            lr *= 255.0
            lg *= 255.0
            lb *= 255.0
        out[index * 3] = int(max(0, min(255, r + lr)))
        out[index * 3 + 1] = int(max(0, min(255, g + lg)))
        out[index * 3 + 2] = int(max(0, min(255, b + lb)))

    # The letterform: the light leaving, in the pure colour of its band.
    # It is not a coloured decal laid over the socket - a piece of bronze
    # with light coming out of it still shows its own bevel and texture,
    # and the hottest parts of it wash towards white.
    emission = QImage(width, height, QImage.Format_ARGB32)
    emission.fill(Qt.transparent)
    for eye, letterform in letterforms.items():
        centre = centres[eye]
        wheel = wheels[eye]
        width_lf = letterform.width()
        height_lf = letterform.height()
        raw_lf = bytes(letterform.constBits())
        stride_lf = letterform.bytesPerLine()
        pixels = bytearray(width_lf * height_lf * 4)
        for y in range(height_lf):
            row = raw_lf[y * stride_lf: y * stride_lf + width_lf * 4]
            alphas = row[3::4]
            for x in range(width_lf):
                alpha = alphas[x]
                if alpha < 24:
                    continue
                angle = math.atan2(y - centre[1], x - centre[0])
                step = int((angle + math.pi) / (2.0 * math.pi) * WHEEL) % WHEEL
                colour, level = wheel[step]
                # A quiet band fades out of the picture, so what the eye
                # shows is the music and not a permanent rainbow.
                brightness = params["core"] * (
                    QUIET_FLOOR + (1.0 - QUIET_FLOOR) * (level ** QUIET_EMISSION)
                )
                # The hottest parts of a light wash towards white, but
                # only a little: the colour has to survive even at the
                # top of the range.
                hot = min(1.0, max(0.0, (brightness - 1.45) * 0.6))
                emissive_r = colour.red() * (1.0 - hot) + 255.0 * hot
                emissive_g = colour.green() * (1.0 - hot) + 255.0 * hot
                emissive_b = colour.blue() * (1.0 - hot) + 255.0 * hot

                offset = (y * width_lf + x) * 4
                pixels[offset] = int(min(255, emissive_r * brightness))
                pixels[offset + 1] = int(min(255, emissive_g * brightness))
                pixels[offset + 2] = int(min(255, emissive_b * brightness))
                pixels[offset + 3] = alpha

                # And on the surface: the bronze's own colour is kept,
                # so the letter keeps its texture and its bevel.
                index = y * width + x
                place = index * 3
                blend = alpha / 255.0
                lit_r = out[place] * 0.24 + emissive_r * brightness * 0.86
                lit_g = out[place + 1] * 0.24 + emissive_g * brightness * 0.86
                lit_b = out[place + 2] * 0.24 + emissive_b * brightness * 0.86
                out[place] = int(max(0, min(255, out[place] * (1.0 - blend) + lit_r * blend)))
                out[place + 1] = int(max(0, min(255, out[place + 1] * (1.0 - blend) + lit_g * blend)))
                out[place + 2] = int(max(0, min(255, out[place + 2] * (1.0 - blend) + lit_b * blend)))
        shaped = QImage(
            bytes(pixels), width_lf, height_lf, width_lf * 4,
            QImage.Format_RGBA8888,
        ).copy()
        layer = QImage(shaped.size(), QImage.Format_ARGB32)
        layer.fill(Qt.transparent)
        painter = QPainter(layer)
        painter.drawImage(0, 0, shaped)
        painter.end()

        painter = QPainter(emission)
        painter.drawImage(0, 0, layer)
        painter.end()

    # The scattered light: the emission, blurred. It takes the shape of
    # the letterform it came from - it is not a circle drawn over the
    # socket - and it is clipped so that it cannot cross the brow.
    bloom = emission.scaled(
        max(1, width // BLOOM_BLUR), max(1, height // BLOOM_BLUR),
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
    ).scaled(
        width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
    )
    painter = QPainter(bloom)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    painter.setClipPath(bloom_path(creases, width, height))
    painter.fillRect(bloom.rect(), QColor(255, 255, 255))
    painter.end()

    pixels = QImage(
        bytes(out), width, height, width * 3, QImage.Format_RGB888
    ).copy()
    result = QImage(pixels.size(), QImage.Format_ARGB32)
    result.fill(PAPER)
    painter = QPainter(result)
    painter.drawImage(0, 0, pixels)
    # And the scattered light on top of that.
    painter.setOpacity(params["bloom"])
    painter.drawImage(0, 0, bloom)
    painter.setOpacity(1.0)
    painter.end()

    return result


# --- The prototype ---------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, default=WIDTH)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    options = parser.parse_args()

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.skull.assets import load_eye_letterform, load_eye_recess

    def render(params: dict, spectrum: str, darken: float):
        """One lit skull."""
        base, source, layout, scale, mask = hooded_skull(options.width, darken)
        left_bands, right_bands = SPECTRA[spectrum]

        letterforms = {}
        centres = {}
        wheels = {}
        creases = {}
        for eye, offset in (("left", 0), ("right", 2)):
            letterform = load_eye_letterform(eye)
            if letterform is None:
                continue
            letterform = letterform.scaled(
                source.width(), source.height(),
                Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
            )
            letterforms[eye] = letterform
            socket = layout.regions[f"eye_{eye}_mask"]
            (cx, cy), (rx, ry) = socket.points
            centres[eye] = (cx * scale, cy * scale)
            levels = left_bands if eye == "left" else right_bands
            wheels[eye] = wheel_table(levels, offset)
            creases[eye] = crease_rows(layout, scale, source, eye)

        # Both sockets' recesses together: the ground the light fills.
        recess = QImage(source.size(), QImage.Format_ARGB32)
        recess.fill(Qt.transparent)
        painter = QPainter(recess)
        for eye in ("left", "right"):
            recess_mask = load_eye_recess(eye)
            if recess_mask is None:
                continue
            painter.drawImage(
                0, 0,
                recess_mask.scaled(
                    source.width(), source.height(),
                    Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
                ),
            )
        painter.end()

        sources = []
        for eye in letterforms:
            sources.extend(eye_sources(
                letterforms[eye], centres[eye], wheels[eye], eye,
            ))
        nose = nose_source(layout.regions.get("nasal_aperture"), scale)
        if nose is not None:
            sources.append(nose)

        light_r, light_g, light_b = light_field(
            base, mask, sources, creases, recess, params["spill"],
            params["reach"], float(options.width),
        )
        lit = composite(
            base, light_r, light_g, light_b,
            letterforms, centres, wheels, creases, mask, params,
        )
        return lit, layout, scale

    def sheet_for(path: Path, panels, caption: int = 26):
        """A row of images, with their names under them."""
        width = panels[0][1].width()
        height = panels[0][1].height()
        sheet = QImage(
            width * len(panels), height + caption, QImage.Format_ARGB32,
        )
        sheet.fill(PAPER)
        painter = QPainter(sheet)
        for index, (name, image) in enumerate(panels):
            painter.drawImage(index * width, 0, image)
        painter.setPen(QColor(206, 198, 186))
        for index, (name, _) in enumerate(panels):
            painter.drawText(index * width + 10, height + 18, name)
        painter.end()
        sheet.save(str(path), "PNG")
        print(f"wrote {path}")

    options.out.mkdir(parents=True, exist_ok=True)

    # The main comparison: the intensity the relic wakes at, and the
    # two things that are still open.
    results = []
    layout = None
    scale = 0.0
    for name, overrides in PANELS:
        params = dict(LEVELS[name.split(",")[0]])
        params.update(overrides)
        darken = params.pop("darken", DARKEN)
        spectrum = params.pop("spectrum", "bass")
        print(f"lighting {name}...", flush=True)
        lit, layout, scale = render(params, spectrum, darken)
        results.append((name, lit))
        path = options.out / (
            f"lighting-{name.replace(',', '').replace(' ', '-')}.png"
        )
        lit.save(str(path), "PNG")
        print(f"wrote {path}")

    sheet_for(options.out / "lighting-comparison.png", results)

    # And the spectrum sheet: the same intensity under three different
    # fixed spectra, which is the only way to see that the amplitudes
    # decide what the eye shows.
    spectrum_panels = []
    for spectrum in ("bass", "middle", "sparse"):
        print(f"lighting the {spectrum} spectrum...", flush=True)
        lit, layout, scale = render(dict(LEVELS["dramatic"]), spectrum, DARKEN)
        spectrum_panels.append((spectrum, lit))
    sheet_for(options.out / "lighting-spectrums.png", spectrum_panels)

    # And a detail sheet: the left socket, where the spectrum has to
    # show without turning into a decal, and the nose, where the
    # combined signal has to look like light coming out of the skull.
    (cx, cy), (rx, ry) = layout.regions["eye_left_mask"].points
    margin = 0.55
    socket_crop = (
        int((cx - rx * (1.0 + margin)) * scale),
        int((cy - ry * (1.0 + margin)) * scale),
        int(rx * 2 * (1.0 + margin) * scale),
        int(ry * 2 * (1.0 + margin) * scale),
    )
    nose_region = layout.regions.get("nasal_aperture")
    nx0, ny0, nx1, ny1 = nose_region.bounding_box()
    side = max(nx1 - nx0, ny1 - ny0) * 1.7
    nose_crop = (
        int(((nx0 + nx1) / 2.0 - side / 2.0) * scale),
        int(((ny0 + ny1) / 2.0 - side / 2.0) * scale),
        int(side * scale),
        int(side * scale),
    )

    zoom = 2
    nose_zoom = 3
    piece_w = socket_crop[2] * zoom
    piece_h = socket_crop[3] * zoom
    nose_w = nose_crop[2] * nose_zoom
    nose_h = nose_crop[3] * nose_zoom
    slot = max(piece_w, nose_w)
    detail = QImage(
        slot * len(results) + 30 * (len(results) - 1),
        piece_h + nose_h + 20,
        QImage.Format_ARGB32,
    )
    detail.fill(PAPER)
    painter = QPainter(detail)
    for index, (name, image) in enumerate(results):
        x = index * (slot + 30)
        painter.drawImage(
            x, 0,
            image.copy(*socket_crop).scaled(piece_w, piece_h),
        )
        painter.drawImage(
            x + (slot - nose_w) // 2, piece_h + 20,
            image.copy(*nose_crop).scaled(nose_w, nose_h),
        )
    painter.end()
    path = options.out / "lighting-detail.png"
    detail.save(str(path), "PNG")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
