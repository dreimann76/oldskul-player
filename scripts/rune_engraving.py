"""Engrave the relic's runes into the artwork.

This is *development tooling*, not part of the player.  The runes it
cuts are baked into the artwork that ships - the jaw's seven letters
come with the donor's jaw, and the crown's Dagaz comes from the
donor's forehead - so the player never calls this.

It is kept because the transplant scripts need it.  The donor is
registered against a reference picture of the master that has the
crown's rune cut into it, because the raw artwork has the old
lettering baked into it and that would pull the match onto the wrong
features.  ``transplant_jaw.engraved_reference()`` builds that
reference.

The crown's upper-right rune used to be baked into the source artwork
as an A-like shape.  This module cuts the Elder Futhark Dagaz in its
place: the baked shape is painted out, and the rune is engraved into
the bronze with the tools the artwork already uses - a hot rim along
the lower-left edge and a soft glow around it.

The source PNG is never modified.  The engraving happens on a copy.
"""

from __future__ import annotations

import bisect
import sys
from pathlib import Path
from typing import Iterable, Optional

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from oldskul.skull.assets import load_rune_image  # noqa: E402
from oldskul.skull.rune_shapes import ASPECT, RUNES  # noqa: E402
from oldskul.skull.runes import JAW_PLACEMENT, JAW_WORD  # noqa: E402

#: The A-like rune baked into the crown, as a box in the source artwork.
CROWN_BOX = (896, 195, 937, 279)

#: A point inside that rune, used to find its shape.
CROWN_SEED = (905, 235)

#: The rune that replaces it - Elder Futhark Dagaz.
CROWN_RUNE = "dagaz"

#: How tall the crown's runes are cut, in source pixels - the same as
#: the Raidho already engraved beside them.
CROWN_HEIGHT = 78.0

#: How dark a pixel has to be to count as part of the crown's rune.
_CROWN_DARK = 32.0

#: How bright a pixel has to be before it is used to repair a cut, and
#: how bright it may be before it counts as a highlight rather than
#: bronze.
_DONOR_BRIGHTNESS = 55.0
_DONOR_SHADED = 120.0

#: A clean stretch of the skull's own bronze, used as the grain for a
#: repaired cut: x, y, width, height.
_GRAIN_RECT = (640, 190, 160, 100)

#: How much room the halo around a cut is given to spread.
_GLOW_PAD = 14

#: The smallest a dark shape on the crown has to be before it is taken
#: for the engraved rune rather than a fleck of the bronze.
_CROWN_MIN = 200

#: How far the crown's rune is thinned before it is measured, so that
#: the crackle of the bronze is told apart from its strokes.
_CROWN_THIN = 2

#: How far the baked shapes reach past their ink, to take their rims
#: and bevels with them.
_CROWN_REACH = 4


def rune_path(name: str, x: float, y: float, height: float) -> QPainterPath:
    """The outline of a rune, ``height`` tall, with its top left at x, y."""
    contours = RUNES[name]
    width = ASPECT[name] * height
    path = QPainterPath()
    for contour in contours:
        first = contour[0]
        path.moveTo(x + first[0] * width, y + first[1] * height)
        for point in contour[1:]:
            path.lineTo(x + point[0] * width, y + point[1] * height)
        path.closeSubpath()
    path.setFillRule(Qt.OddEvenFill)
    return path


def engrave(image: QImage) -> QImage:
    """The artwork with the relic's crown rune engraved into it.

    The jaw's letters are baked into the artwork - they are the
    donor's own engraving, carried over with the donor's jaw - so only
    the crown is cut here.
    """
    if image.isNull():
        return image
    if image.format() != QImage.Format_ARGB32:
        image = image.convertToFormat(QImage.Format_ARGB32)

    out = image.copy()
    mask = _crown_mask(image)
    bounds = (
        min(point[0] for point in mask) - 48,
        min(point[1] for point in mask) - 48,
        max(point[0] for point in mask) + 48,
        max(point[1] for point in mask) + 48,
    )
    _inpaint(image, out, mask, bounds)

    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    x, y, height = _crown_placement()
    _engrave_crown(painter, _rune_mask(CROWN_RUNE, height), int(x), int(y))

    painter.end()
    return out


def _rune_mask(name: str, height: float) -> QImage:
    """A rune's ink, scaled to the given height."""
    image = load_rune_image(name)
    if image is None or image.height() == 0:
        return QImage()
    width = max(1, int(round(image.width() * height / image.height())))
    return image.scaled(
        width, max(1, int(round(height))),
        Qt.IgnoreAspectRatio,
        Qt.SmoothTransformation,
    )


