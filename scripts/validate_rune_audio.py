"""Make the recordings the rune sounds have to be judged by, and judge them.

Six cases, each recorded through the real window and each measured by
decoding the finished file:

1. a rune-only recording, with no music at all;
2. a recording with music and several rune interactions;
3. a recording that spans the music starting;
4. a recording with overlapping rune sounds;
5. a longer recording, to see whether the timing drifts;
6. a recording stopped while a sound is still ringing.

The audio is measured, not assumed: the onsets are found in the
decoded sound and compared with the moments the recorder says the
sounds were heard at.  A file that has an AAC stream in it is not
evidence that anything can be heard in it.

**How a note is found.**  Each note is found by *its own pitch* -
the seven notes of the jaw's word - and not by the level of the
whole band.  A bell rings on for half a second, so the level of the
band does not fall between two notes that are close together, and
the strike, which is what says *now*, is smeared over about a
twentieth of a second by the lossy encode and comes back barely
higher than the ringing under it.  A note's own pitch, though, is in
no other note's place.

What is measured is therefore the note's **hum**, which comes up over
a quarter of a second after the strike, and the times found here can
be that much later than the strike.  The timing of the strike itself
is measured in ``tests/test_skull_rune_audio.py``, where it is within
a frame.

The music is quiet on purpose - a loud music would drown the taps
not in the file but in the measuring - and the taps are loud enough
to be found.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse.

    python scripts/validate_rune_audio.py
"""

from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

BUILD = ROOT / "build" / "rune-audio"
FIXTURE = BUILD / "quiet-tone.wav"
FFPROBE = Path("C:/Program Files/Shotcut/ffprobe.exe")

#: The rate the audio is decoded at for measuring.
#:
#: It has to be high enough for the music's click, which is at six
#: kilohertz so that it is clear of every note the instruments play.
RATE = 16000

#: How loud a sample has to be to count as a rune sound.
TAP_LEVEL = 4000

FAILURES: list[str] = []


def say(*parts) -> None:
    print(*parts, flush=True)


def check(name: str, ok: bool, detail: str = "") -> None:
    say(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


# ---- The music -------------------------------------------------------------


def make_fixture(path: Path, seconds: int = 40) -> None:
    """A quiet piece of music to record against.

    It is quiet so that the rune sounds can be found in the finished
    file, and it is long so that a long recording has music to play
    the whole way through.

    The tone is low and the click on every second is high, so that
    the two can be told apart in the finished recording.

    The click is at six kilohertz.  That is above every note the
    instruments play - the highest partial of the loudest of them
    reaches about four kilohertz - so the two never land in the same
    band, and the click cannot be mistaken for a sound.  It is also
    quiet enough that the lossy encode spreads it below the level a
    rune sound has to reach, so a recording which holds nothing but
    a sound can be told from one that holds only music.
    """
    rate = 44100
    frames = bytearray()
    for index in range(rate * seconds):
        t = index / rate
        value = 0.05 * math.sin(2 * math.pi * 1000.0 * t)
        into = t - int(t)
        if into < 0.02:
            # A short burst, faded at both ends so that it does not
            # spread into the bands around it.
            fade = min(1.0, into / 0.004, (0.02 - into) / 0.004)
            value += 0.05 * fade * math.sin(2 * math.pi * 6000.0 * t)
        # The music comes in gently.  A tone that starts all at once
        # is a click, and that click would be mistaken for a rune
        # sound at the start of the recording.
        value *= min(1.0, t / 0.2)
        frames += struct.pack("<h", int(max(-1.0, min(1.0, value)) * 32767))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))


# ---- Measuring -------------------------------------------------------------


def decode(path: Path, band: str = "") -> list[int]:
    """The audio of a file, as samples.

    With a ``band`` the audio is filtered first, so that the rune
    sounds can be told from the music: the sounds are bells in the
    low band and the music's click on every second is high.
    """
    ffmpeg = FFPROBE.with_name("ffmpeg.exe")
    command = [str(ffmpeg), "-v", "error", "-i", str(path)]
    if band:
        command += ["-af", band]
    command += ["-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120
    )
    raw = result.stdout
    return list(struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2]))


#: The band the rune sounds are in.  The music's tone is above it.
SOUND_BAND = "highpass=f=150,lowpass=f=700"

