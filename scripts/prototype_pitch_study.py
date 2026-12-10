"""The forward-pitch study: three candidates, measured against the shipped one.

This is an **offline study**, not an implementation. Nothing here is
wired into the player: the renderer, the artwork, the lighting and the
recorder are all used exactly as they ship, and only the *map* that
takes the picture from the artwork's place to the screen is replaced.

Four maps are compared, each over the same 0° -> 12° -> 0° transition
with the same spectrum and the same light:

* the **baseline**: the shipped :class:`~oldskul.skull.pitch.Pitch`;
* **A — layered parallax**: three layers that move by different
  amounts, so that they slide against each other;
* **B — nonuniform perspective**: a surface with relief, so that the
  upper skull comes towards the viewer and the lower face recedes;
* **C — the hybrid**: less geometry, a small drop of the head, and the
  brow's own shadow.

The model
---------

Every candidate is the same thing: a surface ``z = Z(y)`` that is
rotated about a horizontal line at ``y_p`` and then seen through a
camera ``f`` away. A point at height ``y`` ends up at::

    z_r = Z(y)cos(t) - (y - y_p)sin(t)        the depth after the turn
    y_r = y_p + (y - y_p)cos(t) + Z(y)sin(t)  the height after the turn
    s   = f / (f - z_r)                       how much bigger it looks
    x'  = cx + (x - cx)s
    y'  = y_p + (y_r - y_p)s

With ``Z = 0`` and ``y_p`` on the eye line this is exactly the shipped
map, which is the point: the candidates are the same mathematics with
different numbers, so what changes between them is the *model* and not
the arithmetic.

The map is drawn in bands, as the shipped one is, so that the cost of
a candidate is the cost of the baseline.

Run it with::

    .\\.venv\\Scripts\\python.exe scripts\\prototype_pitch_study.py

The videos and the frames are written to ``%TEMP%\\oldskul-pitch-study``.
"""

from __future__ import annotations

import math
import os
import sys
import tempfile
import time
import wave
from pathlib import Path

os.environ.pop("QT_QPA_PLATFORM", None)      # the real font database
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QFont,
    QImage,
    QPainter,
    QTransform,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

#: How many bands the map is drawn in, as in the shipped renderer.
STRIPS = 96

#: How many frames a second.
FRAME_RATE = 30

#: How far the head comes down, in degrees.
MAX_ANGLE = 12.0

#: How long the awakening takes in the study, in seconds. Longer than
#: the player's own, so that the transition can be seen.
RAMP = 1.0

#: How far below the picture the neck is, as a fraction of its height.
NECK_BELOW = 0.11

#: The candidates, in the order they appear in the comparison sheet.
#:
#: ``camera`` is where the camera is, in picture widths. The shipped one
#: is close - 4.32 widths, from ``CAMERA_WIDTHS * FOCAL_RATIO`` - and a
#: close camera is what makes a pitch throw the skull's corners about
#: and shrink it to fit. ``pivot`` is where the head turns on: on the
#: eye line, as the shipped map does, or at the neck, which is where a
#: head really turns.
CANDIDATES = {
    "baseline": {
        "camera": 4.32, "pivot": "eye", "kind": "flat",
    },
    "a-parallax": {
        "camera": 4.32, "pivot": "eye", "kind": "layered",
        "layers": ((0.26, 0.16, 1.50), (0.56, 0.20, 0.75),
                   (0.86, 0.18, 0.40)),
    },
    "b-relief": {
        "camera": 32.0, "pivot": "neck", "kind": "relief",
    },
    "c-hybrid": {
        "camera": 32.0, "pivot": "neck", "kind": "relief",
        "angle": 0.55, "drop": 0.008, "hooding": 0.55,
    },
    # D — the neck-pivot hybrid: B's pivot, C's brow shadow, the lower
    # face left alone (no jaw recession, so it does not squash), and a
    # small drop to take away the upward movement B had.
    "d-neck-hybrid": {
        "camera": 32.0, "pivot": "neck", "kind": "relief",
        "jaw_relief": 0.0, "drop": 0.012, "hooding": 0.55,
    },
}

#: D's ridge: how deep it stands proud of the face, and how wide it is.
D_RELIEF = 0.08
D_RELIEF_WIDTH = 0.035

