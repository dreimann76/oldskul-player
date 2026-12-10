"""Transplant the donor's rune-bearing jaw into the master artwork.

The two attempts before this one worked a rune at a time: the first
re-rendered the donor's geometry with the master's carving, the second
moved the donor's pixels for one tooth and stopped there.  Both were
fighting the same problem - the donor's runes are drawn in the donor's
own hand, and that hand does not survive being redrawn.

This takes the donor's jaw as a piece of artwork.  The donor's lower
jaw is registered to the master's, its bronze is matched to the
master's tone, and the rune-bearing section is laid over the master's
as one region, so the seven runes arrive with the engraving they were
cut with.

    python scripts/transplant_jaw.py

Writes its figures to docs/images/jaw-transplant/ and its report to
docs/images/jaw-transplant/report.log.  Nothing outside docs/ is
written to, and neither the master nor the donor is modified.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "docs" / "images" / "jaw-transplant"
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


def to_rgba(image: QImage) -> np.ndarray:
    """A QImage as an RGBA array, top row first."""
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = image.width(), image.height()
    raw = np.frombuffer(
        bytes(image.constBits()), dtype=np.uint8
    ).reshape(height, image.bytesPerLine() // 4, 4)
    return raw[:, :width, :4].copy()


def save(name: str, rgb: np.ndarray) -> None:
    path = OUT / name
    cv2.imwrite(str(path), rgb[:, :, ::-1])
    say("   wrote %s" % path)


def fit_width(image: np.ndarray, width: int) -> np.ndarray:
    scale = width / image.shape[1]
    return cv2.resize(image, (width, int(image.shape[0] * scale)),
                      interpolation=cv2.INTER_AREA)


def caption(image: np.ndarray, text: str) -> np.ndarray:
    """An image with a line of text above it."""
    bar = np.full((26, image.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, text, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (225, 225, 225), 1, cv2.LINE_AA)
    return np.vstack([bar, image])


def zoom(image: np.ndarray, factor: int) -> np.ndarray:
    """A crop, enlarged without smoothing, so the pixels can be seen."""
    return cv2.resize(image, (image.shape[1] * factor, image.shape[0] * factor),
                      interpolation=cv2.INTER_NEAREST)


def pair(left: np.ndarray, right: np.ndarray, gap: int = 8) -> np.ndarray:
    height = max(left.shape[0], right.shape[0])
    canvas = np.full((height, left.shape[1] + gap + right.shape[1], 3),
                     24, np.uint8)
    canvas[:left.shape[0], :left.shape[1]] = left
    canvas[:right.shape[0], left.shape[1] + gap:] = right
    return canvas


# ---- The two artworks ------------------------------------------------------


def load_master() -> np.ndarray:
    """The master artwork, with the relic's runes engraved into it.

    It is read from the source assets, not from the artwork that
    ships: that artwork carries the donor's jaw now, and the study
    has to start from the master's own picture.
    """
    path = (
        Path(__file__).resolve().parent.parent
        / "src" / "oldskul" / "skull" / "assets" / "skull_relic"
        / "source" / "skull_base_original.png"
    )
    if path.is_file():
        image = QImage(str(path))
    else:
        image = load_base_image()
    return to_rgba(R.engrave(image))


def donor_dagaz(donor: np.ndarray):
    """The donor's Dagaz: its ink, and the box it is drawn in.

    The crown's rune is the one glyph-sized shape in the donor's
    upper right, between the letter beside it and the knotwork.
    """
    grey = cv2.cvtColor(donor[:, :, :3], cv2.COLOR_RGB2GRAY)
    dark = (grey < 90).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
    best = None
    for index in range(1, count):
        x, y, w, h, area = stats[index]
        if 860 < x < 1120 and 100 < y < 320 and 15 <= w <= 70 and 25 <= h <= 110:
            if best is None or area > best[5]:
                best = (index, x, y, w, h, area)
    if best is None:
        raise SystemExit("the donor's Dagaz was not found")
    index, x, y, w, h, _ = best
    ink = (labels[y:y + h, x:x + w] == index).astype(np.uint8)
    return ink, (x, y, w, h)


def engraved_reference(path: Path) -> np.ndarray:
    """An artwork file, as the player cuts it.

    The jaw's old lettering is baked into the artwork, and it would
    pull a feature match onto the wrong things, so the match is made
    against the picture the player actually shows.
    """
    from PySide6.QtGui import QImage

    image = QImage(str(path))
    if image.isNull():
        raise SystemExit("cannot read %s" % path)
    return to_rgba(R.engrave(image))


def load_donor() -> np.ndarray:
    """The donor artwork.  It has no alpha channel of its own."""
    path = DONOR_PATH
    source = (
        Path(__file__).resolve().parent.parent
        / "src" / "oldskul" / "skull" / "assets" / "skull_relic"
        / "source" / DONOR_PATH.name
    )
    if source.is_file():
        path = source
    donor = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if donor is None:
        raise SystemExit("the donor artwork is missing: %s" % DONOR_PATH)
    donor = donor[:, :, ::-1].copy()
    alpha = np.full(donor.shape[:2], 255, np.uint8)
    return np.dstack([donor, alpha])


# ---- Registration ----------------------------------------------------------


def register(donor: np.ndarray, master: np.ndarray):
    """The transform that puts the donor onto the master.

    The donor is the same artwork at a different size, so a single
    homography fits it: a uniform scale, a quarter of a degree of
    turn, and a shift.  It is found from the whole picture, so the
    jaw is registered together with the eyes, the slider and the
    teeth - nothing is lined up to the runes.
    """
    grey_donor = cv2.cvtColor(donor[:, :, :3], cv2.COLOR_RGB2GRAY)
    grey_master = cv2.cvtColor(master[:, :, :3], cv2.COLOR_RGB2GRAY)
    orb = cv2.ORB_create(nfeatures=8000)
    key_donor, desc_donor = orb.detectAndCompute(grey_donor, None)
    key_master, desc_master = orb.detectAndCompute(grey_master, None)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = sorted(matcher.match(desc_donor, desc_master),
                     key=lambda m: m.distance)
    good = [m for m in matches if m.distance < 45]
    if len(good) < 20:
        raise SystemExit("the donor and the master could not be matched")
    source = np.float32([key_donor[m.queryIdx].pt for m in good])
    target = np.float32([key_master[m.trainIdx].pt for m in good])
    # The same artwork has to be measured the same way every time, so
    # the random seed is fixed before the outliers are thrown out.
    cv2.setRNGSeed(0)
    matrix, inliers = cv2.findHomography(source, target, cv2.RANSAC, 2.5)
    say("   %d matches, %d inliers" % (len(good), int(inliers.sum())))
    scale = float(np.hypot(matrix[0, 0], matrix[1, 0]))
    turn = float(np.degrees(np.arctan2(matrix[1, 0], matrix[0, 0])))
    say("   the donor is scaled by %.4f and turned by %.2f degrees"
        % (scale, turn))
    return matrix


def warp(image: np.ndarray, matrix: np.ndarray, shape) -> np.ndarray:
    return cv2.warpPerspective(image, matrix, (shape[1], shape[0]))


# ---- The jaw region --------------------------------------------------------

#: The span of the seven rune-bearing teeth, in the master's pixels.
#: The first rune is cut at x 372-408 and the last at x 904-925, so
#: the span has to reach past both of them and stop in the bone.
JAW_SPAN = (346, 952)


def slot_lip(master: np.ndarray) -> np.ndarray:
    """Where the slider's slot ends and the jaw's bone begins.

    The slot is a hollow in the bone with a bright rim above it and
    another below, and the progress bar runs along it.  The hollow is
    rebuilt by the player at runtime, so what matters here is where it
    ends: the band's edge has to be below that, or the bone beside the
    slot would be the donor's.

    The hollow is found by its own shadow, which runs the whole width
    of the slot - the bar the artwork bakes into it does not.
    """
    grey = cv2.cvtColor(master[:, :, :3], cv2.COLOR_RGB2GRAY)
    lip = np.full(master.shape[1], -1, np.int32)
    for x in range(master.shape[1]):
        column = grey[955:1006, x]
        for offset in range(len(column) - 3):
            if (column[offset] > 140 and column[offset + 1] > 140
                    and column[offset + 2] > 140 and column[offset + 3] > 140):
                lip[x] = 955 + offset
                break
    # The hollow is not found everywhere, so the gaps are filled in
    # from the columns either side of them.
    known = np.where(lip > 0)[0]
    if len(known) >= 2:
        lip = np.interp(np.arange(master.shape[1]), known,
                        lip[known]).astype(np.int32)
    else:
        lip = np.full(master.shape[1], 999, np.int32)
    # smooth it, so the boundary is a curve and not a step
    kernel = np.ones(21, np.float32) / 21.0
    smooth = np.convolve(lip.astype(np.float32), kernel, mode="same")
    # A little below the hollow, so that the bright bronze along the
    # slot's lower edge is the master's own.
    # The band's edge is kept between the slot's lower rim and the top
    # of the teeth, so that the rim is the master's own and the teeth
    # are the donor's.
    return np.clip(smooth + 12, 1009, 1020).astype(np.int32)


def tooth_tops(master: np.ndarray) -> np.ndarray:
    """Where each tooth begins, for every column.

    The teeth are lit along their top edge, so the first bright pixel
    below the slot is the top of a tooth.
    """
    grey = cv2.cvtColor(master[:, :, :3], cv2.COLOR_RGB2GRAY)
    tops = np.full(master.shape[1], 1042, np.int32)
    for x in range(JAW_SPAN[0], JAW_SPAN[1]):
        column = grey[1012:1060, x]
        bright = np.where(column > 165)[0]
        if len(bright):
            tops[x] = 1012 + int(bright[0])
    return tops


def region_mask(master: np.ndarray, variant: str) -> np.ndarray:
    """The part of the master the donor's jaw is laid over.

    Two variants, both of them the donor's rune-bearing section and
    not the whole face:

    ``band``  the bone that carries the teeth as well as the teeth,
              up to the slider's slot
    ``teeth`` the teeth alone, so the master keeps its own bronze
    around them
    """
    alpha = master[:, :, 3]
    height, width = alpha.shape
    lip = slot_lip(master)
    tops = tooth_tops(master)
    mask = np.zeros((height, width), np.uint8)
    for x in range(JAW_SPAN[0], JAW_SPAN[1]):
        if variant == "teeth":
            edge = int(tops[x])
        else:
            edge = int(lip[x])
        mask[edge:, x] = 255
    # the teeth and the bone between them are the master's own metal
    mask = ((mask > 0) & (alpha > 128)).astype(np.uint8)
    # close the notches between the teeth, which are shadow, not holes
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE,
                            np.ones((9, 9), np.uint8))
    return mask


def feather(mask: np.ndarray, radius: float) -> np.ndarray:
    """A soft edge, so the seam is a transition and not a line."""
    soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), radius)
    return np.clip(soft, 0.0, 1.0)


# ---- Matching the donor's bronze to the master's ----------------------------


def match_tone(donor: np.ndarray, master: np.ndarray, mask: np.ndarray,
               exclude: np.ndarray) -> np.ndarray:
    """Bring the donor's bronze to the master's tone.

    A linear fit per channel, taken on the bronze alone.  The runes
    are left out of the fit, so their own contrast is not squashed to
    fit the metal - which is what flattened the engraving in the first
    transplant.
    """
    sample = (mask > 0) & (exclude == 0)
    matched = donor.copy()
    for channel in range(3):
        x = donor[:, :, channel][sample].astype(np.float32)
        y = master[:, :, channel][sample].astype(np.float32)
        if len(x) < 100:
            continue
        design = np.stack([x, np.ones_like(x)], axis=1)
        (gain, offset), *_ = np.linalg.lstsq(design, y, rcond=None)
        say("   channel %d: %.3f x + %.1f" % (channel, gain, offset))
        matched[:, :, channel] = np.clip(
            gain * donor[:, :, channel].astype(np.float32) + offset,
            0, 255).astype(np.uint8)
    return matched


def rune_boxes() -> list[tuple[int, int, int, int]]:
    """Where the runes are, in the master's pixels."""
    boxes = []
    for name, (centre, top, height) in zip(R.JAW_WORD, R.JAW_PLACEMENT):
        width = R.ASPECT[name] * height
        boxes.append((int(centre - width / 2), int(top),
                      int(round(width)), int(height)))
    return boxes


