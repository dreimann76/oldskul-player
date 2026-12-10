"""Check the recorder against the cases that matter, and prove each one.

    python scripts/validate_recordings.py

Six cases, each made headlessly and each looked at afterwards with
``ffprobe``:

1. the music playing and the skull on the screen;
2. the music playing and the skull hidden;
3. the music starting *after* the recording did;
4. the music never starting at all;
5. a recording that is too short to keep;
6. two recordings in a row.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse, and the window's own dialogs are recorded rather than shown,
so that the probe cannot sit waiting for an answer.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "tone_1khz.wav"
BUILD = ROOT / "build" / "validation"
FFPROBE = Path("C:/Program Files/Shotcut/ffprobe.exe")
FFMPEG = Path("C:/Program Files/Shotcut/ffmpeg.exe")

FAILURES: list[str] = []


def say(*parts) -> None:
    print(*parts, flush=True)


def check(name: str, ok: bool, detail: str = "") -> None:
    """Record whether a check passed."""
    say(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def probe(path: Path) -> dict:
    """What ffprobe says about a file."""
    if not FFPROBE.is_file():
        return {}
    result = subprocess.run(
        [
            str(FFPROBE), "-v", "error",
            "-show_entries",
            "stream=codec_type,nb_frames,duration,width,height",
            "-of", "json", str(path),
        ],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    try:
        return json.loads(result.stdout.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return {}


def streams(path: Path) -> dict:
    """The streams of a file, by kind."""
    data = probe(path)
    out = {}
    for entry in data.get("streams", []):
        out[entry.get("codec_type")] = entry
    return out


def first_sound_time(path: Path) -> float:
    """When the sound in the file begins.

    The leading silence is *in* the samples - the music is delayed
    rather than started late - so the length of the audio stream
    says nothing about when it begins.  This measures it.
    """
    if not FFMPEG.is_file():
        return -1.0
    result = subprocess.run(
        [
            str(FFMPEG), "-hide_banner", "-i", str(path),
            "-af", "silencedetect=noise=-50dB:d=0.2", "-f", "null", "-",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    text = result.stderr.decode("utf-8", "replace")
    for match in re.finditer(r"silence_end:\s*([0-9.]+)", text):
        return float(match.group(1))
    return -1.0


def make_window(app):
    """A skull window whose dialogs are recorded rather than shown."""
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist())
    window.show()
    app.processEvents()

    window.problems = []
    window.offered = []
    window._report_recording_problem = (
        lambda message: window.problems.append(message)
    )
    window._offer_the_recording = (
        lambda path, silent=False: window.offered.append((path, silent))
    )
    window._confirm_silent_recording = lambda: True
    return engine, window


def fresh(path: Path) -> Path:
    """A path with nothing at it yet.

    A file left by an earlier run would make the case look as though
    it had left something behind.
    """
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass
    return path


def load_music(app, engine) -> None:
    """Put the track on the player and let it start."""
    engine.load(str(FIXTURE))
    app.processEvents()
    engine.play()
    app.processEvents()


def run_for(window, seconds: float) -> None:
    """Let the relic run for a while, painting as it goes."""
    app = QApplication.instance()
    wall = time.monotonic()
    while time.monotonic() - wall < seconds:
        app.processEvents()
        window._on_relic_tick()
        time.sleep(1 / 120)


def case_one(app) -> None:
    """The music playing, the skull on the screen."""
    say("\n1. the music playing, the skull showing")
    engine, window = make_window(app)
    load_music(app, engine)

    out = fresh(BUILD / "one.mp4")
    recorder = window._recorder
    recorder._output = out
    recorder.start()
    run_for(window, 2.0)
    path = recorder.stop()

    check("a file was made", path is not None and path.is_file())
    if path is None:
        return
    found = streams(path)
    check("there is a picture", "video" in found, str(found.get("video")))
    check("there is sound", "audio" in found, str(found.get("audio")))
    frames = int(found.get("video", {}).get("nb_frames", 0))
    check("there are frames", frames > 30, f"{frames} frames")
    length = float(found.get("video", {}).get("duration", 0))
    sound = float(found.get("audio", {}).get("duration", 0))
    check("the sound is as long as the picture", abs(sound - length) < 0.2,
          f"sound {sound:.3f}s, picture {length:.3f}s")
    window.close()


def case_two(app) -> None:
    """The music playing, the skull hidden."""
    say("\n2. the music playing, the skull hidden")
    engine, window = make_window(app)
    load_music(app, engine)

    out = fresh(BUILD / "two.mp4")
    recorder = window._recorder
    recorder._output = out
    recorder.start()
    window.hide()
    app.processEvents()
    run_for(window, 2.0)
    path = recorder.stop()

    check("a file was made", path is not None and path.is_file())
    if path is None:
        return
    found = streams(path)
    check("there is a picture", "video" in found)
    check("there is sound", "audio" in found)
    frames = int(found.get("video", {}).get("nb_frames", 0))
    check("there are frames", frames > 30, f"{frames} frames")
    length = float(found.get("video", {}).get("duration", 0))
    sound = float(found.get("audio", {}).get("duration", 0))
    check("the sound is as long as the picture", abs(sound - length) < 0.2,
          f"sound {sound:.3f}s, picture {length:.3f}s")
    window.close()


def case_three(app) -> None:
    """The music starting after the recording did."""
    say("\n3. the music starting after the recording")
    engine, window = make_window(app)
    engine.load(str(FIXTURE))
    app.processEvents()
    # The player is stopped: the relic is dormant.

    out = fresh(BUILD / "three.mp4")
    recorder = window._recorder
    recorder._output = out
    recorder.start()
    run_for(window, 1.5)
    # Now the music starts, halfway through the recording.
    engine.play()
    app.processEvents()
    run_for(window, 2.0)
    path = recorder.stop()

    check("a file was made", path is not None and path.is_file())
    if path is None:
        return
    found = streams(path)
    check("there is a picture", "video" in found)
    check("there is sound", "audio" in found)
    video = float(found.get("video", {}).get("duration", 0))
    sound = float(found.get("audio", {}).get("duration", 0))
    frames = int(found.get("video", {}).get("nb_frames", 0))
    check("the picture covers the whole recording", video > 2.0, f"{video:.3f}s")
    check("the sound does not outlast the picture", sound <= video + 0.2,
          f"sound {sound:.3f}s, picture {video:.3f}s")
    check("the frames count the silence too", frames > 60, f"{frames} frames")

    # The silence before the music is *in* the file, so the sound must
    # begin about a second and a half in - not at the beginning.
    began = first_sound_time(path)
    check("the sound waits for the music to start", 1.2 < began < 1.9,
          f"the sound begins at {began:.3f}s")
    window.close()


def case_four(app) -> None:
    """The music never starting."""
    say("\n4. the music never starting")
    engine, window = make_window(app)
    engine.load(str(FIXTURE))
    app.processEvents()
    # The player stays stopped for the whole recording.

    out = fresh(BUILD / "four.mp4")
    recorder = window._recorder
    recorder._output = out
    recorder.start()
    run_for(window, 1.5)

    refused = ""
    try:
        recorder.stop()
    except Exception as exc:
        refused = str(exc)
    check("a recording with no sound is refused", "no sound" in refused,
          refused.splitlines()[0] if refused else "it was not refused")
    check("no file is left behind", not out.exists())

    # And when it is asked for, it is made.
    recorder.start()
    run_for(window, 1.5)
    path = recorder.stop(allow_silent=True)
    check("a video-only recording is made when it is wanted",
          path is not None and path.is_file())
    if path is not None:
        found = streams(path)
        check("it has a picture", "video" in found)
        check("it has no sound", "audio" not in found, str(found.get("audio")))
    window.close()


def case_five(app) -> None:
    """A recording that is too short to keep."""
    say("\n5. a recording that is too short")
    engine, window = make_window(app)
    load_music(app, engine)

    out = fresh(BUILD / "five.mp4")
    recorder = window._recorder
    recorder._output = out
    recorder.start()
    # One frame's worth, and no more.
    run_for(window, 0.02)
    refused = ""
    try:
        recorder.stop()
    except Exception as exc:
        refused = str(exc)
    check("a recording of nothing is refused", refused != "", refused[:70])
    check("no file is left behind", not out.exists())
    window.close()


def case_six(app) -> None:
    """Two recordings in a row, through the window's own path."""
    say("\n6. two recordings in a row")
    engine, window = make_window(app)
    load_music(app, engine)

    for number in (6, 7):
        out = fresh(BUILD / f"case{number}.mp4")
        window._recorder._output = out
        window.start_recording()
        run_for(window, 1.5)
        window.stop_recording()
        check(f"recording {number} was made", out.is_file(), str(out))
        if not out.is_file():
            check(f"recording {number} had no trouble", False,
                  str(window.problems))
            continue
        found = streams(out)
        check(f"recording {number} has a picture", "video" in found)
        check(f"recording {number} has sound", "audio" in found)
        frames = int(found.get("video", {}).get("nb_frames", 0))
        check(f"recording {number} has frames", frames > 20, f"{frames}")
        check(f"recording {number} was offered to the user",
              bool(window.offered), str(window.offered))
        # The track is four seconds long, so it is put back for the
        # second recording.
        load_music(app, engine)
    window.close()


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    for case in (case_one, case_two, case_three, case_four, case_five,
                 case_six):
        try:
            case(app)
        except Exception as exc:  # pragma: no cover - a probe, not a test
            say(f"  ERROR {case.__name__}: {exc}")
            FAILURES.append(case.__name__)

    say("")
    if FAILURES:
        say(f"{len(FAILURES)} checks failed:")
        for name in FAILURES:
            say(f"  - {name}")
    else:
        say("every check passed")
    sys.stdout.flush()
    os._exit(1 if FAILURES else 0)


if __name__ == "__main__":
    raise SystemExit(main())
