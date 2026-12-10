"""Record the relic's awakening, from the production renderer.

The frames are the ones the player's own window paints - the same
paint path, the same light, the same pitch, the same runes - and they
are written by the production recorder, at the Close-up framing.

Nothing is shown on the desktop: the window is built and never shown,
and the picture is composed into the window's own image, which is what
the recorder takes.

The music is started and stopped while the recording runs, so the
recording holds the whole of the awakening *and* the whole of the
return: the dormant skull, the head coming down, the music playing,
and the head coming back up. Nothing about the awakening is
re-enacted for the recording - the music is played and stopped, and the
player puts the relic to sleep by itself when the music stops.

The relic's clock is driven by the wall clock here, rather than by the
window's own timer. The timer advances the relic by its interval, which
is right when it fires at that interval; the pictures in a recording
are painted less often than that, so the timer would fall behind and
the recording would show the awakening in slow motion.

Run it with::

    .\\.venv\\Scripts\\python.exe scripts\\capture_awakening.py [name]

The name is the file the recording is written to, in the temporary
folder. It is there so that the same script can record the player as
it is now and the player as it was, from a checkout of each.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

from demo_music import a_demo_track, say_where_the_music_is

os.environ.pop("QT_QPA_PLATFORM", None)      # the real font database
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

#: How long the recording runs, in seconds.
SECONDS = 14.0

#: When the music is started, in seconds from the beginning.
START_AT = 1.5

#: When the music is stopped, so that the head comes back up.
STOP_AT = 10.5

#: The framing the recording is made at.
FRAMING = "close-up"

#: How many pictures a second the recording has.
FPS = 30


def _track() -> Path | None:
    """The music the recording is made with."""
    return a_demo_track()


def _paint(window, picture: QImage) -> None:
    """Compose one frame, the way the window's own paint does.

    The picture is the window's composition - the artwork, the light,
    the text - and the pitch is applied to it afterwards, in bands.
    """
    pitch = window._current_pitch()
    if pitch.is_identity():
        painter = QPainter(picture)
        window._paint_relic(painter)
        painter.end()
        return
    frame = window._pitch_frame()
    painter = QPainter(frame)
    window._paint_relic(painter)
    painter.end()
    warped = QPainter(picture)
    window._blit_pitched(warped, frame, pitch)
    warped.end()


class SmoothClock:
    """The recorder's clock: the music's, without the hiccups.

    The recording puts the encoder, the renderer, the analyser and the
    player on the machine at once, and the player skips a little when
    it is squeezed. The recorder's frames are on the player's clock, so
    a skip would stretch the recording and make the animation look
    slower than it is.

    This clock is the player's position when the music started, plus
    the time since - the same clock, without the skips - so the frames
    are where they belong and the sound that is muxed in is the sound
    that was playing.
    """

    def __init__(self, engine) -> None:
        self._engine = engine
        self._base_position = 0.0
        self._base_wall = time.monotonic()
        self._running = False

    def start(self) -> None:
        """Begin counting from where the music is now."""
        self._base_position = self._engine.position()
        self._base_wall = time.monotonic()
        self._running = True

    def position(self) -> float:
        """Where the music is, in seconds.

        It stands still until the music starts, so that the position
        never jumps - a jump would read as a seek and would end the
        recording.
        """
        if not self._running:
            return 0.0
        return self._base_position + (time.monotonic() - self._base_wall)

    def playback_state(self) -> str:
        """Whether the music is playing."""
        return self._engine.playback_state()

    def current_track(self):
        """The music the recorder muxes in."""
        return self._engine.current_track()

    def player(self):
        """The player, for the playback rate."""
        return self._engine.player()

    def playbackRate(self) -> float:     # noqa: N802 (Qt API)
        """The playback speed."""
        return 1.0


def _record(window, recorder, seconds: float, engine, clock) -> Path:
    """Record the window's picture, frame by frame.

    The pictures are on the wall clock, and so are the frames of the
    recording: the recorder's schedule is on the music's clock, and the
    music's clock here is the wall clock. So the awakening in the
    recording takes as long as it takes in the player.
    """
    # The window's own tick would advance the relic by the timer's
    # interval. The timer is disconnected, and the relic is advanced
    # by the time that has really passed instead.
    timer = getattr(window, "_relic_timer", None)
    if timer is not None:
        try:
            timer.timeout.disconnect()
        except (RuntimeError, TypeError):
            pass

    recorder.start()
    frames = int(seconds * FPS)
    began = time.monotonic()
    last = began
    stopped_at: float | None = None
    app = QApplication.instance()

    for index in range(frames):
        now = index / float(FPS)
        if abs(now - START_AT) < 1 / 60.0:
            engine.play()
        elif abs(now - STOP_AT) < 1 / 60.0:
            # The music stops and the player puts the relic to sleep
            # by itself. The sound is cut at the same moment, so that
            # the tail of the recording is the head coming back up in
            # silence.
            engine.stop()
            stopped_at = clock.position()

        # The relic's clock: the wall clock.
        moment = time.monotonic()
        window._relic.update(moment - last)
        last = moment

        picture = window._picture_image()
        picture.fill(0)
        _paint(window, picture)
        recorder.capture(picture)
        if app is not None:
            app.processEvents()

        if engine.playback_state() == "playing" and not clock.running:
            # The music has started: the recorder's clock starts here.
            clock.start()
            clock.running = True

        # The next picture is due at the next frame, so the loop waits
        # for it - but only for as long as it is left.
        wait = (began + (index + 1) / float(FPS)) - time.monotonic()
        if wait > 0:
            time.sleep(wait)

    if stopped_at is not None:
        # The sound is cut where the music stopped, so that the tail
        # of the recording is silent.
        recorder._last_position = stopped_at
    return recorder.stop()


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.recording import framing_by_name
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    name = sys.argv[1] if len(sys.argv) > 1 else "awakening-now"
    out = Path(tempfile.gettempdir()) / "oldskul-awakening"
    out.mkdir(parents=True, exist_ok=True)
    print("the recording is written to", out / f"{name}.mp4")

    track = _track()
    if track is None:
        print("no music was found to record with")
        say_where_the_music_is()
        return 1
    print("the music is", track.name)

    engine = AudioEngine()
    engine.load(track)
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
        framing=FRAMING,
    )
    window._recorder.set_framing(framing_by_name(FRAMING))

    # The window must never put a dialog on the desktop: this script
    # drives the recorder itself, and the window's own watch would end
    # the recording - and then say so, in a message box, on the user's
    # screen.
    window._watch_recording = lambda: None
    window._report_recording_problem = lambda message: None
    window._offer_the_recording = lambda path: None

    clock = SmoothClock(engine)
    clock.running = False
    window._recorder._engine = clock
    window._recorder._output = out / f"{name}.mp4"

    began = time.perf_counter()
    made = _record(window, window._recorder, SECONDS, engine, clock)
    print(f"  {made} ({Path(made).stat().st_size} bytes)")
    print(f"  it took {time.perf_counter() - began:.0f} seconds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
