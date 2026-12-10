"""Rune transplant v2, phase 1: the donor's Othala, as pixels.

The first attempt took the donor's rune *geometry* and re-rendered it
with the application's own carving technique.  That flattened the
donor's engraving and left the master's old carving showing around
the new one.

This does the opposite.  The donor's own pixels - the cut, the bevel,
the bronze around it, the light on it - are taken as a patch and moved
into the master's tooth.  Nothing is re-rendered, re-coloured from a
mask, or smoothed.

Phase 1 is the Othala alone, so that the approach can be judged before
it is applied to the other six teeth.

Run it with::

    python scripts/transplant_runes_v2.py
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

OUT = ROOT / "docs" / "images" / "rune-transplant-v2"
OUT.mkdir(parents=True, exist_ok=True)
DONOR_PATH = ROOT / "dist" / "Bronze Rune Skull with Glowing Futhark Jaw.png"

app = QApplication.instance() or QApplication([])

from oldskul.skull.assets import load_base_image  # noqa: E402
from rune_engraving import (  # noqa: E402
    ASPECT,
    JAW_PLACEMENT,
    JAW_WORD,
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


def crop(image: np.ndarray, box, scale: float = 1.0) -> np.ndarray:
    """A crop of an image, optionally scaled up."""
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


def save(name: str, rgb: np.ndarray) -> None:
    cv2.imwrite(str(OUT / name), rgb[:, :, ::-1])
    say("   wrote %s" % (OUT / name))


def caption(image: np.ndarray, text: str) -> np.ndarray:
    bar = np.full((26, image.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, text, (8, 18), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (235, 235, 235), 1, cv2.LINE_AA)
    return np.vstack([bar, image])


# ---- The two images --------------------------------------------------------

say("the master: the artwork with the relic's runes engraved")
master = to_rgb(engrave(load_base_image()))
HEIGHT, WIDTH = master.shape[:2]
master_luma = luma(master)

donor = cv2.imread(str(DONOR_PATH), cv2.IMREAD_COLOR)[:, :, ::-1].copy()
DONOR_H, DONOR_W = donor.shape[:2]
donor_luma = luma(donor)
say("   the master is %d x %d" % (WIDTH, HEIGHT))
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


# The donor's Othala: the leftmost glyph of the jaw band, matched
# against the app's own shape for ᛟ.
jaw_shapes = shapes_in(donor_stroke, (300, 860, 1150, 1000))
# Only the glyph-sized shapes: the band holds other marks too, and a
# shape test run over everything would happily match a big one.
glyphs = sorted(
    [s for s in jaw_shapes
     if 12 <= s["w"] <= 60 and 35 <= s["h"] <= 90 and s["area"] < 1400],
    key=lambda s: s["x"],
)
say("")
say("   %d glyph-sized shapes in the jaw band" % len(glyphs))
for candidate in glyphs:
    mask = (candidate["labels"] == candidate["id"]).astype(np.uint8)
    ys, xs = np.where(mask > 0)
    sub = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    say("      x %4d y %4d %3dx%-3d  othala %.2f"
        % (candidate["x"], candidate["y"], candidate["w"], candidate["h"],
           shape_iou(sub, canonical_mask("othala", 64))))
othala_shape = glyphs[0]
donor_mask = (othala_shape["labels"] == othala_shape["id"]).astype(np.uint8)
ys, xs = np.where(donor_mask > 0)
donor_box = (int(othala_shape["x"]), int(othala_shape["y"]),
             int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))
say("")
say("the donor's Othala at x %d y %d, %d x %d" % donor_box)

# The master's Othala: the app's own engraving, and where it sits.
name, (centre, top, height) = JAW_WORD[0], JAW_PLACEMENT[0]
master_box = (int(round(centre - ASPECT[name] * height / 2.0)), int(top),
               int(round(ASPECT[name] * height)), int(height))
master_rune = canonical_mask(name, height)
m_ys, m_xs = np.where(master_rune > 0)
master_ink_box = (master_box[0] + int(m_xs.min()), master_box[1] + int(m_ys.min()),
                  int(m_xs.max() - m_xs.min() + 1),
                  int(m_ys.max() - m_ys.min() + 1))
say("the master's Othala at x %d y %d, %d x %d (ink %d x %d)"
    % (master_box + master_ink_box[2:]))

# ---- Registration ----------------------------------------------------------
#
# The donor's rune is scaled *uniformly* to the master's rune height and
# turned to the master's angle.  A uniform scale keeps the donor's
# proportions and its straight edges; and because the donor draws this
# rune wider than the master does, the donor's rune lands wider than
# the master's old one and covers it.

scale = master_ink_box[3] / float(donor_box[3])
donor_centre = (donor_box[0] + donor_box[2] / 2.0,
                donor_box[1] + donor_box[3] / 2.0)
master_centre = (master_ink_box[0] + master_ink_box[2] / 2.0,
                 master_ink_box[1] + master_ink_box[3] / 2.0)

donor_glyph = donor_mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def rotation_matrix(angle: float, pivot, target, scale: float) -> np.ndarray:
    """A turn and a uniform scale, taking the pivot onto the target."""
    radians = math.radians(angle)
    alpha, beta = math.cos(radians) * scale, math.sin(radians) * scale
    tx = target[0] - (alpha * pivot[0] - beta * pivot[1])
    ty = target[1] - (beta * pivot[0] + alpha * pivot[1])
    return np.array([[alpha, -beta, tx], [beta, alpha, ty]], dtype=np.float64)


best = None
for angle in np.arange(-20, 20.5, 1.0):
    matrix = rotation_matrix(angle, donor_centre, master_centre, scale)
    # 0 and 255, so that the warp interpolates between the two.
    warped = cv2.warpAffine(donor_mask * 255, matrix, (WIDTH, HEIGHT),
                            flags=cv2.INTER_LINEAR)
    reference = np.zeros((HEIGHT, WIDTH), np.uint8)
    reference[master_box[1]:master_box[1] + master_box[3],
              master_box[0]:master_box[0] + master_box[2]] = master_rune
    union = np.logical_or(warped > 127, reference > 0).sum()
    if union == 0:
        continue
    iou = float(np.logical_and(warped > 127, reference > 0).sum()) / float(union)
    if best is None or iou > best[0]:
        best = (iou, float(angle))
say("")
say("   registration: uniform scale %.3f, turn %+.1f degrees, overlap %.2f"
    % (scale, best[1], best[0]))

# ---- The donor's patch -----------------------------------------------------
#
# The patch is the donor's own pixels around its rune: the engraving,
# the bronze beside it, the light on it.  It is cut generously, so
# that whatever the master's old engraving reached is covered by
# donor pixels rather than by a fill.

MARGIN = 10
# The patch is cut just wide enough to cover the master's old
# engraving: any wider and it carries the donor's own tooth rim in
# with it, and that rim lands in the middle of the master's tooth.
patch_margin = int(math.ceil(MARGIN / scale)) + 4
patch = (donor_box[0] - patch_margin, donor_box[1] - patch_margin,
         donor_box[2] + patch_margin * 2, donor_box[3] + patch_margin * 2)
say("   the donor's patch: x %d y %d, %d x %d" % patch)

matrix = rotation_matrix(best[1], donor_centre, master_centre, scale)
patch_rgb = cv2.warpAffine(
    donor, matrix, (WIDTH, HEIGHT), flags=cv2.INTER_CUBIC,
    borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0),
)
patch_mask = cv2.warpAffine(
    np.pad(donor_mask * 255, ((10, 10), (10, 10))), matrix, (WIDTH, HEIGHT),
    flags=cv2.INTER_LINEAR,
)

# ---- The region of the master's tooth that is replaced ----------------------
#
# The master's rune and the bronze a little way around it - enough to
# cover the old engraving completely, and no further: the tooth's own
# boundary, its beveled rim and the skull around it are left alone.

# The region that is replaced follows the engraving, not a box: the
# union of the master's old rune and the donor's, grown a little.  A
# rectangular paste leaves a rectangle of the donor's bronze on the
# tooth, and the donor's crackle is finer than the master's, so the
# rectangle shows.  Following the engraving keeps the mismatch down to
# a ring around the rune, and that ring is where the old carving has
# to be covered anyway.
master_rune_full = np.zeros((HEIGHT, WIDTH), np.uint8)
master_rune_full[master_ink_box[1]:master_ink_box[1] + master_ink_box[3],
                 master_ink_box[0]:master_ink_box[0] + master_ink_box[2]] = master_rune * 255
both = np.maximum(master_rune_full, patch_mask)
cover = cv2.dilate(both, np.ones((11, 11), np.uint8))
alpha = cv2.GaussianBlur(cover.astype(np.float32), (7, 7), 1.5)
alpha = np.clip(alpha, 0.0, 1.0)

# ---- Matching the light ----------------------------------------------------
#
# The donor's bronze is moved onto the master's bronze.  The match is
# made on the median and the spread of the bronze, so the engraving's
# own contrast - the thing that makes the donor's rune look carved -
# is left alone.

region = (slice(max(0, master_ink_box[1] - MARGIN),
                 min(HEIGHT, master_ink_box[1] + master_ink_box[3] + MARGIN)),
          slice(max(0, master_ink_box[0] - MARGIN),
                 min(WIDTH, master_ink_box[0] + master_ink_box[2] + MARGIN)))
# The bronze only: the engraving is left out of the match, so that
# the donor's own contrast in the cut is not squashed to fit.
donor_bronze = ~cv2.dilate(patch_mask, np.ones((5, 5), np.uint8)).astype(bool)
master_bronze = ~cv2.dilate(master_rune_full, np.ones((5, 5), np.uint8)).astype(bool)
donor_sample = patch_rgb[region][donor_bronze[region]].astype(np.float32)
master_sample = master[region][master_bronze[region]].astype(np.float32)

# The brightness is matched; the hue is left alone.  A per-channel
# match would drag the engraving's own colour with it - the donor's
# rim is hot white where the master's is gold, and scaling the
# channels separately turns it grey.
donor_median = np.median(donor_sample, axis=0)
master_median = np.median(master_sample, axis=0)
tint = np.where(donor_median > 4.0, master_median / donor_median, 1.0)
tint = np.clip(tint, 0.75, 1.35)
say("   the light: tint %s" % np.round(tint, 3).tolist())

# The tint is applied to the patch as a whole, and partly: the
# donor's bronze is warmer than the master's, and the engraving's rim
# is hotter, so a full correction would take the colour out of the
# very thing that is being transplanted.
TINT_STRENGTH = float(os.environ.get("OLDSKUL_TINT", "0.7"))
TINT_MODE = os.environ.get("OLDSKUL_TINT_MODE", "all")
source = patch_rgb.astype(np.float32)
full = source * tint[None, None, :]
if TINT_MODE == "bronze":
    # The bronze is brought all the way across to the master's tone;
    # the engraving keeps its own pixels, so that the donor's cut is
    # not recoloured into the master's black.
    engraving = cv2.dilate(patch_mask, np.ones((5, 5), np.uint8)) > 0
    matched = source.copy()
    matched[~engraving] = full[~engraving]
    matched = np.clip(matched, 0, 255).astype(np.uint8)
else:
    matched = np.clip(source + TINT_STRENGTH * (full - source),
                      0, 255).astype(np.uint8)

# ---- Two ways of blending --------------------------------------------------
#
# The first is ordinary feathered alpha over the master's bronze.  The
# second is a seamless clone, which moves the donor's patch into the
# master by solving for a smooth correction field - it can take the
# engraving's contrast with it, which is the risk.

feathered = master.copy()
base = feathered[region].astype(np.float32)
blend = matched[region].astype(np.float32)
a = alpha[region][:, :, None]
feathered[region] = np.clip(a * blend + (1.0 - a) * base, 0, 255).astype(np.uint8)

seamless = master.copy()
try:
    seamless = cv2.seamlessClone(
        matched, seamless, (alpha * 255).astype(np.uint8),
        (int(master_centre[0]), int(master_centre[1])),
        cv2.NORMAL_CLONE,
    )
except cv2.error as error:
    say("   seamless cloning refused this patch: %s" % error)

# ---- The results -----------------------------------------------------------

TOOTH = (master_ink_box[0] - 42, master_ink_box[1] - 30,
         master_ink_box[2] + 84, master_ink_box[3] + 60)
DONOR_TOOTH = (donor_box[0] - 42, donor_box[1] - 30,
               donor_box[2] + 84, donor_box[3] + 60)

save("othala-master.png", crop(master, TOOTH))
save("othala-donor.png", crop(donor, DONOR_TOOTH))
save("othala-registered.png", crop(patch_rgb, TOOTH))
save("othala-composite.png", crop(feathered, TOOTH))
save("othala-composite-seamless.png", crop(seamless, TOOTH))
save("skull-preview.png", feathered)
save("skull-preview-seamless.png", seamless)

PANEL_H = 390
panels = []
for name, image, box in (("the master", master, TOOTH),
                         ("the donor", donor, DONOR_TOOTH),
                         ("the registered patch", patch_rgb, TOOTH),
                         ("the composite", feathered, TOOTH),
                         ("seamless clone", seamless, TOOTH)):
    piece = crop(image, box)
    piece = cv2.resize(piece, (int(piece.shape[1] * PANEL_H / piece.shape[0]),
                               PANEL_H), interpolation=cv2.INTER_CUBIC)
    panels.append(caption(piece, name))
width = max(piece.shape[1] for piece in panels)
panels = [np.pad(piece, ((0, 0), (0, width - piece.shape[1]), (0, 0)),
                 constant_values=24) for piece in panels]
rows = []
for i in range(0, len(panels), 2):
    pair = panels[i:i + 2]
    while len(pair) < 2:
        pair.append(np.zeros_like(panels[0]))
    rows.append(np.hstack(pair))
save("othala-comparison.png", np.vstack(rows))

# What changed, and what did not.
difference = np.abs(feathered.astype(np.int16) - master.astype(np.int16)).max(axis=2)
changed = difference > 3
say("")
say("   pixels changed: %d, of which %d are inside the master's rune"
    % (int(changed.sum()),
       int(changed[master_box[1]:master_box[1] + master_box[3],
                   master_box[0]:master_box[0] + master_box[2]].sum())))
old = np.zeros((HEIGHT, WIDTH), bool)
old[master_ink_box[1]:master_ink_box[1] + master_ink_box[3],
    master_ink_box[0]:master_ink_box[0] + master_ink_box[2]] = True
say("   of the master's old rune, %d of %d pixels are covered by the"
    " donor's rune"
    % (int((old & (patch_mask > 127)).sum()), int(old.sum())))

(OUT / "registration.json").write_text(
    json.dumps(
        {
            "donor_box": list(donor_box),
            "master_box": list(master_box),
            "master_ink_box": list(master_ink_box),
            "scale": scale,
            "angle": best[1],
            "overlap": best[0],
            "tint": tint.tolist(),
            "margin": MARGIN,
        },
        indent=2,
    ),
    encoding="utf-8",
)
(OUT / "transplant.log").write_text("\n".join(log), encoding="utf-8")
say("")
say("wrote %s" % (OUT / "registration.json"))