#: How deep the brow stands proud of the face, as a fraction of the
#: picture's height, and how wide the ridge is.
RELIEF = 0.07
RELIEF_WIDTH = 0.04


def _lobe(u: float, centre: float, width: float) -> float:
    """A smooth bump, 1 at its centre and 0 at its edges."""
    t = (u - centre) / max(1e-6, width)
    if abs(t) >= 1.0:
        return 0.0
    return math.cos(t * math.pi / 2.0) ** 2


class Warp:
    """A banded map from the artwork's place to the screen.

    Subclasses supply the horizontal scale and the vertical map; this
    class does the fitting, the banding and the arithmetic.
    """

    def __init__(
        self,
        width: float,
        height: float,
        eye_y: float,
        angle: float,
        pivot: float,
        focal: float,
    ) -> None:
        self.width = float(width)
        self.height = float(height)
        self.eye_y = float(eye_y)
        self.angle = float(angle)
        self.pivot = float(pivot)
        self.focal = float(focal)
        self.identity = abs(angle) < 1e-4
        self._fit = 1.0
        self._ox = 0.0
        self._oy = 0.0
        self._bands: list[tuple[float, float, float, float]] = []
        if self.identity:
            return

        # The raw map, sampled finely, so that the fit is right even
        # where the map is not linear in y.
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
        # drawn in, so that nothing is clipped. This is the shipped
        # behaviour, and it is the reason a pitch shrinks the skull.
        self._left = left
        self._top = top
        self._fit = min(
            self.width / max(1e-6, right - left),
            self.height / max(1e-6, bottom - top),
        )
        self._ox = (self.width - (right - left) * self._fit) / 2.0 - left * self._fit
        self._oy = (self.height - (bottom - top) * self._fit) / 2.0 - top * self._fit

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

    # ---- The map ---------------------------------------------------------

    def _raw(self, y: float) -> tuple[float, float]:
        """The horizontal scale and the destination height, before the fit."""
        raise NotImplementedError

    def _project(self, x: float, y: float) -> tuple[float, float]:
        """Where a point of the picture ends up, after the fit."""
        if self.identity:
            return x, y
        scale, mapped = self._raw(y)
        return (
            (self.width / 2.0 + (x - self.width / 2.0) * scale
             - self._left) * self._fit + self._ox,
            (mapped - self._top) * self._fit + self._oy,
        )

    def project(self, x: float, y: float) -> tuple[float, float]:
        """Where a point of the picture ends up.

        The same name the production map uses, so that the study can
        measure the candidates and the production map the same way.
        """
        return self._project(x, y)

    def band_transform(self, strip: int) -> QTransform:
        """The transform that draws one band of the picture."""
        scale, yscale, tx, ty = self._bands[strip]
        return QTransform(
            self._fit * scale, 0.0, 0.0,
            0.0, self._fit * yscale, 0.0,
            tx, ty,
            1.0,
        )

    def band_bounds(self, strip: int) -> tuple[float, float]:
        """The band, in the picture's own coordinates."""
        step = self.height / STRIPS
        return strip * step, (strip + 1) * step

    def is_identity(self) -> bool:
        """Whether the picture is left where it is."""
        return self.identity

    # ---- Measurements ----------------------------------------------------

    def fit(self) -> float:
        """The scale the fit put on the picture."""
        return self._fit

    def silhouette(self) -> tuple[float, float, float, float]:
        """Where the picture's edges end up."""
        left = top = None
        right = bottom = None
        for index in range(129):
            y = self.height * index / 128
            for x in (0.0, self.width):
                px, py = self._project(x, y)
                left = px if left is None else min(left, px)
                right = px if right is None else max(right, px)
                top = py if top is None else min(top, py)
                bottom = py if bottom is None else max(bottom, py)
        return (left, top, right, bottom)


class FlatWarp(Warp):
    """A flat plate turned about a horizontal line.

    This is the shipped model: ``Z = 0`` and, by default, the pivot on
    the eye line.
    """

    def _raw(self, y: float) -> tuple[float, float]:
        theta = math.radians(self.angle)
        offset = y - self.pivot
        z = -offset * math.sin(theta)
        scale = self.focal / (self.focal - z)
        mapped = self.pivot + offset * math.cos(theta) * scale
        return scale, mapped


