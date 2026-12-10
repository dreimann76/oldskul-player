"""Developer command: prototype the forward-pitch illusion.

Three static approaches to making the skull appear to lower its head
and glare from under a heavier brow, produced from the existing
artwork so they can be compared side by side.

    .\\.venv\\Scripts\\python.exe scripts\\prototype_pitch.py

The candidates are:

**A** - a perspective-assisted pitch. The artwork is treated as a
        shallow surface - the face bulges towards the camera, the
        brow stands proud of it, the sockets are recessed - and tilted
        about a horizontal axis. The result is resampled through that
        warp.

**B** - a brow and socket treatment. No geometry moves. The brow's
        overhang is given a deeper cast shadow and a rim light along
        its lower edge, the sockets are deepened, and the light is
        rearranged so the eyes read as glaring from underneath.

**C** - a second pose, recomposed. The skull is cut into a cranium, a
        midface and a jaw, and the three are re-assembled with
        different offsets and angles, so the proportions say "the head
        is down" rather than merely being shaded that way.

Everything is written to ``docs/images/pitch/``. This is an offline
experiment: it does not touch the player, the renderer or the hit
tests.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QRegion,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

OUT_DIR = ROOT / "docs" / "images" / "pitch"

#: The label colour on the comparison sheet.
INK = QColor(228, 214, 188)
PAPER = QColor(24, 22, 26)


# ---- The artwork ----------------------------------------------------------


def load_artwork():
    """The artwork and its layout."""
    from oldskul.skull.assets import load_base_image, load_layout

    return load_base_image(), load_layout()


def scaled(image: QImage, width: int) -> QImage:
    """The artwork at a given width, keeping its transparency."""
    height = int(round(image.height() * width / image.width()))
    return image.scaled(
        width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
    )


def region_box(layout, region_id):
    """A region's bounding box in source-image pixels."""
    region = layout.regions.get(region_id)
    return region.bounding_box() if region is not None else None


def scaled_box(layout, region_id, scale):
    """A region's bounding box, in the output's pixels."""
    box = region_box(layout, region_id)
    if box is None:
        return None
    return (
        box[0] * scale, box[1] * scale, box[2] * scale, box[3] * scale,
    )


def scaled_region(region, scale):
    """A region in source pixels, moved into the output's pixels."""
    from PySide6.QtGui import QTransform

    transform = QTransform()
    transform.scale(scale, scale)
    return transform.map(region)


# ---- A: the perspective-assisted pitch ------------------------------------


def depth_at(u: float, v: float, size: int, layout) -> float:
    """How far the surface stands towards the camera, in output pixels.

    The skull is not a flat plate. The face is convex, the brow stands
    proud of it, and the sockets are hollows in it. That relief is
    what makes a small tilt read as a head moving rather than a
    picture being squashed.

    ``u`` and ``v`` are output pixels, measured from the middle of the
    face.
    """
    width, height = size
    eye_y = region_box(layout, "eye_left_mask")[1]
    brow_y = region_box(layout, "brow_left")[3]

    def bump(cu: float, cv: float, ru: float, rv: float) -> float:
        return math.exp(-((cu / ru) ** 2 + ((cv - eye_y) / rv) ** 2))

    # The overall convexity of the face, the ridge of the brow, and
    # the hollow of the sockets.
    face = 1.00 * bump(0.0, eye_y, 0.46 * width, 0.62 * height)
    brow = 0.55 * bump(0.0, brow_y, 0.34 * width, 0.10 * height)
    sockets = -0.30 * bump(0.0, eye_y, 0.15 * width, 0.11 * height)
    return (0.11 * width) * (face + brow + sockets)


