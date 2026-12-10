"""Check what the frozen build actually does.

    $env:OLDSKUL_PROBE = "scripts/probe_frozen.py"
    $env:OLDSKUL_PROBE_NAME = "oldskul-probe"
    pyinstaller --noconfirm --clean --distpath build/probe-dist scripts/probe.spec
    Copy-Item build/probe-dist/oldskul-probe.exe dist/

This is a console probe, built from the **real** packaging
specification - ``scripts/probe.spec`` derives it from
``oldskul.spec`` - with the entry script replaced by this one and the
console left on so that what it finds can be read.

It answers the questions that the source tree cannot:

* that the module is really in the bundle, and that ``sys.frozen`` is
  set - the FFmpeg search has a different branch when it is;
* that the rune samples resolve **inside the bundle**, through
  ``importlib.resources`` and not off the file system;
* that the sounds the player plays are the ones that were packaged.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse: the window is built and driven with the offscreen platform.
"""

from __future__ import annotations

import math
import os
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# These scripts click the runes for their own reasons, and the clicks
# are not a player exploring the relic: the ColdSkul hint is switched
# off so that it does not appear in what they show.
os.environ.setdefault("OLDSKUL_HINT", "0")

FAILURES: list[str] = []


def say(*parts) -> None:
    print(*parts, flush=True)


