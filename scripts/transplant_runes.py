"""Surgical rune transplant: the donor's runes into the master's artwork.

The master is the artwork as the player presents it - the source with
the relic's runes engraved in - because that is where the eight rune
regions are.  The donor is the newly generated skull, which carries
the same eight runes, drawn better.

Nothing is redrawn and nothing is generated.  Each of the master's
runes is located in the donor, the donor's own shape is turned and
fitted to the master's slot - one tooth at a time, never the jaw as a
whole - and cut into the bronze the way the app cuts its own runes: a
flat cut with a bright bevel along the lower-left edge.  The rest of
the master's carve is filled with the master's own plate.

The master's pixels outside the eight editing masks are not touched.

Run it with::

    python scripts/transplant_runes.py

It needs OpenCV and NumPy on top of the project's usual
requirements, and it writes its figures to docs/images/rune-transplant/.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "docs" / "images" / "rune-transplant"
OUT.mkdir(parents=True, exist_ok=True)
DONOR_PATH = ROOT / "dist" / "Bronze Rune Skull with Glowing Futhark Jaw.png"

app = QApplication.instance() or QApplication([])

from oldskul.skull.assets import load_base_image  # noqa: E402
from rune_engraving import (  # noqa: E402
    ASPECT,
    CROWN_RUNE,
    JAW_PLACEMENT,
    JAW_WORD,
    _crown_placement,
    _rune_mask,
    engrave,
    rune_path,
)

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


def luma(rgb: np.ndarray) -> np.ndarray:
    """The luminance of an RGB image, as floats."""
    return (
        0.299 * rgb[..., 0].astype(np.float32)
        + 0.587 * rgb[..., 1].astype(np.float32)
        + 0.114 * rgb[..., 2].astype(np.float32)
    )


def canonical_mask(name: str, height: float) -> np.ndarray:
    """A rune's own shape, at the given height."""
    width = max(1, int(round(ASPECT[name] * height)))
    image = QImage(
        width, max(1, int(round(height))), QImage.Format.Format_ARGB32
    )
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(Qt.GlobalColor.white)
    painter.drawPath(rune_path(name, 0, 0, height))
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


def cropped(mask: np.ndarray) -> np.ndarray:
    """A mask, cropped to its own extent."""
    ys, xs = np.where(mask > 0)
    return mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


# ---- The two images --------------------------------------------------------

say("building the master: the artwork with the relic's runes engraved")
master = to_rgb(engrave(load_base_image()))
HEIGHT, WIDTH = master.shape[:2]
master_luma = luma(master)
say("   the master is %d x %d" % (WIDTH, HEIGHT))

donor = cv2.imread(str(DONOR_PATH), cv2.IMREAD_COLOR)[:, :, ::-1].copy()
DONOR_H, DONOR_W = donor.shape[:2]
donor_luma = luma(donor)
say("   the donor is %d x %d" % (DONOR_W, DONOR_H))

# The skull's own body: the gaps between the teeth are open to the
# bottom, so they are the outside and not holes in the bronze.
content = (donor_luma > 10).astype(np.uint8)
flood = content.copy()
pad = np.zeros((DONOR_H + 2, DONOR_W + 2), np.uint8)
cv2.floodFill(flood, pad, (0, 0), 2)
donor_solid = (flood != 2).astype(np.uint8)
chin = int(np.where(donor_solid.any(axis=1))[0][-1])

# The donor's ink.  The bronze is covered in fine dark cracks, and they
# run into the runes and into the gaps between the teeth, so a plain
# threshold finds one enormous shape.  Opening the dark mask with a 5x5
# kernel drops the cracks - they are one or two pixels wide - and
# leaves the runes, whose strokes are thick.
dark = ((donor_luma < 55) & (donor_solid > 0)).astype(np.uint8)
kernel = np.ones((5, 5), np.uint8)
donor_stroke = cv2.morphologyEx(dark, cv2.MORPH_OPEN, kernel)
donor_stroke = cv2.morphologyEx(donor_stroke, cv2.MORPH_CLOSE, kernel)