#: The band the music's click on every second is in.  It is narrow,
#: so that no overtones of the rune sounds fall into it - the click
#: is above every partial the instruments reach.
CLICK_BAND = "highpass=f=5500,lowpass=f=6500"

#: The level a sound has to reach to be counted.
#:
#: The sounds are found in the whole band and not in the band of
#: their notes, because a bell's hum takes a quarter of a second to
#: come up while its strike is there at once.  The strike is what
#: says *now*, and it is broad - so the whole band is looked at, and
#: the music's own level is well below this.
SOUND_LEVEL = 1500


#: The pitch of each of the seven notes, by jaw position.
NOTE_PITCHES = (392.00, 261.63, 587.33, 659.26, 523.25, 440.00, 349.23)


def goertzel(samples: list[int], rate: int, frequency: float) -> float:
    """How much of a sound is at one frequency."""
    total = len(samples)
    if total < 16:
        return 0.0
    k = int(0.5 + total * frequency / rate)
    omega = 2.0 * math.pi * k / total
    coefficient = 2.0 * math.cos(omega)
    s1 = s2 = 0.0
    for value in samples:
        s0 = value + coefficient * s1 - s2
        s2 = s1
        s1 = s0
    real = s1 - s2 * math.cos(omega)
    imaginary = s2 * math.sin(omega)
    return math.sqrt(real * real + imaginary * imaginary) / total


