"""Developer command: capture the Awakened Relic's lighting.

Renders the **real** Skull Relic window - the real renderer, the real
paint path, the real light - and writes the pictures that show what the
light is doing:

* the three passages, so that the eye's colour can be compared with
  the music;
* the three layers on their own, so that the emission, the reflection
  and the bloom can be told apart;
* the body pulse at the ends of its range.

    .\\.venv\\Scripts\\python.exe scripts\\capture_lighting.py
    .\\.venv\\Scripts\\python.exe scripts\\capture_lighting.py --out C:\\shots

The measurements are printed as well as the pictures, because a
screenshot says "it looks pink" and a number says which pixel is pink.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "images" / "lighting"

#: The fixed spectra, so that two runs give the same pictures.
#:
#: The bass is a bass-heavy passage, the middle one is the same music
#: with its middle brought up, and the treble one has its top end
#: brought up instead.
BASS = tuple(
    max(0.02, 0.95 * (0.80 ** index)) for index in range(32)
)
MIDDLE = (
    0.18, 0.16, 0.15, 0.14, 0.16, 0.20, 0.28, 0.38,
    0.50, 0.60, 0.70, 0.80, 0.86, 0.90, 0.88, 0.84,
    0.78, 0.70, 0.62, 0.54, 0.46, 0.40, 0.34, 0.30,
    0.26, 0.22, 0.19, 0.16, 0.13, 0.10, 0.08, 0.06,
)
TREBLE = (
    0.05, 0.04, 0.04, 0.05, 0.04, 0.04, 0.05, 0.06,
    0.08, 0.10, 0.14, 0.18, 0.24, 0.30, 0.40, 0.52,
    0.62, 0.70, 0.78, 0.84, 0.88, 0.90, 0.86, 0.80,
    0.72, 0.64, 0.56, 0.48, 0.40, 0.32, 0.24, 0.16,
)

CASES = {"bass": BASS, "middle": MIDDLE, "treble": TREBLE}


def lit_colour(image: QImage, region) -> tuple[tuple[int, int, int], int]:
    """The mean colour of the pixels inside a region.

    A letterform's *box* holds the bronze around it as well as the
    letter, so the mean of the box is a mixture of the two, and the
    brightest quarter of it is the bronze's own highlight rather than
    the light. The region is the letterform itself, so this is the
    light that is on it.
    """
    box = region.boundingRect()
    x0 = max(0, int(box.left()))
    y0 = max(0, int(box.top()))
    x1 = min(image.width(), int(box.right()))
    y1 = min(image.height(), int(box.bottom()))
    total = 0
    red = green = blue = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            if not region.contains(QPoint(x, y)):
                continue
            colour = image.pixelColor(x, y)
            if colour.alpha() < 40:
                continue
            red += colour.red()
            green += colour.green()
            blue += colour.blue()
            total += 1
    if total == 0:
        return (0, 0, 0), 0
    return (red // total, green // total, blue // total), total


def mean_colour(image: QImage, box) -> tuple[tuple[int, int, int], int]:
    """The mean colour of a box, and how many pixels it covered."""
    x0, y0, x1, y1 = (int(v) for v in box)
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(image.width(), x1)
    y1 = min(image.height(), y1)
    total = 0
    red = green = blue = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            colour = image.pixelColor(x, y)
            if colour.alpha() < 40:
                continue
            red += colour.red()
            green += colour.green()
            blue += colour.blue()
            total += 1
    if total == 0:
        return (0, 0, 0), 0
    return (
        (red // total, green // total, blue // total),
        total,
    )


def hue_of(colour: tuple[int, int, int]) -> float:
    """The hue of a colour, in degrees."""
    qcolour = QColor(*colour)
    hue = qcolour.hueF()
    return 0.0 if hue is None else hue * 360.0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--level", type=float, default=0.85)
    parser.add_argument("--pitch", type=float, default=12.0)
    parser.add_argument("--offscreen", action="store_true")
    options = parser.parse_args()

    if options.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    options.out.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull import renderer as rm
    from oldskul.skull import assets
    from oldskul.skull.assets import load_layout
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    layout = load_layout()
    theme = ThemeManager().get("classic")
    socket_box = layout.regions["eye_left_mask"].bounding_box()
    brow_box = layout.regions["brow_left"].bounding_box()

    def build(bands, pulse=0.60, energy=0.9, breath=0.0):
        engine = AudioEngine()
        window = SkullPlayerWindow(engine, Playlist(), theme=theme)
        window.set_scale_factor(options.scale)
        window.show()
        window.set_spectrum(list(bands))
        window.set_channel_levels([options.level, options.level])
        window.set_relic_awakened(1.0)
        window._relic.options.pitch = options.pitch
        window._relic.options.pulse = pulse
        # The pulse follows the music's own energy, so it has to be
        # driven rather than waited for.
        drive = getattr(window, "_on_raw_level", None)
        for _ in range(40):
            if drive is not None:
                drive(energy)
            app.processEvents()
        # The breath is where the music is compared with where it has
        # been, so it is pinned rather than waited for: -1 is the music
        # fallen and 1 is the music risen.
        window._pulse = breath
        app.processEvents()
        window.grab()
        app.processEvents()
        return window

    def save(window, name):
        image = window.grab().toImage()
        scale = window._art_scale()
        path = options.out / f"{name}.png"
        image.save(str(path), "PNG")
        crop = image.copy(
            *(
                int((socket_box[0] - 70) * scale),
                int((socket_box[1] - 70) * scale),
                int((socket_box[2] - socket_box[0] + 140) * scale),
                int((socket_box[3] - socket_box[1] + 140) * scale),
            )
        ).scaled(
            360, 360, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
        )
        crop.save(str(options.out / f"{name}-socket.png"), "PNG")

        letter, _ = lit_colour(
            image, window._renderer._letterform_region("left", scale)
        )
        hollow, _ = mean_colour(
            image,
            (
                (socket_box[0] + 60) * scale,
                (socket_box[1] + 60) * scale,
                (socket_box[2] - 60) * scale,
                (socket_box[3] - 60) * scale,
            ),
        )
        brow, _ = mean_colour(
            image,
            (
                (brow_box[0] + 40) * scale,
                (brow_box[1] + 60) * scale,
                (brow_box[2] - 40) * scale,
                brow_box[3] * scale,
            ),
        )
        print(
            f"  {name:<18} the letter rgb{letter} hue {hue_of(letter):6.1f}"
            f"   the hollow rgb{hollow} hue {hue_of(hollow):6.1f}"
            f"   under the brow rgb{brow} hue {hue_of(brow):6.1f}"
        )
        window.close()

    from oldskul.skull.spectrum import mixed_colour

    print()
    print("the three passages:")
    for name, bands in CASES.items():
        emitter = mixed_colour(list(bands))
        print(
            f"  {name:<8} the emitter's own colour is "
            f"rgb{emitter.getRgb()[:3]} hue {hue_of(emitter.getRgb()[:3]):6.1f}"
        )
        window = build(bands)
        save(window, f"lighting-{name}")
        window.close()

    print()
    print("the three layers, on the bass:")
    layers = (
        ("lighting-emission", {
            "REFLECTION_PEAK": 0.0,
            "BLOOM_SHARE": 0.0,
            "SOCKET_FILL_SHARE": 0.0,
        }),
        ("lighting-reflection", {
            "EMISSION_SHARE": 0.0,
            "BLOOM_SHARE": 0.0,
            "SOCKET_FILL_SHARE": 0.0,
        }),
        ("lighting-bloom", {
            "EMISSION_SHARE": 0.0,
            "REFLECTION_PEAK": 0.0,
            "SOCKET_FILL_SHARE": 0.0,
        }),
    )
    for name, changes in layers:
        saved = {}
        for key, value in changes.items():
            saved[key] = getattr(rm, key)
            setattr(rm, key, value)
        window = build(BASS)
        save(window, name)
        window.close()
        for key, value in saved.items():
            setattr(rm, key, value)

    print()
    print("the body pulse:")
    forehead = layout.regions["drag_forehead"].bounding_box()
    for breath in (-1.0, 0.0, 1.0):
        window = build(BASS, breath=breath)
        image = window.grab().toImage()
        scale = window._art_scale()
        bronze, _ = mean_colour(
            image,
            (
                int(forehead[0] * scale),
                int(forehead[1] * scale),
                int(forehead[2] * scale),
                int(forehead[3] * scale),
            ),
        )
        print(
            f"  the breath at {breath:+4.1f}: the bronze rgb{bronze}"
        )
        if breath != 0.0:
            save(window, f"lighting-pulse-{'1' if breath > 0 else '0'}")
        window.close()

    print()
    print(f"wrote {options.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