def pitch_warp(
    image: QImage,
    layout,
    angle_deg: float = 6.0,
    pivot_v: float = 0.55,
    distance: float = 2.4,
) -> QImage:
    """Resample the artwork through a tilted, relief-bearing surface.

    The artwork is projected onto a surface whose depth comes from
    :func:`depth_at`, tilted about a horizontal axis, and viewed from
    the front. The inverse mapping is done by displacement field: the
    forward warp is measured on a coarse grid and the fine result is
    interpolated from it.
    """
    width, height = image.width(), image.height()
    theta = math.radians(angle_deg)
    sin_t, cos_t = math.sin(theta), math.cos(theta)

    # The camera sits far enough back for the perspective to be a
    # suggestion rather than a wide-angle distortion.
    camera = distance * width
    focal = camera * 0.72
    pivot = height * pivot_v

    def raw_project(u: float, v: float) -> tuple[float, float]:
        """Where a point on the surface ends up on the screen."""
        x = u - width / 2.0
        y = v - pivot
        z = depth_at(u, v, (width, height), layout)

        # Tilt about the horizontal axis, then look from the front.
        y_t = y * cos_t + z * sin_t
        z_t = -y * sin_t + z * cos_t
        depth = camera + z_t
        if depth < 1.0:
            depth = 1.0
        return (
            focal * x / depth + width / 2.0,
            focal * y_t / depth + pivot,
        )

    # The tilt moves the skull about on the canvas as well as turning
    # it, so the result is brought back to the frame it started in.
    # The shape is left alone - that is the point of the experiment.
    corners = [
        raw_project(u, v)
        for u, v in ((0.0, 0.0), (float(width), 0.0),
                     (0.0, float(height)), (float(width), float(height)))
    ]
    dx0 = min(p[0] for p in corners)
    dx1 = max(p[0] for p in corners)
    dy0 = min(p[1] for p in corners)
    dy1 = max(p[1] for p in corners)
    # One scale for both axes, so the proportions are not distorted.
    fit = min(width / (dx1 - dx0), height / (dy1 - dy0))
    ox = (width - (dx1 - dx0) * fit) / 2.0 - dx0 * fit
    oy = (height - (dy1 - dy0) * fit) / 2.0 - dy0 * fit

    def project(u: float, v: float) -> tuple[float, float]:
        x, y = raw_project(u, v)
        return x * fit + ox, y * fit + oy

    # The displacement field, measured on a fine grid.
    step = 4
    gw = width // step + 2
    gh = height // step + 2
    field = []
    largest = 0.0
    for gy in range(gh):
        row = []
        for gx in range(gw):
            u = (gx - 1) * step
            v = (gy - 1) * step
            x, y = project(u, v)
            row.append((x - u, y - v))
            largest = max(largest, math.hypot(x - u, y - v))
        field.append(row)

    def displacement(u: float, v: float) -> tuple[float, float]:
        """The warp's offset at a point, interpolated from the grid."""
        gx = u / step
        gy = v / step
        ix = min(gw - 2, max(0, int(gx)))
        iy = min(gh - 2, max(0, int(gy)))
        fx = min(1.0, max(0.0, gx - ix))
        fy = min(1.0, max(0.0, gy - iy))
        du = dv = 0.0
        for ox, oy, weight in (
            (0, 0, (1 - fx) * (1 - fy)),
            (1, 0, fx * (1 - fy)),
            (0, 1, (1 - fx) * fy),
            (1, 1, fx * fy),
        ):
            dx, dy = field[iy + oy][ix + ox]
            du += dx * weight
            dv += dy * weight
        return du, dv

    # The inverse mapping, by iteration. The warp is smooth and the
    # displacement is small, so three passes land within a fraction of
    # a pixel.
    source = image.constBits()
    source_stride = image.bytesPerLine()
    raw = bytes(source)
    out = QImage(width, height, QImage.Format_ARGB32)
    out.fill(Qt.transparent)

    for py in range(height):
        v = float(py)
        for px in range(width):
            u = float(px)
            for _ in range(3):
                du, dv = displacement(u, v)
                u = px - du
                v = py - dv

            sx = int(u)
            sy = int(v)
            if sx < 0 or sy < 0 or sx >= width - 1 or sy >= height - 1:
                continue
            fx = u - sx
            fy = v - sy
            base = sy * source_stride + sx * 4
            p00 = raw[base: base + 4]
            p10 = raw[base + 4: base + 8]
            p01 = raw[base + source_stride: base + source_stride + 4]
            p11 = raw[base + source_stride + 4: base + source_stride + 8]
            out.setPixelColor(
                px, py,
                QColor(
                    int(p00[2] * (1 - fx) + p10[2] * fx),
                    int(p00[1] * (1 - fx) + p10[1] * fx),
                    int(p00[0] * (1 - fx) + p10[0] * fx),
                    int(p00[3] * (1 - fx) + p10[3] * fx),
                ),
            )

    # How far the geometry actually moved, in output pixels. This is
    # the honest measure of how much a given angle costs.
    print(
        f"    the geometry moves by up to {largest:.1f} px "
        f"({largest / width * 100:.1f}% of the width)"
    )
    return out