def components(mask: np.ndarray, region: tuple[int, int, int, int]):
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
        out.append(
            {"labels": labels, "id": i, "x": int(x), "y": int(y),
             "w": int(w), "h": int(h), "area": int(area)}
        )
    return out


jaw_shapes = components(donor_stroke, (300, 860, 1150, 1000))
jaw_glyphs = sorted(
    [s for s in jaw_shapes
     if 12 <= s["w"] <= 60 and 35 <= s["h"] <= 90 and s["area"] < 1400],
    key=lambda s: s["x"],
)[:7]
crown_shapes = components(donor_stroke, (860, 120, 1060, 290))
crown_glyph = max(
    crown_shapes,
    key=lambda s: shape_iou(
        cropped((s["labels"] == s["id"]).astype(np.uint8)),
        canonical_mask("dagaz", 64),
    ),
)

# ---- The master's eight runes ---------------------------------------------
#
# The master's runes are cut by the app itself: the shape is filled
# flat, and a bright bevel is drawn along its lower-left edge.  Those
# two are known exactly, so the master's rune is measured from the
# app's own drawing rather than guessed at from the pixels.

TARGETS = []
for name, (centre, top, height) in zip(JAW_WORD, JAW_PLACEMENT):
    width = ASPECT[name] * height
    TARGETS.append({"name": name, "kind": "jaw", "x": centre - width / 2.0,
                    "y": float(top), "w": width, "h": float(height)})
crown_x, crown_y, crown_h = _crown_placement()
TARGETS.append({"name": "dagaz", "kind": "crown", "x": float(crown_x),
                "y": float(crown_y), "w": ASPECT["dagaz"] * float(crown_h),
                "h": float(crown_h)})