class LayeredWarp(Warp):
    """Three layers that move by different amounts.

    The forehead and brow turn by more than the middle of the face, and
    the middle of the face turns by more than the jaw. The layers
    therefore slide against each other, which is what parallax is, and
    the picture is still one continuous map, so there is no seam.

    The layers are normalised so that the *average* turn is the same as
    the baseline's: the brow turns further and the jaw less, but the
    skull as a whole turns by as much as it did before.
    """

    def __init__(self, *args, layers: tuple = (), **kwargs) -> None:
        height = float(args[1])
        self._layers = self._normalised(layers, height)
        super().__init__(*args, **kwargs)

    @staticmethod
    def _normalised(layers: tuple, height: float) -> tuple:
        """The layers, scaled so that the average turn is one."""
        if not layers:
            return layers
        total = 0.0
        for index in range(65):
            u = height * index / 64.0 / height
            total += sum(factor * _lobe(u, centre, width)
                         for (centre, width, factor) in layers)
        mean = total / 65.0
        if mean <= 0:
            return layers
        return tuple(
            (centre, width, factor / mean) for (centre, width, factor)
            in layers
        )

    def _profile(self, y: float) -> float:
        u = y / self.height
        return sum(factor * _lobe(u, centre, width)
                   for (centre, width, factor) in self._layers)

    def _angle_at(self, y: float) -> float:
        return math.radians(self.angle) * self._profile(y)

    def _raw(self, y: float) -> tuple[float, float]:
        theta = self._angle_at(y)
        offset = y - self.pivot
        z = -offset * math.sin(theta)
        scale = self.focal / (self.focal - z)
        mapped = self.pivot + offset * math.cos(theta) * scale
        return scale, mapped


class ReliefWarp(Warp):
    """A surface with relief, turned about the neck.

    The brow stands proud of the face and the jaw is set back, so that
    when the head comes down the brow comes *towards* the viewer while
    the lower face goes away from it. The upper skull therefore grows
    and the lower face recedes, which is a depth cue that a flat plate
    cannot give.

    ``drop`` moves the whole picture down a little, which is the head
    coming down the neck: a movement, rather than a change of shape.
    """

    def __init__(self, *args, relief: float = 0.05, brow: float = 0.34,
                 jaw: float = 0.80, drop: float = 0.0, jaw_relief: float = 0.55,
                 relief_width: float = RELIEF_WIDTH, **kwargs) -> None:
        height = float(args[1])
        self._relief = relief * height
        self._relief_width = relief_width
        self._brow = brow
        self._jaw = jaw
        self._jaw_relief = jaw_relief
        self._drop = drop
        super().__init__(*args, **kwargs)
        if self.identity:
            return
        shift = self._drop * self.height * self.angle / MAX_ANGLE
        self._bands = [
            (scale, yscale, tx, ty + shift)
            for (scale, yscale, tx, ty) in self._bands
        ]

    def _depth(self, y: float) -> float:
        u = y / self.height
        return self._relief * (
            _lobe(u, self._brow, self._relief_width)
            - self._jaw_relief * _lobe(u, self._jaw, 0.20)
        )

    def _raw(self, y: float) -> tuple[float, float]:
        theta = math.radians(self.angle)
        offset = y - self.pivot
        depth = self._depth(y)
        z = depth * math.cos(theta) - offset * math.sin(theta)
        scale = self.focal / (self.focal - z)
        mapped = self.pivot + (
            offset * math.cos(theta) + depth * math.sin(theta)
        ) * scale
        return scale, mapped

    def _project(self, x: float, y: float) -> tuple[float, float]:
        px, py = super()._project(x, y)
        return px, py + self._drop * self.height * self.angle / MAX_ANGLE


# ---------------------------------------------------------------------------
# The candidates
# ---------------------------------------------------------------------------