# ---- B: the brow and socket treatment -------------------------------------


def recess_region(layout, eye: str):
    """The socket's dark recess, as a region in source pixels."""
    from oldskul.skull.assets import eye_recess_region

    return eye_recess_region(eye)


def brow_treatment(image: QImage, layout, scale: float, angle_deg: float) -> QImage:
    """Give the brow an overhang and the sockets a glare.

    Nothing moves. The brow's lower edge gains a deep cast shadow and
    a rim of light along its lip; the socket is deepened towards the
    top and hollowed; and a soft shadow is laid across the upper part
    of the pupil, so the eye looks out from under the brow rather than
    out of a hole.

    ``angle_deg`` is the *apparent* pitch the treatment is aiming at.
    The brow's overhang deepens and reaches further as it grows, which
    is what a heavier brow actually does.
    """
    intensity = max(0.0, min(1.0, angle_deg / 20.0))
    shadow_top = int(120 + 130 * intensity)
    shadow_mid = int(70 + 115 * intensity)
    shadow_low = int(30 + 60 * intensity)
    shadow_reach = int(85 + 95 * intensity)
    deep_top = int(75 + 130 * intensity)
    deep_mid = int(35 + 85 * intensity)
    lid_top = int(25 + 95 * intensity)

    # Shadow on bronze is never black: it keeps a little of the warm
    # light bouncing around inside it. A grey wash reads as dirt, a
    # warm dark reads as shadow.
    shade = QColor(20, 11, 5)
    deep_shade = QColor(24, 13, 6)

    out = QImage(image)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.Antialiasing, True)

    for eye in ("left", "right"):
        recess = scaled_region(recess_region(layout, eye), scale)
        if recess.isEmpty():
            continue
        socket = scaled_box(layout, f"eye_{eye}_mask", scale)
        brow = scaled_box(layout, f"brow_{eye}", scale)
        if socket is None or brow is None:
            continue
        x0, y0, x1, y1 = socket
        bx0, by0, bx1, by1 = brow

        painter.save()
        # The brow's shadow falls on the whole socket - the hollow and
        # the rim of bronze around it - because that is where an
        # overhang's shadow actually lands.
        socket_region = QRegion(
            QRect(
                int(round(x0)), int(round(y0)),
                int(round(x1 - x0)), int(round(y1 - y0)),
            ),
            QRegion.Ellipse,
        )
        painter.setClipRegion(socket_region)
        painter.setPen(Qt.NoPen)

        # The brow's cast shadow: deeper and longer than before, so
        # that the eye sits under an overhang rather than in a hole.
        shadow = QLinearGradient(0, by1, 0, by1 + shadow_reach)
        shadow.setColorAt(0.0, QColor(shade.red(), shade.green(),
                                      shade.blue(), shadow_top))
        shadow.setColorAt(0.30, QColor(shade.red(), shade.green(),
                                       shade.blue(), shadow_mid))
        shadow.setColorAt(0.62, QColor(shade.red(), shade.green(),
                                       shade.blue(), shadow_low))
        shadow.setColorAt(1.0, QColor(shade.red(), shade.green(),
                                      shade.blue(), 0))
        painter.setBrush(QBrush(shadow))
        painter.drawRect(QRectF(x0, by1, x1 - x0, shadow_reach))

        # The socket as a whole, deepening towards the brow.
        deepening = QLinearGradient(0, y0, 0, y0 + (y1 - y0) * 0.78)
        deepening.setColorAt(0.0, QColor(deep_shade.red(), deep_shade.green(),
                                          deep_shade.blue(), deep_top))
        deepening.setColorAt(0.38, QColor(deep_shade.red(), deep_shade.green(),
                                           deep_shade.blue(), deep_mid))
        deepening.setColorAt(1.0, QColor(deep_shade.red(), deep_shade.green(),
                                          deep_shade.blue(), 0))
        painter.setBrush(QBrush(deepening))
        painter.drawRect(QRectF(x0, y0, x1 - x0, y1 - y0))
        painter.restore()

        # The upper lid, dropped over the top of the pupil. It is
        # clipped to the socket, so it stays a shadow in the hollow
        # rather than a grey wash over the brow.
        painter.save()
        painter.setClipRegion(recess)
        painter.setPen(Qt.NoPen)
        lid = QLinearGradient(0, y0, 0, y0 + (y1 - y0) * 0.52)
        lid.setColorAt(0.0, QColor(shade.red(), shade.green(),
                                    shade.blue(), lid_top))
        lid.setColorAt(0.45, QColor(shade.red(), shade.green(),
                                    shade.blue(), int(lid_top * 0.45)))
        lid.setColorAt(1.0, QColor(shade.red(), shade.green(),
                                    shade.blue(), 0))
        painter.setBrush(QBrush(lid))
        painter.drawRect(
            QRectF(x0, y0, x1 - x0, (y1 - y0) * 0.52)
        )
        painter.restore()

    painter.end()
    return out


