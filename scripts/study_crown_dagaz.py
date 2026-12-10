"""Study the crown's Dagaz: the donor's own, against the master's.

The jaw was replaced with the donor's, and the crown's Dagaz was left
alone - it is the other letter, on the plate above the eyes, and the
crown was out of scope.  This asks four questions about it:

1. does the donor's Dagaz have a better, more recognisable shape
   than the one the application cuts?
2. how well does the donor's forehead line up with the master's once
   the donor is registered?
3. could the donor's Dagaz be blended in without disturbing the
   eyebrow, the musical symbol or the knotwork round it?
4. does the result look better at the size the player draws the
   relic, and not only in an enlarged comparison?

    python scripts/study_crown_dagaz.py

The figures go to docs/images/crown-dagaz/.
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

import transplant_jaw as T  # noqa: E402
import rune_engraving as R  # noqa: E402
from oldskul.skull.assets import load_rune_image  # noqa: E402

OUT = ROOT / "docs" / "images" / "crown-dagaz"
OUT.mkdir(parents=True, exist_ok=True)

app = QApplication.instance() or QApplication([])

#: The player's default width for the relic.
PLAYER_WIDTH = 500


def save(name: str, rgb: np.ndarray) -> None:
    path = OUT / name
    cv2.imwrite(str(path), rgb[:, :, ::-1])
    print("   wrote %s" % path)


def caption(image: np.ndarray, text: str) -> np.ndarray:
    bar = np.full((26, image.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, text, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (225, 225, 225), 1, cv2.LINE_AA)
    return np.vstack([bar, image])


def pair(left: np.ndarray, right: np.ndarray, gap: int = 8) -> np.ndarray:
    height = max(left.shape[0], right.shape[0])
    canvas = np.full((height, left.shape[1] + gap + right.shape[1], 3),
                     24, np.uint8)
    canvas[:left.shape[0], :left.shape[1]] = left
    canvas[:right.shape[0], left.shape[1] + gap:] = right
    return canvas


def zoom(image: np.ndarray, factor: int) -> np.ndarray:
    return cv2.resize(image, (image.shape[1] * factor, image.shape[0] * factor),
                      interpolation=cv2.INTER_NEAREST)


def fit_width(image: np.ndarray, width: int) -> np.ndarray:
    scale = width / image.shape[1]
    return cv2.resize(image, (width, int(image.shape[0] * scale)),
                      interpolation=cv2.INTER_AREA)


def half_width(mask: np.ndarray) -> float:
    return float(cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5).max())


# ---- The two Dagaz --------------------------------------------------------

def app_dagaz():
    """The Dagaz the application cuts, as a mask."""
    mask = load_rune_image(R.CROWN_RUNE)
    assert mask is not None
    rgba = mask.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = rgba.width(), rgba.height()
    raw = np.frombuffer(bytes(rgba.constBits()), dtype=np.uint8)
    raw = raw.reshape(height, rgba.bytesPerLine() // 4, 4)[:, :width, :3]
    return (raw.mean(axis=2) > 110).astype(np.uint8)


# ---- The run ---------------------------------------------------------------


def main() -> int:
    master = T.load_master()
    donor = T.load_donor()
    print("registering the donor onto the master:")
    matrix = T.register(donor, master)
    warped = T.warp(donor, matrix, master.shape[:2])

    ink, box = T.donor_dagaz(donor)
    x, y, w, h = box
    corners = np.array([[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]],
                       np.float32)
    mapped = cv2.perspectiveTransform(corners, matrix)[0]
    place = (int(mapped[:, 0].min()), int(mapped[:, 1].min()),
             int(mapped[:, 0].max() - mapped[:, 0].min()),
             int(mapped[:, 1].max() - mapped[:, 1].min()))
    print("   the donor's Dagaz is %d x %d at %d,%d" % (w, h, x, y))
    print("   and lands at x %d-%d, y %d-%d in the master"
          % (place[0], place[0] + place[2], place[1], place[1] + place[3]))
    print("   the application cuts its own Dagaz at x %.1f-%.1f, y %.1f-%.1f"
          % (R._crown_placement()[0],
             R._crown_placement()[0] + R.ASPECT["dagaz"] * R.CROWN_HEIGHT,
             R._crown_placement()[1],
             R._crown_placement()[1] + R.CROWN_HEIGHT))

    # 1. The two shapes.
    app_ink = app_dagaz()
    height = 78
    donor_scaled = cv2.resize(ink.astype(np.uint8),
                              (max(1, int(w * height / h)), height),
                              interpolation=cv2.INTER_AREA)
    app_scaled = cv2.resize(app_ink.astype(np.uint8),
                             (max(1, int(app_ink.shape[1] * height
                                        / app_ink.shape[0])), height),
                             interpolation=cv2.INTER_AREA)
    panels = []
    for name, mask in (("the donor's Dagaz", donor_scaled),
                       ("the application's Dagaz", app_scaled)):
        canvas = np.full((height + 20, 140, 3), 24, np.uint8)
        painted = np.repeat((mask * 255)[:, :, None], 3, axis=2)
        canvas[10:10 + painted.shape[0], 10:10 + painted.shape[1]] = painted
        panels.append(caption(canvas, name))
    save("01-the-two-dagaz.png", pair(panels[0], panels[1]))
    print("   the donor's stroke is %d%% of its height, the application's %d%%"
          % (round(100 * half_width(ink) / h),
             round(100 * half_width(app_ink) / app_ink.shape[0])))

    # 2. How well the forehead lines up.
    band = (860, 150, 1000, 300)
    bx0, by0, bx1, by1 = band
    mine = master[by0:by1, bx0:bx1, :3].astype(int)
    theirs = warped[by0:by1, bx0:bx1, :3].astype(int)
    difference = np.clip(np.abs(mine - theirs).sum(axis=2) * 2, 0, 255)
    print("   over the crown the two differ by a mean of %.1f of 765"
          % float(np.abs(mine - theirs).sum(axis=2).mean()))
    save("02-forehead-alignment.png",
         pair(caption(zoom(mine.astype(np.uint8), 3), "the master's forehead"),
              caption(zoom(theirs.astype(np.uint8), 3),
                      "the donor's, registered")))

    # 3. The region and what is around it.
    marked = master[:, :, :3].copy()
    margin = 14
    region = (place[0] - margin, place[1] - margin,
              place[2] + margin * 2, place[3] + margin * 2)
    cv2.rectangle(marked, (region[0], region[1]),
                  (region[0] + region[2], region[1] + region[3]),
                  (0, 255, 255), 2)
    save("03-the-region-and-its-neighbours.png",
         fit_width(marked[0:420, 700:1250], 700))

    # 4. The prototype.
    mask = np.zeros(master.shape[:2], np.uint8)
    mask[region[1]:region[1] + region[3],
         region[0]:region[0] + region[2]] = 255
    exclude = np.zeros(master.shape[:2], np.uint8)
    exclude[region[1]:region[1] + region[3],
            region[0]:region[0] + region[2]] = 255
    matched = T.match_tone(warped[:, :, :3].copy(), master[:, :, :3],
                            mask, exclude)
    donor_alpha = T.warp(master[:, :, 3], matrix, master.shape[:2])
    out, _ = T.composite(master, matched, mask, donor_alpha, radius=2.0)

    x0, y0 = region[0] - 40, region[1] - 40
    x1, y1 = region[0] + region[2] + 40, region[1] + region[3] + 40
    save("04-prototype-close-up.png",
         pair(caption(zoom(master[y0:y1, x0:x1, :3], 3), "the master"),
              caption(zoom(out[y0:y1, x0:x1, :3], 3),
                      "the donor's Dagaz, transplanted")))
    save("05-prototype-at-player-size.png",
         pair(caption(fit_width(master[:, :, :3], PLAYER_WIDTH),
                      "the master"),
              caption(fit_width(out[:, :, :3], PLAYER_WIDTH),
                      "the donor's Dagaz, transplanted")))
    print("   the region is x %d-%d, y %d-%d"
          % (region[0], region[0] + region[2],
             region[1], region[1] + region[3]))

    # The crown at the player's own scale, which is the only scale that
    # matters for the question of whether it reads.
    scale = PLAYER_WIDTH / master.shape[1]
    panels = []
    for name, image in (("the master", master),
                         ("the donor's Dagaz, transplanted", out)):
        crop = image[170:300, 855:975, :3]
        small = cv2.resize(crop, (int(crop.shape[1] * scale),
                                  int(crop.shape[0] * scale)),
                           interpolation=cv2.INTER_AREA)
        panels.append(caption(small, name))
    save("06-crown-at-player-scale.png", pair(panels[0], panels[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
