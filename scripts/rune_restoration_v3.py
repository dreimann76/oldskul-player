"""Rune restoration, v3: native engraving, with the donor for geometry.

The first transplant took the donor's geometry and re-rendered it; the
second took the donor's pixels.  Both were wrong in the same way: the
donor's *material* came with it, and the donor's bronze does not match
the skull's.

This uses the donor for one thing only - the shape of the runes - and
engraves them the way the skull's own runes are engraved: the bronze
is the skull's, the cut is the skull's, the bevel is the skull's.

The pipeline, for each rune:

* the donor's ink is reduced to an outline, and that outline becomes
  a polygon in the skull's frame, at the skull's own scale;
* the rune the skull already carries is taken out with the app's own
  repair, so the bronze beside it runs into the patch;
* the new rune is cut in, with the app's own conventions.

The three candidates differ only in how the cut is treated:

* **A** the app's existing carving: a flat black cut with a bright
  bevel along its lower-left edge;
* **B** the same geometry with a deeper cut - a graded groove, a
  wider bevel and a shadow inside the upper edge - to read as carved
  rather than printed;
* **C** a hybrid: the cut is filled with the skull's own bronze,
  darkened, so the crackle runs through it, and the rim is the skull's.

Run it with::

    python scripts/rune_restoration_v3.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "docs" / "images" / "rune-restoration-v3"
OUT.mkdir(parents=True, exist_ok=True)
DONOR_PATH = ROOT / "dist" / "Bronze Rune Skull with Glowing Futhark Jaw.png"

app = QApplication.instance() or QApplication([])

import rune_engraving as R  # noqa: E402
from oldskul.skull.assets import load_base_image  # noqa: E402

log: list[str] = []


def say(text: str = "") -> None:
    print(text)
    log.append(text)


# ---- Helpers ---------------------------------------------------------------


def to_rgb(image: QImage) -> np.ndarray:
    """A QImage as an RGB array, top row first."""
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = image.width(), image.height()
    raw = np.frombuffer(
        bytes(image.constBits()), dtype=np.uint8
    ).reshape(height, image.bytesPerLine() // 4, 4)
    return raw[:, :width, :3].copy()


def to_rgba(image: QImage) -> np.ndarray:
    """A QImage as an RGBA array, top row first."""
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = image.width(), image.height()
    raw = np.frombuffer(
        bytes(image.constBits()), dtype=np.uint8
    ).reshape(height, image.bytesPerLine() // 4, 4)
    return raw[:, :width, :4].copy()


def luma(rgb: np.ndarray) -> np.ndarray:
    return (
        0.299 * rgb[..., 0].astype(np.float32)
        + 0.587 * rgb[..., 1].astype(np.float32)
        + 0.114 * rgb[..., 2].astype(np.float32)
    )


def canonical_mask(name: str, height: float) -> np.ndarray:
    """The app's own shape for a rune, at the given height."""
    width = max(1, int(round(R.ASPECT[name] * height)))
    image = QImage(
        width, max(1, int(round(height))), QImage.Format.Format_ARGB32
    )
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(Qt.GlobalColor.white)
    painter.drawPath(R.rune_path(name, 0, 0, height))
    painter.end()
    return (to_rgb(image).mean(axis=2) > 110).astype(np.uint8)


def shape_iou(a: np.ndarray, b: np.ndarray) -> float:
    """How alike two shapes are, ignoring their size and place."""
    if a.shape[0] < 2 or b.shape[0] < 2:
        return 0.0
    ra = cv2.resize(a.astype(np.float32), (64, 64), interpolation=cv2.INTER_AREA)
    rb = cv2.resize(b.astype(np.float32), (64, 64), interpolation=cv2.INTER_AREA)
    ra = (ra > 0.35).astype(np.uint8)
    rb = (rb > 0.35).astype(np.uint8)
    union = np.logical_or(ra > 0, rb > 0).sum()
    if union == 0:
        return 0.0
    return float(np.logical_and(ra > 0, rb > 0).sum()) / float(union)


def save(name: str, rgb: np.ndarray) -> None:
    cv2.imwrite(str(OUT / name), rgb[:, :, ::-1])
    say("   wrote %s" % (OUT / name))