def build(name: str, width: float, height: float, eye_y: float,
          angle: float, brow_y: float) -> Warp:
    """The map for one candidate."""
    settings = CANDIDATES[name]
    focal = settings["camera"] * width
    neck = height * (1.0 + NECK_BELOW)
    pivot = eye_y if settings["pivot"] == "eye" else neck
    angle *= settings.get("angle", 1.0)

    if name == "d-neck-hybrid":
        # The candidate that was chosen: the production map itself,
        # so that the study and the player cannot drift apart.
        from oldskul.skull.pitch import Pitch

        return Pitch(width, height, eye_y, brow_y, angle)

    kind = settings["kind"]
    if kind == "flat":
        return FlatWarp(width, height, eye_y, angle, pivot, focal)
    if kind == "layered":
        layers = settings["layers"]
        return LayeredWarp(width, height, eye_y, angle, pivot, focal,
                            layers=layers)
    relief = RELIEF
    relief_width = RELIEF_WIDTH
    if name == "d-neck-hybrid":
        relief = D_RELIEF
        relief_width = D_RELIEF_WIDTH
    return ReliefWarp(
        width, height, eye_y, angle, pivot, focal,
        relief=relief, brow=brow_y / height, jaw=0.80,
        drop=settings.get("drop", 0.0),
        jaw_relief=settings.get("jaw_relief", 0.55),
        relief_width=relief_width,
    )


def hooding(name: str) -> float:
    """How much of the brow's own shadow the candidate draws.

    It is the production socket-depth layer - the shadow traced along
    the brow's crease - and it is switched off in the shipped options.
    """
    return CANDIDATES[name].get("hooding", 0.0)


def measure(name: str, width: float, height: float, eye_y: float,
            brow_y: float) -> dict:
    """What the map does, in numbers.

    The movements are given *relative to the eye line*, because that is
    what the eye can see: a picture that shifts as a whole says
    nothing, and only the differences between the parts say something.
    """
    warp = build(name, width, height, eye_y, MAX_ANGLE, brow_y)
    rest = build(name, width, height, eye_y, 0.0, brow_y)

    def at(y: float) -> float:
        _, moved = warp.project(width / 2.0, y)
        _, stayed = rest.project(width / 2.0, y)
        return moved - stayed

    eye = at(eye_y)
    # How much wider or narrower the picture is at a height: the
    # horizontal half of the movement, which is what "receding" means.
    def width_at(y: float) -> float:
        if warp.identity:
            return 1.0
        scale, _ = warp._raw(y)
        return warp.fit() * scale

    return {
        "fit": warp.fit(),
        "brow": at(brow_y) - eye,
        "crown": at(0.0) - eye,
        "socket": at(eye_y + 57.0) - eye,
        "chin": at(height * 0.88) - eye,
        "drop": eye,
        "jaw_width": width_at(height * 0.88) - 1.0,
        "brow_width": width_at(brow_y) - 1.0,
    }


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def paint_flat(window, picture: QImage) -> None:
    """The picture as the window draws it, before the pitch."""
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    window._paint_relic(painter)
    painter.end()


def apply_warp(painter: QPainter, flat: QImage, warp: Warp) -> None:
    """Draw the flat picture through the map, in bands."""
    if warp.is_identity():
        painter.drawImage(0, 0, flat)
        return
    painter.setRenderHint(QPainter.Antialiasing, False)
    for strip in range(STRIPS):
        top, bottom = warp.band_bounds(strip)
        painter.save()
        painter.setTransform(warp.band_transform(strip))
        painter.setClipRect(QRectF(0.0, top, flat.width(), bottom - top))
        painter.drawImage(0, 0, flat)
        painter.restore()
    painter.setRenderHint(QPainter.Antialiasing, True)


def render(window, warp: Warp, hooding_value: float = 0.0) -> QImage:
    """One frame, at the given map."""
    # The brow's own shadow is an option of the relic, and the study
    # turns it up for the candidates that use it. Nothing in the
    # player is changed by this.
    window._relic.options.hooding = hooding_value
    flat = QImage(window.width(), window.height(),
                  QImage.Format_ARGB32_Premultiplied)
    flat.fill(0)
    paint_flat(window, flat)

    out = QImage(window.width(), window.height(),
                 QImage.Format_ARGB32_Premultiplied)
    out.fill(0)
    painter = QPainter(out)
    apply_warp(painter, flat, warp)
    painter.end()
    return out


# ---------------------------------------------------------------------------
# The video
# ---------------------------------------------------------------------------


