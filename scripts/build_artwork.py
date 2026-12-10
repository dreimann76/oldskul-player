"""Build the production skull artwork with the donor's runes.

The relic's runes are the donor's own engravings now.  The lower jaw -
the bone that carries the teeth and the seven teeth themselves - was
replaced with the donor's, and the crown's Dagaz was taken from the
donor's forehead.  Both are the donor's pixels, registered to the
master, matched to the master's tone and laid into the master's metal.

The artwork is built from its *sources*, so it can be built again:

- ``source/skull_base_original.png`` - the master's own artwork, before
  the runes were replaced
- ``source/Bronze Rune Skull with Glowing Futhark Jaw.png`` - the donor

The artwork that ships is *committed*.  A routine build never rebuilds
it: it is packaged as it stands.  This script is for the times when
the artwork itself is being revised, and it is deliberately awkward
about the production file:

    python scripts/build_artwork.py                    # a candidate
    python scripts/build_artwork.py --install          # the artwork
    python scripts/build_artwork.py --skip-crown       # the jaw alone

Without ``--install`` the artwork is written to ``build/artwork/``,
which is not part of the source tree, so that no run of this script
can change the artwork that ships by accident.

The small skull baked into the artwork's slider is left exactly where
it is: the jaw's band stops short of it, so the donor's own marker is
not pasted in beside the master's.  The player erases the baked
marker at runtime and draws a rune at the playback position instead.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import transplant_jaw as T  # noqa: E402
from oldskul.skull.assets import load_layout  # noqa: E402
from rune_engraving import CROWN_BOX  # noqa: E402

BASE = ROOT / "src" / "oldskul" / "skull" / "assets" / "skull_relic"
SOURCE = BASE / "source"
ORIGINAL = SOURCE / "skull_base_original.png"
DONOR = SOURCE / "Bronze Rune Skull with Glowing Futhark Jaw.png"
TARGET = BASE / "skull_base.png"

#: Where a candidate artwork goes, when it is not being installed.
#: It is outside the source tree, so that a run of this script cannot
#: change the artwork that ships by accident.
SCRATCH = ROOT / "build" / "artwork"

#: How far the crown's patch reaches past the rune it carries.
CROWN_MARGIN = 14

#: The jaw's band stops at this row; everything above it is the
#: master's own.
JAW_TOP = 980


def load_rgba(path: Path) -> np.ndarray:
    """A PNG as an RGBA array, top row first, in red, green, blue order."""
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise SystemExit("cannot read %s" % path)
    if image.shape[2] == 3:
        alpha = np.full(image.shape[:2], 255, np.uint8)
        image = np.dstack([image, alpha])
    out = image[:, :, :4].copy()
    out[:, :, :3] = out[:, :, :3][:, :, ::-1]
    return out


def crown_region(donor: np.ndarray, matrix: np.ndarray):
    """The patch that carries the donor's Dagaz into the forehead.

    The donor's Dagaz, mapped into the master's frame, with a margin.
    The artwork's own baked rune lies inside that patch, so it is
    replaced with the donor's forehead rather than left showing
    through.
    """
    _, (x, y, w, h) = T.donor_dagaz(donor)
    corners = np.array([[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]],
                       np.float32)
    mapped = cv2.perspectiveTransform(corners, matrix)[0]
    region = (
        int(mapped[:, 0].min()) - CROWN_MARGIN,
        int(mapped[:, 1].min()) - CROWN_MARGIN,
        int(mapped[:, 0].max()) + CROWN_MARGIN,
        int(mapped[:, 1].max()) + CROWN_MARGIN,
    )
    if not (region[0] <= CROWN_BOX[0] and region[1] <= CROWN_BOX[1]
            and region[2] >= CROWN_BOX[2] and region[3] >= CROWN_BOX[3]):
        raise SystemExit(
            "the crown's patch does not cover the artwork's own rune"
        )
    return region


def build_jaw(base: np.ndarray, warped: np.ndarray, donor_alpha: np.ndarray):
    """The donor's lower jaw, laid into the master's metal."""
    mask = T.region_mask(base, "band")

    # The small skull baked into the artwork's slider is not touched.
    # The region stops short of it, so the donor's own marker is not
    # pasted in beside it.  The exclusion is grown by the width of the
    # seam's feather, so that the artwork's own pixels - the marker's
    # and the bone round it - are left exactly as they were.
    marker_box = None
    marker = load_layout().regions.get("seek_marker_baked")
    if marker is not None:
        x0, y0, x1, y1 = (int(v) for v in marker.bounding_box())
        marker_box = (x0, y0, x1, y1)
        mask[max(0, y0):y1 + 1, max(0, x0):x1 + 1] = 0
        print("   the slider's baked marker (x %d-%d, y %d-%d) is left alone"
              % (x0, x1, y0, y1))

    # the runes are left out of the tone fit, so their own contrast is
    # not squashed to fit the metal
    exclude = np.zeros(base.shape[:2], np.uint8)
    for x, y, w, h in T.rune_boxes():
        exclude[max(0, y - 8):y + h + 8, max(0, x - 8):x + w + 8] = 255

    matched = T.match_tone(warped[:, :, :3].copy(), base[:, :, :3],
                            mask, exclude)
    out, blend = T.composite(base, matched, mask, donor_alpha,
                              keep_out=marker_box)
    print("   the jaw's band is %d pixels" % int((mask > 0).sum()))
    return out


def match_tone_robust(donor: np.ndarray, master: np.ndarray,
                       sample: np.ndarray, exclude: np.ndarray) -> np.ndarray:
    """Bring the donor's bronze to the master's tone, by the median.

    The plate round the crown's rune is the brightest part of the
    artwork, and its brightness varies a lot across a small area, so a
    least-squares fit is pulled by the highlights.  The median of the
    ratio between the two is not.
    """
    matched = donor.copy()
    for channel in range(3):
        # The mask has to be a *boolean* one.  A uint8 mask would be
        # taken as a set of indices instead of as a set of pixels, and
        # the gather that follows would build an array of the picture's
        # size squared - which is how this locked the machine up.
        keep = ((sample > 0) & (exclude == 0)
                & (donor[:, :, channel] > 40))
        if keep.sum() < 100:
            continue
        ratio = float(np.median(
            master[:, :, channel][keep].astype(np.float32)
            / donor[:, :, channel][keep].astype(np.float32)
        ))
        print("   channel %d: %.3f x" % (channel, ratio))
        matched[:, :, channel] = np.clip(
            donor[:, :, channel].astype(np.float32) * ratio, 0, 255
        ).astype(np.uint8)
    return matched


def build_crown(base: np.ndarray, donor: np.ndarray, warped: np.ndarray,
                matrix: np.ndarray, donor_alpha: np.ndarray):
    """The donor's Dagaz, taken into the master's forehead."""
    region = crown_region(donor, matrix)
    x0, y0, x1, y1 = region
    print("   the crown's patch is x %d-%d, y %d-%d" % (x0, x1, y0, y1))

    mask = np.zeros(base.shape[:2], np.uint8)
    mask[y0:y1 + 1, x0:x1 + 1] = 255

    # The runes are left out of the tone fit, so their own contrast is
    # not squashed to fit the metal: the donor's Dagaz, and the
    # artwork's own baked rune that it covers.
    exclude = np.zeros(base.shape[:2], np.uint8)
    _, (dx, dy, dw, dh) = T.donor_dagaz(donor)
    corners = np.array([[[dx, dy], [dx + dw, dy],
                         [dx + dw, dy + dh], [dx, dy + dh]]], np.float32)
    mapped = cv2.perspectiveTransform(corners, matrix)[0]
    rx0 = int(mapped[:, 0].min()) - 4
    ry0 = int(mapped[:, 1].min()) - 4
    rx1 = int(mapped[:, 0].max()) + 4
    ry1 = int(mapped[:, 1].max()) + 4
    exclude[ry0:ry1 + 1, rx0:rx1 + 1] = 255
    exclude[CROWN_BOX[1] - 4:CROWN_BOX[3] + 5,
            CROWN_BOX[0] - 4:CROWN_BOX[2] + 5] = 255

    # The tone is fitted on the plate *round* the patch.  The patch
    # itself is the rune and the artwork's own baked rune, and there is
    # no plate inside it to learn the master's tone from.
    ring = np.zeros(base.shape[:2], np.uint8)
    ring[max(0, y0 - 40):y1 + 41, max(0, x0 - 40):x1 + 41] = 255
    ring[y0:y1 + 1, x0:x1 + 1] = 0
    matched = match_tone_robust(warped[:, :, :3].copy(), base[:, :, :3],
                                 ring, exclude)
    out, blend = T.composite(base, matched, mask, donor_alpha, radius=2.0)
    print("   the crown's patch is %d pixels" % int((mask > 0).sum()))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-crown",
        action="store_true",
        help="Build the jaw on its own, without the crown's Dagaz.",
    )
    parser.add_argument(
        "--install",
        action="store_true",
        help=(
            "Write the production artwork, %s.  Without this the artwork "
            "goes to %s, so that a run of this script cannot change the "
            "artwork that ships by accident."
            % (TARGET, SCRATCH)
        ),
    )
    options = parser.parse_args(argv)

    if options.install:
        target = TARGET
    else:
        target = SCRATCH / TARGET.name
        target.parent.mkdir(parents=True, exist_ok=True)

    print("building the artwork with the donor's runes")
    base = load_rgba(ORIGINAL)
    donor = load_rgba(DONOR)
    print("   the master's artwork is %d x %d" % (base.shape[1], base.shape[0]))
    print("   the donor is %d x %d" % (donor.shape[1], donor.shape[0]))

    # The donor is registered against the artwork as the player cuts it,
    # which is the picture the prototype was measured on.  The raw
    # artwork has the old lettering baked into it, and that would pull
    # the match onto the wrong features.
    reference = T.engraved_reference(ORIGINAL)
    matrix = T.register(donor, reference)
    warped = T.warp(donor, matrix, base.shape[:2])
    # the donor has no alpha of its own, so its silhouette is the
    # master's own silhouette carried through the transform
    donor_alpha = T.warp(base[:, :, 3], matrix, base.shape[:2])

    print("   the jaw:")
    out = build_jaw(base, warped, donor_alpha)

    # The jaw's band is the only thing below JAW_TOP that may move, so
    # everything above it is still the master's own.
    if np.any(base[:JAW_TOP, :, :3] != out[:JAW_TOP, :, :3]):
        raise SystemExit("the artwork above the jaw was changed by the jaw")

    if not options.skip_crown:
        print("   the crown:")
        jaw = out
        out = build_crown(out, donor, warped, matrix, donor_alpha)

        # The crown's patch is the only thing that may move above the
        # jaw, and the seam's feather reaches a few pixels past it.
        allowed = np.zeros(base.shape[:2], bool)
        cx0, cy0, cx1, cy1 = crown_region(donor, matrix)
        allowed[max(0, cy0 - 8):cy1 + 9, max(0, cx0 - 8):cx1 + 9] = True
        moved = np.any(jaw[:JAW_TOP, :, :3] != out[:JAW_TOP, :, :3], axis=2)
        if np.any(moved & ~allowed[:JAW_TOP]):
            raise SystemExit("the artwork above the jaw was changed by the crown")
        print("   the artwork above the jaw is untouched, save the crown's patch")

        # And the crown may not reach down into the jaw.
        if np.any(jaw[JAW_TOP:, :, :3] != out[JAW_TOP:, :, :3]):
            raise SystemExit("the artwork below the jaw was changed by the crown")
        print("   the artwork below the jaw is untouched by the crown")

    # the master's own alpha is the silhouette; the donor's pixels only
    # go where there is metal
    out[:, :, 3] = base[:, :, 3]

    changed = np.any(base[:, :, :3] != out[:, :, :3], axis=2)
    rows, columns = np.where(changed)
    print("   %d pixels changed, in x %d-%d, y %d-%d"
          % (int(changed.sum()), columns.min(), columns.max(),
             rows.min(), rows.max()))

    cv2.imwrite(str(target),
                np.dstack([out[:, :, :3][:, :, ::-1], out[:, :, 3]]))
    print("   wrote %s" % target)
    if target is not TARGET:
        print("   this is a candidate; --install writes the artwork that ships")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