def caption(image: np.ndarray, text: str) -> np.ndarray:
    bar = np.full((26, image.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, text, (8, 18), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (235, 235, 235), 1, cv2.LINE_AA)
    return np.vstack([bar, image])


def crop(image: np.ndarray, box, scale: float = 1.0) -> np.ndarray:
    x, y, w, h = (int(v) for v in box)
    x, y = max(0, x), max(0, y)
    w = min(w, image.shape[1] - x)
    h = min(h, image.shape[0] - y)
    piece = image[y:y + h, x:x + w]
    if scale != 1.0:
        piece = cv2.resize(piece, (int(piece.shape[1] * scale),
                                    int(piece.shape[0] * scale)),
                           interpolation=cv2.INTER_CUBIC)
    return piece


# ---- The two images --------------------------------------------------------

say("the master: the artwork with the relic's runes engraved")
master_image = R.engrave(load_base_image())
master = to_rgb(master_image)
HEIGHT, WIDTH = master.shape[:2]
master_luma = luma(master)
say("   the master is %d x %d" % (WIDTH, HEIGHT))

donor = cv2.imread(str(DONOR_PATH), cv2.IMREAD_COLOR)[:, :, ::-1].copy()
DONOR_H, DONOR_W = donor.shape[:2]
donor_luma = luma(donor)
say("   the donor is %d x %d" % (DONOR_W, DONOR_H))

# The donor's ink: the cracks are one or two pixels wide and the runes'
# strokes are thick, so opening the dark mask drops the cracks.
content = (donor_luma > 10).astype(np.uint8)
flood = content.copy()
pad = np.zeros((DONOR_H + 2, DONOR_W + 2), np.uint8)
cv2.floodFill(flood, pad, (0, 0), 2)
donor_solid = (flood != 2).astype(np.uint8)
dark = ((donor_luma < 55) & (donor_solid > 0)).astype(np.uint8)
kernel = np.ones((5, 5), np.uint8)
donor_stroke = cv2.morphologyEx(dark, cv2.MORPH_OPEN, kernel)
donor_stroke = cv2.morphologyEx(donor_stroke, cv2.MORPH_CLOSE, kernel)


def shapes_in(mask: np.ndarray, region):
    """The separate shapes inside a region of a mask."""
    x0, y0, x1, y1 = region
    window = np.zeros_like(mask)
    window[y0:y1, x0:x1] = mask[y0:y1, x0:x1]
    count, labels, stats, _ = cv2.connectedComponentsWithStats(window, 8)
    out = []
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if area < 120 or h < 20:
            continue
        out.append({"labels": labels, "id": i, "x": int(x), "y": int(y),
                    "w": int(w), "h": int(h), "area": int(area)})
    return out


def cropped(mask: np.ndarray) -> np.ndarray:
    """A mask, cropped to its own extent."""
    ys, xs = np.where(mask > 0)
    return mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


jaw_glyphs = sorted(
    [s for s in shapes_in(donor_stroke, (300, 860, 1150, 1000))
     if 12 <= s["w"] <= 60 and 35 <= s["h"] <= 90 and s["area"] < 1400],
    key=lambda s: s["x"],
)[:7]
crown_glyph = max(
    shapes_in(donor_stroke, (860, 120, 1060, 290)),
    key=lambda s: shape_iou(
        cropped((s["labels"] == s["id"]).astype(np.uint8)),
        canonical_mask("dagaz", 64),
    ),
)


# ---- The geometry ----------------------------------------------------------
#
# The donor's rune is reduced to an outline, and the outline is the
# geometry that gets engraved.  It is scaled up first, so that the
# outline is found on a smooth mask rather than on the donor's own
# pixels, and then simplified to a polygon.

def ink_fraction(mask: np.ndarray) -> float:
    """How much of its own box a rune's ink fills."""
    ys, xs = np.where(mask > 0)
    if not len(xs):
        return 0.0
    box = (xs.max() - xs.min() + 1) * (ys.max() - ys.min() + 1)
    return float(mask.sum()) / float(box)


def stroke_half_width(mask: np.ndarray) -> float:
    """Half the width of a rune's thickest stroke, in pixels.

    The largest distance from the ink to the nearest background is the
    radius of the thickest stroke.
    """
    return float(cv2.distanceTransform(mask, cv2.DIST_L2, 5).max())


def opened_out(name: str, height: float, target: float, resolution: int = 8):
    """The app's own outline for a rune, opened out to the donor's weight.

    The donor draws its runes with heavier strokes than the app
    engraves them - the donor's Othala has a stroke about a fifth of
    its height, the app's about a tenth - and tracing the donor's
    raster would give a soft, rounded, unevenly weighted outline.  So
    the shape comes from the app's vectors and the *weight* comes from
    the donor: the outline is dilated until its stroke is as wide as
    the donor's.

    A dilation is uniform, so the stroke stays even all the way round,
    and the shape is scaled afterwards, so the proportion of the rune
    that is stroke is the donor's.
    """
    mask = canonical_mask(name, height * resolution)
    base = stroke_half_width(mask)
    # Half way to the donor's weight.  The donor's rune is a few dozen
    # pixels across, and its weight cannot be traced without a rounded,
    # uneven outline - so the weight is approached, not imposed, and
    # the shape keeps its form.
    target_radius = (base + target * height * resolution) / 2.0
    best = None
    for radius in range(0, int(resolution * height * 0.12) + 1):
        if radius:
            grown = cv2.dilate(mask, np.ones((radius * 2 + 1,) * 2, np.uint8))
        else:
            grown = mask
        width = stroke_half_width(grown)
        if best is None or abs(width - target_radius) < abs(best[0] - target_radius):
            best = (width, radius, grown)
    width, radius, grown = best
    return (grown, radius / float(height * resolution),
            width / float(height * resolution),
            base / float(height * resolution))


def mask_polygons(mask: np.ndarray, epsilon: float = 0.8):
    """A mask's outline, as polygons."""
    contours, _ = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    polygons = []
    for contour in contours:
        simplified = cv2.approxPolyDP(contour, epsilon, True)
        polygons.append(simplified.reshape(-1, 2).astype(np.float64))
    return polygons


def donor_polygons(shape, epsilon: float = 0.55):
    """A rune's outline, as polygons, in the donor's own pixels."""
    mask = (shape["labels"] == shape["id"]).astype(np.uint8)
    ys, xs = np.where(mask > 0)
    cut = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1] * 255
    big = cv2.resize(cut, (cut.shape[1] * 4, cut.shape[0] * 4),
                     interpolation=cv2.INTER_CUBIC)
    big = (big > 110).astype(np.uint8)
    contours, hierarchy = cv2.findContours(
        big, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE
    )
    polygons = []
    for contour in contours:
        simplified = cv2.approxPolyDP(contour, epsilon * 4.0, True)
        polygons.append(simplified.reshape(-1, 2).astype(np.float64) / 4.0)
    # The holes are kept: they are added to the path as subpaths and
    # the odd-even fill cuts them out, which is how the rune's
    # hollow centre is made.
    return polygons