# ---- Placement ----------------------------------------------------------


def _crown_placement() -> tuple[float, float, float]:
    """Where the crown's Dagaz is cut, in the source artwork."""
    x0, y0, x1, y1 = CROWN_BOX
    width = ASPECT[CROWN_RUNE] * CROWN_HEIGHT
    centre_x = (x0 + x1) / 2.0
    centre_y = (y0 + y1) / 2.0
    return centre_x - width / 2.0, centre_y - CROWN_HEIGHT / 2.0, CROWN_HEIGHT


# ---- Finding the baked shapes -------------------------------------------


def _luminance(data: bytes, stride: int, x: int, y: int) -> float:
    offset = y * stride + x * 4
    return (data[offset + 2] + data[offset + 1] + data[offset]) / 3.0


class _Pixels:
    """Fast access to the artwork's pixels.

    The engraving walks over the artwork many times, and the overhead
    of asking Qt for a pixel adds up, so the pixels are read from the
    image's own bytes instead.
    """

    def __init__(self, image: QImage) -> None:
        self._data = bytes(image.constBits())
        self._stride = image.bytesPerLine()
        self._width = image.width()
        self._height = image.height()

    def luma(self, x: int, y: int) -> float:
        offset = y * self._stride + x * 4
        data = self._data
        return (data[offset + 2] + data[offset + 1] + data[offset]) / 3.0

    def colour(self, x: int, y: int) -> tuple[int, int, int]:
        offset = y * self._stride + x * 4
        data = self._data
        return data[offset + 2], data[offset + 1], data[offset]


def _dark_pixels(
    image: QImage,
    data: bytes,
    stride: int,
    box: tuple[int, int, int, int],
    threshold: float,
) -> set[tuple[int, int]]:
    """The pixels in a box dark enough to be part of a baked shape."""
    x0, y0, x1, y1 = box
    x1 = min(x1, image.width())
    y1 = min(y1, image.height())
    dark = set()
    for y in range(max(0, y0), y1):
        for x in range(max(0, x0), x1):
            if _luminance(data, stride, x, y) < threshold:
                dark.add((x, y))
    return dark


def _neighbours(x: int, y: int) -> Iterable[tuple[int, int]]:
    yield x - 1, y
    yield x + 1, y
    yield x, y - 1
    yield x, y + 1


def _components(
    dark: set[tuple[int, int]], bounds: tuple[int, int, int, int]
) -> list[set[tuple[int, int]]]:
    """The connected groups of dark pixels."""
    x0, y0, x1, y1 = bounds
    remaining = set(dark)
    groups = []
    while remaining:
        seed = remaining.pop()
        group = {seed}
        stack = [seed]
        while stack:
            cx, cy = stack.pop()
            for nx, ny in _neighbours(cx, cy):
                if not (x0 <= nx < x1 and y0 <= ny < y1):
                    continue
                if (nx, ny) in remaining:
                    remaining.discard((nx, ny))
                    group.add((nx, ny))
                    stack.append((nx, ny))
        groups.append(group)
    return groups


def _grow(
    dark: set[tuple[int, int]],
    seed: tuple[int, int],
    bounds: tuple[int, int, int, int],
) -> set[tuple[int, int]]:
    """The dark pixels connected to a seed."""
    x0, y0, x1, y1 = bounds
    if seed not in dark:
        return set()
    group = {seed}
    stack = [seed]
    while stack:
        cx, cy = stack.pop()
        for nx, ny in _neighbours(cx, cy):
            if not (x0 <= nx < x1 and y0 <= ny < y1):
                continue
            if (nx, ny) in dark and (nx, ny) not in group:
                group.add((nx, ny))
                stack.append((nx, ny))
    return group


def _dilate(
    shape: set[tuple[int, int]],
    reach: int,
    bounds: tuple[int, int, int, int],
) -> set[tuple[int, int]]:
    """A shape grown by a few pixels, to take its rim with it."""
    x0, y0, x1, y1 = bounds
    grown: set[tuple[int, int]] = set()
    for x, y in shape:
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                nx, ny = x + dx, y + dy
                if x0 <= nx < x1 and y0 <= ny < y1:
                    grown.add((nx, ny))
    return grown


def _erode(
    shape: set[tuple[int, int]],
    radius: int,
    bounds: tuple[int, int, int, int],
) -> set[tuple[int, int]]:
    """A shape shrunk, keeping only its solid middle."""
    x0, y0, x1, y1 = bounds
    out = set()
    for x, y in shape:
        keep = True
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if (x + dx, y + dy) not in shape:
                    keep = False
                    break
            if not keep:
                break
        if keep:
            out.add((x, y))
    return out


