"""Developer command: prototype the relic's awakening as an animation.

An offline study of the awakening gesture: the dormant skull, a
restrained head-lowering movement, the brow and socket shading coming
up, a hold, and the reverse.

    .\\.venv\\Scripts\\python.exe scripts\\prototype_awakening.py

Three things are being tried here that the static prototypes could not
settle.

**The shadow follows the artwork.** The earlier brow treatment started
its gradient at a straight line under the brow, which read as a cut
across the bronze. Here the shadow's upper boundary is traced from the
artwork itself: for every column across the socket, the edge is found
where the brow's lit ridge turns over into its own shadow. The shadow
then falls from *that* edge, so it follows the brow's curve.

**The movement is one gesture, not two.** The head comes down and the
glare comes up on the same curve, and they go back the other way when
the relic sleeps - the head lifting as the light fades. The earlier
version dipped the head and brought it straight back up again while the
glare rose on a curve of its own, which read as a nod with the glare
bolted onto it, and then nodded a second time on the way back.

The head is down while the relic is awake and comes back up as it
sleeps, so the pitch is expressed as a *change* - which is the only
thing a flat illustration has to work with. How far it comes down is
the one number this is tuned with: ``--peak-angle``.

**The geometry is rendered in strips.** The perspective is drawn as a
long series of thin horizontal bands, each with its own affine
transform taken from the exact perspective at that band's height. Qt
draws an affine transform exactly and quickly, so the bronze's texture
stays crisp - which the per-pixel resampling of the earlier study did
not manage.

The output is an animated GIF. Nothing here touches the player.

The GIF is written by hand - there is no encoder in the standard library
and no ffmpeg on this machine - and the palette is a median cut over the
frames' own colours, because Qt's 8-bit conversion is a fixed 3-3-2
colour cube that bands a bronze gradient badly.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QImage,
    QPainter,
    QPainterPath,
    QTransform,
)

OUT_DIR = ROOT / "docs" / "images" / "pitch"

#: The frame size. The skull window is 500 wide; this is a little
#: larger so the texture survives the GIF's palette.
WIDTH = 520

#: The timing, in milliseconds.
AWAKE_MS = 540
HOLD_MS = 600
SLEEP_MS = 540

#: The frame interval, in milliseconds. A GIF's delay is counted in
#: hundredths of a second, so the interval has to be a whole number of
#: them - otherwise the animation plays back faster than it was drawn,
#: and the timings above stop meaning anything.
FRAME_MS = 30

#: How far the head comes down, in degrees. This is the one number the
#: gesture is tuned with; it can be raised if the movement still reads
#: as convincing, or taken to zero for a skull that never moves.
PEAK_ANGLE = 8.0

#: How many horizontal bands the perspective is drawn in.
STRIPS = 160

#: The camera. The artwork is viewed from a little under two artwork-
#: widths away, through a lens a little shorter than that.
CAMERA_WIDTHS = 2.4
FOCAL_RATIO = 0.72

#: The background the frames are composited over. The review sheets
#: use the same colour, so the GIF sits on the page.
PAPER = QColor(24, 22, 26)

#: Shadow on bronze is never black: it keeps a little of the warm
#: light bouncing around inside it.
SHADE = QColor(20, 11, 5)
DEEP_SHADE = QColor(24, 13, 6)


# ---- The artwork's own contours -------------------------------------------


def scaled_box(layout, region_id, scale):
    """A region's bounding box, in the output's pixels."""
    region = layout.regions.get(region_id)
    if region is None:
        return None
    x0, y0, x1, y1 = region.bounding_box()
    return (x0 * scale, y0 * scale, x1 * scale, y1 * scale)


def _ellipse_path(region, scale) -> Optional[QPainterPath]:
    """An elliptical region as a path, in the output's pixels."""
    if region is None or region.kind != "ellipse":
        return None
    (cx, cy), (rx, ry) = region.points
    path = QPainterPath()
    path.addEllipse(QRectF(
        (cx - rx) * scale, (cy - ry) * scale, rx * 2.0 * scale, ry * 2.0 * scale
    ))
    return path