def place_polygons(polygons, donor_box, scale, master_centre):
    """The polygons, moved into the skull's frame.

    The scale is uniform, so the donor's proportions survive: a rune
    that the donor draws wider than the skull does is engraved wider
    here too, rather than squeezed back into the old slot.
    """
    origin = np.array(donor_box[:2], np.float64)
    offset = (np.array(master_centre, np.float64)
              - (origin + np.array(donor_box[2:4], np.float64) / 2.0) * scale)
    placed = []
    for polygon in polygons:
        placed.append((polygon + origin) * scale + offset)
    return placed


def path_from_polygons(polygons) -> QPainterPath:
    """A path from the polygons, filled odd-even so the holes stay."""
    path = QPainterPath()
    path.setFillRule(Qt.OddEvenFill)
    for polygon in polygons:
        path.addPolygon(
            [QPointF(float(x), float(y)) for x, y in polygon]
        )
    path.closeSubpath()
    return path


# ---- The three candidates --------------------------------------------------

def engrave_native(painter: QPainter, path: QPainterPath) -> None:
    """Candidate A: the app's own carving.

    A flat black cut with a bright bevel along the lower-left edge -
    the same two calls the jaw's runes are cut with.
    """
    painter.setBrush(Qt.NoBrush)
    pen = QPen(QColor(255, 214, 150))
    pen.setWidthF(1.8)
    painter.setPen(pen)
    painter.drawPath(path.translated(-1.0, 1.0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor(5, 3, 1)))
    painter.drawPath(path)


def path_mask(path: QPainterPath, width: int, height: int) -> np.ndarray:
    """A path, rasterised into a float mask."""
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(Qt.GlobalColor.white)
    painter.drawPath(path)
    painter.end()
    return to_rgb(image).mean(axis=2) / 255.0


