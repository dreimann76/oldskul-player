"""Which surfaces each eye's light can reach.

The artwork is fixed, so the geometry of the light is fixed too. The
brow overhangs the socket: the bronze under the overhang is in the
brow's shadow, and the bronze below it can see the eye. That is
worked out once, here, and the painting uses it.

What this carries is the *line of sight* only. How bright a surface
ends up is the painting's business - the falloff from the emitter, how
much of the light the bronze catches, and the colour of the music.

The point of the shadow being a *shadow* and not a wash of dark is
that nothing is drawn over anything. The light simply does not get
to the surfaces the brow is in front of, and the surfaces it does get
to keep their own light. A dark wash over the socket would have the
same shape and the wrong cause: it would put the bar back.

The nasal cavity is here for the same reason. It is a hole in the
middle of the face, and the light that fills it comes down the
sinuses from the eyes; so what can be lit inside it is worked out
from the artwork's own shape, and the bridge of the nose above it is
not in it at all.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from PySide6.QtGui import QImage

from oldskul.skull.assets import eye_brow_edges

logger = logging.getLogger(__name__)

#: How deep the brow's own shadow reaches, in artwork pixels. At the
#: crease the brow stops the light altogether; below it the light
#: comes back over the depth of the shadow the brow casts.
SHADOW_DEPTH = 19.0

#: How the light comes back under the brow. The shadow is deepest
#: right at the crease and lifts quickly, which is how the underside
#: of a brow looks - the shade is a soft edge, not a hard one.
SHADOW_CURVE = 1.6


class Brow:
    """The shadow a brow casts over its own socket.

    The crease is the brow's turn-over: the line where the ridge of
    lit bronze becomes the shadow beneath it. It is traced from the
    artwork, so the shadow follows the brow's own curve instead of
    cutting a straight line across the skull - which is exactly the
    artefact the pitch experiments recorded against the B-style
    treatment, whose shadow was a drawn wash rather than a shadow.
    """

    def __init__(self, eye: str) -> None:
        self.eye = eye
        self.edges = eye_brow_edges(eye)
        self.columns = sorted(self.edges)

    def crease(self, x: float) -> Optional[float]:
        """The crease at a column, interpolated between columns.

        The trace is not taken at every column, so the height is
        interpolated between the two nearest ones; without that the
        shadow would step from one column to the next.

        Beyond either end of the trace the crease is held flat, which
        is what the brow does: the ridge runs on out to the temple at
        one end and turns down towards the bridge of the nose at the
        other.
        """
        columns = self.columns
        if not columns:
            return None
        if x <= columns[0]:
            return float(self.edges[columns[0]])
        if x >= columns[-1]:
            return float(self.edges[columns[-1]])
        low = 0
        high = len(columns) - 1
        while low < high:
            middle = (low + high) // 2
            if columns[middle] < x:
                low = middle + 1
            else:
                high = middle
        right = columns[low]
        left = columns[low - 1]
        span = right - left
        amount = 0.0 if span <= 0 else (x - left) / span
        return self.edges[left] + (
            self.edges[right] - self.edges[left]
        ) * amount

    def shadow(self, x: float, y: float) -> float:
        """How much of the eye's light gets past the brow at this point.

        Zero at and above the crease - the brow's own mass is in the
        way - and it comes back over the depth of the shadow.
        """
        crease = self.crease(x)
        if crease is None:
            return 1.0
        if y <= crease:
            return 0.0
        depth = (y - crease) / SHADOW_DEPTH
        if depth >= 1.0:
            return 1.0
        return depth ** SHADOW_CURVE


#: The brightness below which a pixel is the cavity rather than
#: bronze.
NASAL_DARK = 70

#: The brightness of the bronze that catches the light on the lip.
NASAL_BRIGHT = 150.0

#: How far the light reaches out of the cavity, in artwork pixels. The
#: cavity is a hole in the skull: the light that comes down the
#: sinuses from the eyes fills it, and the bronze of the lip just
#: inside the opening catches what spills out of it.
NASAL_REACH = 6

#: Where the two eyes' light arrives in the cavity, as a fraction of
#: the cavity's own width and height.
#:
#: The light comes down the sinuses from the eyes and enters the
#: cavity at its upper corners, so the left eye fills the left side
#: and the right eye the right, and the middle is where the two meet.
#: That is what keeps the two channels separate in the cavity rather
#: than averaging them into one colour.
NASAL_SOURCE_X = 0.30
NASAL_SOURCE_Y = 0.12

#: How far the septum may be from the cavity's middle line and still
#: be the septum, in artwork pixels.
SEPTUM_REACH = 24

#: How wide the septum may be and still be the septum rather than the
#: teeth, in artwork pixels.
SEPTUM_WIDTH = 16

#: How far the septum may move from one row to the next and still be
#: the same blade, in artwork pixels.
SEPTUM_TRACK = 10

#: How much of the cavity's opening has to be on each side of the
#: septum for it to be the septum and not a speckle, in artwork
#: pixels.
SEPTUM_SIDE = 8


@dataclass(frozen=True)
class Nasal:
    """The nasal cavity: where it is, and what can be lit inside it.

    ``mask`` holds the cavity's own surfaces - the inside of the
    opening and the lip of bronze just around it - in the artwork's
    pixels, covering the crop ``box``. ``left`` and ``right`` are the
    two points where the eyes' light arrives, also in artwork pixels.

    ``septum`` is the blade standing in the middle of the cavity: for
    each row it holds the row and the blade's own extent in it, as
    ``(row, first, last)``. The light does not come through it.
    """

    mask: QImage
    box: tuple[int, int, int, int]
    left: tuple[float, float]
    right: tuple[float, float]
    septum: tuple[tuple[int, int, int], ...] = ()


def _trace_septum(
    cavity: set[tuple[int, int]], midline: float
) -> tuple[tuple[int, int, int], ...]:
    """The septum: the blade standing in the cavity's middle.

    The cavity is grown through the artwork's dark pixels, so the
    septum - which is bronze, and therefore not dark - shows up as a
    gap in the opening's rows. The gap nearest the cavity's middle is
    the septum, and the longest run of rows that have one is the
    blade: the odd gap higher up is the artwork's own speckle.

    The blade is *tracked* rather than looked for afresh in each row,
    because lower down the gap widens into the teeth and the narrow
    gap that is left is not the blade any more. Following the blade
    keeps it standing in the middle, where the anatomy says it is.

    Each row of the result is ``(row, first, last)``: the blade's own
    extent in that row.
    """
    rows: dict[int, list[int]] = {}
    for x, y in cavity:
        rows.setdefault(y, []).append(x)

    gaps: dict[int, tuple[int, int]] = {}
    centre = midline
    for y in sorted(rows):
        xs = sorted(rows[y])
        runs: list[tuple[int, int]] = []
        start = previous = xs[0]
        for x in xs[1:]:
            if x != previous + 1:
                runs.append((start, previous))
                start = x
            previous = x
        runs.append((start, previous))

        best = None
        best_distance = SEPTUM_TRACK + 1.0
        for index, (before, after) in enumerate(zip(runs, runs[1:])):
            first = before[1] + 1
            last = after[0] - 1
            if last < first:
                continue
            if last - first + 1 > SEPTUM_WIDTH:
                continue
            # There has to be cavity on both sides of it, or it is a
            # speckle in the artwork rather than a blade.
            if before[1] - before[0] + 1 < SEPTUM_SIDE:
                continue
            if after[1] - after[0] + 1 < SEPTUM_SIDE:
                continue
            distance = abs((first + last) / 2.0 - centre)
            if distance < best_distance:
                best_distance = distance
                best = (first, last)
        if best is None:
            continue
        gaps[y] = best
        centre = (best[0] + best[1]) / 2.0

    # The blade is the longest run of rows that have a gap: the
    # speckle higher up is only a row or two long.
    longest: list[int] = []
    current: list[int] = []
    previous_row = None
    for y in sorted(gaps):
        if previous_row is not None and y == previous_row + 1:
            current.append(y)
        else:
            current = [y]
        if len(current) > len(longest):
            longest = list(current)
        previous_row = y

    return tuple((y, gaps[y][0], gaps[y][1]) for y in longest)


def nasal_cavity(
    image, seed: tuple[int, int], reach: int = NASAL_REACH
) -> Optional[Nasal]:
    """The nasal cavity: the opening, and the lip just inside it.

    The cavity is the dark hole in the middle of the face, between the
    two eye chambers. It is found by growing through the artwork's own
    dark pixels outwards from the aperture's centre, so that it
    follows the artwork's shape rather than a shape of our own: the
    arch of the nose above it, the septum between the nostrils and
    the teeth below are all bronze, and none of them is lit.

    What can be lit is the inside of the cavity and the bronze of the
    lip just around it, which catches what spills out of the opening.
    The bridge of the nose above is solid bronze and is not in the
    mask, so no light can get through it.

    The mask is in the artwork's own pixels, so it does not depend on
    the size of the window.
    """
    from PySide6.QtGui import QImage

    rgb = image.convertToFormat(QImage.Format_RGB32)
    data = bytes(rgb.constBits())
    stride = rgb.bytesPerLine()
    width, height = rgb.width(), rgb.height()

    def lightness(x: int, y: int) -> int:
        offset = y * stride + x * 4
        return (data[offset + 2] + data[offset + 1] + data[offset]) // 3

    sx, sy = int(seed[0]), int(seed[1])
    if not (0 <= sx < width and 0 <= sy < height):
        return None
    if lightness(sx, sy) > NASAL_DARK:
        return None

    # The cavity: the artwork's own dark pixels, grown outwards.
    cavity = {(sx, sy)}
    frontier = [(sx, sy)]
    while frontier:
        following = []
        for x, y in frontier:
            for nx, ny in (
                (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)
            ):
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                if (nx, ny) in cavity:
                    continue
                if lightness(nx, ny) > NASAL_DARK:
                    continue
                cavity.add((nx, ny))
                following.append((nx, ny))
        frontier = following

    if len(cavity) < 16:
        return None

    # The lip: the bronze just inside the opening, which catches what
    # spills out of it. It is grown from the cavity itself, so it
    # cannot reach round to the far side of the nose.
    distance: dict[tuple[int, int], int] = {}
    frontier = list(cavity)
    for step in range(1, reach + 1):
        following = []
        for x, y in frontier:
            for nx, ny in (
                (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)
            ):
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                if (nx, ny) in cavity or (nx, ny) in distance:
                    continue
                distance[(nx, ny)] = step
                following.append((nx, ny))
        frontier = following
        if not frontier:
            break

    xs = [point[0] for point in cavity]
    ys = [point[1] for point in cavity]
    left = max(0, min(xs) - reach)
    top = max(0, min(ys) - reach)
    right = min(width, max(xs) + reach + 1)
    bottom = min(height, max(ys) + reach + 1)
    mask_width = right - left
    mask_height = bottom - top

    # The mask: the inside of the cavity at full strength, and the lip
    # fading away from it in proportion to how brightly it catches the
    # light.
    alpha = bytearray(mask_width * mask_height)
    for x, y in cavity:
        alpha[(y - top) * mask_width + (x - left)] = 255
    for (x, y), step in distance.items():
        ramp = 1.0 - (step / (reach + 1.0))
        brightness = min(1.0, lightness(x, y) / NASAL_BRIGHT)
        alpha[(y - top) * mask_width + (x - left)] = int(
            255 * ramp * brightness
        )
    mask = QImage(
        bytes(alpha), mask_width, mask_height, mask_width,
        QImage.Format_Alpha8,
    ).copy()

    # Where the two eyes' light arrives.
    span = max(xs) - min(xs)
    height_span = max(ys) - min(ys)
    source_y = min(ys) + height_span * NASAL_SOURCE_Y
    left_source = (min(xs) + span * NASAL_SOURCE_X, source_y)
    right_source = (max(xs) - span * NASAL_SOURCE_X, source_y)

    # The blade in the middle of the cavity, which the light does not
    # come through.
    septum = _trace_septum(cavity, (min(xs) + max(xs)) / 2.0)

    return Nasal(
        mask=mask,
        box=(left, top, right, bottom),
        left=left_source,
        right=right_source,
        septum=septum,
    )


def load_nasal_cavity(image, seed: tuple[int, int]) -> Optional[Nasal]:
    """The nasal cavity, from the derived mask when there is one.

    The cavity is worked out from the artwork, and the artwork does not
    change, so it is derived once and kept as an asset. The derivation
    is in ``scripts/derive_skull_assets.py``; if the file is not there
    the cavity is worked out again, which costs a moment but gives the
    same answer.
    """
    import json

    from oldskul.skull.assets import asset_dir

    root = asset_dir() / "derived"
    mask_path = root / "nasal_cavity.png"
    meta_path = root / "nasal_cavity.json"
    if mask_path.is_file() and meta_path.is_file():
        mask = QImage(str(mask_path))
        if not mask.isNull():
            try:
                meta = json.loads(meta_path.read_text("utf-8"))
                return Nasal(
                    mask=mask.convertToFormat(QImage.Format_Alpha8),
                    box=tuple(int(v) for v in meta["box"]),
                    left=tuple(float(v) for v in meta["left"]),
                    right=tuple(float(v) for v in meta["right"]),
                    septum=tuple(
                        (int(row[0]), int(row[1]), int(row[2]))
                        for row in meta.get("septum", ())
                    ),
                )
            except (KeyError, ValueError, TypeError):
                logger.warning("The nasal cavity's metadata is unusable")
    return nasal_cavity(image, seed)