def brow_edge(image: QImage, layout, scale, eye: str) -> dict[int, float]:
    """Where the brow's lit ridge turns over into its own shadow.

    The bronze is speckled, and the first version of this scan was fooled
    by that: it stopped at the first row darker than half the *running*
    peak, so a single bright speckle anywhere above the ridge counted as
    the crest, and the shadow then began high on the brow - which drew a
    hard rectangle across the flat of the skull.

    So the luminance is smoothed down each column first, the crest is
    the brightest smoothed row in the brow, and the edge is only taken
    where the ridge genuinely falls away below it.
    """
    brow = scaled_box(layout, f"brow_{eye}", scale)
    socket = scaled_box(layout, f"eye_{eye}_mask", scale)
    if brow is None or socket is None:
        return {}

    top = max(0, int(brow[1]))
    bottom = min(image.height() - 1, int(brow[3]))
    left = max(0, int(socket[0]))
    right = min(image.width() - 1, int(socket[2]))
    if bottom <= top:
        return {}

    edges: dict[int, float] = {}
    for x in range(left, right + 1):
        column = []
        for y in range(top, bottom + 1):
            total = 0.0
            count = 0
            for dy in (-1, 0, 1):
                colour = image.pixelColor(x, y + dy)
                if colour.alpha() < 40:
                    continue
                total += (colour.red() + colour.green() + colour.blue()) / 3.0
                count += 1
            column.append(total / count if count else -1.0)

        crest = max(range(len(column)), key=lambda i: column[i])
        peak = column[crest]
        if peak < 70.0:
            # No lit ridge in this column at all.
            continue
        # The edge is the bottom of the *lit band* that the crest belongs
        # to - the crease where the brow's lit surface turns over. The
        # earlier rule, which stopped at the first row darker than a
        # fraction of the peak, latched onto whatever happened to be
        # bright just above the real crease, and cut a notch into the
        # brow where it did.
        threshold = max(95.0, peak * 0.55)
        edge = top + crest
        for i in range(crest + 1, len(column)):
            if column[i] < threshold:
                break
            edge = top + i
        edges[x] = float(edge)

    return _smooth_edges(edges, left, right)