def groove_fields(path: QPainterPath, width: int, height: int):
    """What a groove in the metal needs: where it is, how deep, and which way is up.

    The mask is the cut itself, the distance is how far each pixel is
    from the edge of it, and the grade is the crown's own: a groove
    is deepest - and so darkest - at the top, and warms towards the
    bottom where the light reaches further in.
    """
    mask = path_mask(path, width, height)
    solid = (mask > 0.5).astype(np.uint8)
    distance = cv2.distanceTransform(solid, cv2.DIST_L2, 5)
    rows = np.where(solid.any(axis=1))[0]
    grade = np.zeros((height, width), np.float32)
    if len(rows) and rows[-1] > rows[0]:
        grade[:] = ((np.arange(height, dtype=np.float32)[:, None] - rows[0])
                    / float(rows[-1] - rows[0]))
    # How wide a wall this stroke can carry.  A narrow stroke cannot
    # take a wide wall - shaded on both sides it stops being a cut
    # and becomes a tube - so the wall is a fraction of the stroke's
    # own width, and never more than a couple of pixels.
    local = cv2.dilate(distance, np.ones((13, 13), np.uint8)).astype(np.float32)
    wall = np.clip(0.30 * local, 0.8, 2.6)
    band = np.clip(1.0 - distance / np.maximum(wall, 0.8), 0.0, 1.0)
    # The wall is softened, so that it reads as the rounding of a
    # groove rather than as a line drawn inside it.
    band = cv2.GaussianBlur(band, (0, 0), 0.8) * (distance > 0)

    # Which way each wall faces.  The gradient of the distance points
    # into the cut, which is the way the wall beside it faces; the
    # light comes from the lower left, where the app's own bevel
    # catches it, so a wall is lit when it looks that way.
    smooth = cv2.GaussianBlur(distance, (0, 0), 1.0)
    rows_g, columns_g = np.gradient(smooth)
    facing = -columns_g + rows_g
    scale = max(1.0, float(np.abs(facing).max()))
    lit = band * np.clip(facing / scale, 0.0, 1.0)
    dark = band * np.clip(-facing / scale, 0.0, 1.0)
    return mask, distance, grade, lit, dark


def engrave_deep(painter: QPainter, path: QPainterPath, fields) -> None:
    """Candidate B: the app's cut, but carved deeper.

    The cut keeps the app's bright lip along the lower-left edge, and
    gains the two things the flat cut does not have: a floor that
    grades from the dark of the top to the warmth of the bottom, the
    way the crown's own groove does, and walls that shade with the
    light - the upper wall in shadow, the lower wall catching it - so
    the rune reads as a groove in the metal rather than a shape
    printed on it.
    """
    mask, distance, grade, lit, dark = fields
    width, height = mask.shape[1], mask.shape[0]

    deep = np.array([7.0, 3.0, 1.0], np.float32)
    shallow = np.array([22.0, 10.0, 3.0], np.float32)
    floor = deep[None, None, :] + (shallow - deep)[None, None, :] * grade[:, :, None]
    floor = floor + lit[:, :, None] * np.array([30.0, 18.0, 6.0], np.float32)
    floor = floor - dark[:, :, None] * np.array([8.0, 5.0, 2.0], np.float32)
    floor = np.clip(floor, 0, 255).astype(np.uint8)

    # The app's own bevel, drawn first so that the cut covers its
    # inner half and only the lip outside the contour is left.
    painter.setBrush(Qt.NoBrush)
    pen = QPen(QColor(255, 214, 150))
    pen.setWidthF(1.8)
    painter.setPen(pen)
    painter.drawPath(path.translated(-1.0, 1.0))

    cut = QImage(floor.data, width, height, width * 3,
                 QImage.Format.Format_RGB888)
    painter.save()
    painter.setClipPath(path)
    painter.drawImage(0, 0, cut)
    painter.restore()


def engrave_hybrid(painter: QPainter, path: QPainterPath, fields,
                   surface: np.ndarray, offset) -> None:
    """Candidate C: the skull's own bronze in the cut.

    The cut is filled with the metal that is already there, darkened
    and warmed, so the crackle runs through it and the rune looks like
    the bronze itself was worked - not like a shape laid over it. The
    walls are shaded the way the deeper cut shades them, so the bronze
    in the groove still reads as a recess.
    """
    mask, distance, grade, lit, dark = fields
    width, height = mask.shape[1], mask.shape[0]

    metal = surface.astype(np.float32) * 0.26 + np.array([9.0, 4.0, 1.0],
                                                          np.float32)
    metal = metal + lit[:, :, None] * np.array([40.0, 24.0, 9.0], np.float32)
    metal = metal - dark[:, :, None] * np.array([10.0, 6.0, 2.0], np.float32)
    metal = np.clip(metal, 0, 255).astype(np.uint8)

    painter.setBrush(Qt.NoBrush)
    pen = QPen(QColor(255, 214, 150))
    pen.setWidthF(1.8)
    painter.setPen(pen)
    painter.drawPath(path.translated(-1.0, 1.0))

    cut = QImage(metal.data, width, height, width * 3,
                 QImage.Format.Format_RGB888)
    painter.save()
    painter.setClipPath(path)
    painter.drawImage(0, 0, cut)
    painter.restore()


# ---- Working on one rune ---------------------------------------------------

