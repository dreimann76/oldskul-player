"""Developer command: the bronze heart in the nasal cavity.

The heart is rendered through the real paint path - the real window,
the real artwork and the real renderer - so that what is captured is
what the player draws.

It writes:

``heart-gem.png``
    The nasal cavity with the heart still down in it, with the gem in
    both of its states: the dark stone and the ruby.

``heart-out.png`` / ``heart-favourite.png``
    The heart out of the cavity, unmarked and marked.

``heart-nose.png``
    A close-up of the nose, for the detail.

``heart-sequence.mp4``
    The whole sequence: the pointer arriving, the heart waiting, the
    emergence, the marking, the unmarking and the retraction.

``heart-before-after.png``
    The same shots as they were before the polish pass, beside the
    ones they are now.

It also measures what the heart costs to draw.

The video is written with ffmpeg, which is looked for in the same
places the player looks for it.

    .\\.venv\\Scripts\\python.exe scripts\\capture_heart.py
    .\\.venv\\Scripts\\python.exe scripts\\capture_heart.py --out C:\\shots
"""

from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "images" / "heart"

#: The window's own scale, for cropping the cavity.
SCALE = 0.38109756097560976

#: Where the cavity is, in the artwork's own pixels.
CAVITY_BOX = (540, 564, 766, 764)

#: How many frames a second the sequence is captured at.
FPS = 30

#: How long the heart is shown before the pointer arrives.
BEFORE_FRAMES = 12

#: How long the heart waits after the pointer arrives, in frames.  The
#: wait is the hover delay, and it is a little longer here so that it
#: can be seen to be a wait.
WAIT_FRAMES = 8

#: How long the emergence takes, in frames.
EMERGE_FRAMES = 20

#: How long the heart sits out before it is marked.
SETTLE_FRAMES = 8

#: How long the confirmation pulse lasts.
PULSE_FRAMES = 18

#: How long the marked heart is shown for.
LIT_FRAMES = 16

#: How long the unmarking takes.
UNLIT_FRAMES = 14

#: How long the retraction takes.
RETRACT_FRAMES = 20


def build_window(awake: float = 1.0):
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
    window.set_relic_awakened(awake)
    return window


def grab(window) -> QImage:
    """One frame of the real window."""
    app = QApplication.instance()
    for _ in range(3):
        window.grab()
        app.processEvents()
    return window.grab().toImage()


def crop_nose(image: QImage, size: int = 360) -> QImage:
    """A close-up of the nose.

    The crop is the same as the one used before the polish pass, so
    that the two sets of pictures line up.
    """
    x0, y0, x1, y1 = CAVITY_BOX
    crop = image.copy(
        QRect(
            int((x0 - 40) * SCALE),
            int((y0 - 50) * SCALE),
            int((x1 - x0 + 80) * SCALE),
            int((y1 - y0 + 90) * SCALE),
        )
    ).scaled(
        size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
    )
    canvas = QImage(crop.size(), QImage.Format.Format_ARGB32)
    canvas.fill(QColor(16, 16, 20))
    painter = QPainter(canvas)
    painter.drawImage(0, 0, crop)
    painter.end()
    return canvas


def side_by_side(
    images: list[QImage], labels: list[str], width: int = 360
) -> QImage:
    """A sheet of pictures, each with a label."""
    height = width
    label = 24
    gap = 8
    sheet = QImage(
        gap + len(images) * (width + gap), gap + label + height + gap,
        QImage.Format.Format_ARGB32,
    )
    sheet.fill(QColor(18, 18, 22))
    painter = QPainter(sheet)
    font = painter.font()
    font.setPointSize(9)
    painter.setFont(font)
    for index, image in enumerate(images):
        x = gap + index * (width + gap)
        painter.setPen(QColor(232, 226, 214))
        painter.drawText(
            x, gap, width, label,
            Qt.AlignLeft | Qt.AlignVCenter, labels[index],
        )
        painter.drawImage(
            QRect(x, gap + label, width, height), image
        )
    painter.end()
    return sheet


def write_video(frames: list[QImage], target: Path) -> bool:
    """Write the frames out as an MP4, with ffmpeg."""
    from oldskul.skull.recording import find_ffmpeg

    ffmpeg = find_ffmpeg("")
    if ffmpeg is None:
        print("no ffmpeg was found, so the video was not written")
        return False
    with tempfile.TemporaryDirectory() as scratch:
        scratch_path = Path(scratch)
        for index, frame in enumerate(frames):
            frame.save(str(scratch_path / f"frame_{index:04d}.png"), "PNG")
        command = [
            str(ffmpeg),
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            "-framerate", str(FPS),
            "-i", str(scratch_path / "frame_%04d.png"),
            "-c:v", "libx264",
            "-preset", "slow",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            str(target),
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"ffmpeg failed:\n{result.stderr}")
            return False
    return True


