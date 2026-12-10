"""Play the Third Encounter through to the Final Transmission.

    .\\.venv\\Scripts\\python.exe scripts\\play_the_transmission.py [folder]

This drives the real window - the same paint path, the same
controller, the same recorder - and plays the conversation to the end
and then the revelation that follows it.

The pictures it takes are the ones the window paints, and the
recording is made the way the player makes one: the music stopping
for the conversation, the transmission in its place, and the music
coming back afterwards.

**Nothing is heard.**  The soundtrack is muted at the output, so the
run is silent: the recording is made from the files that were played,
not from what came out of the speakers, and it is the same recording
either way.

Nothing is shown on the desktop: the window is built and never shown,
and it is driven with the offscreen platform.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from demo_music import a_demo_track, say_where_the_music_is

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# The run is silent: the music and the relic's voice are muted at the
# output, and the recording is made from the files that were played.
os.environ.setdefault("OLDSKUL_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

#: Where the pictures and the recording go.
FOLDER = Path(
    sys.argv[1] if len(sys.argv) > 1
    else Path(os.environ.get("TEMP", ".")) / "oldskul-final-transmission"
)

#: The five notes of the secret, as jaw positions.
SECRET = (3, 4, 5, 2, 1)

#: How long the clock is turned between the window's own ticks.
TICK = 0.04

#: The moments of the transmission that are photographed, and when.
MOMENTS = (
    ("01-recognition", 0.6),
    ("02-accelerating", 4.0),
    ("03-cacophony", 8.5),
    ("04-the-silence", 11.2),
    ("05-the-declaration", 12.4),
    ("06-the-relic-is-alien", 18.2),
)


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.encounter import _rune_id
    from oldskul.skull.recording import framing_by_name
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    FOLDER.mkdir(parents=True, exist_ok=True)

    track = _track()
    if track is None:
        say("no music was found to play the encounter with")
        say_where_the_music_is()
        return 1
    say("the music is:", track.name)

    engine = AudioEngine()
    engine.load(track)
    engine.set_volume(20)
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
        framing="close-up",
    )
    window._watch_recording = lambda: None
    window._report_recording_problem = lambda message: None
    window._offer_the_recording = lambda path, **kwargs: None
    window._confirm_silent_recording = lambda: True

    recorder = window._recorder
    recorder.set_framing(framing_by_name("close-up"))
    recorder._output = FOLDER / "the-final-transmission.mp4"

    engine.play()
    _wait_for(app, window, 12.0, lambda: window._relic.eased() > 0.98)
    say("the relic is awake at", round(window._relic.eased(), 3))

    window.start_recording()
    say("the recording is running")

    # ---- The secret ------------------------------------------------------
    for position in SECRET:
        window._encounter.press(_rune_id(position))
        _pump(app, window, 0.2)
    say("the secret has been played:", window._encounter.describe())

    # ---- The conversation ------------------------------------------------
    _wait_for(app, window, 30.0, lambda: window._encounter.state().value
              == "demonstrating")
    say("the relic is answering")
    _capture(window, FOLDER / "00-the-conversation.png")

    deadline = time.monotonic() + 300.0
    while time.monotonic() < deadline:
        state = window._encounter.state().value
        if state == "awaiting":
            say(f"round: {window._encounter.expected()}")
            for position in window._encounter.expected():
                window._encounter.press(_rune_id(position))
                _pump(app, window, 0.12)
        elif state == "complete":
            break
        else:
            _pump(app, window, 0.2)
    say("the conversation has been won")
    say("the encounter says:", window._encounter.describe())
    say("the transmission is running:", window._final.is_busy())

    # ---- The transmission ------------------------------------------------
    # The soundtrack plays for real here - it is only muted at the
    # output - and the sight is built from the player's own position,
    # so each moment of the piece is waited for rather than set.
    for name, at in MOMENTS:
        _wait_for(app, window, 40.0, lambda: window._final.position() >= at)
        say(f"   {name}: {window._final.phase()} at "
            f"{window._final.position():.2f} s")
        _capture(window, FOLDER / f"{name}.png")

    # The end of it: the relic is AlienSkul, and the music is back.
    _wait_for(app, window, 20.0, lambda: not window._final.is_busy())
    _pump(app, window, 1.0)
    say("the relic's look is now:", window.relic_mode())
    say("the music is:", engine.playback_state())
    _capture(window, FOLDER / "07-alien-skul.png")

    say("")
    say("the stretches of music:")
    for span in recorder._spans:
        say(
            f"   {span.start:6.2f} s to "
            f"{span.end if span.end is not None else 0:6.2f} s"
            f"   from {span.source_start:6.2f} s in the track"
            f"   fade in {span.fade_in:.2f}   fade out {span.fade_out:.2f}"
        )
    say("the sounds:")
    for event in recorder.events():
        say(
            f"   {event.time:6.2f} s   {event.name}"
            f"   at {event.volume:.2f}"
            f"   for {event.duration if event.duration is not None else 'all of it'}"
        )

    window.stop_recording()
    path = recorder._output if recorder._output is not None else None
    say("")
    say("the recording is:", path)
    if path is None or not path.is_file():
        return 1
    return 0


def _pump(app, window, seconds: float) -> None:
    """Turn the window's clock for so long."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(TICK / 2)


def _wait_for(app, window, seconds: float, ready) -> bool:
    """Turn the window's clock until something is true."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(TICK / 2)
        if ready():
            return True
    return False


def _capture(window, path: Path) -> None:
    """Take the picture the window paints, and write it out."""
    picture = window._render_picture()
    if picture.save(str(path), "PNG"):
        say("   the picture is", path)


def _track() -> Path | None:
    """A real recording to play the encounter with."""
    return a_demo_track()


if __name__ == "__main__":
    sys.exit(main())