def engrave_jaw_rune(base: QImage, name: str, box, polygons, candidate: str):
    """One jaw rune, engraved the way the candidate asks for."""
    x, y, w, h = box
    out = base.copy()

    # Take the rune the skull already carries out, with the app's own
    # repair: the bronze beside the cut is run into the patch, and the
    # hammered grain of the metal is laid over it.
    old = canonical_mask(name, float(h))
    old_full = np.zeros((HEIGHT, WIDTH), np.uint8)
    old_full[y:y + h, x:x + w] = old * 255
    old_full = cv2.dilate(old_full, np.ones((7, 7), np.uint8))
    pixels = set()
    ys, xs = np.where(old_full > 0)
    for row, column in zip(ys.tolist(), xs.tolist()):
        pixels.add((column, row))
    bounds = (max(0, x - 48), max(0, y - 48),
              min(WIDTH, x + w + 48), min(HEIGHT, y + h + 48))
    R._inpaint(base, out, pixels, bounds)

    path = path_from_polygons(polygons)
    surface = to_rgb(out)

    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if candidate == "A":
        engrave_native(painter, path)
    else:
        fields = groove_fields(path, WIDTH, HEIGHT)
        if candidate == "B":
            engrave_deep(painter, path, fields)
        else:
            engrave_hybrid(painter, path, fields, surface, (x, y, w, h))
    painter.end()
    return out


def crown_groove(mask_image: QImage):
    """The crown's groove, with its walls shaded.

    The colour is the crown's own - the same three stops the app
    grades its cut with - and the walls are given the same treatment
    the jaw's deeper cut has, so the plate's rune reads as a groove
    and not as a shape painted on the plate.
    """
    ink, distance, band, lit, dark = mask_fields(mask_image)
    height, width = ink.shape
    stops = np.array([[34.0, 14.0, 4.0], [58.0, 23.0, 7.0],
                       [80.0, 33.0, 10.0]], np.float32)
    ramp = np.linspace(0.0, 2.0, height, dtype=np.float32)
    colour = np.empty((height, width, 3), np.float32)
    for row in range(height):
        level = ramp[row]
        low = int(min(1.0, level))
        colour[row, :] = stops[low] + (stops[low + 1] - stops[low]) * (level - low)
    colour = colour + lit[:, :, None] * np.array([26.0, 15.0, 5.0], np.float32)
    colour = colour - dark[:, :, None] * np.array([10.0, 6.0, 2.0], np.float32)
    colour = np.clip(colour, 0, 255).astype(np.uint8)

    rgba = to_rgba(mask_image)
    pixels = np.dstack([colour, rgba[:, :, 3:4]])
    image = QImage(pixels.data, width, height, width * 4,
                   QImage.Format.Format_RGBA8888)
    return image


def mask_fields(mask_image: QImage):
    """The same wall fields as the jaw's cut, for a baked mask."""
    ink = (to_rgb(mask_image).mean(axis=2) > 110).astype(np.uint8)
    distance = cv2.distanceTransform(ink, cv2.DIST_L2, 5)
    local = cv2.dilate(distance, np.ones((13, 13), np.uint8)).astype(np.float32)
    wall = np.clip(0.30 * local, 0.8, 2.6)
    band = np.clip(1.0 - distance / np.maximum(wall, 0.8), 0.0, 1.0)
    band = cv2.GaussianBlur(band, (0, 0), 0.8) * (distance > 0)
    smooth = cv2.GaussianBlur(distance, (0, 0), 1.0)
    rows_g, columns_g = np.gradient(smooth)
    facing = -columns_g + rows_g
    scale = max(1.0, float(np.abs(facing).max()))
    lit = band * np.clip(facing / scale, 0.0, 1.0)
    dark = band * np.clip(-facing / scale, 0.0, 1.0)
    return ink, distance, band, lit, dark


def engrave_crown_rune(base: QImage, mask_image: QImage, at, candidate: str):
    """The crown's Dagaz, engraved the way the crown's other marks are."""
    x, y = at
    out = base.copy()

    old = to_rgb(mask_image).mean(axis=2)
    old_full = np.zeros((HEIGHT, WIDTH), np.uint8)
    old_full[y:y + old.shape[0], x:x + old.shape[1]] = (old > 110).astype(np.uint8) * 255
    old_full = cv2.dilate(old_full, np.ones((13, 13), np.uint8))
    pixels = set()
    ys, xs = np.where(old_full > 0)
    for row, column in zip(ys.tolist(), xs.tolist()):
        pixels.add((column, row))
    bounds = (max(0, x - 48), max(0, y - 48),
              min(WIDTH, x + old.shape[1] + 48),
              min(HEIGHT, y + old.shape[0] + 48))
    R._inpaint(base, out, pixels, bounds)

    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if candidate == "B":
        # The crown's own groove, with its walls shaded: the rim and
        # the glow stay exactly where the app puts them, so the plate
        # keeps its light.
        painter.drawImage(x - R._GLOW_PAD, y - R._GLOW_PAD,
                          R._glow(mask_image))
        painter.drawImage(x, y, crown_groove(mask_image))
        rim = QLinearGradient(0, y, 0, y + mask_image.height())
        rim.setColorAt(0.0, QColor(255, 140, 30))
        rim.setColorAt(0.45, QColor(255, 178, 62))
        rim.setColorAt(1.0, QColor(255, 212, 118))
        painter.drawImage(x, y, R._tint(R._offset(mask_image, -2, 2),
                                        QBrush(rim)))
    else:
        R._engrave_crown(painter, mask_image, x, y)
    painter.end()
    return out


