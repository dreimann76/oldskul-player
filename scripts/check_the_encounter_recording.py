"""Look at what a Third Encounter recording actually contains.

    python scripts/check_the_encounter_recording.py <recording> [track]

A recording of the encounter is only worth keeping if the sound in it
is the sound that was heard: the music fading out, the relic's voice,
the shofars of the demonstration, the bells of the answers, and the
music coming back where it left off.

**The stream's metadata says nothing about any of that.**  An audio
stream that is the right length can be silent from end to end.  So the
file is decoded and the samples are looked at.

The music and the voice are *found* rather than assumed: each one is
correlated against the whole of the file it should have come from, and
the place where the two agree best is where it is.  The agreement is
then reported, because "the voice is in the recording" is worth
nothing without saying how clearly it is there.

A few milliseconds of delay is expected - the recorder's own filters
delay the sound a little - and the search for the best place allows
for it.

Nothing here touches the desktop or plays anything: the file is read.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

FFMPEG = Path("C:/Program Files/Shotcut/ffmpeg.exe")

#: The rate the samples are read at.  Low, because the correlation and
#: the levels do not need more than this.
RATE = 8000

#: How long a window is, in seconds, when the levels are looked at.
WINDOW = 0.25

#: How quiet a window has to be to count as silence, in decibels.
SILENCE = -45.0

#: How long the piece of sound that is searched for is, in seconds.
PIECE = 1.0


def decode(path: Path, start: float = 0.0, length: float | None = None) -> np.ndarray:
    """The samples of a file, as floats between -1 and 1."""
    if not FFMPEG.is_file():
        raise SystemExit(f"FFmpeg is not there: {FFMPEG}")
    command = [
        str(FFMPEG), "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.3f}", "-i", str(path), "-vn",
        "-ac", "1", "-ar", str(RATE),
    ]
    if length is not None:
        command += ["-t", f"{length:.3f}"]
    command += ["-f", "s16le", "-"]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise SystemExit(
            f"{path} could not be decoded: "
            f"{result.stderr.decode('utf-8', 'replace').strip()}"
        )
    data = np.frombuffer(result.stdout[: len(result.stdout) // 2 * 2], dtype="<i2")
    return data.astype(np.float64) / 32768.0


def envelope(samples: np.ndarray, window: float = WINDOW) -> list[tuple[float, float]]:
    """The level of the sound, in windows, as (the second, the decibels)."""
    size = int(RATE * window)
    count = len(samples) // size
    if count == 0:
        return []
    blocks = samples[: count * size].reshape(count, size)
    rms = np.sqrt(np.mean(blocks * blocks, axis=1))
    with np.errstate(divide="ignore"):
        decibels = 20 * np.log10(np.where(rms > 0, rms, 1e-9))
    return [(index * window, float(value)) for index, value in enumerate(decibels)]


def agreement(left: np.ndarray, right: np.ndarray) -> float:
    """How well two signals of the same length agree, from -1 to 1."""
    size = min(left.size, right.size)
    if size == 0:
        return 0.0
    a = left[:size]
    b = right[:size]
    a = a - a.mean()
    b = b - b.mean()
    denominator = np.sqrt(float((a * a).sum()) * float((b * b).sum()))
    if denominator <= 0.0:
        return 0.0
    return float((a * b).sum() / denominator)


def find(piece: np.ndarray, whole: np.ndarray) -> tuple[float, float]:
    """Where in ``whole`` the piece of sound came from.

    The whole of the file is correlated against the piece, and the
    place where the two agree best is where the piece is.

    The correlation is **normalised** at every place before the best
    one is chosen.  A plain correlation prefers the loudest part of
    the file - a drum in the middle of a quiet passage can match a
    piece of music worse than the music does and still score higher -
    so the plain answer would be the loudest thing in the track
    rather than the right thing.

    It returns the agreement there, from -1 to 1, and the offset in
    the whole, in seconds.
    """
    if piece.size == 0 or whole.size < piece.size:
        return 0.0, 0.0
    count = whole.size - piece.size + 1
    size = piece.size + whole.size
    blocks = 1 << (size - 1).bit_length()
    spectrum_piece = np.fft.rfft(piece, blocks)
    spectrum_whole = np.fft.rfft(whole, blocks)
    raw = np.fft.irfft(spectrum_whole * np.conj(spectrum_piece), blocks)[:count]

    # The sum and the sum of squares of the piece, and of every window
    # of the whole, so that the correlation can be made into a
    # correlation *coefficient*.
    piece_sum = float(piece.sum())
    piece_squares = float((piece * piece).sum())
    running = np.concatenate(([0.0], np.cumsum(whole)))
    running_squares = np.concatenate(([0.0], np.cumsum(whole * whole)))
    window_sum = running[piece.size : piece.size + count] - running[:count]
    window_squares = (
        running_squares[piece.size : piece.size + count] - running_squares[:count]
    )

    n = float(piece.size)
    covariance = raw - window_sum * piece_sum / n
    whole_var = window_squares - window_sum * window_sum / n
    piece_var = piece_squares - piece_sum * piece_sum / n
    denominator = np.sqrt(np.maximum(whole_var, 0.0) * max(piece_var, 1e-30))
    with np.errstate(divide="ignore", invalid="ignore"):
        scores = np.where(denominator > 0.0, covariance / denominator, 0.0)
    at = int(np.argmax(scores))
    return float(scores[at]), at / RATE


def silences(rows: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The stretches that are quiet enough to be silence."""
    out: list[tuple[float, float]] = []
    inside = False
    begin = 0.0
    for when, level in rows:
        if level < SILENCE and not inside:
            inside = True
            begin = when
        elif level >= SILENCE and inside:
            inside = False
            out.append((begin, when))
    if inside:
        out.append((begin, rows[-1][0] + WINDOW))
    return out


