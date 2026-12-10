"""The relic's forward pitch.

When the music starts, the skull lowers its head: the brow comes down
over the sockets and the eyes glare from underneath it.

The head turns on the **neck**, not on the eyes, and the face is not a
flat plate: the brow's ridge stands proud of it. Those two things are
what make the movement read as a turn rather than as a squash.

* The **neck pivot** keeps the lower face from being squashed upwards.
  A head nods about the joint under it; turning the picture about the
  line of the eyes instead compresses everything below the eyes and
  makes the skull look smaller.
* The **relief** - the brow standing proud of the face - is what
  brings the brow down over the socket. A flat plate turned about any
  axis cannot do it: in this artwork the brow's ridge is only a few
  pixels above the socket, so nothing but depth moves the brow over
  the eye.
* The **camera** stands far back, so that the perspective is a
  suggestion and the picture's corners are not thrown about. A close
  camera magnifies the skull as it comes towards the viewer, and the
  fit that keeps it in the frame then shrinks it again.
* The small **drop** takes away the movement the turn leaves behind:
  the face is foreshortened, so the picture is shorter once the head
  has come down, and the face is put back exactly where it was. Only
  the shape of the head changes; the head does not slide.

**The geometry is drawn in strips.** Each band of the picture is drawn
with its own affine transform, taken from the exact perspective at that
band's height, so that the bands tile without a seam and the bronze's
texture stays crisp. Qt draws an affine transform exactly and quickly,
so this costs nothing per frame beyond the bands themselves.

**The map has to be undone for the hit tests.** A click has to land on
the control the user aimed at, not on the one that would have been
there before, so the pitch carries the inverse of its own map - and the
window's hit area, which is the artwork's silhouette, is warped with it.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QRect
from PySide6.QtGui import QRegion, QTransform

#: How many bands the perspective is drawn in. Each band is drawn with
#: its own affine transform, so the bands have to be thin enough that
#: the perspective within one of them is straight.
STRIPS = 96

#: How far away the camera is, in picture widths.
#:
#: The camera sits far enough back for the perspective to be a
#: suggestion rather than a wide-angle distortion. A close camera
#: would throw the picture's corners about, and the picture would then
#: have to be scaled down to fit the window it is drawn in - which
#: would shrink the skull as it came down, and move it about as it
#: woke. A distant one keeps the picture's size.
CAMERA_WIDTHS = 32.0

#: How short the lens is, as a fraction of the camera's distance.
FOCAL_RATIO = 1.0

#: How far below the picture the neck is, as a fraction of its height.
#:
#: The head turns on the joint under it. The picture's bottom edge is
#: the jaw, so the neck is below that.
NECK_BELOW = 0.11

#: How far the brow's ridge stands proud of the face, as a fraction of
#: the picture's height.
RELIEF = 0.08

#: How wide that ridge is, as a fraction of the picture's height.
#:
#: It is a ridge and not a bulge: the socket's top is just below it,
#: and a wide relief would take the light down with it.
RELIEF_WIDTH = 0.035



def _lobe(u: float, centre: float, width: float) -> float:
    """A smooth bump, 1 at its centre and 0 at its edges.

    The bump and its slope both reach zero at the edges, so the map it
    is part of has no crease where the relief ends.
    """
    t = (u - centre) / max(1e-6, width)
    if abs(t) >= 1.0:
        return 0.0
    return math.cos(t * math.pi / 2.0) ** 2


class Pitch:
    """The map from the artwork's place to where it is drawn.

    The map is worked out in the *window's* pixels, because that is
    the space the picture is drawn in. ``angle`` is how far the head
    comes down, in degrees; an angle of zero is the identity, and
    nothing is warped.
    """

    def __init__(
        self,
        width: float,
        height: float,
        eye_y: float,
        brow_y: float,
        angle: float,
    ) -> None:
        self.width = float(width)
        self.height = float(height)
        self.eye_y = float(eye_y)
        self.brow_y = float(brow_y)
        self.angle = float(angle)
        self.identity = abs(angle) < 1e-4

        # The head turns on the neck, and the brow's ridge is the only
        # part of the face that stands proud of it.
        self.pivot = self.height * (1.0 + NECK_BELOW)
        self.focal = CAMERA_WIDTHS * self.width * FOCAL_RATIO
        self._brow = self.brow_y / self.height if self.height else 0.0

        # The turn's own sine and cosine. The map is worked out at
        # several hundred heights, and the angle does not change while
        # it is worked out, so they are worked out once here.
        theta = math.radians(self.angle)
        self._cos = math.cos(theta)
        self._sin = math.sin(theta)

        # The head drops as it comes down, so that the turn does not
        # leave the skull drifting upwards in the frame. How far it
        # has to drop is worked out from the map itself, so that it
        # holds at every angle and not only at the one the study
        # measured.
        self._drop = 0.0

        self._left = 0.0
        self._top = 0.0
        self._fit = 1.0
        self._ox = 0.0
        self._oy = 0.0
        self._bands: list[tuple[float, float, float, float]] = []
        if self.identity:
            return

        # The raw map, sampled finely, so that the fit is right even
        # where the map is not linear in y: the relief's ridge is
        # wider than the picture's edge, and the widest part of the
        # picture is not at a corner.
        samples = 256
        left = right = top = bottom = None
        for index in range(samples + 1):
            y = self.height * index / samples
            scale, mapped = self._raw(y)
            x0 = self.width / 2.0 - self.width / 2.0 * scale
            x1 = self.width / 2.0 + self.width / 2.0 * scale
            left = x0 if left is None else min(left, x0)
            right = x1 if right is None else max(right, x1)
            top = mapped if top is None else min(top, mapped)
            bottom = mapped if bottom is None else max(bottom, mapped)

        # The fit: the picture is brought back into the frame it was
        # drawn in, so that nothing is clipped.
        self._left = left
        self._top = top
        self._fit = min(
            self.width / max(1e-6, right - left),
            self.height / max(1e-6, bottom - top),
        )
        self._ox = (self.width - (right - left) * self._fit) / 2.0 - left * self._fit
        self._oy = (self.height - (bottom - top) * self._fit) / 2.0 - top * self._fit

        # The drop, worked out from the map: the face is put back
        # exactly where it was, so that the head does not slide up the
        # frame as it comes down. A fixed share would only be right at
        # one angle.
        _, eye_mapped = self._raw(self.eye_y)
        self._drop = self.eye_y - (
            (eye_mapped - top) * self._fit + self._oy
        )

        # The bands. Each one has its own horizontal scale - the
        # perspective's own at that band's height - and its own
        # vertical scale, chosen so that the band lands *exactly*
        # where the perspective puts it, so that consecutive bands tile
        # without a seam.
        step = self.height / STRIPS
        for strip in range(STRIPS):
            y0 = strip * step
            y1 = (strip + 1) * step
            scale, _ = self._raw((y0 + y1) / 2.0)
            _, mapped0 = self._raw(y0)
            _, mapped1 = self._raw(y1)
            yscale = (mapped1 - mapped0) / max(1e-6, y1 - y0)
            ty = self._fit * (mapped0 - top - yscale * y0) + self._oy
            tx = self._fit * (
                self.width / 2.0 * (1.0 - scale) - left
            ) + self._ox
            self._bands.append((scale, yscale, tx, ty))

    # ---- The map --------------------------------------------------------

    def _depth(self, y: float) -> float:
        """How far the face at that height stands proud of the brow.

        Only the brow stands proud: the rest of the face is left flat,
        so that the lower face keeps its shape instead of being
        recessed as well as turned.
        """
        u = y / self.height if self.height else 0.0
        return RELIEF * self.height * _lobe(u, self._brow, RELIEF_WIDTH)

    def _raw(self, y: float) -> tuple[float, float]:
        """The horizontal scale and the destination height, before the fit."""
        offset = y - self.pivot
        depth = self._depth(y)
        # The turn: the surface is rotated about the neck, and the
        # relief carries the brow towards the viewer.
        z = depth * self._cos - offset * self._sin
        scale = self.focal / (self.focal - z)
        mapped = self.pivot + (
            offset * self._cos + depth * self._sin
        ) * scale
        return scale, mapped

    def is_identity(self) -> bool:
        """Whether the picture is left where it is."""
        return self.identity

    def project(self, x: float, y: float) -> tuple[float, float]:
        """Where a point of the picture is drawn.

        The forward map - the one the picture is drawn with. The
        inverse of it is what the hit tests use.
        """
        if self.identity:
            return x, y
        scale, mapped = self._raw(y)
        return (
            (self.width / 2.0 + (x - self.width / 2.0) * scale
             - self._left) * self._fit + self._ox,
            (mapped - self._top) * self._fit + self._oy + self._drop,
        )

    def fit(self) -> float:
        """The scale the picture was brought back to fit the frame.

        It is a little under one: the turn grows the picture a little,
        and the fit takes that back so that nothing is clipped. How
        much is how much the skull shrinks as the head comes down.
        """
        return self._fit

    def band_transform(self, strip: int) -> QTransform:
        """The transform that draws one band of the picture."""
        scale, yscale, tx, ty = self._bands[strip]
        return QTransform(
            self._fit * scale, 0.0, 0.0,
            0.0, self._fit * yscale, 0.0,
            tx, ty + self._drop,
            1.0,
        )

    def band_bounds(self, strip: int) -> tuple[float, float]:
        """The band, in the picture's own coordinates."""
        step = self.height / STRIPS
        return strip * step, (strip + 1) * step

    def inverse(self, x: float, y: float) -> tuple[float, float]:
        """Where a point on the screen was in the picture.

        This is what the hit tests need: the pointer's position has to
        be taken back through the map before the layout is asked which
        control is under it.

        The relief makes the vertical map something that cannot be
        solved in one step, so it is solved by bisection: the map goes
        down the picture in one piece, so the answer is between two
        tries and twenty-eight of them are nearer than a millionth of a
        pixel.
        """
        if self.identity:
            return x, y

        # Where in the picture's own height the point was.
        target = (y - self._drop - self._oy) / self._fit + self._top
        low = 0.0
        high = self.height
        for _ in range(28):
            middle = (low + high) / 2.0
            _, mapped = self._raw(middle)
            if mapped < target:
                low = middle
            else:
                high = middle
        original_y = (low + high) / 2.0

        scale, _ = self._raw(original_y)
        if abs(scale) < 1e-9:
            scale = 1e-9 if scale >= 0 else -1e-9
        raw_x = (x - self._ox) / self._fit + self._left
        original_x = self.width / 2.0 + (raw_x - self.width / 2.0) / scale
        return original_x, original_y

    def map_region(self, region: QRegion, grow: int = 2) -> QRegion:
        """The picture's silhouette, warped into place.

        The picture is warped in bands, and each band has its own
        transform, so the silhouette is taken apart band by band, each
        piece is moved by the band it is in, and the pieces are put
        back together. A band's transform is a scaling, so a region
        can be taken apart and put back together exactly.

        ``grow`` widens the result by so many pixels. The silhouette's
        edge is stepped from band to band and the picture's is not, so
        without a little room the edge of the skull is clipped in a row
        of small notches.
        """
        if self.identity:
            return region

        pieces = []
        for strip in range(STRIPS):
            top, bottom = self.band_bounds(strip)
            band = QRegion(
                QRect(
                    0, int(top),
                    int(self.width) + 1,
                    max(1, int(bottom - top) + 1),
                )
            )
            piece = region.intersected(band)
            if piece.isEmpty():
                continue
            mapped = self.band_transform(strip).map(piece)
            if not mapped.isEmpty():
                pieces.append(mapped)

        # The pieces are put back together in pairs, so that the work
        # stays proportional to the number of rectangles rather than
        # to its square.
        while len(pieces) > 1:
            merged = []
            for index in range(0, len(pieces), 2):
                if index + 1 < len(pieces):
                    merged.append(pieces[index].united(pieces[index + 1]))
                else:
                    merged.append(pieces[index])
            pieces = merged
        result = pieces[0] if pieces else QRegion()

        if grow > 0:
            for dx, dy in ((grow, 0), (-grow, 0), (0, grow), (0, -grow)):
                result = result.united(result.translated(dx, dy))
        return result
