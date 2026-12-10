"""Capture the two faces of the player, for the README.

    .\\.venv\\Scripts\\python.exe scripts\\capture_the_two_faces.py

The two pictures are the ones a visitor to the repository should see
first: the conventional interface, and the Skull Relic.

The music in them is made here and now - a chord of three notes, and
the same chord under other names.  It is not a recording of anybody's,
and it is not the player's own music either.  The relic is lit by the
analyser of that same tone, so the pictures show the real thing doing
what it does with music.

If FFmpeg is on the machine the tone is written as an MP3 with tags,
so that the readout shows a title rather than a file name; without it
the tone is written as a WAV and the readout shows the file's name.

Nothing is shown on the desktop: the windows are built, laid out and
drawn into a picture, and never put in front of anybody.
"""

from __future__ import annotations

import math
import os
import struct
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

os.environ.pop("QT_QPA_PLATFORM", None)      # the real font database
os.environ.setdefault("OLDSKUL_SILENT", "1")  # and no sound
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

#: Where the pictures go.
OUT = Path(__file__).resolve().parents[1] / "docs" / "images" / "public"

#: The chord, and the names the four pieces are given.
CHORD = (220.0, 277.18, 329.63)
TRACKS = (
    ("A Sample Track", "OldSkul Player", "Screenshots"),
    ("Another Sample", "OldSkul Player", "Screenshots"),
    ("Third Sample", "OldSkul Player", "Screenshots"),
    ("Fourth Sample", "OldSkul Player", "Screenshots"),
)
SECONDS = 6
RATE = 44100


def _a_tone(path: Path, notes=CHORD) -> Path:
    """A short piece of music, written as a WAV file."""
    frames = bytearray()
    for index in range(RATE * SECONDS):
        t = index / RATE
        # A slow swell, so that the picture shows the level moving.
        swell = 0.5 - 0.5 * math.cos(2 * math.pi * t / SECONDS)
        value = sum(math.sin(2 * math.pi * note * t) for note in notes)
        value = value / len(notes) * swell * 0.6
        frames += struct.pack("<h", int(max(-1.0, min(1.0, value)) * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(bytes(frames))
    return path


def _as_mp3(wav: Path, mp3: Path, title: str, artist: str, album: str) -> Path | None:
    """The tone as an MP3 with tags, if FFmpeg is on the machine."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from oldskul.skull.recording import find_ffmpeg

        ffmpeg = find_ffmpeg()
    except Exception:
        ffmpeg = None
    if ffmpeg is None:
        return None
    result = subprocess.run(
        [str(ffmpeg), "-v", "error", "-y", "-i", str(wav),
         "-metadata", f"title={title}",
         "-metadata", f"artist={artist}",
         "-metadata", f"album={album}",
         "-id3v2_version", "3", str(mp3)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
    )
    return mp3 if result.returncode == 0 and mp3.is_file() else None


def _settle(app, seconds: float = 0.4) -> None:
    """Let the window catch up with what has changed."""
    deadline = seconds
    while deadline > 0:
        app.processEvents()
        deadline -= 0.02


def main() -> int:
    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine, Track
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.main_window import MainWindow
    from oldskul.ui.theme_manager import ThemeManager

    OUT.mkdir(parents=True, exist_ok=True)
    print("the pictures are written to", OUT.resolve())

    scratch = Path(tempfile.mkdtemp(prefix="oldskul-faces-"))
    tracks: list[Track] = []
    for index, (title, artist, album) in enumerate(TRACKS):
        wav = _a_tone(scratch / f"{index}.wav")
        mp3 = _as_mp3(wav, scratch / f"{index}.mp3", title, artist, album)
        tracks.append(Track.from_file(mp3 or wav))
    print(f"  the music: {', '.join(t.title for t in tracks)}")

    # The analyser is attached **before** the music starts: the tap
    # takes the decoded audio, and a tap attached after the fact would
    # hear nothing at all.
    engine = AudioEngine()
    analyzer = engine.analyzer()
    engine.load(tracks[0].path)
    engine.play()

    playlist = Playlist()
    playlist.extend(tracks)

    # ---- The conventional interface --------------------------------------
    window = MainWindow(engine, theme=ThemeManager().get("classic"),
                         playlist=playlist)
    window.setAttribute(Qt.WA_DontShowOnScreen, True)
    window.show()

    # Wait for a frame in which the music is loud enough to show: the
    # tone swells, and a picture taken in the quiet of it would have
    # an empty visualiser in it.
    loudest = 0.0
    for _ in range(600):
        app.processEvents()
        bins = analyzer.bins()
        loudest = max(loudest, max(bins) if bins else 0.0)
        if loudest >= 0.85:
            break
        time.sleep(0.02)
    _settle(app, 0.3)
    print(f"  the analyser: fft={analyzer.is_fft_active()} "
          f"loudest={loudest:.2f}")

    picture = window.grab()
    path = OUT / "classic.png"
    picture.save(str(path))
    print(f"  classic.png   {picture.width()}x{picture.height()}")

    window.close()
    app.processEvents()

    # ---- The Skull Relic --------------------------------------------------
    relic = SkullPlayerWindow(engine, playlist, theme=ThemeManager().get("classic"))
    relic.setAttribute(Qt.WA_DontShowOnScreen, True)
    relic.show()
    app.processEvents()

    # The relic is lit by the analyser of the tone, so the picture is
    # the real thing and not a drawing of it.
    bands = list(analyzer.bins())
    if not any(bands):
        # Nothing was decoded - fall back to a shape that shows the
        # picture rather than an empty eye.
        bands = [0.2, 0.5, 0.8, 0.6, 0.35, 0.15, 0.05]
    relic.set_spectrum(bands)
    relic.set_channel_levels([0.7, 0.6])
    _settle(app, 1.0)

    picture = relic.grab()
    path = OUT / "relic.png"
    picture.save(str(path))
    print(f"  relic.png   {picture.width()}x{picture.height()}")

    relic.close()
    app.processEvents()
    engine.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