# ---- The composite ---------------------------------------------------------


def composite(master: np.ndarray, donor: np.ndarray, mask: np.ndarray,
              donor_alpha: np.ndarray, radius: float = 2.0,
              keep_out=None):
    """The donor's jaw laid into the master's artwork.

    ``keep_out`` is a box the donor may not reach, whatever the
    feather says: the artwork's own pixels there are kept exactly.
    """
    soft = feather(mask, radius)
    if keep_out is not None:
        x0, y0, x1, y1 = keep_out
        soft[max(0, y0):y1 + 1, max(0, x0):x1 + 1] = 0.0
    # the master keeps its own edge, and so does the donor
    keep = np.minimum(master[:, :, 3].astype(np.float32),
                      donor_alpha.astype(np.float32)) / 255.0
    blend = soft * keep
    out = master.copy()
    for channel in range(3):
        out[:, :, channel] = np.clip(
            master[:, :, channel].astype(np.float32) * (1.0 - blend)
            + donor[:, :, channel].astype(np.float32) * blend,
            0, 255).astype(np.uint8)
    return out, blend


# ---- The run ---------------------------------------------------------------


def main() -> None:
    say("the master: the artwork with the relic's runes engraved")
    master = load_master()
    donor = load_donor()
    height, width = master.shape[:2]
    say("   the master is %d x %d" % (width, height))
    say("   the donor is %d x %d" % (donor.shape[1], donor.shape[0]))

    say("")
    say("registering the donor onto the master:")
    matrix = register(donor, master)
    warped = warp(donor, matrix, master.shape[:2])
    # the donor has no alpha of its own, so its silhouette is the
    # master's own silhouette, carried backwards through the transform
    donor_alpha = warp(master[:, :, 3], matrix, master.shape[:2])

    boxes = rune_boxes()
    exclude = np.zeros(master.shape[:2], np.uint8)
    for x, y, w, h in boxes:
        exclude[max(0, y - 8):y + h + 8, max(0, x - 8):x + w + 8] = 255

    variants = {}
    for variant in ("band", "teeth"):
        say("")
        say("the %s:" % variant)
        mask = region_mask(master, variant)
        say("   the region is %d pixels" % int((mask > 0).sum()))
        matched = match_tone(warped[:, :, :3].copy(), master[:, :, :3],
                             mask, exclude)
        out, blend = composite(master, matched, mask, donor_alpha)
        variants[variant] = (out, blend, mask)
        say("   %d pixels take the donor, of %d"
            % (int((blend > 0.02).sum()), blend.size))

    band, blend, mask = variants["band"]
    teeth = variants["teeth"][0]

    # ---- the figures --------------------------------------------------
    say("")
    say("the figures:")

    save("01-master-skull.png",
         fit_width(master[:, :, :3], 656))
    save("02-donor-skull.png",
         fit_width(donor[:, :, :3], 656))

    # the jaw region, marked on the registered donor
    marked = warped[:, :, :3].copy()
    outline = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    edge = cv2.subtract(outline, mask)
    marked[edge > 0] = (0, 255, 255)
    save("03-donor-jaw-region.png", fit_width(marked, 656))

    # the registered donor over the master
    registered = master[:, :, :3].copy()
    blend_view = np.zeros_like(registered)
    blend_view[:, :, 1] = (blend * 255).astype(np.uint8)
    registered = cv2.addWeighted(registered, 1.0, blend_view, 0.55, 0)
    save("04-registered-donor-jaw.png", fit_width(registered, 656))

    # the jaw, before and after
    window = (250, 990, 750, 209)
    x0, y0, w, h = window
    save("05-jaw-before-after.png",
         pair(caption(master[y0:y0 + h, x0:x0 + w, :3], "the master"),
              caption(band[y0:y0 + h, x0:x0 + w, :3],
                      "the donor's jaw, transplanted")))

    # the whole skull, after
    save("06-composite-skull.png", fit_width(band[:, :, :3], 656))
    save("07-composite-skull-at-app-size.png",
         fit_width(band[:, :, :3], 500))

    # the close-ups, enlarged so the engraving can be judged
    for name, (x, y, w, h), factor in (
            ("08-closeup-othala", (335, 1010, 130, 115), 3),
            ("09-closeup-uruz", (785, 1025, 100, 105), 4),
            ("10-closeup-right", (895, 1010, 130, 115), 3),
            ("12-closeup-left-seam", (290, 985, 140, 130), 3)):
        save("%s.png" % name,
             pair(caption(zoom(master[y:y + h, x:x + w, :3], factor),
                          "the master"),
                  caption(zoom(band[y:y + h, x:x + w, :3], factor),
                          "the donor's jaw")))

    # the two variants, side by side with the master
    x0, y0, w, h = window
    save("11-variant-comparison.png",
         np.vstack([
             pair(caption(master[y0:y0 + h, x0:x0 + w, :3], "the master"),
                  caption(band[y0:y0 + h, x0:x0 + w, :3],
                          "the donor's jaw band, bone and teeth")),
             pair(caption(master[y0:y0 + h, x0:x0 + w, :3], ""),
                  caption(teeth[y0:y0 + h, x0:x0 + w, :3],
                          "the donor's teeth, the master's bronze kept")),
         ]))

    (OUT / "report.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    say("")
    say("wrote %s" % (OUT / "report.log"))


if __name__ == "__main__":
    main()