class FakeEngine:
    """Just enough of a player for the recorder."""

    def __init__(self, path: Path) -> None:
        from oldskul.audio.player import Track

        self._track = Track(path=path, title="Study")
        self._position = 0.0

    def current_track(self):
        return self._track

    def position(self) -> float:
        return self._position

    def playback_state(self) -> str:
        return "playing"

    def player(self):
        return self

    def playbackRate(self) -> float:     # noqa: N802 (Qt API)
        return 1.0


def silent_track(path: Path, seconds: float = 8.0) -> Path:
    """A silent stereo file, so that the recorder has something to mux."""
    rate = 44100
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(int(rate * seconds) * 4))
    return path


def relic_value(frame: int) -> float:
    """The relic's own value over the study's timeline.

    Dormant, then awake, then back to dormant.
    """
    ramp = int(RAMP * FRAME_RATE)
    hold = int(1.0 * FRAME_RATE)
    if frame < ramp:
        t = frame / max(1, ramp)
    elif frame < ramp + hold:
        return 1.0
    elif frame < 2 * ramp + hold:
        t = 1.0 - (frame - ramp - hold) / max(1, ramp)
    else:
        return 0.0
    return t * t * (3.0 - 2.0 * t)


def check_against_the_shipped_map(window, width, height, eye_y, angle,
                                 brow_y) -> int:
    """The baseline must be the shipped map, not an imitation of it.

    The study's model is the same mathematics as the shipped one, and
    this is the proof: the two maps are drawn and the pictures are
    compared pixel by pixel.
    """
    from oldskul.skull.pitch import Pitch

    shipped = Pitch(width, height, eye_y, angle)
    mine = build("baseline", width, height, eye_y, angle, brow_y)
    first = render(window, shipped)
    second = render(window, mine)
    if first.size() != second.size():
        return -1
    a = bytes(first.constBits())
    b = bytes(second.constBits())
    if len(a) != len(b):
        return -1
    return max((abs(x - y) for x, y in zip(a, b)), default=0)


def detail_sheet(window, width: float, height: float, eye_y: float,
                 brow_y: float, out: Path) -> Path:
    """The socket, magnified, at rest and at the full pitch.

    This is where the pitch has to read: the brow over the eye, and
    the shadow under it.
    """
    box = window._geometry.regions["eye_left_mask"].bounding_box()
    scale = window._art_scale()
    crop = QRectF((box[0] - 30) * scale, (box[1] - 40) * scale,
                  (box[2] - box[0] + 60) * scale,
                  (box[3] - box[1] + 80) * scale)
    cell_w, cell_h = 480, 540
    detail = QImage(1920, cell_h * len(CANDIDATES),
                    QImage.Format_ARGB32_Premultiplied)
    painter = QPainter(detail)
    painter.fillRect(detail.rect(), QColor(0x14, 0x16, 0x1A))
    font = QFont("Bahnschrift", 22)
    for column, angle in enumerate((0.0, MAX_ANGLE)):
        for row, name in enumerate(CANDIDATES):
            warp = build(name, width, height, eye_y, angle, brow_y)
            window._relic._value = 1.0
            picture = render(window, warp, hooding(name))
            cell_x = column * 960
            cell_y = row * cell_h
            painter.drawImage(
                QRectF(cell_x, cell_y, cell_w, cell_h), picture, crop
            )
            painter.setFont(font)
            painter.setPen(QColor(0xE0, 0xC0, 0x80))
            painter.drawText(
                QRectF(cell_x + 10, cell_y + 6, 460, 28),
                Qt.AlignLeft | Qt.AlignVCenter,
                f"{name}  {angle:.0f}°",
            )
            painter.setPen(QColor(0x50, 0x50, 0x58))
            painter.drawRect(QRectF(cell_x + 1, cell_y + 1, cell_w - 2,
                                    cell_h - 2))
    painter.end()
    path = out / "sheet-detail.png"
    detail.save(str(path))
    return path