def measure(window, frames: int = 150) -> tuple[float, float, float]:
    """How long a frame takes, with the heart out, with it in, and
    without it at all.

    All three are measured the same way, through the real paint path,
    and the median is taken rather than the mean, so that a moment of
    the machine being busy does not show up as the heart being slow.
    """
    state = window._heart

    def timed() -> float:
        times = []
        for _ in range(frames):
            start = time.perf_counter()
            window.grab()
            times.append((time.perf_counter() - start) * 1000.0)
        return statistics.median(times)

    # Warm everything up first, so that the first frame - which is
    # the one that builds the heart's layers - is not counted.
    for _ in range(20):
        window.grab()

    state.set_hovered(True)
    for _ in range(80):
        state.update(0.016)
    out = timed()

    state.set_hovered(False)
    for _ in range(80):
        state.update(0.016)
    hidden = timed()

    from oldskul.skull import renderer as renderer_module

    original = renderer_module.SkullRenderer.paint_heart
    renderer_module.SkullRenderer.paint_heart = lambda *a, **k: None
    without = timed()
    renderer_module.SkullRenderer.paint_heart = original

    return out, hidden, without


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--offscreen", action="store_true")
    options = parser.parse_args()

    if options.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    options.out.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])
    window = build_window()
    # The heart is driven by hand here, so that the sequence is the
    # same every time, and the relic's own timer is kept out of it.
    window._relic_timer.stop()

    state = window._heart
    frames: list[QImage] = []

    def hold(count: int) -> None:
        for _ in range(count):
            frames.append(grab(window))

    # 1. The heart is down in the cavity, and the gem says whether the
    #    track is a favourite.
    hold(BEFORE_FRAMES)
    gem_unmarked = frames[-1]
    state.toggle()
    for _ in range(30):
        state.update(0.016)
        frames.append(grab(window))
    gem_marked = frames[-1]
    state.toggle()
    for _ in range(30):
        state.update(0.016)

    # 2. The pointer arrives.  The heart waits before it comes out.
    state.set_hovered(True)
    hold(WAIT_FRAMES)

    # 3. The emergence.
    for _ in range(EMERGE_FRAMES):
        state.update(1.0 / FPS)
        frames.append(grab(window))

    # 4. The heart is out, and settles.
    hold(SETTLE_FRAMES)
    out = frames[-1]

    # 5. The click, and the pulse it sets off.
    state.toggle()
    for _ in range(PULSE_FRAMES):
        state.update(1.0 / FPS)
        frames.append(grab(window))

    # 6. The marked heart, steady.
    hold(LIT_FRAMES)
    marked = frames[-1]

    # 7. The unmarking, and the retraction.
    state.toggle()
    for _ in range(UNLIT_FRAMES):
        state.update(1.0 / FPS)
        frames.append(grab(window))
    state.set_hovered(False)
    for _ in range(RETRACT_FRAMES):
        state.update(1.0 / FPS)
        frames.append(grab(window))

    window.close()

    # ---- The pictures ----------------------------------------------------

    gem_sheet = side_by_side(
        [crop_nose(gem_unmarked), crop_nose(gem_marked)],
        ["the gem, unmarked", "the gem, marked"],
    )
    gem_sheet.save(str(options.out / "heart-gem.png"), "PNG")
    print(f"wrote {options.out / 'heart-gem.png'}")

    out.save(str(options.out / "heart-out.png"), "PNG")
    print(f"wrote {options.out / 'heart-out.png'}")
    marked.save(str(options.out / "heart-favourite.png"), "PNG")
    print(f"wrote {options.out / 'heart-favourite.png'}")
    crop_nose(marked).save(str(options.out / "heart-nose.png"), "PNG")
    print(f"wrote {options.out / 'heart-nose.png'}")

    video = options.out / "heart-sequence.mp4"
    if write_video(frames, video):
        print(f"wrote {video} ({len(frames)} frames)")

    # ---- Before and after ------------------------------------------------

    before_dir = options.out / "before"
    if before_dir.is_dir():
        pairs = [
            (
                "heart-nose-hidden.png",
                crop_nose(gem_unmarked),
                "down in the cavity, before",
                "the gem, after",
                "heart-before-after-hidden.png",
            ),
            (
                "heart-out.png",
                crop_nose(out),
                "the heart, before",
                "the heart, after",
                "heart-before-after-heart-out.png",
            ),
            (
                "heart-favourite.png",
                crop_nose(marked),
                "marked, before",
                "marked, after",
                "heart-before-after-heart-favourite.png",
            ),
        ]
        for name, after, before_label, after_label, target_name in pairs:
            before_path = before_dir / name
            if not before_path.is_file():
                continue
            before = QImage(str(before_path))
            sheet = side_by_side(
                [crop_nose(before), after],
                [before_label, after_label],
            )
            target = options.out / target_name
            sheet.save(str(target), "PNG")
            print(f"wrote {target}")

    # ---- What it costs ----------------------------------------------------

    window = build_window()
    window._relic_timer.stop()
    out_ms, hidden_ms, without_ms = measure(window)
    window.close()
    print()
    print(f"  a frame with no heart at all: {without_ms:.2f} ms")
    print(f"  a frame with the heart in:    {hidden_ms:.2f} ms")
    print(f"  a frame with the heart out:   {out_ms:.2f} ms")
    print(f"  the heart costs:              {out_ms - without_ms:.2f} ms a frame")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