# ---- The three runes under test --------------------------------------------

def rune_weights() -> dict:
    """The stroke of each jaw rune, as a share of its own height."""
    weights = {}
    for name in R.JAW_WORD:
        mask = canonical_mask(name, 200.0)
        weights.setdefault(name, []).append(
            stroke_half_width(mask) / 200.0
        )
    return {name: sum(values) / len(values)
            for name, values in weights.items()}


JAW_TARGETS = [
    {"name": "othala", "letter": "O",
     "donor": jaw_glyphs[0], "kind": "jaw"},
    {"name": "uruz", "letter": "U",
     "donor": jaw_glyphs[5], "kind": "jaw"},
]
CROWN_TARGET = {"name": "dagaz", "letter": "D",
                "donor": crown_glyph, "kind": "crown"}


def jaw_box(name: str):
    """Where the skull engraves a jaw rune."""
    for rune_name, (centre, top, height) in zip(R.JAW_WORD, R.JAW_PLACEMENT):
        if rune_name == name:
            width = R.ASPECT[name] * height
            return (int(round(centre - width / 2.0)), int(top),
                    int(round(width)), int(height))
    raise KeyError(name)


def master_centre(name: str):
    """The centre of the rune the skull already carries."""
    x, y, w, h = jaw_box(name)
    mask = canonical_mask(name, float(h))
    ys, xs = np.where(mask > 0)
    return (x + (xs.min() + xs.max()) / 2.0, y + (ys.min() + ys.max()) / 2.0)


def donor_box_of(shape) -> tuple:
    mask = (shape["labels"] == shape["id"]).astype(np.uint8)
    ys, xs = np.where(mask > 0)
    return (int(shape["x"]), int(shape["y"]),
            int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


def build_geometry(shape, name: str, kind: str):
    """The rune's outline, in the skull's frame.

    The shape comes from the app's own vectors, opened out to the
    weight the donor draws it at, and scaled uniformly to sit in the
    skull's slot.
    """
    mask = (shape["labels"] == shape["id"]).astype(np.uint8)
    ys, xs = np.where(mask > 0)
    donor_box = (int(shape["x"]), int(shape["y"]),
                 int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))
    donor_weight = stroke_half_width(mask) / float(donor_box[3])

    slot = jaw_box(name) if kind == "jaw" else crown_box()
    grown, delta, weight, base = opened_out(name, float(slot[3]), donor_weight)
    polygons = mask_polygons(grown)

    ys, xs = np.where(grown > 0)
    width = xs.max() - xs.min() + 1
    height = ys.max() - ys.min() + 1
    scale = min(slot[2] / float(width), slot[3] / float(height))
    middle = ((xs.min() + xs.max()) / 2.0, (ys.min() + ys.max()) / 2.0)
    centre = (slot[0] + slot[2] / 2.0, slot[1] + slot[3] / 2.0)

    placed = []
    for polygon in polygons:
        points = polygon - np.array(middle, np.float64)
        placed.append(points * scale + np.array(centre, np.float64))
    return (placed, scale, donor_box, delta, donor_weight, weight, base, slot)


def crown_box():
    """Where the skull engraves the crown's Dagaz."""
    x, y, height = R._crown_placement()
    return (int(round(x)), int(round(y)),
            int(round(R.ASPECT["dagaz"] * height)), int(height))