# ---- C: the recomposed second pose ----------------------------------------


def fade_edge(image: QImage, top: float = 0.0, bottom: float = 0.0) -> QImage:
    """Fade a part's top and/or bottom edge out, so it can be blended."""
    out = QImage(image)
    painter = QPainter(out)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    painter.setPen(Qt.NoPen)
    width, height = out.width(), out.height()

    if top > 0:
        fade = QLinearGradient(0, 0, 0, top)
        fade.setColorAt(0.0, QColor(0, 0, 0, 255))
        fade.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(fade))
        painter.drawRect(QRectF(0, 0, width, top))

    if bottom > 0:
        fade = QLinearGradient(0, height - bottom, 0, height)
        fade.setColorAt(0.0, QColor(0, 0, 0, 0))
        fade.setColorAt(1.0, QColor(0, 0, 0, 255))
        painter.setBrush(QBrush(fade))
        painter.drawRect(QRectF(0, height - bottom, width, bottom))

    painter.end()
    return out


def recomposed_pose(
    image: QImage, layout, scale: float, angle_deg: float
) -> QImage:
    """A second pose, built by re-assembling the skull in parts.

    The skull is cut into a cranium, a midface and a jaw. The cranium
    is shortened and tipped forward, the jaw is drawn up and tucked,
    and the midface stays where it is. The result says "the head is
    down" through its proportions rather than through its shading.

    The joins are feathered, so they blend - but they are joins, and
    that is the point of showing this one.
    """
    intensity = max(0.0, min(1.0, angle_deg / 20.0))
    width, height = image.width(), image.height()

    brow_y = int(round(scaled_box(layout, "brow_left", scale)[3]))
    teeth_y = int(round(scaled_box(layout, "control_play_pause", scale)[1]))

    # The three parts, with a generous overlap so they can be blended.
    overlap = 46
    cranium = image.copy(0, 0, width, brow_y + overlap)
    midface = image.copy(
        0, brow_y - overlap, width, teeth_y + overlap - (brow_y - overlap)
    )
    jaw = image.copy(0, teeth_y - overlap, width, height - (teeth_y - overlap))

    # Feather the joins: each part fades out where the next one takes
    # over, so the seams are soft rather than cut.
    cranium = fade_edge(cranium, bottom=overlap * 1.4)
    midface = fade_edge(midface, top=overlap * 1.4, bottom=overlap * 1.4)
    jaw = fade_edge(jaw, top=overlap * 1.4)

    tilt = 1.0 + 4.2 * intensity
    lift = 3 + 26 * intensity

    out = QImage(width, height, QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    # The cranium: shortened and tipped forward, so the skull reads as
    # leaning over the eyes.
    painter.save()
    painter.translate(width / 2.0, brow_y + overlap)
    painter.rotate(-tilt)
    painter.scale(1.0, 1.0 - 0.055 * intensity)
    painter.translate(-width / 2.0, -(brow_y + overlap))
    painter.drawImage(0, 0, cranium)
    painter.restore()

    # The jaw: drawn up and turned in, as a chin tucks.
    painter.save()
    painter.translate(width / 2.0, teeth_y - overlap)
    painter.rotate(tilt * 0.7)
    painter.translate(-width / 2.0, -(teeth_y - overlap))
    painter.drawImage(0, teeth_y - overlap - lift, jaw)
    painter.restore()

    # The midface, sitting between them.
    painter.drawImage(0, brow_y - overlap, midface)

    painter.end()
    return out


# ---- The comparison sheet -------------------------------------------------


def label_block(painter: QPainter, rect: QRectF, title: str, note: str) -> None:
    """A caption under one of the candidates."""
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(PAPER))
    painter.drawRect(rect)

    font = QFont("Segoe UI", 13)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(INK)
    painter.drawText(
        QRectF(rect.left() + 14, rect.top() + 8, rect.width() - 28, 22),
        Qt.AlignLeft | Qt.AlignVCenter,
        title,
    )

    small = QFont("Segoe UI", 10)
    painter.setFont(small)
    painter.setPen(QColor(168, 156, 138))
    painter.drawText(
        QRectF(rect.left() + 14, rect.top() + 30, rect.width() - 28, 34),
        Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
        note,
    )