def report(name: str, piece: np.ndarray, whole: np.ndarray) -> float:
    """Where a piece of sound is in a file, and how well it agrees."""
    score, offset = find(piece, whole)
    print(f"   {name} is found at {offset:.2f} s, agreeing at {score:.3f}")
    return score


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    return main_for(sys.argv[1:])


def main_for(argv: list[str]) -> int:
    """The check, with the arguments given."""
    recording = Path(argv[0])
    if not recording.is_file():
        print(f"There is no recording at {recording}")
        return 1
    track = Path(argv[1]) if len(argv) > 1 else None

    from oldskul.skull.rune_sounds import sample_file

    print(f"the recording is {recording}")
    samples = decode(recording)
    length = samples.size / RATE
    print(f"   it is {length:.2f} seconds long")

    rows = envelope(samples)
    print("\nthe quiet stretches in it:")
    for begin, end in silences(rows):
        print(f"   {begin:6.2f} s to {end:6.2f} s   ({end - begin:.2f} s)")

    # ---- The voices ------------------------------------------------------
    print("\nthe relic's voices:")
    for name in ("first_contact", "lost_contact"):
        voice_file = sample_file(name)
        if voice_file is None:
            continue
        voice = decode(voice_file)
        print(f"   {name} is {voice.size / RATE:.2f} s long in the package")
        score = report(f"   {name}", voice[: int(PIECE * RATE)], samples)
        print("      it is in the recording" if score > 0.5
              else "      it is not in the recording")

    # ---- The music -------------------------------------------------------
    if track is not None and track.is_file():
        source = decode(track)
        print(f"\nthe music, against {track.name}:")
        # The piece at the end is the *last* second of the recording,
        # not the first second of the last few: the music fades in
        # when it comes back, and the relic's voice may still be
        # sounding over it.
        windows = (
            (0, int(PIECE * RATE)),
            (max(0, samples.size - int(PIECE * RATE)), samples.size),
        )
        for begin, end in windows:
            piece = samples[begin:end]
            if piece.size < int(0.5 * RATE):
                continue
            score, offset = find(piece, source)
            print(f"   {begin / RATE:6.2f} s to {end / RATE:6.2f} s of the "
                  f"recording agrees at {score:.3f}, "
                  f"from {offset:.2f} s in the track")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
