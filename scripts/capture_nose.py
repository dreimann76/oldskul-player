"""Developer command: the nasal cavity, lit by the two eyes.

The nasal cavity is not an emitter. It is a hole in the middle of the
face between the two eye chambers, and it is lit by the light that
comes down the sinuses from the eyes - the O's light down the left
passage and the S's down the right one.

Four cases are rendered through the real paint path:

* **left** - only the left channel is playing, so only the left side
  of the cavity is lit.
* **right** - only the right channel is playing, so only the right
  side is lit.
* **both** - the two channels with contrasting colours, so that the
  cavity shows both of them, and where they meet.
* **silence** - nothing playing, so the cavity is dark.

The nasal layer is also rendered on its own, so that what the cavity
gets can be measured without the eyes' own light in the way, and so
that the bridge of the nose can be checked for light that should not
be there.

    .\\.venv\\Scripts\\python.exe scripts\\capture_nose.py
    .\\.venv\\Scripts\\python.exe scripts\\capture_nose.py --out C:\\shots
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "images" / "lighting"

#: The window's own scale, for cropping the cavity.
SCALE = 0.38109756097560976

#: Where the cavity is, in the artwork's own pixels. This is the same
#: box the derived mask was cut from.
CAVITY_BOX = (540, 564, 766, 764)


def spectrum_at(centre: float, width: float = 4.0) -> list[float]:
    """A spectrum with its energy at one place in the range."""
    return [
        max(0.02, 0.95 * (0.72 ** (((index - centre) / width) ** 2)))
        for index in range(32)
    ]


BASS = spectrum_at(5)
TREBLE = spectrum_at(27)

#: The four cases, and what each is meant to show. Each case gives
#: the two channels' spectra and their levels.
CASES = (
    ("left", "the left channel only", BASS, [], 0.9, 0.0),
    ("right", "the right channel only", [], TREBLE, 0.0, 0.9),
    ("both", "both channels, in contrast", BASS, TREBLE, 0.9, 0.9),
    ("silence", "nothing playing", [], [], 0.0, 0.0),
)


def render(left: list[float], right: list[float], levels, pitch: float):
    """The real window, awake and playing."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    theme = ThemeManager().get("classic")
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=theme)
    window.set_scale_factor(1.0)
    window.show()
    window.set_channel_spectra(left, right)
    window.set_channel_levels(list(levels))
    window.set_relic_awakened(1.0)
    window._relic.options.pitch = pitch
    app = QApplication.instance()
    for _ in range(4):
        window.grab()
        app.processEvents()
    image = window.grab().toImage()
    window.close()
    return image