def build_sheet(cells, columns=2, cell_width=520, gap=18, title=None):
    """A labelled sheet of the candidates."""

    cell_height = int(
        round(cell_width * cells[0][2].height() / cells[0][2].width())
    )
    caption = 62
    header = 46 if title else 0
    rows = (len(cells) + columns - 1) // columns
    sheet_w = columns * cell_width + (columns + 1) * gap
    sheet_h = rows * (cell_height + caption) + (rows + 1) * gap + header

    sheet = QImage(sheet_w, sheet_h, QImage.Format_ARGB32)
    sheet.fill(PAPER)
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    if title:
        font = QFont("Segoe UI", 17)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(INK)
        painter.drawText(
            QRectF(gap, 8, sheet_w - 2 * gap, 32),
            Qt.AlignLeft | Qt.AlignVCenter,
            title,
        )

    for index, (label, note, image) in enumerate(cells):
        column = index % columns
        row = index // columns
        x = gap + column * (cell_width + gap)
        y = header + gap + row * (cell_height + caption + gap)
        painter.drawImage(QRectF(x, y, cell_width, cell_height), image)
        label_block(
            painter,
            QRectF(x, y + cell_height, cell_width, caption),
            label,
            note,
        )

    painter.end()
    return sheet


def build_matrix(rows, columns, cell_width=430, gap=14, title=None):
    """A grid: one row per technique, one column per angle."""
    cell_height = int(
        round(cell_width * rows[0][2][0][2].height() / rows[0][2][0][2].width())
    )
    caption = 34
    header = 44 if title else 0
    left = 138
    count = len(columns)
    sheet_w = left + count * cell_width + (count + 1) * gap
    sheet_h = header + gap + len(rows) * (cell_height + caption + gap)

    sheet = QImage(sheet_w, sheet_h, QImage.Format_ARGB32)
    sheet.fill(PAPER)
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    if title:
        font = QFont("Segoe UI", 17)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(INK)
        painter.drawText(
            QRectF(gap, 6, sheet_w - 2 * gap, 32),
            Qt.AlignLeft | Qt.AlignVCenter,
            title,
        )

    heading = QFont("Segoe UI", 12)
    heading.setBold(True)
    painter.setFont(heading)
    painter.setPen(QColor(198, 184, 162))
    for column, label in enumerate(columns):
        x = left + gap + column * (cell_width + gap)
        painter.drawText(
            QRectF(x, header + 2, cell_width, 26),
            Qt.AlignHCenter | Qt.AlignVCenter,
            label,
        )

    for row_index, (name, note, cells) in enumerate(rows):
        y = header + gap + row_index * (cell_height + caption + gap)
        font = QFont("Segoe UI", 13)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(INK)
        painter.drawText(
            QRectF(gap, y, left - gap - 10, 40),
            Qt.AlignRight | Qt.AlignVCenter,
            name,
        )
        small = QFont("Segoe UI", 9)
        painter.setFont(small)
        painter.setPen(QColor(158, 148, 132))
        painter.drawText(
            QRectF(gap, y + 34, left - gap - 10, cell_height - 34),
            Qt.AlignRight | Qt.AlignTop | Qt.TextWordWrap,
            note,
        )

        for column, (label, _note, image) in enumerate(cells):
            x = left + gap + column * (cell_width + gap)
            painter.drawImage(QRectF(x, y, cell_width, cell_height), image)
            font = QFont("Segoe UI", 10)
            painter.setFont(font)
            painter.setPen(QColor(186, 172, 150))
            painter.drawText(
                QRectF(x, y + cell_height + 2, cell_width, caption - 6),
                Qt.AlignHCenter | Qt.AlignVCenter,
                label,
            )

    painter.end()
    return sheet


