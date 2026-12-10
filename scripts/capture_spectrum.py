"""Developer command: the multicoloured letterform.

Renders the **real** Skull Relic window under four signals, so that
the letter can be seen carrying the spectrum rather than one averaged
colour:

* **bass** - the energy at the bottom of the spectrum, in both eyes.
* **mid** - the energy in the middle.
* **treble** - the energy at the top.
* **asymmetric** - the left channel in the bass and the right in the
  treble, so that the two eyes show different colours at the same
  time.

Each is rendered through the real paint path, with the per-channel
spectra going in as the analyser would deliver them.

    .\\.venv\\Scripts\\python.exe scripts\\capture_spectrum.py
    .\\.venv\\Scripts\\python.exe scripts\\capture_spectrum.py --out C:\\shots
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "images" / "lighting"

#: The window's own scale, for cropping the sockets.
SCALE = 0.38109756097560976


def spectrum_at(centre: float, width: float = 4.0) -> list[float]:
    """A spectrum with its energy at one place in the range.

    The analyser works in decibels, so the fall-off is a curve rather
    than a line: the bands either side of the peak are still there,
    just quieter.
    """
    return [
        max(0.02, 0.95 * (0.72 ** (((index - centre) / width) ** 2)))
        for index in range(32)
    ]


#: The four signals, and what each is meant to show.
CASES = (
    ("bass", "the bass in both eyes", spectrum_at(5), spectrum_at(5)),
    ("mid", "the middle in both eyes", spectrum_at(16), spectrum_at(16)),
    ("treble", "the treble in both eyes", spectrum_at(27), spectrum_at(27)),
    ("asymmetric", "the left in the bass, the right in the treble",
     spectrum_at(5), spectrum_at(27)),
)


def render(left: list[float], right: list[float], level: float, pitch: float,
           emission: float = None):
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
    window.set_channel_levels([level, level])
    window.set_relic_awakened(1.0)
    window._relic.options.pitch = pitch
    if emission is not None:
        window._relic.options.emission = emission
    app = QApplication.instance()
    for _ in range(4):
        window.grab()
        app.processEvents()
    image = window.grab().toImage()
    window.close()
    return image


def letter_hues(lit: QImage, dark: QImage, eye: str) -> dict:
    """The colours the letter is putting out, and how much of each.

    The two pictures differ only in the emission, so the difference is
    the light the letter itself is giving out - the marquee and the
    readouts, which are painted over it, are in both and cancel.
    """
    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.renderer import SkullRenderer

    renderer = SkullRenderer(SkullArtwork(load_base_image(), load_layout()))
    region = renderer._letterform_region(eye, SCALE)
    if region is None:
        return {}
    box = region.boundingRect()

    # The families the palette is made of, by hue.
    families = (
        ("red", 345, 20), ("orange", 20, 45), ("yellow", 45, 70),
        ("green", 70, 160), ("cyan", 160, 200), ("blue", 200, 255),
        ("violet", 255, 345),
    )
    counts = {name: 0 for name, _lo, _hi in families}
    changes = []
    brightest = (0, 0, 0)
    strongest = 0
    for y in range(box.top(), box.bottom() + 1):
        for x in range(box.left(), box.right() + 1):
            if not region.contains(QPoint(x, y)):
                continue
            a = lit.pixelColor(x, y)
            b = dark.pixelColor(x, y)
            # The light may be of any colour, so the whole of the
            # change is what counts, not just the red in it.
            added = ((a.red() - b.red()) + (a.green() - b.green())
                     + (a.blue() - b.blue()))
            if added <= 0:
                continue
            changes.append((added, a.hueF(), a.getRgb()[:3]))
            if added > strongest:
                strongest = added
                brightest = a.getRgb()[:3]
    if not changes:
        return {"total": 0, "brightest": brightest, "families": {}}

    # The brightest fifth of the letter is where the light is doing
    # the most, and there the finished pixel is the light's colour.
    changes.sort(reverse=True)
    strongest_fifth = changes[: max(1, len(changes) // 5)]
    for _added, hue, _rgb in strongest_fifth:
        if hue is None:
            continue
        degrees = hue * 360.0
        for name, low, high in families:
            if low <= high:
                if low <= degrees < high:
                    counts[name] += 1
                    break
            elif degrees >= low or degrees < high:
                counts[name] += 1
                break
    return {
        "total": len(changes),
        "brightest": brightest,
        "families": {k: v for k, v in counts.items() if v},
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

    from oldskul.skull.assets import load_layout

    layout = load_layout()
    shots = {}
    crops = {}

    for name, title, left, right in CASES:
        image = render(left, right, options.level, options.pitch)
        image.save(str(options.out / f"spectrum-{name}.png"), "PNG")
        shots[name] = image
        for eye in ("left", "right"):
            box = layout.regions[f"eye_{eye}_mask"].bounding_box()
            crop = image.copy(
                QRect(
                    int((box[0] - 40) * SCALE),
                    int((box[1] - 40) * SCALE),
                    int((box[2] - box[0] + 80) * SCALE),
                    int((box[3] - box[1] + 80) * SCALE),
                )
            ).scaled(
                400, 400, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
            )
            canvas = QImage(crop.size(), QImage.Format_ARGB32)
            canvas.fill(QColor(16, 16, 20))
            painter = QPainter(canvas)
            painter.drawImage(0, 0, crop)
            painter.end()
            canvas.save(str(options.out / f"spectrum-{name}-{eye}.png"), "PNG")
            crops[(name, eye)] = crop

        unlit = render(left, right, options.level, options.pitch,
                        emission=0.0)
        for eye, label in (("left", "the O"), ("right", "the S")):
            counts = letter_hues(image, unlit, eye)
            families = ", ".join(
                f"{key} {value}" for key, value in counts["families"].items()
            )
            bands = left if eye == "left" else right
            peak = max(range(len(bands)), key=lambda i: bands[i])
            print()
            print(f"  {name} - {title}")
            print(f"    {label}: {counts['total']} px lit, the strongest "
                  f"light is rgb{counts['brightest']}")
            print(f"    {label}: the colours in it: {families}")
            print(f"    {label}: the loudest band is {peak}, at "
                  f"{bands[peak]:.2f}")
        print(f"    wrote {options.out / f'spectrum-{name}.png'}")

    # A sheet of the two eyes, so that the colours can be compared.
    names = [case[0] for case in CASES]
    column = 400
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
    for index, (name, title, _l, _r) in enumerate(CASES):
        x = gap + index * (column + gap)
        painter.setPen(QColor(232, 226, 214))
        painter.drawText(x, gap, column, label,
                         Qt.AlignLeft | Qt.AlignVCenter, f"{name} - {title}")
        painter.drawImage(QRect(x, gap + label, column, column),
                          crops[(name, "right")])
    painter.end()
    canvas.save(str(options.out / "spectrum-comparison.png"), "PNG")
    print()
    print(f"wrote {options.out / 'spectrum-comparison.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