def _crown_mask(image: QImage) -> set[tuple[int, int]]:
    """The pixels of the crown's baked rune, with its rim.

    The crackle of the bronze is dark as well as the rune, but it is
    thin: the shape is thinned before it is measured, so only the
    strokes of the rune are kept.
    """
    data = bytes(image.constBits())
    stride = image.bytesPerLine()
    box = CROWN_BOX
    dark = _dark_pixels(image, data, stride, box, _CROWN_DARK)
    core = _erode(dark, _CROWN_THIN, box)
    if len(core) < 100:
        core = dark
    return _dilate(core, _CROWN_REACH, box)


def _inpaint(
    source: QImage,
    out: QImage,
    mask: set[tuple[int, int]],
    bounds: tuple[int, int, int, int],
) -> None:
    """Fill the masked pixels with the bronze around them.

    The cut is filled first with the tone of the bronze beside it, then
    the whole image is softened and the softened colour is taken back
    for the cut alone.  The bronze of the tooth then runs into the
    patch, instead of stopping dead at its edge.
    """
    if not mask:
        return

    pixels = _Pixels(source)
    for x, y in mask:
        out.setPixelColor(x, y, _surrounding(pixels, mask, x, y))

    # The softening is done on the part of the artwork the cut is in,
    # which is a fraction of the whole.
    x0, y0, x1, y1 = bounds
    area = out.copy(QRect(x0, y0, x1 - x0, y1 - y0))
    softened = area
    for shrink in (16, 6):
        width = max(1, softened.width() // shrink)
        height = max(1, softened.height() // shrink)
        softened = softened.scaled(
            width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
        ).scaled(
            softened.width(),
            softened.height(),
            Qt.IgnoreAspectRatio,
            Qt.SmoothTransformation,
        )

    for x, y in mask:
        out.setPixelColor(x, y, softened.pixelColor(x - x0, y - y0))

    _texture(out, mask)


def _texture(out: QImage, mask: set[tuple[int, int]]) -> None:
    """Give the filled cuts the hammered grain of the metal.

    The grain is taken from a clean stretch of the skull's own bronze
    and laid over the patch, so the repaired area looks worked rather
    than sanded flat.
    """
    if not mask:
        return
    donor = out.copy(QRect(*_GRAIN_RECT))
    if donor.isNull():
        return
    width = donor.width()
    height = donor.height()
    soft = donor.scaled(
        max(1, width // 4), max(1, height // 4),
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
    ).scaled(width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

    grain_pixels = _Pixels(donor)
    soft_pixels = _Pixels(soft)
    # The grain of each cell of the donor is worked out once.
    grain = [
        _grain(int(grain_pixels.luma(x, y) - soft_pixels.luma(x, y)))
        for y in range(height)
        for x in range(width)
    ]
    x0, y0 = _GRAIN_RECT[0], _GRAIN_RECT[1]
    for x, y in mask:
        strength = grain[((y - y0) % height) * width + ((x - x0) % width)]
        base = out.pixelColor(x, y)
        out.setPixelColor(
            x,
            y,
            QColor(
                _clamp(base.red() + strength),
                _clamp(base.green() + strength),
                _clamp(base.blue() + strength),
            ),
        )


def _luma(colour: QColor) -> int:
    return (colour.red() + colour.green() + colour.blue()) // 3


def _grain(value: int) -> int:
    """The grain of the metal, kept to a sensible strength."""
    if value > 26:
        return 26
    if value < -26:
        return -26
    return value


def _clamp(value: int) -> int:
    return 0 if value < 0 else (255 if value > 255 else value)


def _surrounding(
    pixels: _Pixels,
    mask: set[tuple[int, int]],
    x: int,
    y: int,
    reach: int = 4,
) -> QColor:
    """The colour of the bronze just outside a cut.

    Only the lit bronze is used, so that a patch is repaired with the
    metal rather than with the shadow the cut left in it.
    """
    red = green = blue = 0
    count = 0
    shadow = None
    width = pixels._width
    height = pixels._height
    for distance in range(2, reach):
        for nx, ny in (
            (x - distance, y),
            (x + distance, y),
            (x, y - distance),
            (x, y + distance),
        ):
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if (nx, ny) in mask:
                continue
            r, g, b = pixels.colour(nx, ny)
            if (r + g + b) / 3 < 45:
                if shadow is None:
                    shadow = (r, g, b)
                continue
            red += r
            green += g
            blue += b
            count += 1
    if not count:
        if shadow is not None:
            return QColor(*shadow)
        r, g, b = pixels.colour(x, y)
        return QColor(r, g, b)
    return QColor(red // count, green // count, blue // count)


# ---- Engraving ----------------------------------------------------------


def _engrave_crown(painter: QPainter, mask: QImage, x: int, y: int) -> None:
    """Cut a rune into the crown's plate.

    The plate's other marks are grooves: a hot rim along the lower-left
    edge of the cut and a soft glow around them.
    """
    if mask.isNull():
        return
    height = mask.height()
    width = mask.width()

    rim_colour = QLinearGradient(0, 0, 0, height)
    rim_colour.setColorAt(0.0, QColor(255, 140, 30))
    rim_colour.setColorAt(0.45, QColor(255, 178, 62))
    rim_colour.setColorAt(1.0, QColor(255, 212, 118))

    groove_colour = QLinearGradient(0, 0, 0, height)
    groove_colour.setColorAt(0.0, QColor(34, 14, 4))
    groove_colour.setColorAt(0.55, QColor(58, 23, 7))
    groove_colour.setColorAt(1.0, QColor(80, 33, 10))

    painter.drawImage(x - _GLOW_PAD, y - _GLOW_PAD, _glow(mask))
    painter.drawImage(x, y, _tint(mask, QBrush(groove_colour)))
    painter.drawImage(x, y, _tint(_offset(mask, -2, 2), QBrush(rim_colour)))


def _glow(mask: QImage) -> QImage:
    """The warm halo the cut throws into the bronze.

    The halo is given room to spread: the mask itself is cropped tight
    to the ink, so a blur built on it would be cut off along its top
    and left edges.
    """
    pad = _GLOW_PAD
    padded = QImage(
        mask.width() + pad * 2, mask.height() + pad * 2, QImage.Format_ARGB32
    )
    padded.fill(Qt.transparent)
    painter = QPainter(padded)
    painter.drawImage(pad, pad, mask)
    painter.end()
    return _tint(_blur(padded, 7), QColor(255, 140, 35, 130))


def _blur(mask: QImage, radius: int) -> QImage:
    """The mask, blurred.

    The letters are cut thin, so a blur that keeps its weight has to be
    done on the ink itself rather than on a shrunken copy of it.
    """
    if radius < 1:
        return mask
    width = mask.width()
    height = mask.height()
    alpha = mask.convertToFormat(QImage.Format_Alpha8)
    raw = bytes(alpha.constBits())
    stride = alpha.bytesPerLine()
    values = [
        [raw[y * stride + x] for x in range(width)] for y in range(height)
    ]

    for row in values:
        for x in range(width):
            low = max(0, x - radius)
            high = min(width, x + radius + 1)
            row[x] = sum(row[low:high]) // (high - low)
    for x in range(width):
        column = [values[y][x] for y in range(height)]
        for y in range(height):
            low = max(0, y - radius)
            high = min(height, y + radius + 1)
            values[y][x] = sum(column[low:high]) // (high - low)

    out = QImage(mask.size(), QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    for y in range(height):
        for x in range(width):
            if values[y][x]:
                out.setPixelColor(x, y, QColor(255, 255, 255, values[y][x]))
    return out


def _tint(mask: QImage, colour) -> QImage:
    """The mask, in the given colour."""
    out = QImage(mask.size(), QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    painter.drawImage(0, 0, mask)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(out.rect(), colour)
    painter.end()
    return out


def _offset(mask: QImage, dx: int, dy: int) -> QImage:
    """The mask moved, with the original cut out of it.

    What is left is the sliver along the lower-left edge of the cut.
    The ink is made solid first, so the sliver is a clean band rather
    than a scatter of half-transparent pixels.
    """
    solid = _solid(mask)
    out = QImage(solid.size(), QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    painter.drawImage(dx, dy, solid)
    painter.setCompositionMode(QPainter.CompositionMode_SourceOut)
    painter.drawImage(0, 0, solid)
    painter.end()
    return out


def _solid(mask: QImage) -> QImage:
    """The mask with its ink made solid."""
    out = QImage(mask.size(), QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    for y in range(mask.height()):
        for x in range(mask.width()):
            if mask.pixelColor(x, y).alpha() >= 128:
                out.setPixelColor(x, y, QColor(255, 255, 255, 255))
    return out


def _soften(mask: QImage, shrink: int) -> QImage:
    """The mask, blurred."""
    width = max(1, mask.width() // max(1, shrink))
    height = max(1, mask.height() // max(1, shrink))
    small = mask.scaled(width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return small.scaled(
        mask.width(), mask.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation
    )