def build_detail(original, rows, angles, cell_width=250, gap=12):
    """The eye region of every candidate, magnified.

    The brow is where the pitch has to read, so the sockets are cut
    out and blown up.
    """
    crop_box = (85, 112, 155, 100)
    cw, ch = crop_box[2], crop_box[3]
    cell_h = int(round(cell_width * ch / cw))
    caption = 30
    header = 44
    left = 138
    columns = len(angles) + 1
    sheet_w = left + columns * cell_width + (columns + 1) * gap
    sheet_h = header + gap + (len(rows) + 1) * (cell_h + caption + gap)

    sheet = QImage(sheet_w, sheet_h, QImage.Format_ARGB32)
    sheet.fill(PAPER)
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    font = QFont("Segoe UI", 17)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(INK)
    painter.drawText(
        QRectF(gap, 6, sheet_w - 2 * gap, 32),
        Qt.AlignLeft | Qt.AlignVCenter,
        "OldSkul - the eyes, magnified",
    )

    heading = QFont("Segoe UI", 12)
    heading.setBold(True)
    painter.setFont(heading)
    painter.setPen(QColor(198, 184, 162))
    labels = ["original"] + [f"{a:g} deg" for a in angles]
    for column, label in enumerate(labels):
        x = left + gap + column * (cell_width + gap)
        painter.drawText(
            QRectF(x, header + 2, cell_width, 26),
            Qt.AlignHCenter | Qt.AlignVCenter,
            label,
        )

    all_rows = [("Original", "the artwork as it ships", [])]
    all_rows += rows

    for row_index, (name, note, cells) in enumerate(all_rows):
        y = header + gap + row_index * (cell_h + caption + gap)
        font = QFont("Segoe UI", 13)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(INK)
        painter.drawText(
            QRectF(gap, y, left - gap - 10, 40),
            Qt.AlignRight | Qt.AlignVCenter,
            name,
        )
        small = QFont("Segoe UI", 9)
        painter.setFont(small)
        painter.setPen(QColor(158, 148, 132))
        painter.drawText(
            QRectF(gap, y + 34, left - gap - 10, cell_h - 34),
            Qt.AlignRight | Qt.AlignTop | Qt.TextWordWrap,
            note,
        )

        # The original is the first column of every row, so each
        # candidate can be read straight against it.
        row_cells = [original] + [
            image for _label, _note, image in cells
        ]
        for column, image in enumerate(row_cells):
            x = left + gap + column * (cell_width + gap)
            crop = image.copy(
                crop_box[0], crop_box[1], crop_box[2], crop_box[3]
            ).scaled(
                cell_width, cell_h, Qt.IgnoreAspectRatio,
                Qt.SmoothTransformation,
            )
            painter.drawImage(QRectF(x, y, cell_width, cell_h), crop)

    painter.end()
    return sheet