def nasal_layer(scale: float, left: list[float], right: list[float],
                levels) -> QImage:
    """The nasal light on its own, on a transparent ground.

    Rendering the nasal layer by itself means the measurement is of the
    cavity's own light, and not of the eyes' light that happens to
    fall near it.
    """
    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.renderer import EyeLight, SkullRenderer

    renderer = SkullRenderer(SkullArtwork(load_base_image(), load_layout()))
    layer = renderer._nasal_layer(scale)
    if layer is None:
        return QImage()

    mask, offset, cavity = layer
    canvas = QImage(mask.size(), QImage.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    # The layer is painted at the cavity's place in the window, so the
    # canvas is moved back to the origin to hold it.
    painter.translate(-offset.x(), -offset.y())
    quiet = [0.0] * 32
    renderer._paint_nasal_light(
        painter, scale,
        EyeLight(left or quiet, levels[0]),
        EyeLight(right or quiet, levels[1]),
        1.0,
    )
    painter.end()
    return canvas


def halves(image: QImage, cavity, scale: float) -> dict:
    """What the two halves of the cavity are showing.

    The cavity is split where the septum is, so that the left eye's
    light and the right eye's can be looked at separately.
    """
    left_x, right_x = cavity.left[0], cavity.right[0]
    middle = (left_x + right_x) / 2.0
    offset_x = cavity.box[0]
    width = image.width()
    left_colours = []
    right_colours = []
    left_total = 0
    right_total = 0
    for y in range(image.height()):
        for x in range(width):
            colour = image.pixelColor(x, y)
            if colour.alpha() < 8:
                continue
            source_x = offset_x + x / scale
            if source_x < middle:
                left_colours.append(colour)
                left_total += colour.alpha()
            else:
                right_colours.append(colour)
                right_total += colour.alpha()
    return {
        "left": left_colours,
        "right": right_colours,
        "left_total": left_total,
        "right_total": right_total,
    }


def brightest(colours) -> tuple:
    """The strongest colour in a set, and how many there were."""
    if not colours:
        return (0, 0, 0, 0)
    best = max(colours, key=lambda c: c.alpha())
    return (
        best.red(), best.green(), best.blue(), best.alpha()
    )


def cavity_parts(layer: QImage, mask: QImage) -> dict:
    """How the cavity's light is shared out.

    The opening is the hole itself, where the mask is at full
    strength; the lip is the bronze just around it, where the mask
    fades; and the bridge is everything else, which is not in the mask
    at all and so cannot be lit.
    """
    opening = 0
    lip = 0
    outside = 0
    lit_outside = 0
    if layer.isNull():
        return {"opening": 0, "lip": 0, "outside": 0, "lit_outside": 0}
    mask_data = bytes(mask.constBits())
    mask_stride = mask.bytesPerLine()
    for y in range(layer.height()):
        for x in range(layer.width()):
            alpha = layer.pixelColor(x, y).alpha()
            value = mask_data[y * mask_stride + x]
            if value >= 255:
                opening += alpha
            elif value > 0:
                lip += alpha
            else:
                outside += 1
                if alpha > 0:
                    lit_outside += 1
    return {
        "opening": opening,
        "lip": lip,
        "outside": outside,
        "lit_outside": lit_outside,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--level", type=float, default=0.9)
    parser.add_argument("--pitch", type=float, default=12.0)
    parser.add_argument("--offscreen", action="store_true")
    options = parser.parse_args()

    if options.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    options.out.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])

    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.renderer import SkullRenderer

    renderer = SkullRenderer(SkullArtwork(load_base_image(), load_layout()))
    cavity = renderer._nasal_cavity()
    if cavity is None:
        print("no nasal cavity was found")
        return 1
    layer = renderer._nasal_layer(SCALE)
    scaled_mask = layer[0] if layer is not None else None

    shots = {}
    crops = {}
    for name, title, left, right, left_level, right_level in CASES:
        levels = (left_level, right_level)
        image = render(left, right, levels, options.pitch)
        image.save(str(options.out / f"nose-{name}.png"), "PNG")
        shots[name] = image

        x0, y0, x1, y1 = CAVITY_BOX
        crop = image.copy(
            QRect(
                int((x0 - 20) * SCALE),
                int((y0 - 20) * SCALE),
                int((x1 - x0 + 40) * SCALE),
                int((y1 - y0 + 40) * SCALE),
            )
        ).scaled(340, 340, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        canvas = QImage(crop.size(), QImage.Format_ARGB32)
        canvas.fill(QColor(16, 16, 20))
        painter = QPainter(canvas)
        painter.drawImage(0, 0, crop)
        painter.end()
        canvas.save(str(options.out / f"nose-{name}-cavity.png"), "PNG")
        crops[name] = crop

        # The nasal light on its own, so that the measurement is of the
        # cavity and not of the eyes.
        layer = nasal_layer(SCALE, left, right, levels)
        if not layer.isNull():
            layer.save(str(options.out / f"nose-{name}-layer.png"), "PNG")

        measured = halves(layer, cavity, SCALE)
        left_rgb = brightest(measured["left"])
        right_rgb = brightest(measured["right"])
        parts = cavity_parts(layer, scaled_mask)
        left_total = measured["left_total"]
        right_total = measured["right_total"]
        print()
        print(f"  {name} - {title}")
        print(f"    the cavity's left side:  rgb{left_rgb[:3]} "
              f"at {left_rgb[3]}/255, {len(measured['left'])} px, "
              f"{left_total} of light")
        print(f"    the cavity's right side: rgb{right_rgb[:3]} "
              f"at {right_rgb[3]}/255, {len(measured['right'])} px, "
              f"{right_total} of light")
        print(f"    the near side carries "
              f"{max(left_total, right_total) / max(min(left_total, right_total), 1):.2f}"
              f" times the far side")
        print(f"    inside the opening: {parts['opening']}, on the lip: "
              f"{parts['lip']}, lit outside the mask: "
              f"{parts['lit_outside']} of {parts['outside']} px")

    # A sheet of the four, so that they can be compared.
    names = [case[0] for case in CASES]
    column = 340
    gap = 10
    label = 26
    width = gap + len(names) * (column + gap)
    height = gap + label + column + gap
    canvas = QImage(width, height, QImage.Format_ARGB32)
    canvas.fill(QColor(18, 18, 22))
    painter = QPainter(canvas)
    font = QFont()
    font.setPointSize(9)
    painter.setFont(font)
    for index, (name, title, _l, _r, _ll, _rl) in enumerate(CASES):
        x = gap + index * (column + gap)
        painter.setPen(QColor(232, 226, 214))
        painter.drawText(x, gap, column, label,
                         Qt.AlignLeft | Qt.AlignVCenter, f"{name} - {title}")
        painter.drawImage(QRect(x, gap + label, column, column),
                          crops[name])
    painter.end()
    canvas.save(str(options.out / "nose-comparison.png"), "PNG")
    print()
    print(f"wrote {options.out / 'nose-comparison.png'}")

    # The cavity has to stay behind the eyes. The light the letter
    # gives out and the light the cavity shows are both layers of
    # colour laid over the artwork, so they can be compared as what
    # they are: the strength of the light itself.
    from oldskul.skull import spectrum
    from oldskul.skull.renderer import EMISSION_FLOOR

    layer = nasal_layer(SCALE, BASS, TREBLE, (0.9, 0.9))
    nasal_peak = max(
        (layer.pixelColor(x, y).alpha()
         for y in range(layer.height())
         for x in range(layer.width())),
        default=0,
    )
    stops = spectrum.pattern(BASS, EMISSION_FLOOR)
    letter_peak = max(stop.alpha() for stop in stops)
    print(f"  the light the O puts out: {letter_peak}/255")
    print(f"  the light the cavity shows: {nasal_peak}/255")
    print(f"  the cavity is at {nasal_peak / max(letter_peak, 1):.0%} "
          f"of the letters' own light")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