def _smooth_edges(edges: dict[int, float], left: int, right: int) -> dict[int, float]:
    """The traced edge as one continuous curve.

    The gaps - the columns with no lit ridge - are bridged, and then the
    trace is put through a median and a blur, so that the shadow's
    leading edge follows the brow instead of stepping down it.
    """
    if not edges:
        return {}
    known = sorted(edges)
    filled: dict[int, float] = {}
    for x in range(left, right + 1):
        if x in edges:
            filled[x] = edges[x]
            continue
        before = [k for k in known if k < x]
        after = [k for k in known if k > x]
        if before and after:
            lo, hi = before[-1], after[0]
            t = (x - lo) / (hi - lo)
            filled[x] = edges[lo] + (edges[hi] - edges[lo]) * t
        elif before:
            filled[x] = edges[before[-1]]
        else:
            filled[x] = edges[after[0]]

    values = [filled[x] for x in range(left, right + 1)]
    medians = []
    for i in range(len(values)):
        window = values[max(0, i - 2):i + 3]
        medians.append(sorted(window)[len(window) // 2])
    smoothed = []
    for i in range(len(medians)):
        window = medians[max(0, i - 1):i + 2]
        smoothed.append(sum(window) / len(window))

    # The brow is one continuous curve, so the trace is not allowed to
    # jump: each column is held within a pixel of its neighbours' mean,
    # which walks a step out over the columns that caused it.
    for _ in range(60):
        moved = False
        for i in range(1, len(smoothed) - 1):
            average = (smoothed[i - 1] + smoothed[i + 1]) / 2.0
            if smoothed[i] > average + 1.0:
                smoothed[i] = average + 1.0
                moved = True
            elif smoothed[i] < average - 1.0:
                smoothed[i] = average - 1.0
                moved = True
        if not moved:
            break

    return {x: smoothed[i] for i, x in enumerate(range(left, right + 1))}


def shadow_ramp(
    image: QImage,
    layout,
    scale: float,
    eye: str,
    reach: float,
    colour: QColor,
    curve: float,
    peak_alpha: float,
) -> Optional[QImage]:
    """A shadow that falls from the brow's own edge.

    The image is the shadow alone - the warm dark at the alpha the
    fall-off gives - so it can be laid over the artwork with whatever
    opacity the moment calls for.
    """
    socket = scaled_box(layout, f"eye_{eye}_mask", scale)
    if socket is None:
        return None
    edges = brow_edge(image, layout, scale, eye)
    if not edges:
        return None

    left = max(0, int(socket[0]))
    top = max(0, int(socket[1]))
    right = min(image.width(), int(socket[2]) + 1)
    bottom = min(image.height(), int(socket[3]) + 1)

    out = QImage(right - left, bottom - top, QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    for x in range(left, right):
        edge = edges.get(x)
        if edge is None:
            continue
        for y in range(max(top, int(edge) - 4), bottom):
            distance = y - edge
            fall = 1.0 - distance / reach
            if fall <= 0.0:
                continue
            alpha = 255.0 * peak_alpha * (fall ** curve)
            if distance < 0.0:
                # A four-pixel feather, so the shadow does not begin on a
                # hard line.
                alpha *= (distance + 4.0) / 4.0
            if alpha <= 0:
                continue
            out.setPixelColor(
                x - left, y - top,
                QColor(colour.red(), colour.green(), colour.blue(), int(alpha)),
            )

    # The shadow belongs to the brow and the socket. Without this it
    # spills onto the flat of the skull beside the brow, where it reads
    # as a smudge rather than as an overhang.
    brow_path = _ellipse_path(layout.regions.get(f"brow_{eye}"), scale)
    socket_path = _ellipse_path(layout.regions.get(f"eye_{eye}_mask"), scale)
    if brow_path is not None and socket_path is not None:
        # The path is mapped into the shadow's own coordinates: the
        # painter's clip is taken in device space, so translating the
        # painter does not move the path with it.
        clip_path = QTransform().translate(-left, -top).map(
            brow_path.united(socket_path)
        )
        clipped = QImage(out.size(), QImage.Format_ARGB32)
        clipped.fill(Qt.transparent)
        painter = QPainter(clipped)
        painter.setClipPath(clip_path)
        painter.drawImage(0, 0, out)
        painter.end()
        return clipped
    return out


# ---- The perspective, drawn in strips --------------------------------------


def pitch_terms(angle_deg: float, eye_y: float, width: int, height: int):
    """The flat-plate pitch, as the terms the strips need.

    The map is ``x' = W/2 + (x - W/2)/(1 + kY)`` and
    ``y' = eye_y + C*Y/(1 + kY)``, with ``Y = y - eye_y``. Each strip
    uses the map's linearisation at its own height.
    """
    theta = math.radians(angle_deg)
    sin_t, cos_t = math.sin(theta), math.cos(theta)
    camera = CAMERA_WIDTHS * width
    focal = camera * FOCAL_RATIO
    k = sin_t / focal

    def a_of(y: float) -> float:
        return 1.0 / (1.0 + k * (y - eye_y))

    def b_of(y: float) -> float:
        return cos_t / (1.0 + k * (y - eye_y)) ** 2

    def yprime(y: float) -> float:
        return eye_y + cos_t * (y - eye_y) / (1.0 + k * (y - eye_y))

    # The destination's bounds, so the result can be brought back into
    # the frame it started in.
    corners = []
    for x, y in ((0.0, 0.0), (float(width), 0.0),
                 (0.0, float(height)), (float(width), float(height))):
        corners.append(
            (width / 2.0 + (x - width / 2.0) * a_of(y), yprime(y))
        )
    dx0 = min(p[0] for p in corners)
    dx1 = max(p[0] for p in corners)
    dy0 = min(p[1] for p in corners)
    dy1 = max(p[1] for p in corners)
    fit = min(width / (dx1 - dx0), height / (dy1 - dy0))
    ox = (width - (dx1 - dx0) * fit) / 2.0 - dx0 * fit
    oy = (height - (dy1 - dy0) * fit) / 2.0 - dy0 * fit

    return a_of, b_of, yprime, fit, ox, oy, dx0, dy0


def render_frame(
    artwork: QImage,
    shadows: list[tuple[QImage, float, QPointF]],
    scale: float,
    angle_deg: float,
    strength: float,
    eye_y: float,
) -> QImage:
    """One frame of the awakening."""
    width, height = artwork.width(), artwork.height()
    out = QImage(width, height, QImage.Format_ARGB32)
    out.fill(PAPER)

    if abs(angle_deg) < 1e-4:
        # No tilt: a plain draw, so the resting frames are pristine.
        painter = QPainter(out)
        painter.drawImage(0, 0, artwork)
        for image, opacity, offset in shadows:
            painter.setOpacity(strength * opacity)
            painter.drawImage(offset, image)
        painter.setOpacity(1.0)
        painter.end()
        return out

    a_of, b_of, yprime, fit, ox, oy, dx0, dy0 = pitch_terms(
        angle_deg, eye_y, width, height
    )

    painter = QPainter(out)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.setRenderHint(QPainter.Antialiasing, False)

    step = height / STRIPS
    for strip in range(STRIPS):
        y0 = strip * step
        y1 = (strip + 1) * step
        mid = (y0 + y1) / 2.0

        # The horizontal term is the perspective's own at this band's
        # height. The vertical term is chosen so that the band lands
        # *exactly* where the perspective puts it - so that consecutive
        # bands tile without a seam.
        a = a_of(mid)
        yscale = (yprime(y1) - yprime(y0)) / max(1e-6, y1 - y0)
        yoffset = yprime(y0) - yscale * y0

        transform = QTransform(
            fit * a, 0.0, 0.0,          # m11, m12, m13
            0.0, fit * yscale, 0.0,      # m21, m22, m23
            fit * (width / 2.0 * (1.0 - a) - dx0) + ox,   # m31
            fit * (yoffset - dy0) + oy,                   # m32
            1.0,                         # m33
        )

        painter.save()
        painter.setTransform(transform)
        painter.setClipRect(QRectF(0.0, y0, width, y1 - y0))
        painter.drawImage(0, 0, artwork)
        for image, opacity, offset in shadows:
            painter.setOpacity(strength * opacity)
            painter.drawImage(offset, image)
        painter.setOpacity(1.0)
        painter.restore()

    painter.end()
    return out


# ---- The sequence ---------------------------------------------------------


def smoothstep(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def state_at(elapsed_ms: float, peak_angle: float = PEAK_ANGLE) -> tuple[float, float]:
    """The shading strength and the tilt at a moment.

    One gesture, not two. The head comes down and the glare comes up
    together, on the same curve, and they go back the other way when the
    relic sleeps - the head lifting as the light fades.

    The earlier version dipped the head and brought it back up again
    while the glare rose on its own curve, which read as a nod with the
    glare bolted onto it, and then nodded again on the way back.
    """
    if elapsed_ms < AWAKE_MS:
        u = elapsed_ms / AWAKE_MS
        return smoothstep(u), smoothstep(u) * peak_angle
    if elapsed_ms < AWAKE_MS + HOLD_MS:
        return 1.0, peak_angle
    if elapsed_ms < AWAKE_MS + HOLD_MS + SLEEP_MS:
        u = (elapsed_ms - AWAKE_MS - HOLD_MS) / SLEEP_MS
        fall = smoothstep(u)
        return 1.0 - fall, peak_angle * (1.0 - fall)
    return 0.0, 0.0


# ---- A palette ------------------------------------------------------------
#
# Qt's own 8-bit conversion is a fixed 3-3-2 colour cube, which bands a
# bronze gradient badly - a mean error of fifteen levels a channel on the
# artwork, and it is flat wrong in the dark half of the ramp. So the
# palette is built here, by median cut over the frames' own colours, and
# the frames are mapped onto it by hand.


def _rgb_planes(image: QImage) -> tuple[bytes, bytes, bytes]:
    """The red, green and blue planes of an ARGB32 image.

    An ARGB32 image is stored as four bytes per pixel, and on a little-
    endian machine that is blue, green, red, alpha - not the order the
    format's name suggests.
    """
    raw = bytes(image.constBits())
    stride = image.bytesPerLine()
    width = image.width()
    rows = [
        raw[y * stride: y * stride + width * 4] for y in range(image.height())
    ]
    return (
        b"".join(row[2::4] for row in rows),
        b"".join(row[1::4] for row in rows),
        b"".join(row[0::4] for row in rows),
    )


def _histogram(frames) -> dict[int, int]:
    """The frames' colours, in five bits a channel, counted."""
    histogram: dict[int, int] = {}
    for frame in frames:
        red, green, blue = _rgb_planes(frame)
        # One pixel in sixteen is plenty for a palette, and keeps the
        # histogram quick enough to build over the whole sequence.
        for index in range(0, len(red), 16):
            key = (
                ((red[index] >> 3) << 10)
                | ((green[index] >> 3) << 5)
                | (blue[index] >> 3)
            )
            histogram[key] = histogram.get(key, 0) + 1
    return histogram


def _bounds(entries) -> tuple[list[int], list[int]]:
    """The smallest box, in five-bit colour space, holding the entries."""
    low = [31, 31, 31]
    high = [0, 0, 0]
    for key, _ in entries:
        for axis, shift in enumerate((10, 5, 0)):
            value = (key >> shift) & 31
            if value < low[axis]:
                low[axis] = value
            if value > high[axis]:
                high[axis] = value
    return low, high


def build_palette(frames, count: int = 256) -> list[tuple[int, int, int]]:
    """A palette by median cut over the frames' colours."""
    boxes: list[list] = [list(_histogram(frames).items())]

    while len(boxes) < count:
        # Split the fullest box that can still be split.
        target = -1
        fullest = 0
        for index, entries in enumerate(boxes):
            if len(entries) < 2:
                continue
            weight = sum(count for _, count in entries)
            if weight > fullest:
                fullest = weight
                target = index
        if target < 0:
            break

        entries = boxes[target]
        low, high = _bounds(entries)
        axis = max(range(3), key=lambda a: high[a] - low[a])
        shift = (10, 5, 0)[axis]
        entries.sort(key=lambda entry: (entry[0] >> shift) & 31)

        # Cut where the two halves are closest in weight. A plain median
        # cannot be used: the artwork has flat regions whose colour
        # outweighs everything else, and a median would fall inside one.
        total = sum(weight for _, weight in entries)
        running = 0
        cut = 1
        imbalance = None
        for position, (_, weight) in enumerate(entries[:-1]):
            running += weight
            difference = abs(total - 2 * running)
            if imbalance is None or difference < imbalance:
                imbalance = difference
                cut = position + 1

        boxes[target] = entries[:cut]
        boxes.append(entries[cut:])

    palette = []
    for entries in boxes:
        totals = [0, 0, 0]
        weight = 0
        for key, count in entries:
            for axis, shift in enumerate((10, 5, 0)):
                totals[axis] += ((key >> shift) & 31) * count
            weight += count
        palette.append(tuple(
            min(255, (total // weight) * 8 + 4) for total in totals
        ))
    return palette


def nearest_table(palette) -> bytearray:
    """A lookup from a five-bit colour to its nearest palette entry."""
    table = bytearray(32768)
    for key in range(32768):
        red = ((key >> 10) & 31) * 8 + 4
        green = ((key >> 5) & 31) * 8 + 4
        blue = (key & 31) * 8 + 4
        best = 0
        best_distance = 1 << 30
        for index, (pr, pg, pb) in enumerate(palette):
            dr = red - pr
            dg = green - pg
            db = blue - pb
            distance = dr * dr + dg * dg + db * db
            if distance < best_distance:
                best_distance = distance
                best = index
        table[key] = best
    return table


def quantise(image: QImage, table) -> bytes:
    """The indices of an image's pixels in the palette."""
    red, green, blue = _rgb_planes(image)
    out = bytearray(len(red))
    for index in range(len(red)):
        out[index] = table[
            ((red[index] >> 3) << 10)
            | ((green[index] >> 3) << 5)
            | (blue[index] >> 3)
        ]
    return bytes(out)


# ---- A GIF writer ---------------------------------------------------------


class _Bits:
    """The least-significant-bit-first packing GIF's codes want."""

    def __init__(self) -> None:
        self.out = bytearray()
        self.buffer = 0
        self.count = 0

    def write(self, code: int, width: int) -> None:
        self.buffer |= code << self.count
        self.count += width
        while self.count >= 8:
            self.out.append(self.buffer & 0xFF)
            self.buffer >>= 8
            self.count -= 8

    def flush(self) -> bytes:
        if self.count > 0:
            self.out.append(self.buffer & 0xFF)
            self.buffer = 0
            self.count = 0
        return bytes(self.out)


def lzw(indices, min_code_size: int = 8) -> bytes:
    """GIF's variable-width LZW."""
    clear = 1 << min_code_size
    end = clear + 1
    width = min_code_size + 1
    next_code = end + 1
    table: dict[int, int] = {}
    bits = _Bits()
    bits.write(clear, width)

    prefix = indices[0]
    for value in indices[1:]:
        key = (prefix << 8) | value
        found = table.get(key)
        if found is not None:
            prefix = found
            continue
        bits.write(prefix, width)
        if next_code < 4096:
            table[key] = next_code
            next_code += 1
            # The width grows one code *after* the dictionary fills the
            # current one: the decoder is a step behind the encoder here,
            # and widening early desynchronises the two.
            if next_code > (1 << width) and width < 12:
                width += 1
        else:
            bits.write(clear, width)
            table = {}
            width = min_code_size + 1
            next_code = end + 1
        prefix = value
    bits.write(prefix, width)
    bits.write(end, width)
    return bits.flush()


def _blocks(data: bytes) -> bytes:
    """GIF's sub-block framing."""
    out = bytearray()
    for start in range(0, len(data), 255):
        piece = data[start:start + 255]
        out.append(len(piece))
        out += piece
    out.append(0)
    return bytes(out)


def write_gif(path: Path, planes, width: int, height: int, palette, delay_cs: int) -> None:
    """An animated GIF over one shared colour table."""
    out = bytearray(b"GIF89a")
    out += width.to_bytes(2, "little")
    out += height.to_bytes(2, "little")
    out += bytes([0xF7, 0, 0])  # A global table of 256 entries.
    for red, green, blue in palette:
        out += bytes([red, green, blue])
    # The table is always 256 entries, so that the codes stay the same
    # width whatever the palette turned out to be worth.
    for _ in range(256 - len(palette)):
        out += bytes([0, 0, 0])
    # The Netscape looping extension.
    out += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"

    for plane in planes:
        out += b"\x21\xf9\x04" + bytes([0x04, delay_cs & 0xFF, delay_cs >> 8, 0, 0])
        out += b"\x2c" + (0).to_bytes(2, "little") + (0).to_bytes(2, "little")
        out += width.to_bytes(2, "little") + height.to_bytes(2, "little")
        out += bytes([0x00])  # No local table; the global one serves.
        out += bytes([8])
        out += _blocks(lzw(plane, 8))

    out += b"\x3b"
    path.write_bytes(bytes(out))


# ---- The prototype ---------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_DIR / "awakening.gif")
    parser.add_argument("--width", type=int, default=WIDTH)
    parser.add_argument(
        "--peak-angle",
        type=float,
        default=PEAK_ANGLE,
        help="how far the head comes down, in degrees",
    )
    options = parser.parse_args()

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.skull.assets import load_base_image, load_layout

    artwork, layout = load_base_image(), load_layout()
    source = artwork.scaled(
        options.width,
        int(round(artwork.height() * options.width / artwork.width())),
        Qt.IgnoreAspectRatio,
        Qt.SmoothTransformation,
    )
    scale = source.width() / artwork.width()

    # The eye line, which is where the head is hinged.
    eye_y = scaled_box(layout, "eye_left_mask", scale)[1]

    # The shadows, built once from the artwork's own contours.
    shadows: list[tuple[QImage, float, QPointF]] = []
    for eye in ("left", "right"):
        socket = scaled_box(layout, f"eye_{eye}_mask", scale)
        height = socket[3] - socket[1]
        near = shadow_ramp(
            source, layout, scale, eye, 0.52 * height, SHADE, 1.6, 1.0
        )
        far = shadow_ramp(
            source, layout, scale, eye, 1.05 * height, DEEP_SHADE, 1.3, 0.45
        )
        if near is not None:
            shadows.append((near, 0.72, QPointF(socket[0], socket[1])))
        if far is not None:
            shadows.append((far, 0.55, QPointF(socket[0], socket[1])))

    print(f"artwork at {source.width()}x{source.height()}, {len(shadows)} shadows")

    total_ms = AWAKE_MS + HOLD_MS + SLEEP_MS
    frames = []
    # One frame past the end, so that the last one lands exactly on the
    # sequence's end - and therefore exactly back on the dormant skull,
    # rather than a fraction of a degree short of it.
    count = total_ms // FRAME_MS + 1
    for index in range(count):
        elapsed = index * FRAME_MS
        strength, angle = state_at(elapsed, options.peak_angle)
        frame = render_frame(
            source, shadows, scale, angle, strength, eye_y
        )
        frames.append(frame)
        if index % 10 == 0:
            print(
                f"  frame {index}/{count}  "
                f"shade {strength:.2f}  tilt {angle:.1f} deg",
                flush=True,
            )

    options.out.parent.mkdir(parents=True, exist_ok=True)
    print("building the palette...", flush=True)
    palette = build_palette(frames)
    table = nearest_table(palette)
    print(f"encoding {len(frames)} frames...", flush=True)
    planes = [quantise(frame, table) for frame in frames]
    write_gif(
        options.out,
        planes,
        source.width(),
        source.height(),
        palette,
        delay_cs=max(1, FRAME_MS // 10),
    )
    print(f"wrote {options.out} ({options.out.stat().st_size // 1024} KB)")

    # A contact sheet, so the poses can be compared at a glance.
    moments = (
        (0, "dormant"),
        (270, "lowering"),
        (540, "awake"),
        (1500, "lifting"),
    )
    caption = 26
    sheet = QImage(
        source.width() * len(moments), source.height() + caption,
        QImage.Format_ARGB32,
    )
    sheet.fill(PAPER)
    painter = QPainter(sheet)
    for index, (moment, label) in enumerate(moments):
        frame = frames[min(moment // FRAME_MS, len(frames) - 1)]
        painter.drawImage(index * source.width(), 0, frame)
    font = painter.font()
    font.setPointSize(11)
    painter.setFont(font)
    for index, (moment, label) in enumerate(moments):
        painter.setPen(QColor(206, 198, 186))
        painter.drawText(
            index * source.width() + 10, source.height() + 18, label
        )
    painter.end()
    path = options.out.with_name("awakening-poses.png")
    sheet.save(str(path), "PNG")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