def build_hybrid_sheet(cells, cell_width=430, gap=14):
    """One sheet: the treatments whole, and then magnified on the eye."""
    crop_box = (80, 104, 175, 116)
    cw, ch = crop_box[2], crop_box[3]
    crop_h = int(round(cell_width * ch / cw))

    full_h = int(
        round(cell_width * cells[0][2].height() / cells[0][2].width())
    )
    caption = 46
    header = 46
    left = 132
    count = len(cells)
    sheet_w = left + count * cell_width + (count + 1) * gap
    sheet_h = header + gap + full_h + caption + gap + crop_h + caption + gap

    sheet = QImage(sheet_w, sheet_h, QImage.Format_ARGB32)
    sheet.fill(PAPER)
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    font = QFont("Segoe UI", 17)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(INK)
    painter.drawText(
        QRectF(gap, 6, sheet_w - 2 * gap, 32),
        Qt.AlignLeft | Qt.AlignVCenter,
        "OldSkul - the awakened posture, compared",
    )

    small = QFont("Segoe UI", 10)
    painter.setFont(small)
    painter.setPen(QColor(158, 148, 132))
    painter.drawText(
        QRectF(gap, header + gap, sheet_w - 2 * gap, 18),
        Qt.AlignLeft | Qt.AlignVCenter,
        "Every treatment is applied to the shipped artwork. The brow "
        "shading is laid on first and the whole shaded skull is then "
        "tilted, so the shadow stays attached to the brow.",
    )

    rows = (("whole skull", full_h), ("left socket", crop_h))
    y = header + gap + 22
    for row_index, (row_name, row_h) in enumerate(rows):
        font = QFont("Segoe UI", 12)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(INK)
        painter.drawText(
            QRectF(gap, y, left - gap - 12, 40),
            Qt.AlignRight | Qt.AlignVCenter,
            row_name,
        )

        for column, (title, note, image) in enumerate(cells):
            x = left + gap + column * (cell_width + gap)
            if row_index == 0:
                painter.drawImage(
                    QRectF(x, y, cell_width, row_h), image
                )
            else:
                crop = image.copy(
                    crop_box[0], crop_box[1], crop_box[2], crop_box[3]
                ).scaled(
                    cell_width, row_h, Qt.IgnoreAspectRatio,
                    Qt.SmoothTransformation,
                )
                painter.drawImage(QRectF(x, y, cell_width, row_h), crop)

            font = QFont("Segoe UI", 11)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(INK)
            painter.drawText(
                QRectF(x, y + row_h + 4, cell_width, 18),
                Qt.AlignHCenter | Qt.AlignVCenter,
                title,
            )
            font = QFont("Segoe UI", 9)
            painter.setFont(font)
            painter.setPen(QColor(158, 148, 132))
            painter.drawText(
                QRectF(x, y + row_h + 21, cell_width, 34),
                Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                note,
            )

        # The next band starts below this one's caption.
        y += row_h + caption + gap

    painter.end()
    return sheet