for target in TARGETS:
    x = int(round(target["x"]))
    y = int(round(target["y"]))
    w = int(round(target["w"]))
    h = int(round(target["h"]))
    target["box"] = (x, y, w, h)

    if target["kind"] == "jaw":
        shape_image = QImage(w, h, QImage.Format.Format_ARGB32)
        shape_image.fill(0)
        painter = QPainter(shape_image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(Qt.GlobalColor.white)
        painter.drawPath(rune_path(target["name"], 0, 0, float(h)))
        painter.end()
        cut = (to_rgb(shape_image).mean(axis=2) > 110).astype(np.uint8)
        # The same shape with its soft edge, so the cut can be blended
        # in without a stair-stepped edge.
        raw = np.frombuffer(bytes(shape_image.constBits()), dtype=np.uint8)
        raw = raw.reshape(h, shape_image.bytesPerLine() // 4, 4)
        target["cut_soft"] = raw[:, :w, 3].astype(np.float32) / 255.0
    else:
        cut = (to_rgb(_rune_mask(CROWN_RUNE, float(crown_h))).mean(axis=2)
               > 110).astype(np.uint8)
        cut = cv2.resize(cut, (w, h), interpolation=cv2.INTER_AREA)
        cut = (cut > 0.5).astype(np.uint8)
        target["cut_soft"] = cut.astype(np.float32)
    target["cut"] = cut

    # The three kinds of pixel around the master's rune: the cut, the
    # bevel that the carving throws, and the bronze around it.
    box_luma = master_luma[y:y + h, x:x + w]
    inside = cut > 0
    near = cv2.dilate(cut, np.ones((7, 7), np.uint8)) > 0
    far = cv2.dilate(cut, np.ones((21, 21), np.uint8)) > 0
    ring = near & ~inside
    ring_values = box_luma[ring]
    threshold = (float(np.percentile(ring_values, 85))
                 if ring_values.size else 0.0)
    target["bevel_mask"] = ring & (box_luma > threshold)
    target["field_mask"] = far & ~near

for target, shape in zip(TARGETS[:7], jaw_glyphs):
    target["donor_shape"] = shape
TARGETS[7]["donor_shape"] = crown_glyph

say("")
say("   the master's runes:")
for target in TARGETS:
    say("     %-8s %-6s box %-22s cut %5d px"
        % (target["name"], target["kind"], str(target["box"]),
           int(target["cut"].sum())))

# ---- The master's teeth ----------------------------------------------------
#
# The jaw is arched, so the gaps between the teeth are not vertical and
# no band of rows finds them all.  Each tooth's edges are found by
# scanning outwards along the rune's own rows.


def tooth_around(x0: int, x1: int, y0: int, y1: int):
    """The tooth that holds a rune."""
    half = max(3, (y1 - y0) // 6)
    band = master_luma[y0 + half:y1 - half]
    if band.size == 0:
        band = master_luma[y0:y1]
    dark = (band < 45).mean(axis=0)

    def edge(direction: int) -> int:
        x = x0 - 1 if direction < 0 else x1 + 1
        while 0 <= x < WIDTH:
            window = dark[max(0, x - 2):x + 3]
            if len(window) and window.mean() > 0.85:
                return x
            x += direction
        return -1

    return edge(-1), edge(1)


say("")
say("the master's teeth, found along each rune's own rows:")
TEETH = []
for target in TARGETS[:7]:
    x, y, w, h = target["box"]
    left, right = tooth_around(x, x + w - 1, y, y + h)
    TEETH.append((left, right))
    say("   %-8s rune x %d..%d   tooth edges x %d and %d"
        % (target["name"], x, x + w - 1, left, right))

# ---- The eight editing masks -----------------------------------------------
#
# Each rune's own region, and the few pixels of bevel around it that
# belong to the same carving.

MASKS = np.zeros((HEIGHT, WIDTH), bool)
for target in TARGETS:
    x, y, w, h = target["box"]
    patch = np.zeros((HEIGHT, WIDTH), np.uint8)
    patch[y:y + h, x:x + w] = 1
    MASKS |= cv2.dilate(patch, np.ones((9, 9), np.uint8)) > 0


# ---- Fitting one rune ------------------------------------------------------

def fit_matrix(angle: float, sx: float, sy: float, centre, target):
    """A turn and a fit, from the donor's crop into the master's box.

    The rune keeps the donor's drawing; the two scales are the ones
    that make it fill the master's slot exactly, which is how the
    master's own runes sit in theirs.
    """
    radians = math.radians(angle)
    alpha, beta = math.cos(radians), math.sin(radians)
    a00, a01 = alpha * sx, beta * sy
    a10, a11 = -beta * sx, alpha * sy
    tx = target[0] - (a00 * centre[0] + a01 * centre[1])
    ty = target[1] - (a10 * centre[0] + a11 * centre[1])
    return np.array([[a00, a01, tx], [a10, a11, ty]], dtype=np.float64)


def place_rune(target):
    """The turn and the fit that bring the donor's rune to its slot.

    Every angle is tried and the one whose ink sits best on the
    master's own ink is kept: each tooth is registered on its own.
    """
    shape = target["donor_shape"]
    mask = (shape["labels"] == shape["id"]).astype(np.uint8)
    ys, xs = np.where(mask > 0)
    # 0 and 255, so that the warp interpolates between the two.
    donor_ink = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1] * 255
    origin = (shape["x"], shape["y"])
    dh, dw = donor_ink.shape

    x, y, w, h = target["box"]
    master_cut = target["cut"]
    m_ys, m_xs = np.where(master_cut > 0)
    master_h = m_ys.max() - m_ys.min() + 1
    master_w = m_xs.max() - m_xs.min() + 1
    # The fit works on the shape's extent, so the two are anchored on
    # their bounding boxes: anchoring one on its centre of mass and
    # the other on its box leaves the rune sitting off its slot.
    anchor = ((m_xs.min() + m_xs.max()) / 2.0,
              (m_ys.min() + m_ys.max()) / 2.0)
    centre = (dw / 2.0, dh / 2.0)

    best = None
    for angle in np.arange(-30, 31, 2.0):
        radians = math.radians(angle)
        turned_w = abs(dw * math.cos(radians)) + abs(dh * math.sin(radians))
        turned_h = abs(dw * math.sin(radians)) + abs(dh * math.cos(radians))
        sx, sy = master_w / turned_w, master_h / turned_h
        matrix = fit_matrix(angle, sx, sy, centre, anchor)
        warped = cv2.warpAffine(
            donor_ink, matrix, (w, h), flags=cv2.INTER_LINEAR
        )
        union = np.logical_or(warped > 127, master_cut > 0).sum()
        if union == 0:
            continue
        overlap = float(
            np.logical_and(warped > 127, master_cut > 0).sum()
        ) / float(union)
        if best is None or overlap > best[0]:
            best = (overlap, float(angle), sx, sy)
    return best, donor_ink, origin


# ---- The composite ---------------------------------------------------------

composite = master.copy()
report = []

say("")
say("placing and pasting:")
for index, target in enumerate(TARGETS):
    best, donor_ink, origin = place_rune(target)
    if best is None:
        say("     %-8s COULD NOT BE PLACED" % target["name"])
        continue
    overlap, angle, sx, sy = best
    dh, dw = donor_ink.shape
    x, y, w, h = target["box"]
    master_cut = target["cut"]
    m_ys, m_xs = np.where(master_cut > 0)
    anchor = ((m_xs.min() + m_xs.max()) / 2.0,
              (m_ys.min() + m_ys.max()) / 2.0)

    # The same fit, this time in the master's own frame.
    centre = (origin[0] + dw / 2.0, origin[1] + dh / 2.0)
    matrix = fit_matrix(angle, sx, sy, centre, (anchor[0] + x, anchor[1] + y))

    donor_frame = np.zeros((DONOR_H, DONOR_W), np.uint8)
    donor_frame[origin[1]:origin[1] + dh, origin[0]:origin[0] + dw] = donor_ink
    donor_soft = cv2.warpAffine(donor_frame, matrix, (WIDTH, HEIGHT),
                                flags=cv2.INTER_LINEAR)
    warped_ink = donor_soft > 127

    master_cut_full = np.zeros((HEIGHT, WIDTH), bool)
    master_cut_full[y:y + h, x:x + w] = master_cut > 0
    master_bevel_full = np.zeros((HEIGHT, WIDTH), bool)
    master_bevel_full[y:y + h, x:x + w] = target["bevel_mask"]

    # The donor's rune has to be able to stand in for the master's
    # carve: it has to cover it.  Where the master's carve reaches
    # past the donor's rune, the rest is filled with plate.
    leftover = (master_cut_full & ~warped_ink).astype(np.uint8)
    depth = float(cv2.distanceTransform(leftover, cv2.DIST_L2, 3).max())

    target["donor_origin"] = [int(origin[0]), int(origin[1])]
    target["donor_size"] = [int(dw), int(dh)]
    target["overlap"] = overlap
    target["angle"] = angle
    target["fit"] = [sx, sy]
    target["depth"] = depth

    # The donor's rune has to be able to stand in for the master's
    # carve.  Where the master's carve reaches past the donor's rune,
    # the rest is filled with plate - and if that patch is wide, it
    # shows.  The donor draws its runes at a different weight from the
    # weight the master engraves them at: the crown's Dagaz is drawn
    # light where the master engraves it heavy, and the master's groove
    # reaches five pixels past the donor's stroke.  Filling that would
    # leave a plate-coloured patch where the groove was, so that rune
    # is left as the app engraves it and is reported.
    if depth > 4.0:
        say("     %-8s LEFT ALONE: the master's carve reaches %.1f px past"
            " the donor's rune (the donor draws it at %d%% of the master's"
            " weight), and filling that would leave a visible patch"
            % (target["name"], depth,
               int(round(100.0 * warped_ink.sum()
                         / max(1, int(master_cut.sum()))))))
        report.append(target)
        continue

    # The master engraves a rune as a flat cut with a bright bevel
    # along its lower-left edge.  The donor's rune is put in the same
    # way: the donor's own shape, cut flat in the master's colour,
    # with the bevel put on the donor's shape exactly the way the app
    # puts it on the master's.
    shifted = np.roll(np.roll(donor_soft, 1, axis=0), -1, axis=1)
    bevel_soft = np.clip(
        cv2.dilate(shifted, np.ones((3, 3), np.uint8)).astype(np.int16)
        - shifted.astype(np.int16), 0, 255
    ).astype(np.uint8)
    bevel_ring = (bevel_soft > 127) & ~warped_ink

    # The master's own colour for the cut, row by row: flat black on
    # the jaw, and the crown's groove keeps its gradient.
    row_colour = np.zeros((h, 3), np.float32)
    for r in range(h):
        row = master[y + r, x:x + w][master_cut[r] > 0]
        row_colour[r] = row.mean(axis=0) if row.size else np.array(
            [5.0, 3.0, 1.0], np.float32)
    bevel_pixels = master[y:y + h, x:x + w][target["bevel_mask"]]
    bevel_colour = (bevel_pixels.mean(axis=0) if bevel_pixels.size
                    else np.array([255.0, 214.0, 150.0], np.float32))

    # The region the edit happens in.
    region = (slice(max(0, y - 12), min(HEIGHT, y + h + 12)),
              slice(max(0, x - 12), min(WIDTH, x + w + 12)))

    # The plate that fills the rest of the master's carve: the
    # master's own bronze, taken from further along the row than the
    # carve and stretched back across it.  Nothing is invented; it is
    # the master's own pixels, carried inwards.
    plate_fill = np.zeros((region[0].stop - region[0].start,
                           region[1].stop - region[1].start, 3), np.float32)
    carve = master_cut_full[region]
    for r in range(plate_fill.shape[0]):
        row = carve[r]
        columns = np.where(row)[0]
        if not len(columns):
            continue
        full_row = master[region[0].start + r].astype(np.float32)
        low, high = int(columns.min()), int(columns.max())
        outside = np.where(~row)[0]
        far = outside[(outside < low - 8) | (outside > high + 8)]
        if not len(far):
            far = outside
        if not len(far):
            continue
        first, last = int(far.min()), int(far.max())
        for column in columns:
            t = (column - low) / float(max(1, high - low))
            wanted = first + int(round(t * (last - first)))
            source = far[np.argmin(np.abs(far - wanted))]
            plate_fill[r, column] = full_row[region[1].start + source]

    rows = np.clip(np.arange(region[0].start, region[0].stop) - y, 0, h - 1)
    cut_colour = row_colour[rows][:, None, :]

    # What is pasted: the master's carve and its bevel, and the donor's
    # rune and the bevel put on it.
    paste = (master_cut_full | master_bevel_full | warped_ink | bevel_ring) & MASKS

    in_cut = warped_ink[region]
    in_bevel = bevel_ring[region] & ~in_cut
    in_fill = (master_cut_full | master_bevel_full) & ~warped_ink & ~bevel_ring
    out = np.where(
        in_cut[:, :, None],
        cut_colour,
        np.where(
            in_bevel[:, :, None],
            bevel_colour[None, None, :],
            np.where(in_fill[region][:, :, None], plate_fill, 0.0),
        ),
    )

    np.savez_compressed(
        Path("C:/tmp") / ("cls_%s.npz" % target["name"]),
        cut=warped_ink, bevel=bevel_ring,
        mcut=master_cut_full, mbevel=master_bevel_full,
    )

    # The blend: feathered by about a pixel, and confined to the
    # master's rune region.
    # The blend is feathered by about a pixel, and it follows the soft
    # edges of the shapes rather than their stair-stepped outlines.
    master_soft = np.zeros((HEIGHT, WIDTH), np.float32)
    master_soft[y:y + h, x:x + w] = target["cut_soft"]
    paste_soft = np.maximum(
        np.maximum(master_soft * 255.0, donor_soft.astype(np.float32)),
        np.maximum(bevel_soft.astype(np.float32),
                   master_bevel_full.astype(np.float32) * 255.0),
    )
    alpha = cv2.GaussianBlur(paste_soft[region] / 255.0, (3, 3), 0.7)
    alpha = np.clip(alpha, 0.0, 1.0) * MASKS[region].astype(np.float32)

    base = composite[region].astype(np.float32)
    composite[region] = np.clip(
        alpha[:, :, None] * out + (1.0 - alpha[:, :, None]) * base, 0, 255
    ).astype(np.uint8)

    w_ys, w_xs = np.where(warped_ink)
    note = ""
    if target["kind"] == "jaw":
        left, right = TEETH[index]
        inside_tooth = left <= w_xs.min() and w_xs.max() <= right
        note = "tooth x %d..%d: %s (clear by %d and %d px)" % (
            left, right, "inside" if inside_tooth else "OVERFLOWS",
            w_xs.min() - left, right - w_xs.max())
        target["tooth"] = [left, right]
        target["inside_tooth"] = bool(inside_tooth)
    say("     %-8s angle %+5.1f  fit x%.2f y%.2f  overlap %.2f  depth %.1f px"
        % (target["name"], angle, sx, sy, overlap, depth))
    if note:
        say("            %s" % note)
    report.append(target)

    target["pasted"] = [int(w_xs.min()), int(w_xs.max()),
                        int(w_ys.min()), int(w_ys.max())]

# Nothing outside the eight masks may move: the blending is held inside
# them, and this is the guarantee.
composite[~MASKS] = master[~MASKS]

difference = np.abs(composite.astype(np.int16) - master.astype(np.int16)).max(axis=2)
outside = ~MASKS
unchanged = int(
    np.all(composite[outside] == master[outside], axis=1).sum()
)
say("")
say("   pixels outside the eight masks: %d, of which %d are unchanged"
    % (int(outside.sum()), unchanged))
say("   pixels inside the eight masks: %d, of which %d changed"
    % (int(MASKS.sum()), int((difference[MASKS] > 0).sum())))


# ---- The figures ------------------------------------------------------------

def caption(image: np.ndarray, text: str) -> np.ndarray:
    bar = np.full((28, image.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, text, (10, 20), cv2.FONT_HERSHEY_SIMPLEX,
                0.62, (235, 235, 235), 1, cv2.LINE_AA)
    return np.vstack([bar, image])


def panel(image: np.ndarray, centre, scale: float,
          out_w: int, out_h: int) -> np.ndarray:
    """A crop of an image, scaled and centred on a panel."""
    x0 = int(round(centre[0] - out_w / (2.0 * scale)))
    y0 = int(round(centre[1] - out_h / (2.0 * scale)))
    x1 = int(round(centre[0] + out_w / (2.0 * scale)))
    y1 = int(round(centre[1] + out_h / (2.0 * scale)))
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(image.shape[1], x1), min(image.shape[0], y1)
    piece = image[y0:y1, x0:x1]
    if piece.size == 0:
        return np.full((out_h, out_w, 3), 24, np.uint8)
    return cv2.resize(piece, (out_w, out_h), interpolation=cv2.INTER_CUBIC)


def stack(rows):
    out = rows[0]
    for row in rows[1:]:
        out = np.vstack([out, np.full((6, out.shape[1], 3), 90, np.uint8), row])
    return out


def save(name: str, rgb: np.ndarray) -> None:
    cv2.imwrite(str(OUT / name), rgb[:, :, ::-1])
    say("   wrote %s" % (OUT / name))


jaw = [t for t in report if t["kind"] == "jaw"]
master_span = (max(t["box"][0] + t["box"][2] for t in jaw)
               - min(t["box"][0] for t in jaw))
donor_span = (max(t["donor_origin"][0] + t["donor_size"][0] for t in jaw)
              - min(t["donor_origin"][0] for t in jaw))
master_centre = ((min(t["box"][0] for t in jaw)
                  + max(t["box"][0] + t["box"][2] for t in jaw))
                 / 2.0, 1065)
donor_centre = ((min(t["donor_origin"][0] for t in jaw)
                 + max(t["donor_origin"][0] + t["donor_size"][0] for t in jaw))
                / 2.0, 930)

JAW_W, JAW_H = 680, 150
rows = []
for name, image, centre, scale in (
        ("the master, as the player shows it", master, master_centre, 1.0),
        ("the donor", donor, donor_centre, master_span / float(donor_span)),
        ("the composite", composite, master_centre, 1.0)):
    rows.append(caption(panel(image, centre, scale, JAW_W, JAW_H), name))
save("jaw-comparison.png", stack(rows))

crown = [t for t in report if t["kind"] == "crown"]
if crown:
    crown = crown[0]
    box = crown["box"]
    centre = (box[0] + box[2] / 2.0, box[1] + box[3] / 2.0)
    donor_centre = (crown["donor_origin"][0] + crown["donor_size"][0] / 2.0,
                    crown["donor_origin"][1] + crown["donor_size"][1] / 2.0)
    master_scale = 2.0
    donor_scale = master_scale * box[3] / float(crown["donor_size"][1])
    rows = []
    for name, image, at, scale in (
            ("the master", master, centre, master_scale),
            ("the donor", donor, donor_centre, donor_scale),
            ("the composite", composite, centre, master_scale)):
        rows.append(caption(panel(image, at, scale, 300, 220), name))
    save("crown-comparison.png", stack(rows))

DETAIL_W, DETAIL_H = 200, 190
rows = []
for target in report:
    bx, by, bw, bh = target["box"]
    dox, doy = target["donor_origin"]
    dwid, dhei = target["donor_size"]
    pieces = []
    for image, (px, py, pw, ph), text in (
            (master, (bx - 10, by - 10, bw + 20, bh + 20), "master"),
            (donor, (dox - 10, doy - 10, dwid + 20, dhei + 20), "donor"),
            (composite, (bx - 10, by - 10, bw + 20, bh + 20), "composite")):
        piece = panel(image, (px + pw / 2.0, py + ph / 2.0),
                      (DETAIL_W - 30) / float(pw), DETAIL_W - 30, DETAIL_H)
        cv2.putText(piece, text, (6, DETAIL_H - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (210, 210, 210), 1,
                    cv2.LINE_AA)
        pieces.append(piece)
    row = pieces[0]
    for piece in pieces[1:]:
        row = np.hstack([row, np.full((DETAIL_H, 4, 3), 90, np.uint8), piece])
    tag = np.full((DETAIL_H, 110, 3), 24, np.uint8)
    cv2.putText(tag, target["name"], (8, DETAIL_H // 2 + 4),
                cv2.FONT_HERSHEY_SIMPLEX, 0.62, (235, 235, 235), 1, cv2.LINE_AA)
    rows.append(np.hstack([tag, row]))
save("rune-details.png", stack(rows))

overlay = (master * 0.42).astype(np.uint8)
overlay[difference > 3] = np.array([255, 70, 40], np.uint8)
save("difference.png", overlay)
save("difference-amplified.png",
     np.dstack([np.clip(difference * 8, 0, 255).astype(np.uint8)] * 3))

mask_image = np.full(master.shape, 16, np.uint8)
mask_image[MASKS] = np.array([70, 160, 255], np.uint8)
save("the-eight-masks.png", mask_image)

save("oldskul-rune-transplant.png", composite)

(OUT / "report.json").write_text(
    json.dumps(
        {
            "master": {"width": WIDTH, "height": HEIGHT},
            "donor": {"path": str(DONOR_PATH),
                      "width": DONOR_W, "height": DONOR_H},
            "targets": [
                {
                    "name": t["name"],
                    "kind": t["kind"],
                    "master_box": list(t["box"]),
                    "donor_origin": t.get("donor_origin"),
                    "donor_size": t.get("donor_size"),
                    "angle": t.get("angle"),
                    "fit": t.get("fit"),
                    "overlap": t.get("overlap"),
                    "depth": t.get("depth"),
                    "pasted": t.get("pasted"),
                    "tooth": t.get("tooth"),
                    "inside_tooth": t.get("inside_tooth"),
                    "transplanted": "pasted" in t,
                }
                for t in report
            ],
        },
        indent=2,
    ),
    encoding="utf-8",
)
(OUT / "transplant.log").write_text("\n".join(log), encoding="utf-8")
say("")
say("wrote %s" % (OUT / "report.json"))