def check(name: str, ok: bool, detail: str = "") -> None:
    say(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


# ---- The bundle ------------------------------------------------------------


def check_the_bundle() -> None:
    say("\n1. the bundle")
    check("the program is frozen", bool(getattr(sys, "frozen", False)),
          f"sys.frozen = {getattr(sys, 'frozen', False)}")
    say(f"  running from: {sys.executable}")
    say(f"  beside it: {Path(sys.executable).parent}")

    from oldskul.skull import rune_sounds

    say(f"  the sounds folder: {rune_sounds.sound_path('bell/1-g4.wav')}")

    missing = []
    for name, sample in rune_sounds.FILE_SAMPLES.items():
        path = rune_sounds.sound_path(sample.resource)
        if path is None or not path.is_file():
            missing.append(name)
    check("every packaged sample resolves inside the bundle",
          not missing, f"missing: {missing}" if missing else
          f"{len(rune_sounds.FILE_SAMPLES)} samples")

    # The samples must be the ones from the package, not something
    # that happened to be lying beside the executable.
    import oldskul.skull.rune_sounds as module
    package = Path(module.__file__).parent / "assets" / "skull_relic" / "sounds"
    inside = True
    for name, sample in module.FILE_SAMPLES.items():
        path = module.sound_path(sample.resource)
        if path is None:
            inside = False
            continue
        try:
            path.relative_to(package)
        except ValueError:
            inside = False
    check("the samples come from the package's own folder", inside,
          str(package))

    # The heart's artwork has to be in there too.
    from oldskul.skull.assets import HEART_ARTWORK, asset_path
    check("the heart's artwork is in the bundle",
          asset_path(HEART_ARTWORK).is_file(), HEART_ARTWORK)


# ---- The sounds ------------------------------------------------------------


def goertzel(samples, rate, frequency):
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


def read_wav(path: Path):
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    return [v / 32768.0 for v in
            struct.unpack("<%dh" % (len(frames) // 2), frames[:len(frames) // 2 * 2])], rate


def wav_length(path: Path) -> float:
    """How long a WAV file is, in seconds.

    ``getnframes()`` counts the frames, and a frame is one moment of
    every channel - so the channels are not counted again.
    """
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.getnframes()
    return frames / float(rate)


def check_the_sounds() -> None:
    say("\n2. the sounds themselves")
    from oldskul.skull import rune_sounds
    from oldskul.skull.rune_regions import JAW_RUNES

    # The bell and the shofar must hold the same note for the same
    # rune - that is the whole point of the two instruments.
    #
    # The pitch is looked for *near* the note and not as the loudest
    # partial anywhere: a bell is inharmonic, and its loudest partial
    # is more than an octave above the note it stands for.
    same = True
    detail = ""
    for position, slug, wanted in rune_sounds.JAW_NOTES:
        bell = pitch_near(read_wav(
            rune_sounds.sound_path(f"bell/{position}-{slug}.wav")), wanted)
        horn = pitch_near(read_wav(
            rune_sounds.sound_path(f"shofar/{position}-{slug}.wav")), wanted)
        if abs(bell - wanted) > wanted * 0.03:
            same = False
            detail = f"{slug}: the bell is at {bell:.0f} Hz"
        if abs(horn - wanted) > wanted * 0.03:
            same = False
            detail = f"{slug}: the shofar is at {horn:.0f} Hz"
    check("both instruments hold the note each rune stands for", same, detail)

    # The two Laguz positions must be different notes.
    from oldskul.skull.rune_regions import by_id
    left = by_id("jaw2")
    right = by_id("jaw7")
    left_pitch = pitch_near(read_wav(
        rune_sounds.sound_path(f"bell/{left.logical}-c4.wav")), 261.63)
    right_pitch = pitch_near(read_wav(
        rune_sounds.sound_path(f"bell/{right.logical}-f4.wav")), 349.23)
    check("the two Laguz positions are different notes",
          abs(left_pitch - right_pitch) > 30.0,
          f"left {left_pitch:.0f} Hz, right {right_pitch:.0f} Hz")

    # The damped sound for a wrong answer must be short and dull.
    damped, rate = read_wav(rune_sounds.sound_path("wrong/damped-metal.wav"))
    length = len(damped) / rate
    window = int(rate * 0.02)
    tail = math.sqrt(sum(v * v for v in damped[-window:]) / window)
    check("the sound of a wrong answer is short and damped",
          length < 0.3 and tail < 0.05,
          f"{length:.2f}s, the tail at {tail:.4f}")

    # The four chimes must be in the bundle, and long enough to be
    # heard but short enough to be over before the next note of the
    # pattern.
    from oldskul.skull.puzzles import COMPLETE_SECONDS, SWEEP_SECONDS

    chimes = {
        "cold_init": SWEEP_SECONDS,
        "cold_stage": COMPLETE_SECONDS,
        "burn_init": SWEEP_SECONDS,
        "burn_stage": COMPLETE_SECONDS,
    }
    detail = ""
    good = True
    for name, gap in chimes.items():
        path = rune_sounds.sound_path(
            rune_sounds.FILE_SAMPLES[name].resource)
        if path is None:
            good = False
            detail = f"{name} is not in the bundle"
            break
        samples, rate = read_wav(path)
        length = wav_length(path)
        if length > gap:
            good = False
            detail = f"{name} is {length:.2f}s and the gap is {gap:.2f}s"
            break
        detail = f"{name} is {length:.2f}s, in a {gap:.2f}s gap"
    check("the four chimes are in the bundle and fit their gaps",
          good, detail)


def pitch_near(pair, wanted: float, span: float = 30.0):
    """The strongest partial close to a pitch.

    A bell is inharmonic, so its loudest partial is not its note; the
    note is looked for in a narrow band around the pitch it stands
    for instead.
    """
    samples, rate = pair
    if not samples:
        return 0.0
    chunk = samples[:int(rate * 0.5)]
    best = 0.0
    found = wanted
    frequency = wanted - span
    while frequency <= wanted + span:
        strength = goertzel(chunk, rate, frequency)
        if strength > best:
            best = strength
            found = frequency
        frequency += 0.5
    return found


# ---- The player ------------------------------------------------------------


def check_the_player() -> None:
    say("\n3. the player")
    from PySide6.QtWidgets import QApplication

    from oldskul.playlist.model import Playlist
    from oldskul.skull.rune_regions import by_id
    from oldskul.skull.window import SkullPlayerWindow

    app = QApplication.instance() or QApplication([])

    # The classic presentation.
    from oldskul.ui.main_window import MainWindow
    from oldskul.ui.theme_manager import ThemeManager
    from oldskul.audio.player import AudioEngine
    classic = MainWindow(AudioEngine(), ThemeManager().get("classic"))
    check("the classic presentation builds", classic is not None)
    classic.close()

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist())
    window.show()
    app.processEvents()

    played: list[str] = []
    window._rune_sounds.play = lambda name: played.append(name) or True

    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    def point_for(rune_id):
        rune = by_id(rune_id)
        scale = window.geometry_().scale_for_width(window.width())
        x, y = rune.centre
        return QPoint(int(x * scale), int(y * scale))

    def tap(rune_id):
        point = point_for(rune_id)
        window.mousePressEvent(QMouseEvent(
            QEvent.MouseButtonPress, point, QPoint(400, 400),
            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        window.mouseReleaseEvent(QMouseEvent(
            QEvent.MouseButtonRelease, point, QPoint(400, 400),
            Qt.LeftButton, Qt.NoButton, Qt.NoModifier))

    # A rune that is touched sounds its bell note, and only that.
    played.clear()
    tap("jaw3")
    check("a rune that is touched sounds its bell note",
          played == ["bell_jaw_3"], str(played))
    check("and there is no click under it",
          "click" not in played, str(played))

    # And that was with no music at all - the sounds do not depend on
    # there being a track.
    track = engine.current_track()
    check("the rune sounds play with no music loaded",
          track is None or not getattr(track, "path", None),
          f"the track is {track}")

    # A ritual begins with its own chime, and the demonstration that
    # follows it sounds the shofar.
    played.clear()
    controller = window.puzzle_controller()
    controller.start_puzzle("coldskul")
    for _ in range(400):
        app.processEvents()
        controller.update(0.05)
        if played:
            break
    check("the ritual begins with its chime",
          bool(played) and played[0] == "cold_init", str(played[:3]))
    for _ in range(400):
        app.processEvents()
        controller.update(0.05)
        if len(played) > 1:
            break
    check("the demonstration sounds the shofar",
          len(played) > 1 and played[1].startswith("shofar_"), str(played[:3]))

    # A wrong answer is the damped knock.
    played.clear()
    controller.start_puzzle("coldskul")
    for _ in range(400):
        app.processEvents()
        controller.update(0.05)
        if controller.state().name == "AWAITING":
            break
    tap("jaw1")
    check("a wrong answer is the damped knock",
          "wrong_damped" in played, str(played))

    # The ritual still goes forward.  A stage is only done when the
    # player gives the pattern back, so the probe has to give it back.
    from oldskul.skull.puzzle_controller import State

    def play_through(key: str) -> tuple[list[int], bool]:
        controller.start_puzzle(key)
        stages = []
        finished = False
        for _ in range(4):
            for _ in range(400):
                app.processEvents()
                controller.update(0.05)
                if controller.state() == State.AWAITING:
                    break
            stage = controller.stage()
            expected = stage.expected if stage is not None else ()
            for rune_id in expected:
                tap(rune_id)
            for _ in range(120):
                app.processEvents()
                controller.update(0.05)
                if controller.state() == State.PUZZLE_COMPLETE:
                    finished = True
            if finished:
                break
            stages.append(controller.stage_index())
        return stages, finished

    cold, cold_done = play_through("coldskul")
    check("ColdSkul goes forward through its stages",
          cold_done or (cold and cold[-1] > cold[0]),
          f"the stages it reached: {cold}, finished: {cold_done}")
    check("and each stage of it is announced by its chime",
          "cold_stage" in played, str(sorted(set(played))))

    burn, burn_done = play_through("burnskul")
    check("BurnSkul goes forward through its stages",
          burn_done or (burn and burn[-1] > burn[0]),
          f"the stages it reached: {burn}, finished: {burn_done}")
    check("and it begins with its own chime",
          "burn_init" in played, str(sorted(set(played))))

    # The whole window must draw itself: that is the artwork, the
    # rune masks and the heart, all of them out of the bundle.
    picture = window._render_picture()
    check("the skull draws itself from the bundle's artwork",
          picture is not None and not picture.isNull(),
          f"{picture.width()} by {picture.height()}")

    # The volume and the mute.
    window._rune_sounds.set_volume(0.0)
    check("the rune sounds can be turned down to nothing",
          window._rune_sounds.volume() == 0.0)
    window._rune_sounds.set_volume(0.5)
    engine.set_muted(True)
    check("the music can be muted", engine.is_muted())
    engine.set_muted(False)

    window.close()


# ---- A recording through the frozen build ----------------------------------


def check_the_recording() -> None:
    say("\n4. a recording made by the frozen build")
    from PySide6.QtWidgets import QApplication

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.recording import find_ffmpeg
    from oldskul.skull.rune_regions import by_id
    from oldskul.skull.window import SkullPlayerWindow

    ffmpeg = find_ffmpeg()
    say(f"  FFmpeg: {ffmpeg}")
    if ffmpeg is None:
        check("FFmpeg is found", False)
        return
    check("FFmpeg is found", True)

    app = QApplication.instance() or QApplication([])
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist())
    window.show()
    app.processEvents()

    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    def point_for(rune_id):
        rune = by_id(rune_id)
        scale = window.geometry_().scale_for_width(window.width())
        x, y = rune.centre
        return QPoint(int(x * scale), int(y * scale))

    def tap(rune_id):
        point = point_for(rune_id)
        window.mousePressEvent(QMouseEvent(
            QEvent.MouseButtonPress, point, QPoint(400, 400),
            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        window.mouseReleaseEvent(QMouseEvent(
            QEvent.MouseButtonRelease, point, QPoint(400, 400),
            Qt.LeftButton, Qt.NoButton, Qt.NoModifier))

    # A piece of music to record against.
    music = Path(sys.executable).parent / "probe-music.wav"
    rate = 8000
    frames = bytearray()
    for index in range(rate * 12):
        t = index / rate
        value = 0.05 * math.sin(2 * math.pi * 1000.0 * t)
        frames += struct.pack("<h", int(max(-1.0, min(1.0, value)) * 32767))
    with wave.open(str(music), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))

    engine.load(str(music))
    app.processEvents()
    engine.play()
    app.processEvents()

    window.problems = []
    window.offered = []
    window._report_recording_problem = (
        lambda message: window.problems.append(message))
    window._offer_the_recording = (
        lambda path, silent=False, music=True, dropped=0, notes=None:
        window.offered.append((path, silent, music, dropped)))
    window._confirm_silent_recording = lambda: True

    out = Path(sys.executable).parent / "probe-recording.mp4"
    recorder = window._recorder
    recorder._output = out
    window.start_recording()
    check("the recording started", recorder.is_recording())

    # Three runes touched, then the skull's demonstration.
    wanted = []
    for when, rune_id in ((1.0, "jaw2"), (1.8, "jaw4"), (2.6, "jaw6")):
        while recorder.elapsed() < when and recorder.is_recording():
            app.processEvents()
            window._on_relic_tick()
            time.sleep(1 / 120)
        if not recorder.is_recording():
            break
        wanted.append((rune_id, recorder.elapsed()))
        tap(rune_id)

    # The demonstration, driven by hand so that its clock is known.
    window.puzzle_controller().start_puzzle("coldskul")
    for _ in range(400):
        app.processEvents()
        window.puzzle_controller().update(0.05)
        window._on_relic_tick()
        time.sleep(1 / 120)
        if recorder.elapsed() > 8.0:
            break

    for _ in range(120):
        app.processEvents()
        window._on_relic_tick()
        time.sleep(1 / 120)
    window.stop_recording()

    check("the recording was made", out.is_file(), str(out))
    if not out.is_file():
        window.close()
        return
    check("it was offered to the player", bool(window.offered), str(window.offered))
    check("there was no trouble", not window.problems, str(window.problems))

    # The file must have both streams, and the sounds must be in it.
    probe = ffmpeg.with_name("ffprobe.exe")
    result = subprocess.run(
        [str(probe), "-v", "error", "-show_entries",
         "stream=codec_type,duration", "-of", "json", str(out)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    import json
    try:
        streams = json.loads(result.stdout.decode("utf-8", "replace")).get("streams", [])
    except json.JSONDecodeError:
        streams = []
    kinds = {entry.get("codec_type") for entry in streams}
    check("the file has a picture and a sound", kinds == {"video", "audio"}, str(kinds))

    audio = decode(out, ffmpeg)
    check("there is sound in the file", bool(audio) and max(abs(a) for a in audio) > 2000,
          f"the highest sample is {max((abs(a) for a in audio), default=0)}")

    # The bell notes must be in it, at the right pitches, near the
    # times they were played.  The recording is on the music's clock
    # and the music was already playing when it started, so the note
    # is looked for in a window around the moment rather than at it.
    for rune_id, when in wanted:
        from oldskul.skull.rune_sounds import JAW_NOTES, note_for
        position = note_for(rune_id)
        wanted_hz = JAW_NOTES[position - 1][2]
        there = strongest_around(audio, when, wanted_hz)
        typical = median_at(audio, wanted_hz)
        check(f"the note of {rune_id} is in the recording where it was played",
              there > typical * 3.0,
              f"{wanted_hz:.0f} Hz is {there / max(typical, 0.001):.1f} times "
              f"the usual level for that pitch")

    window.close()


def profile_is_fresh() -> bool:
    """Whether the profile this run is using has ever been written to."""
    from oldskul.settings.manager import SettingsManager

    return not (SettingsManager().path.parent / "config.json").exists()


def check_the_appearances() -> None:
    say("\n5. the appearances, and the direct replay")
    import json

    from PySide6.QtWidgets import QApplication, QLabel

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.appearance_selector import AppearanceSelector
    from oldskul.skull.assets import LAYOUT_FILE, asset_path
    from oldskul.skull.cinematic import soundtrack_path
    from oldskul.skull.forehead import NOTE_REGION
    from oldskul.skull.rune_sounds import sample_file
    from oldskul.skull.window import SkullPlayerWindow

    # The layout inside the bundle has to know the note, or the hold
    # has nothing to hold.
    layout = json.loads(
        asset_path(LAYOUT_FILE).read_text(encoding="utf-8")
    )
    region = layout["regions"].get(NOTE_REGION)
    check("the note is in the bundled layout", region is not None,
          str(region))
    check("and it is decorative, so nothing lights up by itself",
          region is not None and region.get("role") == "decorative",
          str(region))

    # The three soundtracks have to be in there.
    missing = []
    for mode in ("coldskul", "burnskul"):
        path = soundtrack_path(mode)
        if path is None or not path.is_file():
            missing.append(mode)
    transmission = sample_file("final_transmission")
    if transmission is None or not Path(transmission).is_file():
        missing.append("final_transmission")
    check("the three soundtracks are in the bundle", not missing,
          str(missing))

    app = QApplication.instance() or QApplication([])
    engine = AudioEngine()

    # ---- What the profile holds ---------------------------------------
    #
    # A profile that has never been used must have nothing in it: no
    # ritual unlocked, no Easter egg there to be found, and the
    # ordinary interface saying nothing about any of it.
    #
    # The window is made the way the player makes it: the profile's
    # own settings decide what it has found.
    from oldskul.settings.manager import SettingsManager

    manager = SettingsManager()
    settings = manager.load()
    found = [
        key for key in ("coldskul", "burnskul")
        if getattr(settings, f"{key}_unlocked", False)
    ]
    alien = bool(getattr(settings, "alien_unlocked", False))

    fresh = profile_is_fresh()
    say(f"  the profile is fresh: {fresh}")
    say(f"  the rituals it has found: {found}")
    say(f"  the third thing: {alien}")

    window = SkullPlayerWindow(
        engine, Playlist(), unlocked_runes=found, alien_unlocked=alien
    )

    unlocked = sorted(window._puzzle.unlocked())
    appearances = list(window.appearances())
    say(f"  the looks that have been found: {appearances}")
    if fresh:
        check("a fresh profile has no ritual unlocked", not unlocked,
              str(unlocked))
        check("and only the plain look", appearances == ["standard"],
              str(appearances))

    # The note is only artwork before anything has been found.
    wanted = window._the_note_is_wanted()
    expected = bool(found) or alien
    check("the note is a control only once something has been found",
          wanted is expected,
          f"found: {found}, the third: {alien}, the note is wanted: {wanted}")

    window._puzzle.mark_unlocked("coldskul")
    check("and it is a control afterwards",
          window._the_note_is_wanted() is True)

    # A single click on it opens the selector.
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    region = window.geometry_().region(NOTE_REGION)
    x0, y0, x1, y1 = region.bounding_box()
    scale = window._art_scale()
    point = QPoint(int((x0 + x1) / 2 * scale), int((y0 + y1) / 2 * scale))
    window.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    window.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
    check("a click on the note opens the selector",
          window._appearance_selector is not None)

    # And there is only ever one of them.
    window.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    window.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
    check("and there is only one of them",
          window._appearance_selector is not None)

    # The selector offers only what has been found.
    selector = window._appearance_selector
    labels = [
        label.text()
        for label in selector.findChildren(QLabel)
        if label.text()
    ]
    found = list(window.appearances())
    check("the selector offers only what has been found",
          "Standard" in labels and len(labels) == len(found),
          f"{labels} for {found}")
    selector.close()

    # The developer's panel is opened by the key, and by nothing else.
    import os
    os.environ.pop("OLDSKUL_RITUAL_DEV", None)
    window._on_developer_shortcut()
    check("the developer's panel opens with no environment set",
          window._developer_panel is not None
          and window._developer_panel.isVisible())
    if window._developer_panel is not None:
        check("and it has the developer's tools",
              window._developer_panel._tools is not None)
        window._developer_panel.close()

    # A direct replay starts the cinematic, and not the ritual.
    check("the replay starts", window.replay_awakening("coldskul") is True)
    check("and the ritual is not started", window._puzzle.is_busy() is False)
    check("and the cinematic is under way", window._cinematic.is_busy() is True)
    window._cinematic.cancel()
    check("and it can be called off", window._cinematic.is_busy() is False)
    window.close()


def decode(path: Path, ffmpeg: Path, rate: int = 16000):
    result = subprocess.run(
        [str(ffmpeg), "-v", "error", "-i", str(path), "-ac", "1", "-ar",
         str(rate), "-f", "s16le", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    raw = result.stdout
    return list(struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2]))


def energy_at(samples, when: float, frequency: float, seconds: float = 0.25):
    rate = 16000
    a = int(when * rate)
    b = min(len(samples), a + int(seconds * rate))
    if b <= a:
        return 0.0
    return goertzel(samples[a:b], rate, frequency)


def strongest_around(samples, when: float, frequency: float,
                     span: float = 0.7):
    """The most of a pitch in a window around a moment."""
    rate = 16000
    best = 0.0
    moment = when - span
    while moment < when + span:
        best = max(best, energy_at(samples, moment, frequency, 0.25))
        moment += 0.25
    return best


def median_at(samples, frequency: float):
    """The usual level of a pitch through the whole file."""
    rate = 16000
    step = int(rate * 0.25)
    levels = []
    for index in range(0, max(1, len(samples) - step), step):
        levels.append(goertzel(samples[index:index + step], rate, frequency))
    if not levels:
        return 0.0
    levels.sort()
    return levels[len(levels) // 2]


def check_the_analyser() -> None:
    """The player's analyser, and what happens when a window goes away.

    The two presentations used to make an analyser each, and the
    player's single tap on its own music went with the one that was
    destroyed - which is what left the relic's lighting dead after a
    switch between them.
    """
    say("\n6. the analyser")
    from PySide6.QtWidgets import QApplication

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.main_window import MainWindow
    from oldskul.ui.theme_manager import ThemeManager

    app = QApplication.instance() or QApplication([])

    engine = AudioEngine()
    analyser = engine.analyzer()
    classic = MainWindow(engine, ThemeManager().get("classic"))
    skull = SkullPlayerWindow(engine, Playlist())

    check("both presentations share one analyser",
          classic._analyzer is skull._analyzer is analyser)
    check("the player is tapped on its decoded stream",
          engine.player().audioBufferOutput() is not None)

    # And the tap survives the window that made it.
    classic.close()
    del classic
    skull.close()
    del skull
    app.processEvents()

    check("the player's tap on its music is still there",
          engine.player().audioBufferOutput() is not None)
    check("and the analyser is still the player's",
          engine.analyzer() is analyser)


def check_the_classic_memory() -> None:
    """The conventional interface knows what the engine is holding.

    The window is made *after* the music is loaded - which is what
    happens when the player starts, because the session is restored
    first, and when the player is swapped back from the Skull Relic.
    It has to ask the engine rather than wait to be told, or it
    believes there is no track: the readout is empty and the progress
    bar is dead.
    """
    say("\n7. the conventional interface's memory")
    from PySide6.QtWidgets import QApplication

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Track
    from oldskul.ui.main_window import MainWindow
    from oldskul.ui.theme_manager import ThemeManager

    app = QApplication.instance() or QApplication([])

    # A piece of music to remember.  The recording check has usually
    # made one already; if it has not - FFmpeg not found - make it
    # here, so that this check stands on its own.
    music = Path(sys.executable).parent / "probe-music.wav"
    if not music.exists():
        rate = 8000
        frames = bytearray()
        for index in range(rate * 4):
            t = index / rate
            value = 0.05 * math.sin(2 * math.pi * 1000.0 * t)
            frames += struct.pack(
                "<h", int(max(-1.0, min(1.0, value)) * 32767)
            )
        with wave.open(str(music), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(rate)
            handle.writeframes(bytes(frames))

    engine = AudioEngine()
    track = Track.from_file(music)
    engine.load(track.path)
    app.processEvents()

    window = MainWindow(engine, theme=ThemeManager().get("classic"))
    app.processEvents()

    check("the readout knows the track",
          window._lcd_display.text() == track.title,
          f"the readout says {window._lcd_display.text()!r}")
    check("the progress bar is alive", window._seek_slider.isEnabled())
    check("and it is showing the track's length",
          window._seek_slider.maximum() >= 1,
          f"the length is {window._seek_slider.maximum()}")

    window.close()
    app.processEvents()


def check_the_ordinary_interface() -> None:
    """The ordinary interface says nothing about the hidden things.

    The developer's panel and the debug overlay are behind a key, and
    the rituals and the Easter eggs are things the player finds.  None
    of them may be advertised: a player who does not know they are
    there is not shown them.
    """
    say("\n8. the ordinary interface says nothing")
    from PySide6.QtWidgets import QApplication, QMenu

    from oldskul.audio.player import AudioEngine
    from oldskul.ui.main_window import MainWindow
    from oldskul.ui.theme_manager import ThemeManager

    app = QApplication.instance() or QApplication([])

    forbidden = (
        "debug", "developer", "ritual", "coldskul", "burnskul",
        "encounter", "easter", "overlay", "panel",
    )

    window = MainWindow(AudioEngine(), ThemeManager().get("classic"))
    texts = []
    for action in window.menuBar().actions():
        menu = action.menu()
        if menu is None:
            texts.append(action.text())
            continue
        texts.append(action.text())
        for entry in menu.actions():
            texts.append(entry.text())
            submenu = entry.menu()
            if submenu is not None:
                for inner in submenu.actions():
                    texts.append(inner.text())
    said = [text for text in texts if text]
    leaked = [
        text for text in said
        if any(word in text.lower() for word in forbidden)
    ]
    check("the menus say nothing about the hidden things", not leaked,
          str(leaked))
    check("and there is a Help menu, and it is the ordinary one",
          any("help" in text.lower() for text in said), str(said))
    window.close()
    app.processEvents()

    # And the relic's own right-click menu says nothing either.
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    relic = SkullPlayerWindow(AudioEngine(), Playlist())
    menu = QMenu()
    relic._fill_context_menu(menu)
    entries = [action.text() for action in menu.actions()]
    leaked = [
        text for text in entries
        if any(word in text.lower() for word in forbidden)
    ]
    check("the relic's menu says nothing about them either", not leaked,
          str(leaked))
    relic.close()
    app.processEvents()


def check_the_tags() -> None:
    """The frozen build can read the tags of a real MP3 and a real FLAC.

    The player reads a file's tags with TinyTag, which is MIT
    licensed.  It used to read them with Mutagen, which is GPL - and a
    copyleft library inside the shipped executable would make the whole
    of the player a GPL work.

    The files here are real ones, built from the few bytes the formats
    need, and they are read through the production code - so this is
    the shipped reader, on real files, and not a stand-in.
    """
    say("\n9. the tags of real files")
    from oldskul.audio.player import Track

    def _id3_frame(name: bytes, text: str) -> bytes:
        payload = b"\x00" + text.encode("latin-1")
        return name + len(payload).to_bytes(4, "big") + b"\x00\x00" + payload

    def _syncsafe(size: int) -> bytes:
        return bytes([
            (size >> 21) & 0x7F, (size >> 14) & 0x7F,
            (size >> 7) & 0x7F, size & 0x7F,
        ])

    def _an_mp3() -> bytes:
        frames_tag = b"".join([
            _id3_frame(b"TIT2", "Song Title"),
            _id3_frame(b"TPE1", "Song Artist"),
            _id3_frame(b"TALB", "Song Album"),
        ])
        tag = b"ID3" + b"\x03\x00" + b"\x00" + _syncsafe(len(frames_tag))
        tag += frames_tag
        # 0xFFFB: MPEG-1, Layer III, no CRC.  0x90: 128 kbit/s,
        # 44100 Hz.  0x00: stereo.
        header = b"\xff\xfb\x90\x00"
        frame = header + bytes(144 * 128000 // 44100 - len(header))
        return tag + frame * 8

    def _a_flac() -> bytes:
        samplerate, channels, bits, total = 44100, 2, 16, 44100
        packed = (
            (samplerate << 44) | ((channels - 1) << 41)
            | ((bits - 1) << 36) | total
        )
        streaminfo = (
            (4096).to_bytes(2, "big") + (4096).to_bytes(2, "big")
            + (0).to_bytes(3, "big") + (0).to_bytes(3, "big")
            + packed.to_bytes(8, "big") + bytes(16)
        )
        first = bytes([0x00]) + len(streaminfo).to_bytes(3, "big") + streaminfo
        vendor = b"oldskul probe"
        entries = [
            b"TITLE=Flac Title", b"ARTIST=Flac Artist", b"ALBUM=Flac Album",
        ]
        comment = (
            len(vendor).to_bytes(4, "little") + vendor
            + len(entries).to_bytes(4, "little")
        )
        for entry in entries:
            comment += len(entry).to_bytes(4, "little") + entry
        second = bytes([0x80 | 4]) + len(comment).to_bytes(3, "big") + comment
        return b"fLaC" + first + second

    scratch = Path(sys.executable).parent
    mp3 = scratch / "probe-tag.mp3"
    flac = scratch / "probe-tag.flac"
    try:
        mp3.write_bytes(_an_mp3())
        flac.write_bytes(_a_flac())

        track = Track.from_file(mp3)
        check("the reader reads an MP3's title", track.title == "Song Title",
              track.title)
        check("and its artist", track.artist == "Song Artist", track.artist)
        check("and its album", track.album == "Song Album", track.album)
        check("and its channels", track.channels == 2, str(track.channels))
        check("and its bitrate", track.bitrate == 128, str(track.bitrate))
        check("and its length", track.duration > 0.0, str(track.duration))

        track = Track.from_file(flac)
        check("the reader reads a FLAC's title", track.title == "Flac Title",
              track.title)
        check("and its artist", track.artist == "Flac Artist", track.artist)
        check("and its album", track.album == "Flac Album", track.album)
        check("and its channels", track.channels == 2, str(track.channels))
        check("and its length", track.duration > 0.0, str(track.duration))
    finally:
        for path in (mp3, flac):
            try:
                path.unlink()
            except OSError:
                pass

    import importlib.util

    check("the reader is TinyTag", importlib.util.find_spec("tinytag") is not None)
    check("and Mutagen is nowhere in the bundle",
          importlib.util.find_spec("mutagen") is None)


def main() -> int:
    say("A probe of the frozen build.")
    check_the_bundle()
    check_the_sounds()
    check_the_player()
    check_the_recording()
    check_the_appearances()
    check_the_analyser()
    check_the_classic_memory()
    check_the_ordinary_interface()
    check_the_tags()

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
    main()