def run_hybrid(source, layout, scale, options) -> int:
    """The final comparison: the brow treatment alone, and with the tilt.

    The order matters. The brow's shadow is laid on the artwork in the
    artwork's own space - where the brow and the socket actually are -
    and the whole *shaded* skull is then tilted. The shadow therefore
    travels with the brow instead of being left behind on the socket.
    """
    print("B at 15...", flush=True)
    b15 = brow_treatment(source, layout, scale, 15.0)
    print("B at 20...", flush=True)
    b20 = brow_treatment(source, layout, scale, 20.0)

    hybrids = []
    for angle in (5.0, 10.0):
        print(f"A at {angle:g} + B at 15...", flush=True)
        hybrids.append((angle, pitch_warp(b15, layout, angle_deg=angle)))

    cells = [
        ("Original (dormant)",
         "The artwork as it ships.",
         source),
        ("B at 15 deg",
         "The brow treatment alone: a deeper cast shadow, a hooded "
         "socket, a lid shadow over the upper pupil.",
         b15),
        ("B at 20 deg",
         "The same treatment, pushed until the socket's interior "
         "detail starts to go.",
         b20),
        ("A at 5 deg + B at 15 deg",
         "The brow is shaded first, then the whole shaded skull is "
         "tilted five degrees.",
         hybrids[0][1]),
        ("A at 10 deg + B at 15 deg",
         "The same, tilted ten degrees.",
         hybrids[1][1]),
    ]

    sheet = build_hybrid_sheet(cells)
    path = options.out / "pitch-hybrid.png"
    sheet.save(str(path), "PNG")
    print()
    print(f"wrote {path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--width", type=int, default=520)
    parser.add_argument(
        "--angles",
        default="5,10,15,20",
        help="The apparent pitches to try, in degrees.",
    )
    parser.add_argument(
        "--mode",
        choices=("sweep", "hybrid"),
        default="sweep",
        help=(
            "sweep: every technique at every angle. hybrid: the final "
            "comparison of the brow treatment alone and in combination "
            "with the perspective."
        ),
    )
    options = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    options.out.mkdir(parents=True, exist_ok=True)

    # A real application, on the real platform: the comparison sheet
    # is labelled, and the offscreen platform has no font database.
    app = QApplication.instance() or QApplication([])

    angles = [float(a) for a in options.angles.split(",")]

    artwork, layout = load_artwork()
    source = scaled(artwork, options.width)
    width = source.width()
    height = source.height()
    scale = width / artwork.width()

    print(f"artwork at {width}x{height} (scale {scale:.4f})")
    print(f"angles: {', '.join(f'{a:g}' for a in angles)}")

    source.save(str(options.out / "pitch-original.png"), "PNG")

    if options.mode == "hybrid":
        return run_hybrid(source, layout, scale, options)

    rows = []
    for technique, note, make in (
        (
            "A - perspective",
            "The face is given relief and tilted about a horizontal "
            "axis. Nothing is re-shaded.",
            lambda angle: pitch_warp(source, layout, angle_deg=angle),
        ),
        (
            "B - brow and socket",
            "Nothing moves. The brow gains a deeper cast shadow and a "
            "lit lip; the socket is deepened and hooded.",
            lambda angle: brow_treatment(source, layout, scale, angle),
        ),
        (
            "C - recomposed pose",
            "The skull is cut into a cranium, a midface and a jaw and "
            "re-assembled with different offsets.",
            lambda angle: recomposed_pose(source, layout, scale, angle),
        ),
    ):
        cells = []
        for angle in angles:
            print(f"  {technique} at {angle:g} deg...", flush=True)
            image = make(angle)
            name = technique.split(" - ")[0].lower()
            image.save(
                str(options.out / f"pitch-{name}-{angle:g}.png"), "PNG"
            )
            cells.append((f"{angle:g} deg", "", image))
        rows.append((technique, note, cells))

    print("building the matrix...")
    matrix = build_matrix(
        rows,
        [f"{a:g} deg" for a in angles],
        title="OldSkul - three ways of lowering the skull's head",
    )
    matrix.save(str(options.out / "pitch-comparison.png"), "PNG")

    print("building the detail sheet...")
    detail = build_detail(source, rows, angles)
    detail.save(str(options.out / "pitch-detail.png"), "PNG")

    print()
    print(f"wrote {options.out / 'pitch-comparison.png'}")
    print(f"wrote {options.out / 'pitch-detail.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