def mask_from_polygons(polygons):
    """The polygons, rasterised, with where they sit."""
    points = np.vstack(polygons)
    x0 = int(np.floor(points[:, 0].min())) - 2
    y0 = int(np.floor(points[:, 1].min())) - 2
    x1 = int(np.ceil(points[:, 0].max())) + 3
    y1 = int(np.ceil(points[:, 1].max())) + 3
    image = QImage(x1 - x0, y1 - y0, QImage.Format.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    painter.setBrush(Qt.GlobalColor.white)
    moved = [[(x - x0, y - y0) for x, y in polygon] for polygon in polygons]
    painter.drawPath(path_from_polygons(moved))
    painter.end()
    return image, (x0, y0)


# ---- Rendering -------------------------------------------------------------

RENDERS = {}
say("")
say("the runes under test:")
for target in JAW_TARGETS:
    (polygons, scale, box, delta, donor_weight, weight, base,
     slot) = build_geometry(
        target["donor"], target["name"], target["kind"]
    )
    target["polygons"] = polygons
    target["scale"] = scale
    target["donor_box"] = box
    target["delta"] = delta
    points = np.vstack(polygons)
    say("   %-8s %s  the donor draws it %d x %d with a stroke %.0f%% of its"
        " height; the app's outline has one of %.0f%%, so it is opened out"
        " to %.0f%%"
        % (target["name"], target["letter"], box[2], box[3],
           donor_weight * 100, base * 100, weight * 100))
    say("            engraved %.0f x %.0f px at x %.1f y %.1f, in a slot of"
        " %d x %d"
        % (points[:, 0].max() - points[:, 0].min(),
           points[:, 1].max() - points[:, 1].min(),
           points[:, 0].min(), points[:, 1].min(),
           slot[2], slot[3]))

say("   the jaw's own runes, the stroke each is drawn at:")
for name, share in rune_weights().items():
    say("      %-8s %.0f%% of its height" % (name, share * 100))

for target in JAW_TARGETS:
    name = target["name"]
    for candidate in ("A", "B", "C"):
        RENDERS[(name, candidate)] = engrave_jaw_rune(
            master_image, name, jaw_box(name), target["polygons"], candidate
        )

crown_x, crown_y, crown_height = R._crown_placement()
crown_mask = R._rune_mask(R.CROWN_RUNE, crown_height)
crown_origin = (int(round(crown_x)), int(round(crown_y)))
crown_ink = (to_rgb(crown_mask).mean(axis=2) > 110).astype(np.uint8)
crown_shape = CROWN_TARGET["donor"]
crown_donor = (crown_shape["labels"] == crown_shape["id"]).astype(np.uint8)
crown_donor_rows = np.where(crown_donor.any(axis=1))[0]
crown_donor_weight = (stroke_half_width(crown_donor)
                      / float(crown_donor_rows[-1] - crown_donor_rows[0] + 1))
say("   dagaz   D  the crown's rune is the app's own baked mask, %d x %d,"
    % (crown_ink.shape[1], crown_ink.shape[0]))
say("            with a stroke %.0f%% of its height; the donor draws its"
    " own at %.0f%%, so the shape is kept as it is"
    % (100 * stroke_half_width(crown_ink) / crown_ink.shape[0],
       100 * crown_donor_weight))
for candidate in ("A", "B", "C"):
    RENDERS[("dagaz", candidate)] = engrave_crown_rune(
        master_image, crown_mask, crown_origin, candidate
    )


def rgb_of(image: QImage) -> np.ndarray:
    return to_rgb(image)


# ---- The geometry on its own ------------------------------------------------

for target in JAW_TARGETS:
    polygons = target["polygons"]
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    painter.setBrush(Qt.GlobalColor.white)
    painter.drawPath(path_from_polygons(polygons))
    painter.end()
    save("geometry-%s.png" % target["name"], to_rgb(image))

# The crown's rune is not rebuilt from vectors, so its own mask is
# what is shown.
image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
image.fill(Qt.transparent)
painter = QPainter(image)
painter.drawImage(crown_origin[0], crown_origin[1], crown_mask)
painter.end()
save("geometry-dagaz.png", to_rgb(image))

# ---- The review assets -----------------------------------------------------

def stack(rows, gap=8):
    out = rows[0]
    for row in rows[1:]:
        out = np.vstack([out, np.full((gap, out.shape[1], 3), 90, np.uint8), row])
    return out


def pair(left, right, gap=8):
    height = max(left.shape[0], right.shape[0])
    canvas = np.full((height, left.shape[1] + gap + right.shape[1], 3), 24, np.uint8)
    canvas[:left.shape[0], :left.shape[1]] = left
    canvas[:right.shape[0], left.shape[1] + gap:] = right
    return canvas


def fit_height(image: np.ndarray, height: int) -> np.ndarray:
    scale = height / image.shape[0]
    return cv2.resize(image, (int(image.shape[1] * scale), height),
                      interpolation=cv2.INTER_CUBIC)


def fit_width(image: np.ndarray, width: int) -> np.ndarray:
    scale = width / image.shape[1]
    return cv2.resize(image, (width, int(image.shape[0] * scale)),
                      interpolation=cv2.INTER_CUBIC)


# 1. The Othala: master, donor, and the three candidates.
othala = JAW_TARGETS[0]
box = jaw_box("othala")
TOOTH = (box[0] - 46, box[1] - 34, box[2] + 92, box[3] + 68)
DONOR_TOOTH = (othala["donor_box"][0] - 46, othala["donor_box"][1] - 34,
               othala["donor_box"][2] + 92, othala["donor_box"][3] + 68)
PANEL_H = 430

pieces = []
pieces.append(caption(fit_height(crop(master, TOOTH), PANEL_H),
                       "the master, as it is"))
pieces.append(caption(fit_height(crop(donor, DONOR_TOOTH), PANEL_H),
                       "the donor"))
for candidate, label in (("A", "A: the app's own carving"),
                          ("B", "B: a deeper cut"),
                          ("C", "C: the skull's own bronze in the cut")):
    rendered = rgb_of(RENDERS[("othala", candidate)])
    pieces.append(caption(fit_height(crop(rendered, TOOTH), PANEL_H), label))
width = max(piece.shape[1] for piece in pieces)
pieces = [np.pad(piece, ((0, 0), (0, width - piece.shape[1]), (0, 0)),
                 constant_values=24) for piece in pieces]
save("othala-candidates.png", stack(pieces[:2]) if False else
     np.vstack([np.hstack([pieces[0], pieces[1]]),
                np.hstack([pieces[2], pieces[3]]),
                np.hstack([pieces[4], np.zeros_like(pieces[4])])]))

# 2. Before and after, for each of the three runes.
PREFERRED = os.environ.get("OLDSKUL_V3_PREFERRED", "B")
say("")
say("the preferred method is %s" % PREFERRED)

for target in JAW_TARGETS + [CROWN_TARGET]:
    name = target["name"]
    before = master
    after = rgb_of(RENDERS[(name, PREFERRED)])
    if target["kind"] == "jaw":
        x, y, w, h = jaw_box(name)
        window = (x - 46, y - 34, w + 92, h + 68)
    else:
        x, y, w, h = crown_box()
        window = (x - 40, y - 40, w + 80, h + 80)
    row = pair(caption(fit_height(crop(before, window), 430), "before"),
               caption(fit_height(crop(after, window), 430),
                       "after, method %s" % PREFERRED))
    save("%s-before-after.png" % name, row)

# 3. The whole skull, at the size it is drawn and at a display size.
final = master_image
for target in JAW_TARGETS:
    name = target["name"]
    final = engrave_jaw_rune(final, name, jaw_box(name),
                             target["polygons"], PREFERRED)
final = engrave_crown_rune(final, crown_mask, crown_origin, PREFERRED)
final_rgb = rgb_of(final)
save("skull-native-resolution.png", final_rgb)
# The player draws the relic 500 pixels wide by default; that is
# the size the runes are actually seen at.
save("skull-display-size.png", fit_width(final_rgb, 500))

# 4. What was touched, and what was not.
say("")
say("what the restoration touched:")
master_rgb = rgb_of(master_image)
changed = np.any(master_rgb != final_rgb, axis=2)
say("   %d pixels differ from the master, of %d"
    % (int(changed.sum()), changed.size))
ys, xs = np.where(changed)
windows = []
for target in JAW_TARGETS + [CROWN_TARGET]:
    if target["kind"] == "jaw":
        x, y, w, h = jaw_box(target["name"])
        windows.append((x - 48, y - 48, w + 96, h + 96))
    else:
        x, y, w, h = crown_box()
        windows.append((x - 48, y - 48, w + 96, h + 96))
inside = np.zeros(changed.shape, bool)
for x0, y0, w, h in windows:
    inside[max(0, y0):y0 + h, max(0, x0):x0 + w] = True
say("   %d of them are inside the three runes and their surroundings;"
    % int((changed & inside).sum()))
say("   %d are elsewhere" % int((changed & ~inside).sum()))
for target in JAW_TARGETS + [CROWN_TARGET]:
    name = target["name"]
    before = master_rgb
    after = rgb_of(RENDERS[(name, PREFERRED)])
    differ = np.any(before != after, axis=2)
    rows, columns = np.where(differ)
    say("   %-8s %5d px changed, in x %d-%d, y %d-%d"
        % (name, int(differ.sum()), columns.min(), columns.max(),
           rows.min(), rows.max()))

(OUT / "report.log").write_text("\n".join(log) + "\n", encoding="utf-8")
say("")
say("wrote %s" % (OUT / "report.log"))