def record_panels(window, width: float, height: float, eye_y: float,
                  brow_y: float, names: tuple, out: Path, filename: str,
                  total: int, track: Path, columns: int = 2,
                  cell: tuple = (960, 540)) -> Path:
    """Record the candidates side by side, on one timeline."""
    from oldskul.skull.recording import DemoRecorder, framing_by_name

    rows = (len(names) + columns - 1) // columns
    grid = QImage(cell[0] * columns, cell[1] * rows,
                  QImage.Format_ARGB32_Premultiplied)
    recorder = DemoRecorder(
        FakeEngine(track),
        output=out / filename,
        framing=framing_by_name("cinematic"),
    )
    recorder.start()
    font = QFont("Bahnschrift", 22)
    for frame in range(total):
        value = relic_value(frame)
        window._relic._value = value
        angle = value * value * (3.0 - 2.0 * value) * MAX_ANGLE
        painter = QPainter(grid)
        painter.fillRect(grid.rect(), QColor(0x14, 0x16, 0x1A))
        for index, name in enumerate(names):
            warp = build(name, width, height, eye_y, angle, brow_y)
            picture = render(window, warp, hooding(name))
            cell_x = (index % columns) * cell[0]
            cell_y = (index // columns) * cell[1]
            scale = min((cell[0] - 20) / width, (cell[1] - 44) / height)
            painter.drawImage(
                QRectF(cell_x + (cell[0] - width * scale) / 2.0,
                       cell_y + 34 + (cell[1] - 34 - height * scale) / 2.0,
                       width * scale, height * scale),
                picture,
            )
            painter.setFont(font)
            painter.setPen(QColor(0xE0, 0xC0, 0x80))
            painter.drawText(
                QRectF(cell_x + 16, cell_y + 6, cell[0] - 32, 28),
                Qt.AlignLeft | Qt.AlignVCenter, name,
            )
            painter.setPen(QColor(0x50, 0x50, 0x58))
            painter.drawRect(QRectF(cell_x + 1, cell_y + 1, cell[0] - 2,
                                    cell[1] - 2))
        painter.end()
        recorder._engine._position = frame / FRAME_RATE
        recorder.capture(grid)
        time.sleep(1.0 / FRAME_RATE)
    recorder._engine._position = total / FRAME_RATE
    recorder.stop()
    return out / filename


def socket_sheet(window, width: float, height: float, eye_y: float,
                 brow_y: float, names: tuple, out: Path,
                 angles: tuple = (0.0, 6.0, 12.0)) -> Path:
    """The socket, magnified, at each of the given angles."""
    box = window._geometry.regions["eye_left_mask"].bounding_box()
    scale = window._art_scale()
    crop = QRectF((box[0] - 30) * scale, (box[1] - 40) * scale,
                  (box[2] - box[0] + 60) * scale,
                  (box[3] - box[1] + 80) * scale)
    cell_w, cell_h = 640, 540
    sheet = QImage(cell_w * len(angles), cell_h * len(names),
                   QImage.Format_ARGB32_Premultiplied)
    painter = QPainter(sheet)
    painter.fillRect(sheet.rect(), QColor(0x14, 0x16, 0x1A))
    font = QFont("Bahnschrift", 22)
    for column, angle in enumerate(angles):
        for row, name in enumerate(names):
            warp = build(name, width, height, eye_y, angle, brow_y)
            window._relic._value = 1.0
            picture = render(window, warp, hooding(name))
            cell_x = column * cell_w
            cell_y = row * cell_h
            painter.drawImage(QRectF(cell_x, cell_y, cell_w, cell_h),
                              picture, crop)
            painter.setFont(font)
            painter.setPen(QColor(0xE0, 0xC0, 0x80))
            painter.drawText(
                QRectF(cell_x + 12, cell_y + 6, cell_w - 24, 28),
                Qt.AlignLeft | Qt.AlignVCenter,
                f"{name}  {angle:.0f}°",
            )
            painter.setPen(QColor(0x50, 0x50, 0x58))
            painter.drawRect(QRectF(cell_x + 1, cell_y + 1, cell_w - 2,
                                    cell_h - 2))
    painter.end()
    path = out / "sheet-sockets.png"
    sheet.save(str(path))
    return path


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.recording import DemoRecorder, framing_by_name
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    out = Path(tempfile.gettempdir()) / "oldskul-pitch-study"
    out.mkdir(parents=True, exist_ok=True)
    print("the study is written to", out)

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(),
                                theme=ThemeManager().get("classic"))
    width = float(window.width())
    height = float(window.height())
    eye_y = window._eye_line()
    box = window._geometry.regions["brow_left"].bounding_box()
    brow_y = box[1] * window._art_scale()
    print(f"the picture is {width:.0f} x {height:.0f}; "
          f"the eye line is at {eye_y:.0f}, the brow at {brow_y:.0f}")

    # A fixed spectrum, so that every frame of every candidate is the
    # same light.
    bands = 16
    window._spectrum = [0.55 - 0.03 * i for i in range(bands)]
    window._spectrum_left = list(window._spectrum)
    window._spectrum_right = list(window._spectrum)
    window._level = 0.7
    window._channels = [0.7, 0.66]
    window._spectrum_at = time.monotonic()

    total = int((2 * RAMP + 2.0) * FRAME_RATE)
    track = silent_track(out / "silent.wav")

    # The baseline has to be the shipped map, not an imitation of it.
    worst = check_against_the_shipped_map(window, width, height, eye_y,
                                          MAX_ANGLE, brow_y)
    print()
    print("the baseline against the shipped map: the largest difference "
          f"in a channel is {worst} (0 means identical)")

    for name in CANDIDATES:
        print()
        print(f"=== {name} ===")
        recorder = DemoRecorder(
            FakeEngine(track),
            output=out / f"{name}.mp4",
            framing=framing_by_name("cinematic"),
        )
        recorder.start()
        cost = 0.0
        for frame in range(total):
            value = relic_value(frame)
            window._relic._value = value
            angle = value * value * (3.0 - 2.0 * value) * MAX_ANGLE
            warp = build(name, width, height, eye_y, angle, brow_y)
            started = time.perf_counter()
            picture = render(window, warp, hooding(name))
            cost += (time.perf_counter() - started) * 1000.0
            recorder._engine._position = frame / FRAME_RATE
            recorder.capture(picture)
            time.sleep(1.0 / FRAME_RATE)
        recorder._engine._position = total / FRAME_RATE
        made = recorder.stop()
        print(f"  {made} ({Path(made).stat().st_size} bytes)")
        print(f"  the paint and the map cost {cost / total:.2f} ms a frame")

        warp = build(name, width, height, eye_y, MAX_ANGLE, brow_y)
        numbers = measure(name, width, height, eye_y, brow_y)
        print(f"  the fit at {MAX_ANGLE:.0f}°: {numbers['fit']:.4f} "
              f"(the skull is {100 * (1 - numbers['fit']):.1f} % smaller)")
        print(f"  the brow moves {numbers['brow']:+6.2f} px "
              f"relative to the eye line")
        print(f"  the crown moves {numbers['crown']:+6.2f} px, "
              f"the socket {numbers['socket']:+6.2f} px, "
              f"the chin {numbers['chin']:+6.2f} px")
        print(f"  the picture as a whole drops {numbers['drop']:+6.2f} px")
        print(f"  the picture's edges end up at {warp.silhouette()}")

    # ---- The comparison sheet -------------------------------------------
    print()
    print("=== the comparison sheet ===")
    made = record_panels(window, width, height, eye_y, brow_y,
                         tuple(CANDIDATES), out, "comparison.mp4", total,
                         track, columns=3, cell=(640, 540))
    print(f"  {made} ({Path(made).stat().st_size} bytes)")

    print()
    print("=== the shipped map, C and D, side by side ===")
    made = record_panels(window, width, height, eye_y, brow_y,
                         ("baseline", "c-hybrid", "d-neck-hybrid"),
                         out, "comparison-bcd.mp4", total, track,
                         columns=3, cell=(640, 1080))
    print(f"  {made} ({Path(made).stat().st_size} bytes)")

    # ---- The still frames ------------------------------------------------
    for name in CANDIDATES:
        warp = build(name, width, height, eye_y, MAX_ANGLE, brow_y)
        window._relic._value = 1.0
        picture = render(window, warp, hooding(name))
        picture.save(str(out / f"still-{name}.png"))

    # ---- The sheets ------------------------------------------------------
    detail_sheet(window, width, height, eye_y, brow_y, out)
    path = socket_sheet(window, width, height, eye_y, brow_y,
                        ("baseline", "c-hybrid", "d-neck-hybrid"), out)
    print(f"  the sockets at 0°, 6° and 12°: {path}")
    print()
    print("the still frames and the sheets are in", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
