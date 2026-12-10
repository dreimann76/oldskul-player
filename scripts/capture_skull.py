"""Developer command: capture the Skull Relic interface.

Writes two screenshots - the plain interface and the interface with the
debug geometry overlay - so the rendering can be reviewed and the
geometry calibrated without running the player by hand.

    .\\.venv\\Scripts\\python.exe scripts\\capture_skull.py
    .\\.venv\\Scripts\\python.exe scripts\\capture_skull.py --scale 1.5
    .\\.venv\\Scripts\\python.exe scripts\\capture_skull.py --out C:\\shots

Screenshots go outside the source tree by default.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402
from oldskul.ui.theme_manager import ThemeManager  # noqa: E402

DEFAULT_OUT = Path.home() / "AppData" / "Local" / "OldSkulPlayer" / "screenshots"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument(
        "--offscreen",
        action="store_true",
        help=(
            "Render without a display. The offscreen platform has no font "
            "database, so overlay labels come out as empty boxes; use this "
            "for headless checks, not for calibration."
        ),
    )
    parser.add_argument(
        "--track",
        type=Path,
        default=None,
        help="Load this audio file so the seek bar and time are populated.",
    )
    parser.add_argument(
        "--state",
        choices=("playing", "paused", "stopped"),
        default="paused",
        help="The playback state to show.",
    )
    parser.add_argument(
        "--volume",
        type=int,
        default=58,
        help="The volume level to show, 0-100.",
    )
    parser.add_argument(
        "--position",
        type=float,
        default=107.0,
        help="The playback position in seconds, for the seek bar.",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=267.0,
        help="The track duration in seconds, for the seek bar.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help=(
            "Show a sample track's metadata in the eyes, without needing an "
            "audio file. Useful for reviewing the eye text."
        ),
    )
    parser.add_argument(
        "--spectrum",
        action="store_true",
        help="Show the S lit with a sample spectrum, without playing audio.",
    )
    parser.add_argument(
        "--level",
        type=float,
        default=None,
        help="Show the eyes lit at this loudness (0-1), without playing audio.",
    )
    parser.add_argument(
        "--channels",
        default=None,
        help=(
            "Show the S's meter at these channel levels, e.g. "
            "\"0.7,0.4\", without playing audio."
        ),
    )
    parser.add_argument(
        "--muted",
        action="store_true",
        help="Show the muted state: the speaker greyed and its waves gone.",
    )
    parser.add_argument(
        "--awake",
        action="store_true",
        help="Show the awakened relic: the bronze darkened and the brow down.",
    )
    parser.add_argument(
        "--light",
        default=None,
        help=(
            "Show fixed emitter levels, e.g. \"0.8,0.35\", so a lighting "
            "screenshot is reproducible."
        ),
    )
    options = parser.parse_args()

    if options.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    app = QApplication.instance() or QApplication([])
    app.setApplicationName("OldSkul Player")

    theme = ThemeManager().get("classic")
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=theme)
    if not window.is_ready():
        print("Skull interface unavailable:", window.load_error())
        return 1

    if options.track:
        engine.load(options.track)
        engine.duration_changed.emit(options.duration)
        engine.position_changed.emit(options.position)
    elif options.demo:
        # A sample track, so the eye text can be reviewed without an
        # audio file to hand.
        from oldskul.audio.player import Track

        engine._current = Track(
            path=Path("Foxy Shazam - Oh Lord.mp3"),
            title="Oh Lord",
            artist="Foxy Shazam",
            album="Old Skull",
            duration=options.duration,
            bitrate=320,
            channels=2,
            format="MP3",
        )
        engine.duration_changed.emit(options.duration)
        engine.position_changed.emit(options.position)
    engine.set_volume(options.volume)
    engine.state_changed.emit(options.state)

    window.set_scale_factor(options.scale)
    window.show()
    if options.spectrum:
        # A plausible spectrum: the low bands are the loud ones, and
        # the energy falls away towards the top.
        window.set_spectrum(
            [
                max(0.0, 0.92 * math.exp(-((index - 5) / 13.0) ** 2) + 0.06)
                for index in range(32)
            ]
        )
    if options.level is not None:
        window.set_level(options.level)
    if options.muted:
        engine.set_muted(True)
    if options.awake:
        window.set_relic_awakened(1.0)
    if options.light is not None:
        levels = [float(part) for part in options.light.split(",")]
        window.set_channel_levels(levels)
        window.set_spectrum(
            [
                max(0.0, 0.9 - index * 0.024)
                for index in range(32)
            ]
        )
    if options.channels is not None:
        window.set_channel_levels(
            [float(part) for part in options.channels.split(",")]
        )
    app.processEvents()

    options.out.mkdir(parents=True, exist_ok=True)
    plain = options.out / "skull.png"
    overlay = options.out / "skull_debug.png"

    window.capture_screenshot(plain, with_overlay=False)
    window.capture_screenshot(overlay, with_overlay=True)

    print(f"wrote {plain}")
    print(f"wrote {overlay}")
    print(f"window size: {window.width()}x{window.height()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
