"""Capture the relic in its three looks, and during both awakenings.

The pictures are the ones the player's own window paints - the same
paint path, the same light, the same spectrum, the same runes - and
they are written as PNGs, one for each look and one for each moment
of each awakening.

Nothing is shown on the desktop: the window is built and never shown,
and the picture is composed into the window's own image, which is what
the recorder takes.

The music is a **real** recording, not a synthetic one, because that
is the thing the relic actually has to look right on: the spectrum's
colour, and the eyes' colour that follows it, are only worth looking
at against real music.

The awakenings are captured with a stand-in for the soundtrack's
player, so that each moment of the transformation can be looked at on
its own instead of the whole thing having to be caught in the act.

Run it with::

    .\\.venv\\Scripts\\python.exe scripts\\capture_the_modes.py [folder]
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from demo_music import a_demo_track, say_where_the_music_is

os.environ.pop("QT_QPA_PLATFORM", None)      # the real font database
# The run is silent: the music is muted at the output, so the capture
# does not make a sound on the machine that is running it.
os.environ.setdefault("OLDSKUL_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import QUrl  # noqa: E402
from PySide6.QtGui import QPainter  # noqa: E402
from PySide6.QtMultimedia import QMediaPlayer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

#: The looks, and the file each one is written to.
LOOKS = (
    ("standard", "standard"),
    ("coldskul", "blizzard"),
    ("burnskul", "inferno"),
    ("thirdencounter", "alien"),
)

#: The moments of each awakening that are captured, in seconds.
MOMENTS = {
    "coldskul": (0.0, 1.18, 3.50, 7.65),
    "burnskul": (0.0, 0.60, 1.80, 7.00, 12.70),
}


def _track() -> Path | None:
    """A real recording to look at the relic against."""
    return a_demo_track()


class StubPlayer:
    """The soundtrack's player, stood in for.

    It reports the position it is told to report, so that each moment
    of an awakening can be looked at on its own.  Everything else is
    the truth: it is loaded, it plays, and it ends.
    """

    def __init__(self, duration: float) -> None:
        self._duration = int(duration * 1000)
        self._position = 0
        self.playing = False

    def setSource(self, _source) -> None:      # noqa: N802 - Qt's name
        self._position = 0

    def setPosition(self, position: int) -> None:   # noqa: N802
        self._position = int(position)

    def play(self) -> None:
        self.playing = True

    def stop(self) -> None:
        self.playing = False

    def pause(self) -> None:
        self.playing = False

    def position(self) -> int:
        return self._position

    def duration(self) -> int:
        return self._duration

    def mediaStatus(self):      # noqa: N802 - Qt's name
        return QMediaPlayer.MediaStatus.BufferedMedia

    def at(self, seconds: float) -> None:
        """Put the soundtrack at a moment."""
        self._position = int(seconds * 1000)


def _paint(window, path: Path) -> None:
    """Compose one picture, the way the window's own paint does."""
    picture = window._picture_image()
    picture.fill(0)
    painter = QPainter(picture)
    window._paint_relic(painter)
    painter.end()
    picture.save(str(path))


def _settle(window, seconds: float = 0.6) -> None:
    """Let the picture catch up with what has changed.

    The eye's colour is *followed* rather than snapped to, so a change
    of look takes a moment to arrive - and the pictures would
    otherwise be caught on the way.
    """
    app = QApplication.instance()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        picture = window._picture_image()
        picture.fill(0)
        painter = QPainter(picture)
        window._paint_relic(painter)
        painter.end()
        if app is not None:
            app.processEvents()


def _awake(window, engine) -> None:
    """Wait for the relic to wake up with the music."""
    engine.play()
    end = time.monotonic() + 12.0
    while time.monotonic() < end:
        app = QApplication.instance()
        if app is not None:
            app.processEvents()
        if window._relic.eased() > 0.98:
            return
        time.sleep(0.05)
    print("  (the relic did not wake up in time)")


def _capture_awakening(window, mode: str, out: Path) -> None:
    """Capture the moments of one awakening."""
    from oldskul.skull.cinematic import soundtrack_path

    soundtrack = soundtrack_path(mode)
    if soundtrack is None:
        print(f"  no soundtrack for {mode}")
        return

    cinematic = window._cinematic
    stub = StubPlayer(7.65 if mode == "coldskul" else 12.70)
    cinematic._player = stub
    cinematic._output = None

    cinematic.start(mode, soundtrack)
    # The fade-out and the hold, before the horn.
    for _ in range(45):
        cinematic.update(0.02)

    for moment in MOMENTS[mode]:
        stub.at(moment)
        _settle(window, 0.05)
        name = f"awakening-{mode}-{moment:05.2f}s.png".replace(".", "-", 1)
        _paint(window, out / name)
        print(f"  {name}")

    cinematic.cancel()
    cinematic._player = None


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    folder = sys.argv[1] if len(sys.argv) > 1 else "captures"
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    print("the pictures are written to", out.resolve())

    track = _track()
    if track is None:
        print("no music was found to look at the relic against")
        say_where_the_music_is()
        return 1
    print("the music is", track.name)

    engine = AudioEngine()
    engine.load(track)
    engine.set_volume(25)
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
        framing="close-up",
    )
    window.resize(1080, 1080)

    _awake(window, engine)
    _settle(window, 1.0)

    for mode, name in LOOKS:
        window.set_relic_mode(mode)
        _settle(window, 1.2)
        _paint(window, out / f"look-{name}.png")
        print(f"  look-{name}.png")

    # And the alien look with the relic asleep: the look it is in
    # when nothing is playing and nothing is lit.
    window.set_relic_mode("thirdencounter")
    window._relic._value = 0.0
    window._relic._target = 0.0
    _settle(window, 0.8)
    _paint(window, out / "look-alien-dormant.png")
    print("  look-alien-dormant.png")

    window.set_relic_mode("standard")
    _settle(window, 0.5)

    for mode in ("coldskul", "burnskul"):
        print(f"the {mode} awakening:")
        _capture_awakening(window, mode, out)

    engine.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
