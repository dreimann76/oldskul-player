"""Play the Third Encounter through, and watch it happen.

    .\\.venv\\Scripts\\python.exe scripts\\play_the_encounter.py [folder] [--lose]
    .\\.venv\\Scripts\\python.exe scripts\\play_the_encounter.py --rounds 8,9,10,12
    .\\.venv\\Scripts\\python.exe scripts\\play_the_encounter.py --mistakes 4

This drives the real window - the same paint path, the same
controller, the same recorder - and plays the encounter from the
secret to the end.  The pictures it takes are the ones the window
paints, and the recording is made the way the player makes one.

The secret is played for real, as five taps on the jaw, so that the
demonstration shows the whole thing: the green that grows with the
notes, the music stopping, the skull going dark, and the relic
answering.

``--lose`` answers wrongly, so that the other end of the encounter can
be seen: the mistake, the damped knock, the link lost, the relic's
own voice giving up, and the music coming back.

``--rounds`` and ``--mistakes`` set the difficulty: how many runes
each round has, and how many wrong answers the conversation forgives.
They are the same numbers the developer's tools change, and they are
changed the same way - the rounds that have not been reached yet are
played at the new lengths.

The pictures are written to the given folder (the temporary folder by
default) and the recording beside them.  The recording is looked at
afterwards, and what is in it is measured rather than assumed.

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
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

#: The arguments that are flags, and the rest.
FLAGS = [word for word in sys.argv[1:] if word.startswith("--")]

#: The flags that are followed by a value.
WITH_A_VALUE = ("--rounds", "--mistakes")

#: Whether the encounter is to be lost rather than won.
LOSE = "--lose" in FLAGS


def _flag_value(name: str) -> str | None:
    """The text after a flag, if the flag is there."""
    for index, word in enumerate(sys.argv):
        if word == name and index + 1 < len(sys.argv):
            return sys.argv[index + 1]
        if word.startswith(name + "="):
            return word.split("=", 1)[1]
    return None


def _plain_arguments() -> list[str]:
    """The arguments that are neither flags nor a flag's value.

    The folder is one of them: the difficulty's value is not a folder
    to put the pictures in.
    """
    plain = []
    skip = False
    for word in sys.argv[1:]:
        if skip:
            skip = False
            continue
        if word in WITH_A_VALUE:
            skip = True
            continue
        if word.startswith("--"):
            continue
        plain.append(word)
    return plain


#: Where the pictures and the recording go.
PLAIN = _plain_arguments()

#: Where the pictures and the recording go.
FOLDER = Path(
    PLAIN[0] if PLAIN
    else Path(os.environ.get("TEMP", ".")) / "oldskul-third-encounter"
)

#: The five notes of the secret, as jaw positions.
SECRET = (3, 4, 5, 2, 1)

#: How long the clock is turned between the window's own ticks.
TICK = 0.04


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
    recorder._output = FOLDER / "the-third-encounter.mp4"

    # The difficulty, if it was asked for: the rounds and the number
    # of mistakes the conversation is played at.
    encounter = window._encounter
    rounds = _flag_value("--rounds")
    mistakes = _flag_value("--mistakes")
    try:
        if rounds is not None:
            encounter.round_lengths = rounds
        if mistakes is not None:
            encounter.failures_allowed = mistakes
    except ValueError as exc:
        say("the difficulty was not changed:", exc)
        return 1
    say("the encounter is at:", encounter.describe())

    engine.play()
    _wait_for(app, window, 12.0, lambda: window._relic.eased() > 0.98)
    say("the relic is awake at", round(window._relic.eased(), 3))

    # The window's own path is used, so that the rune sounds are
    # reported to the recorder as they are heard: the demonstration's
    # shofars and the answers' bells belong in the recording.
    window.start_recording()
    say("the recording is running")

    # ---- The secret ------------------------------------------------------
    for position in SECRET:
        window._encounter.press(_rune_id(position))
        _pump(app, window, 0.2)
    say("the secret has been played:", encounter.describe())
    _capture(window, FOLDER / "01-the-secret.png")

    # ---- The encounter ---------------------------------------------------
    _wait_for(app, window, 30.0, lambda: encounter.state().value == "first_contact")
    say("the encounter has begun")
    _capture(window, FOLDER / "02-the-encounter-begins.png")

    _wait_for(app, window, 30.0, lambda: encounter.state().value == "demonstrating")
    say("the relic is answering")
    _capture(window, FOLDER / "03-first-contact.png")

    # ---- The conversation ------------------------------------------------
    round_number = 0
    shown = False
    deadline = time.monotonic() + 120.0
    while time.monotonic() < deadline:
        state = encounter.state().value
        if state == "awaiting":
            round_number += 1
            say(f"round {round_number}: {encounter.expected()}")
            if LOSE:
                # The wrong answer, twice: the first mistake shows the
                # sequence again, and the second one loses the link.
                for attempt in range(2):
                    wrong = next(
                        position for position in range(1, 8)
                        if position != encounter.expected()[0]
                    )
                    window._encounter.press(_rune_id(wrong))
                    _pump(app, window, 0.4)
                    if attempt == 0:
                        # The sequence is shown again, and the second
                        # mistake has to wait for it.
                        _wait_for(
                            app, window, 30.0,
                            lambda: encounter.state().value == "awaiting",
                        )
                continue
            for position in encounter.expected():
                window._encounter.press(_rune_id(position))
                _pump(app, window, 0.15)
        elif state == "demonstrating" and not shown:
            # The picture is taken while a rune is lit, so that the
            # colour the rune is lit in can be seen.
            if _wait_for(
                app, window, 5.0, lambda: bool(encounter.lit_runes())
            ):
                _capture(window, FOLDER / "04-the-sequence.png")
                say("   the relic is showing the sequence")
            shown = True
        elif state == "complete":
            say("the conversation has been won")
            break
        elif state == "lost":
            say("the link has been lost")
            break
        else:
            _pump(app, window, 0.2)

    _capture(window, FOLDER / "05-the-end.png")
    say("the encounter says:", encounter.describe())

    # The music is put back where it was, and fades in.  The recording
    # is left running for a few seconds so that the returning music is
    # in the file, and not just in the world.
    say("the music is coming back")
    say("   the gain as it comes back:")
    for _ in range(12):
        _pump(app, window, 0.1)
        say(f"      {engine.gain():.3f}")
    _pump(app, window, 3.0)

    say("the stretches of music the recorder was told about:")
    for span in recorder._spans:
        say(
            f"   {span.start:6.2f} s to {span.end if span.end is not None else 0:6.2f} s"
            f"   from {span.source_start:6.2f} s in the track"
            f"   fade in {span.fade_in:.2f}   fade out {span.fade_out:.2f}"
        )
    say("the sounds the recorder was told about:")
    for event in recorder.events():
        say(
            f"   {event.time:6.2f} s   {event.name}"
            f"   at {event.volume:.2f}"
            f"   for {event.duration if event.duration is not None else 'all of it'}"
        )

    window.stop_recording()
    path = recorder._output if recorder._output is not None else None
    say("the recording is:", path)
    if path is None or not path.is_file():
        return 1

    # The recording is looked at afterwards: what is in it is measured,
    # not assumed.  The voice is found in it, and the music is found in
    # it, and the two are compared with the files they came from.
    say("")
    _check_the_recording(path, track)
    return 0


def _check_the_recording(path: Path, track: Path) -> None:
    """Look inside the recording and say what is in it."""
    import importlib.util

    script = Path(__file__).resolve().parent / "check_the_encounter_recording.py"
    spec = importlib.util.spec_from_file_location("the_check", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.main_for([str(path), str(track)])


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