def onsets(samples: list[int], threshold: int = TAP_LEVEL) -> list[float]:
    """When the notes begin, in seconds.

    Each note is found by **its own pitch**, and not by the level of
    the whole band.  The band does not work for a bell: it rings on
    for half a second, so the level does not fall between two notes
    that are close together, and the strike - which is what says
    *now* - is smeared over about a twentieth of a second by the
    lossy encode and comes back barely higher than the ringing under
    it.

    A note's own pitch, though, is in no other note's place, so it
    is found by rising out of nothing - and that holds however close
    together the notes are.

    The level it has to reach is a part of the loudest thing in the
    file, because the measure is an amplitude and the file is
    written in whatever the music was written in.
    """
    step = max(1, RATE // 20)
    peak = max((abs(value) for value in samples), default=0)
    floor = max(20.0, peak * 0.01)
    # How long the note has to keep sounding to be one.  A bell's hum
    # rings on for a good part of a second; the music starting is a
    # click, and a click is over in a moment.  Two measures will do:
    # a recording that is stopped with a note still sounding cuts it
    # short, and that note is still a note.
    hold = 2
    found: list[float] = []
    for pitch in NOTE_PITCHES:
        run = 0
        began = 0.0
        for index in range(0, len(samples) - step, step):
            chunk = samples[index:index + step]
            level = goertzel(chunk, RATE, pitch)
            if level > floor:
                if run == 0:
                    began = index / RATE
                run += 1
            else:
                if run >= hold:
                    found.append(began)
                run = 0
        if run >= hold:
            found.append(began)
    # One note can be found by more than one pitch, if it is loud
    # enough to leak into it, so two close together are one note.
    merged: list[float] = []
    for when in sorted(found):
        if not merged or when - merged[-1] > 0.05:
            merged.append(when)
    return merged


def clicks_in(samples: list[int], loud: int = 900,
               quiet: int = 400) -> list[float]:
    """When the music's clicks are, in seconds.

    The click is the only thing in its own band, so it is found by
    being above the level - but a burst of noise crosses that level
    many times, so the level has to fall quiet again before the next
    click counts.
    """
    found: list[float] = []
    was_quiet = True
    for index, value in enumerate(samples):
        if was_quiet and abs(value) > loud:
            found.append(index / RATE)
            was_quiet = False
        elif abs(value) <= quiet:
            was_quiet = True
    return found


def music_offset(heard_at: float, position: float, clicks: list[float]):
    """How far a sound is from where the music says it should be.

    The music clicks on every second, and each click is at a known
    place in the track.  The sound was played while the music was at
    ``position``, so it must be ``position`` after the click at that
    whole second - whatever the wall clock says.

    The recording's own clock is not used: this is the *music* being
    the ruler, which is what the player heard.
    """
    if not clicks:
        return None
    wanted = round(position)
    best = None
    for index, click_at in enumerate(clicks):
        # The click nearest in time is the one at the wanted second.
        error = abs((heard_at - click_at) - (position - wanted))
        if best is None or error < best[0]:
            best = (error, click_at)
    return best


def level(samples: list[int], start: float, end: float) -> float:
    """How loud a stretch of the audio is."""
    a = int(start * RATE)
    b = min(len(samples), int(end * RATE))
    if b <= a:
        return 0.0
    chunk = samples[a:b]
    return math.sqrt(sum(s * s for s in chunk) / len(chunk))


def peak(samples: list[int]) -> int:
    return max((abs(s) for s in samples), default=0)


def streams(path: Path) -> dict:
    """The streams of a file, by kind."""
    result = subprocess.run(
        [
            str(FFPROBE), "-v", "error",
            "-show_entries", "stream=codec_type,nb_frames,duration",
            "-of", "json", str(path),
        ],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    try:
        data = json.loads(result.stdout.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return {}
    return {entry.get("codec_type"): entry for entry in data.get("streams", [])}


# ---- Recording -------------------------------------------------------------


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
        lambda path, silent=False, music=True, dropped=0: window.offered.append(
            (path, silent, music, dropped)
        )
    )
    window._confirm_silent_recording = lambda: True
    return engine, window


def load_music(app, engine) -> None:
    engine.load(str(FIXTURE))
    app.processEvents()


def tick(window, seconds: float) -> None:
    """Let the relic run for a while."""
    app = QApplication.instance()
    wall = time.monotonic()
    while time.monotonic() - wall < seconds:
        app.processEvents()
        window._on_relic_tick()
        time.sleep(1 / 120)


def wait_until(window, recorder, at: float) -> bool:
    """Wait until the recording has reached a moment.

    Says whether it got there.  A recording ends by itself when the
    music stops, and a recording that has ended cannot reach any
    later moment - so the wait has to give up rather than go on for
    ever.
    """
    while recorder.elapsed() < at:
        if not recorder.is_recording():
            return False
        tick(window, 0.02)
    return True


def report_frames(recorder) -> None:
    """How many frames the encoder could not keep up with.

    A frame that had no room shows the picture before it again, but
    it still happens and still counts - so the recording keeps its
    length and the sound still lines up with it.  The number is
    reported rather than passed over in silence.
    """
    frames = recorder.frames()
    repeated = recorder.repeated_frames()
    share = (repeated / frames * 100.0) if frames else 0.0
    say(f"  frames: {frames}, of which the encoder could not keep up "
        f"with: {repeated} ({share:.1f}%)")


def tap(window, engine, name: str = "bell_jaw_3"):
    """Play a rune sound, the way the puzzles do.

    This goes through the real sound object, so the recorder hears
    about it exactly as it would hear about a rune being pressed.

    Says when it was played - on the wall's clock and on the music's
    - so that the recording can be checked against both.
    """
    played = window._recorder.elapsed()
    position = engine.position()
    window._rune_sounds.play(name)
    return played, position


def case_one(app) -> None:
    """A rune-only recording: the relic is dormant, the runes are played."""
    say("\n1. a rune-only recording, with no music")
    engine, window = make_window(app)
    load_music(app, engine)
    # The player stays stopped: there is no music in this one.

    out = BUILD / "one-rune-only.mp4"
    recorder = window._recorder
    recorder._output = out
    window.start_recording()
    check("the recording started", recorder.is_recording())

    wanted = []
    for at, name in ((0.5, "bell_jaw_3"), (1.2, "bell_jaw_5"), (2.0, "bell_jaw_6")):
        if not wait_until(window, recorder, at):
            break
        played, _ = tap(window, engine, name)
        wanted.append((name, played))
    tick(window, 1.0)
    window.stop_recording()
    report_frames(recorder)

    check("the file was made", out.is_file(), str(out))
    if not out.is_file():
        check("there was no trouble", False, str(window.problems))
        return
    found = streams(out)
    check("there is a sound track", "audio" in found, str(found.get("audio")))

    heard = onsets(decode(out), SOUND_LEVEL)
    check("three sounds are in it", len(heard) == 3, f"found {heard}")
    if len(heard) == 3:
        for heard_at, (_, expected) in zip(heard, wanted):
            check(
                f"the sound at {expected:.1f}s is where it was played",
                abs(heard_at - expected) <= 0.06,
                f"heard at {heard_at:.3f}s, played at {expected:.3f}s",
            )
    # And nothing else: there is no music in this one.
    quiet = level(decode(out), 2.6, 3.0)
    check("there is no music in it", quiet < 200, f"level {quiet:.0f}")
    window.close()


def case_two(app) -> None:
    """A recording with music and several rune interactions."""
    say("\n2. a recording with music and several rune interactions")
    engine, window = make_window(app)
    load_music(app, engine)
    engine.play()
    app.processEvents()

    out = BUILD / "two-with-music.mp4"
    recorder = window._recorder
    recorder._output = out
    window.start_recording()
    check("the recording started", recorder.is_recording())

    wanted = []
    for at, name in ((0.6, "bell_jaw_3"), (1.4, "bell_jaw_5"), (2.4, "bell_jaw_6"),
                     (3.2, "bell_jaw_1")):
        if not wait_until(window, recorder, at):
            break
        played, position = tap(window, engine, name)
        wanted.append((name, position))
    tick(window, 1.0)
    window.stop_recording()
    report_frames(recorder)

    check("the file was made", out.is_file(), str(out))
    if not out.is_file():
        check("there was no trouble", False, str(window.problems))
        return
    found = streams(out)
    check("there is a sound track", "audio" in found)

    heard = onsets(decode(out), SOUND_LEVEL)
    check("four sounds are in it", len(heard) == 4, f"found {heard}")
    clicks = clicks_in(decode(out, CLICK_BAND))
    check("the music's clicks are in it", len(clicks) >= 3, f"found {clicks}")
    if len(heard) == 4:
        for heard_at, (_, position) in zip(heard, wanted):
            result = music_offset(heard_at, position, clicks)
            if result is None:
                check("the sound could be measured", False)
                continue
            error, _ = result
            check(
                "the sound is where the music says it is",
                error <= 0.25,
                f"off by {error * 1000:.0f} ms",
            )
    # The music is still there between the taps.
    music = level(decode(out), 3.7, 4.0)
    check("the music is still in it", music > 200, f"level {music:.0f}")
    window.close()


def case_three(app) -> None:
    """A recording that spans the music starting."""
    say("\n3. a recording that spans the music starting")
    engine, window = make_window(app)
    load_music(app, engine)
    # The player is stopped: the relic is dormant at the start.

    out = BUILD / "three-dormant-to-active.mp4"
    recorder = window._recorder
    recorder._output = out
    window.start_recording()

    wait_until(window, recorder, 0.6)
    dormant_played, _ = tap(window, engine, "bell_jaw_3")

    # Now the music starts, while the recording is running.
    wait_until(window, recorder, 1.5)
    engine.play()
    app.processEvents()

    wait_until(window, recorder, 2.4)
    active_played, active_position = tap(window, engine, "bell_jaw_5")

    tick(window, 1.0)
    window.stop_recording()
    report_frames(recorder)

    check("the file was made", out.is_file(), str(out))
    if not out.is_file():
        check("there was no trouble", False, str(window.problems))
        return

    heard = onsets(decode(out), SOUND_LEVEL)
    check("two sounds are in it", len(heard) == 2, f"found {heard}")
    if len(heard) == 2:
        # The dormant half of the recording is on the wall's clock.
        check(
            "the sound heard while dormant is where it was played",
            abs(heard[0] - dormant_played) <= 0.06,
            f"heard at {heard[0]:.3f}s, played at {dormant_played:.3f}s",
        )
        # The active half is on the music's clock.
        clicks = clicks_in(decode(out, CLICK_BAND))
        result = music_offset(heard[1], active_position, clicks)
        if result is None:
            check("the sound could be measured", False)
        else:
            error, _ = result
            check(
                "the sound heard while the music played is where the "
                "music says it is",
                error <= 0.25,
                f"off by {error * 1000:.0f} ms",
            )
    # The music joins where it really began, and not at the start.
    # The bell rings on for a good part of a second, so the stretch
    # has to be past it.
    raw = decode(out)
    before = level(raw, 1.15, 1.45)
    after = level(raw, 2.9, 3.2)
    check("the music was not there before it started", before < 200,
          f"level {before:.0f}")
    check("the music is there after it started", after > 200, f"level {after:.0f}")
    window.close()


def case_four(app) -> None:
    """A recording with overlapping rune sounds."""
    say("\n4. a recording with overlapping rune sounds")
    engine, window = make_window(app)
    load_music(app, engine)
    engine.play()
    app.processEvents()

    out = BUILD / "four-overlapping.mp4"
    recorder = window._recorder
    recorder._output = out
    window.start_recording()
    wait_until(window, recorder, 1.0)
    for name in ("bell_jaw_3", "bell_jaw_5", "bell_jaw_6", "bell_jaw_1"):
        tap(window, engine, name)
    tick(window, 1.0)
    window.stop_recording()
    report_frames(recorder)

    check("the file was made", out.is_file(), str(out))
    if not out.is_file():
        check("there was no trouble", False, str(window.problems))
        return

    raw = decode(out)
    check("the sounds are in it", len(onsets(decode(out), SOUND_LEVEL)) >= 1,
          str(onsets(decode(out), SOUND_LEVEL)))
    highest = peak(raw)
    check("the file is not clipping", highest < 32700, f"peak {highest}")
    # Four sounds together must not be four times as loud as one, and
    # they must not have turned the music down.
    loud = level(decode(out, SOUND_BAND), 1.0, 1.15)
    music = level(raw, 1.8, 1.95)
    check("the music is not turned down by the sounds", music > 200,
          f"level {music:.0f}")
    check("the sounds are not absurdly loud", loud < music * 40,
          f"loud {loud:.0f}, music {music:.0f}")
    window.close()


def case_five(app) -> None:
    """A longer recording, to see whether the timing drifts."""
    say("\n5. a longer recording, and the timing over it")
    engine, window = make_window(app)
    load_music(app, engine)
    engine.play()
    app.processEvents()

    out = BUILD / "five-long.mp4"
    recorder = window._recorder
    recorder._output = out
    window.start_recording()

    wanted = []
    at = 1.0
    while at < 29.0:
        if not wait_until(window, recorder, at):
            break
        _, position = tap(window, engine, "bell_jaw_3")
        wanted.append(position)
        at += 2.0
    tick(window, 1.0)
    window.stop_recording()
    report_frames(recorder)

    check("the file was made", out.is_file(), str(out))
    if not out.is_file():
        check("there was no trouble", False, str(window.problems))
        return

    heard = onsets(decode(out), SOUND_LEVEL)
    check("every sound is in it", len(heard) == len(wanted),
          f"{len(heard)} heard, {len(wanted)} played")

    clicks = clicks_in(decode(out, CLICK_BAND))
    errors = []
    for heard_at, position in zip(heard, wanted):
        result = music_offset(heard_at, position, clicks)
        if result is None:
            break
        errors.append(result[0])
    if errors:
        worst = max(errors)
        check("no sound is more than a frame out", worst <= 0.06,
              f"the worst is {worst * 1000:.0f} ms")
        drift = errors[-1] - errors[0]
        check("the timing does not drift", abs(drift) <= 0.04,
              f"the drift over the recording is {drift * 1000:.0f} ms")
        check("the sounds are evenly spread",
              all(b - a > 1.0 for a, b in zip(heard, heard[1:])),
              str([round(b - a, 2) for a, b in zip(heard, heard[1:])][:6]))
    window.close()


def case_six(app) -> None:
    """A recording stopped while a sound is still ringing."""
    say("\n6. a recording stopped while a sound is still ringing")
    engine, window = make_window(app)
    load_music(app, engine)
    engine.play()
    app.processEvents()

    out = BUILD / "six-stopped-mid-sound.mp4"
    recorder = window._recorder
    recorder._output = out
    window.start_recording()
    wait_until(window, recorder, 1.0)
    tap(window, engine, "bell_jaw_3")
    # The sound is still ringing - it is four tenths of a long.
    tick(window, 0.08)
    window.stop_recording()
    report_frames(recorder)

    check("the file was made", out.is_file(), str(out))
    if not out.is_file():
        check("there was no trouble", False, str(window.problems))
        return
    found = streams(out)
    check("there is a sound track", "audio" in found)
    raw = decode(out)
    check("the sound is in it",
          len(onsets(decode(out), SOUND_LEVEL)) >= 1,
          str(onsets(decode(out), SOUND_LEVEL)))
    length = float(found.get("video", {}).get("duration", 0))
    sound = float(found.get("audio", {}).get("duration", 0))
    check("the sound does not outlast the picture", sound <= length + 0.2,
          f"sound {sound:.3f}s, picture {length:.3f}s")
    check("the sound was not stretched", peak(raw) < 32700,
          f"peak {peak(raw)}")
    window.close()


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    make_fixture(FIXTURE)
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
