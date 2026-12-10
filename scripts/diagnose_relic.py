"""Developer command: diagnose the Awakened Relic at runtime.

Renders the **real** Skull Relic window - the real renderer, the real
paint path, the real light - under deterministic signals, and measures
what comes out. Nothing here is a model of the renderer: it is the
renderer.

    .\\.venv\\Scripts\\python.exe scripts\\diagnose_relic.py
    .\\.venv\\Scripts\\python.exe scripts\\diagnose_relic.py --case treble
    .\\.venv\\Scripts\\python.exe scripts\\diagnose_relic.py --pitch 12

**The spectra are fixed**, so two runs produce the same images and the
same numbers, and so the offline lighting study's spectra can be used
here unchanged - the same 32 band values drive both, which is what
makes the two comparable at all.

The measurements are the point. A screenshot says "it looks pink"; a
number says which pixel is pink, how pink, and whether the pink is the
light's own colour or the bronze showing through it.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

#: The fixed spectra. These are the *offline* study's numbers, unaltered,
#: so that the runtime and the study are driven by the same signal.
LEFT_BANDS = (
    0.92, 0.88, 0.84, 0.78, 0.72, 0.66, 0.60, 0.55,
    0.50, 0.46, 0.52, 0.60, 0.68, 0.74, 0.70, 0.62,
    0.55, 0.50, 0.46, 0.44, 0.42, 0.40, 0.38, 0.35,
    0.32, 0.28, 0.24, 0.20, 0.16, 0.12, 0.08, 0.05,
)
MIDDLE_LEFT = (
    0.18, 0.16, 0.15, 0.14, 0.16, 0.20, 0.28, 0.38,
    0.50, 0.60, 0.70, 0.80, 0.86, 0.90, 0.88, 0.84,
    0.78, 0.70, 0.62, 0.54, 0.46, 0.40, 0.34, 0.30,
    0.26, 0.22, 0.19, 0.16, 0.13, 0.10, 0.08, 0.06,
)
SPARSE_LEFT = (
    0.04, 0.05, 0.86, 0.04, 0.04, 0.04, 0.04, 0.05,
    0.05, 0.04, 0.04, 0.04, 0.78, 0.04, 0.04, 0.05,
    0.04, 0.04, 0.05, 0.04, 0.04, 0.05, 0.04, 0.04,
    0.72, 0.04, 0.04, 0.05, 0.04, 0.04, 0.05, 0.04,
)
#: A treble-weighted spectrum, the mirror of the bass one.
TREBLE_LEFT = (
    0.05, 0.04, 0.04, 0.05, 0.04, 0.04, 0.05, 0.06,
    0.08, 0.10, 0.14, 0.18, 0.24, 0.30, 0.40, 0.52,
    0.62, 0.70, 0.78, 0.84, 0.88, 0.90, 0.86, 0.80,
    0.72, 0.64, 0.56, 0.48, 0.40, 0.32, 0.24, 0.16,
)
#: A strictly bass-heavy spectrum: the energy falls away the whole way
#: up the range, with no hump in the middle. This is the signal the
#: crimson is demonstrated with - the offline study's "bass" is
#: bass-*weighted*, and it carries a lump around the middle of the
#: range that rightly shows up as a pink glow.
DEEP_BASS = tuple(
    max(0.02, 0.95 * (0.80 ** index)) for index in range(32)
)

CASES = {
    "bass": LEFT_BANDS,
    "deepbass": DEEP_BASS,
    "middle": MIDDLE_LEFT,
    "treble": TREBLE_LEFT,
    "sparse": SPARSE_LEFT,
}

#: The paper the review sheets are printed on.
PAPER = QColor(24, 22, 26)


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


def describe(name: str, colour, count: int = 0) -> None:
    """One measured colour, said in words as well as numbers."""
    red, green, blue = colour
    q = QColor(red, green, blue)
    hue = q.hueF()
    degrees = 0 if hue is None else hue * 360.0
    if red >= green and red >= blue and red > 90:
        kind = "RED"
    elif green >= red and blue >= red and green > 90:
        kind = "GREEN"
    elif blue >= red and blue >= green and blue > 90:
        kind = "BLUE"
    else:
        kind = "MIXED"
    print(
        f"  {name:34s} rgb({red:3d},{green:3d},{blue:3d})  "
        f"hue {degrees:5.1f}  {kind}"
        + (f"  ({count} px)" if count else "")
    )


def build_window(options):
    """The real Skull Relic window, awake and lit."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    theme = ThemeManager().get("classic")
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=theme)
    if not window.is_ready():
        raise SystemExit("Skull interface unavailable: " + window.load_error())
    window.set_scale_factor(options.scale)
    window.show()
    return window, engine


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "images" / "runtime")
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument(
        "--case", choices=sorted(CASES), default="bass",
        help="The fixed spectrum to render.",
    )
    parser.add_argument(
        "--pitch", type=float, default=None,
        help=(
            "The forward pitch, in degrees, to render at. Left alone, "
            "the relic's own setting is used."
        ),
    )
    parser.add_argument(
        "--level", type=float, default=0.85,
        help="The channel level to render at.",
    )
    parser.add_argument(
        "--as-analyser", action="store_true",
        help=(
            "Tilt the spectrum the way the analyser does, so that the "
            "bands are the ones the player would really deliver."
        ),
    )
    parser.add_argument("--offscreen", action="store_true")
    options = parser.parse_args()

    if options.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    app = QApplication.instance() or QApplication([])

    from oldskul.skull import spectrum
    from oldskul.skull.assets import load_layout

    layout = load_layout()
    bands = list(CASES[options.case])

    window, engine = build_window(options)
    if options.pitch is not None:
        window._relic.options.pitch = options.pitch
    window.set_relic_awakened(1.0)
    window.set_channel_levels([options.level, options.level])
    window.set_spectrum(bands)
    app.processEvents()

    scale = window._art_scale()

    if options.as_analyser:
        # The bands as the analyser would hand them over: tilted up, so
        # that the treble is visible in the spectrum display.
        from oldskul.audio.analyzer import AudioAnalyzer

        tilt = AudioAnalyzer().band_tilt_db()
        window.set_spectrum([
            max(0.0, min(1.0, value + tilt[index] / 60.0))
            for index, value in enumerate(bands)
        ])

    print()
    print(f"case {options.case!r}  scale {scale:.4f}  "
          f"level {options.level}  pitch {window.pitch_angle():g} deg")
    print()
    print("the palette's own arithmetic:")
    print(f"  mixed_colour(bands)                "
          f"{spectrum.mixed_colour(bands).getRgb()[:3]}")
    for index in (0, 4, 8, 16, 24, 31):
        level = bands[index]
        rest, bright = spectrum._at(index / (len(bands) - 1))
        print(f"  band {index:2d} level {level:.2f}                  "
              f"{spectrum._mix(rest, bright, spectrum.band_level(level))}")

    image = window.grab().toImage()

    options.out.mkdir(parents=True, exist_ok=True)
    pitch = window.pitch_angle()
    suffix = f"-pitch{pitch:g}" if pitch else ""
    path = options.out / f"runtime-{options.case}{suffix}.png"
    image.save(str(path), "PNG")
    print()
    print(f"wrote {path}")

    # Where the light lands, in the window's own pixels. The samples are
    # taken from the layout, so they follow the artwork rather than
    # being guessed at.
    def source_box(region_id, inset=(0.0, 0.0, 0.0, 0.0)):
        box = layout.regions[region_id].bounding_box()
        return (
            (box[0] + inset[0]) * scale,
            (box[1] + inset[1]) * scale,
            (box[2] - inset[2]) * scale,
            (box[3] - inset[3]) * scale,
        )

    print()
    print("measured in the rendered window:")
    describe(
        "the socket's hollow",
        *mean_colour(image, source_box("eye_left_mask", (60, 60, 60, 60))),
    )
    describe(
        "just under the brow",
        *mean_colour(image, source_box("brow_left", (40, 60, 40, 0))),
    )
    describe(
        "the cheek below the socket",
        *mean_colour(image, source_box("light_left", (0, 300, 300, 0))),
    )
    describe(
        "the forehead",
        *mean_colour(image, source_box("drag_forehead", (200, 40, 200, 40))),
    )
    describe(
        "the nasal aperture",
        *mean_colour(image, source_box("nasal_aperture", (30, 30, 30, 30))),
    )
    describe(
        "the whole skull",
        *mean_colour(image, (0, 0, image.width(), image.height())),
    )

    # And a detail crop, so the socket can be looked at rather than
    # only measured.
    socket = layout.regions["eye_left_mask"].bounding_box()
    margin = 70.0
    crop_box = (
        int((socket[0] - margin) * scale),
        int((socket[1] - margin) * scale),
        int((socket[2] - socket[0] + margin * 2) * scale),
        int((socket[3] - socket[1] + margin * 2) * scale),
    )
    crop = image.copy(*crop_box).scaled(
        crop_box[2] * 2, crop_box[3] * 2,
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
    )
    detail = QImage(crop.size(), QImage.Format_ARGB32)
    detail.fill(PAPER)
    painter = QPainter(detail)
    painter.drawImage(0, 0, crop)
    painter.end()
    detail_path = options.out / f"runtime-{options.case}{suffix}-socket.png"
    detail.save(str(detail_path), "PNG")
    print(f"wrote {detail_path}")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
