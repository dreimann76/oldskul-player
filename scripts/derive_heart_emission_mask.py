"""Developer command: derive the nasal heart's emission mask.

The artwork is the bronze heart *frame*: a raised metal rim around a
recessed, gently domed panel. This derives the mask of the light
that comes out of that recess.

The recess is found in the artwork itself, which is better than finding
it in a separate map:

* The frame is bright metal and the panel is darker, and at
  :data:`FRAME_BRIGHTNESS` the frame is a **closed ring** all the way
  round - the patina on it does not break it.
* So the panel is simply the hole that ring encloses.
* The light falls off from the middle of the panel, which is found by
  inscribing an ellipse in it. The middle of the panel is lower than
  the middle of the heart, so the light sits down in the recess rather
  than up in the lobes.

The light is kept off the frame: the mask stops at the crease, so the
metal can only be lit by reflection.

    .\\.venv\\Scripts\\python.exe scripts\\derive_heart_emission_mask.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402

#: Where the artwork is looked for. The package copy is the fallback,
#: so the command still works if dist/ has been cleaned.
DIST = ROOT / "dist"
DIST_ARTWORK = DIST / "Bronze Heart.png"

#: Where the derived assets are written.
ASSET_DIR = ROOT / "src" / "oldskul" / "skull" / "assets" / "skull_relic"
PACKAGED_ARTWORK = ASSET_DIR / "heart_bronze.png"
MASK_TARGET = ASSET_DIR / "masks" / "heart_emission.png"

#: Where the bevel's highlight is written.
BEVEL_TARGET = ASSET_DIR / "masks" / "heart_bevel.png"

#: How deep the bevel's highlight goes, in the artwork's own pixels.
#: The heart is drawn at about a twentieth of this size, so a band
#: this deep is the width of a pixel once it is on the screen.
BEVEL_DEPTH = 22

#: How much of the panel the ellipse of light fills. It is kept a
#: little inside the panel, so that the panel's own shape - which is
#: wider at the top - does not clip the light and pull it back up
#: into the lobes.
EMISSION_WIDTH = 0.92
EMISSION_HEIGHT = 0.80

#: How far the light is moved down into the recess, in the artwork's
#: own pixels. The recess is wider at the top, where the lobes are,
#: so a light that is simply centred still sits high.
EMISSION_DROP = 26.0

#: At or above this brightness the artwork is metal - the frame. Below
#: it, the panel. The frame has to be a closed ring at this level, and
#: it is: the dark patina on the metal does not reach down to it.
FRAME_BRIGHTNESS = 80


def load(path: Path) -> QImage:
    image = QImage(str(path))
    if image.isNull():
        raise SystemExit(f"could not read {path}")
    return image.convertToFormat(QImage.Format.Format_ARGB32)


def brightest_components(
    grid: bytearray, width: int, height: int
) -> list[list[int]]:
    """The connected regions of ``grid``, as lists of pixels."""
    labels = [0] * (width * height)
    components = []
    current = 0
    for start in range(width * height):
        if not grid[start] or labels[start]:
            continue
        current += 1
        stack = [start]
        labels[start] = current
        pixels = []
        while stack:
            i = stack.pop()
            pixels.append(i)
            y, x = divmod(i, width)
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < width and 0 <= ny < height:
                    j = ny * width + nx
                    if grid[j] and not labels[j]:
                        labels[j] = current
                        stack.append(j)
        components.append(pixels)
    return components


def fill_holes(grid: bytearray, width: int, height: int) -> bytearray:
    """The regions of *not* ``grid`` that the border cannot reach."""
    outside = bytearray(width * height)
    stack = []

    def seed(i: int) -> None:
        if not grid[i] and not outside[i]:
            outside[i] = 1
            stack.append(i)

    for x in range(width):
        seed(x)
        seed((height - 1) * width + x)
    for y in range(height):
        seed(y * width)
        seed(y * width + width - 1)
    while stack:
        i = stack.pop()
        y, x = divmod(i, width)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                j = ny * width + nx
                if not grid[j] and not outside[j]:
                    outside[j] = 1
                    stack.append(j)
    inner = bytearray(width * height)
    for i in range(width * height):
        if not grid[i] and not outside[i]:
            inner[i] = 1
    return inner


def main() -> None:
    source = DIST_ARTWORK if DIST_ARTWORK.is_file() else PACKAGED_ARTWORK
    if not source.is_file():
        raise SystemExit(f"missing {source}")
    print(f"reading {source}")

    artwork = load(source)
    width, height = artwork.width(), artwork.height()

    # The silhouette, and the artwork's own brightness.
    solid = bytearray(width * height)
    bright = bytearray(width * height)
    for y in range(height):
        row = y * width
        for x in range(width):
            colour = artwork.pixelColor(x, y)
            if colour.alpha() <= 128:
                continue
            solid[row + x] = 1
            lum = (
                colour.red() * 299 + colour.green() * 587
                + colour.blue() * 114
            ) // 1000
            if lum >= FRAME_BRIGHTNESS:
                bright[row + x] = 1
    print(f"silhouette: {sum(solid)} px, metal: {sum(bright)} px")

    # The frame is the metal that reaches the artwork's outline; the
    # panel's own highlights are in the middle and are left out of it.
    frame = bytearray(width * height)
    for component in brightest_components(bright, width, height):
        touches_edge = False
        for i in component:
            y, x = divmod(i, width)
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if not (0 <= nx < width and 0 <= ny < height) \
                        or not solid[ny * width + nx]:
                    touches_edge = True
                    break
            if touches_edge:
                break
        if touches_edge:
            for i in component:
                frame[i] = 1
    print(f"the frame: {sum(frame)} px")

    # The panel is the hole the frame encloses.
    hole = fill_holes(frame, width, height)
    print(f"the hole in the frame: {sum(hole)} px")

    # The frame has dark patina on it, and those patches are enclosed
    # by the bright metal too, so they come out with the hole. The
    # panel is the one big piece of it.
    panel = bytearray(width * height)
    best = []
    for component in brightest_components(hole, width, height):
        if len(component) > len(best):
            best = component
    for i in best:
        panel[i] = 1
    print(f"the panel: {sum(panel)} px")
    if sum(panel) < 1000:
        raise SystemExit(
            "the frame did not close around the panel, so the recess "
            "could not be found"
        )

    xs = [i % width for i in range(width * height) if panel[i]]
    ys = [i // width for i in range(width * height) if panel[i]]
    left, right = min(xs), max(xs)
    top, bottom = min(ys), max(ys)
    centre_x = (left + right) / 2.0
    centre_y = (top + bottom) / 2.0 + EMISSION_DROP
    # The ellipse is kept a little inside the panel.  An ellipse that
    # fills it exactly is clipped by the panel's own shape - which is
    # wider at the top, where the lobes are - and the light ends up
    # back up in the lobes.
    radius_x = max(1.0, (right - left) / 2.0 * EMISSION_WIDTH)
    radius_y = max(1.0, (bottom - top) / 2.0 * EMISSION_HEIGHT)
    print(f"the panel spans x {left}..{right}, y {top}..{bottom}")

    # The light: an ellipse inscribed in the panel, so that it dies
    # away before it reaches the frame.
    mask = QImage(width, height, QImage.Format.Format_ARGB32)
    mask.fill(Qt.transparent)
    painter = QPainter(mask)
    lit = 0
    for y in range(height):
        row = y * width
        dy = (y - centre_y) / radius_y
        for x in range(width):
            i = row + x
            if not panel[i]:
                continue
            dx = (x - centre_x) / radius_x
            value = 1.0 - dx * dx - dy * dy
            if value <= 0.0:
                continue
            v = int(round(255 * value))
            # The mask is white with the strength in its alpha, so that
            # it can be used as a mask and tinted with a colour.
            painter.setPen(QColor(255, 255, 255, v))
            painter.drawPoint(x, y)
            lit += 1
    painter.end()
    print(f"the emission: {lit} px")

    # The artwork, copied into the package byte for byte. It is not
    # re-encoded, because the original carries a signed record of how
    # it was made, and re-encoding would throw that away.
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, PACKAGED_ARTWORK)
    print(f"wrote {PACKAGED_ARTWORK}")

    MASK_TARGET.parent.mkdir(parents=True, exist_ok=True)
    mask.save(str(MASK_TARGET), "PNG")
    print(f"wrote {MASK_TARGET}")

    # The bevel: the upper edges of the heart, where the light catches
    # the metal.  It is worked out here, at the artwork's own size,
    # because at the size the heart is actually drawn a band a pixel
    # wide would come out as a scatter of single pixels.
    bevel = QImage(width, height, QImage.Format.Format_ARGB32)
    bevel.fill(Qt.transparent)
    painter = QPainter(bevel)
    for x in range(width):
        depth = 0
        for y in range(height):
            i = y * width + x
            if not solid[i]:
                depth = 0
                continue
            if depth < BEVEL_DEPTH:
                weight = int(255 * (1.0 - depth / BEVEL_DEPTH))
                painter.setPen(QColor(255, 255, 255, weight))
                painter.drawPoint(x, y)
            depth += 1
    painter.end()
    bevel.save(str(BEVEL_TARGET), "PNG")
    print(f"wrote {BEVEL_TARGET}")

    # A preview, for the eye.
    preview = QImage(artwork)
    painter = QPainter(preview)
    for y in range(height):
        row = y * width
        dy = (y - centre_y) / radius_y
        for x in range(width):
            i = row + x
            if not panel[i]:
                continue
            dx = (x - centre_x) / radius_x
            value = 1.0 - dx * dx - dy * dy
            if value <= 0.0:
                continue
            painter.setPen(QColor(255, 0, 0, int(200 * value)))
            painter.drawPoint(x, y)
    painter.end()
    preview.save(r"C:\tmp\heart_emission_preview.png")
    print("wrote C:\\tmp\\heart_emission_preview.png")


if __name__ == "__main__":
    main()
