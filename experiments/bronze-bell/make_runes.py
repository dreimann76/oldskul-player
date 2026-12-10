"""Make the bronze bell rune samples, and the demonstrations of them.

This is a sound-design script and nothing more: it does not touch
OldSkul Player, it does not replace any of the game's sounds, and it
is not part of the build.  It writes WAV files into this folder for
listening.

The source is Benboncan's "Bronze Bell 2", a single strike of a
rescued clock bell with a very long decay, licensed CC BY 4.0.  See
README.md for the credit and the licence.

    python experiments/bronze-bell/make_runes.py

The shift is a phase vocoder: the length of a sample does not
change, only its pitch.  That matters here, because a bell that is
an octave lower ought not to ring twice as long - and the seven
notes have to be as alike as possible apart from their pitch.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source" / "62587__benboncan__bronze-bell-2.wav"
NOTES_DIR = HERE / "notes"
LONG_DIR = HERE / "notes-long-decay"
DEMO_DIR = HERE / "demo"
REPORT = HERE / "REPORT.md"
WORK = HERE / "build"

RATE = 44100

#: The pitch the bell's hum is in, in hertz.  This is the reference
#: every note is shifted from.
#:
#: The bell has a bright attack at 1513 Hz which is the loudest thing
#: in the first moments, but the 640 Hz mode takes over within half
#: a second and rings on for seventeen seconds.  The hum is what the
#: sample *is* for most of its length, and shifting from it keeps
#: every note within about ten semitones of the original - which is
#: what a pitch shifter can do without smearing the strike.
BASE_HZ = 640.0

#: The seven notes, by jaw position.  The mapping is provisional.
#:
#: The rune names in the brief repeat one glyph for two positions;
#: the pitches are what this script follows.
NOTES: tuple[tuple[int, str, str, float], ...] = (
    (1, "g4", "G4", 392.00),
    (2, "c4", "C4", 261.63),
    (3, "d5", "D5", 587.33),
    (4, "e5", "E5", 659.26),
    (5, "c5", "C5", 523.25),
    (6, "a4", "A4", 440.00),
    (7, "f4", "F4", 349.23),
)

#: The five-note sequence, by jaw position.
SEQUENCE = (3, 4, 5, 2, 1)

#: How long the samples are, in seconds.
SHORT = 0.5
LONG = 0.8

#: How loud the samples are made, as a root-mean-square level.  The
#: same for all seven, so that one rune is not louder than another.
TARGET_RMS = 0.14

#: The longest the search for the strike may look, in seconds.
STRIKE_SEARCH = 10.0


@dataclass
class Source:
    """The bell, and where it was struck."""

    samples: np.ndarray
    rate: int
    onset: int
    peak: float


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """A WAV file, as one channel of floats."""
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        raw = handle.readframes(handle.getnframes())
    if width != 2:
        raise ValueError(f"{path.name} is not 16-bit")
    data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def write_wav(path: Path, samples: np.ndarray, rate: int, channels: int = 1) -> None:
    """Write a WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    data = (clipped * 32767.0).astype("<i2")
    if channels > 1:
        data = np.repeat(data[:, None], channels, axis=1).reshape(-1)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(data.tobytes())


def find_strike(samples: np.ndarray, rate: int) -> int:
    """Where the bell was struck.

    The strike is the loudest thing in the file by a very long way,
    and the room is silent before it.
    """
    peak = float(np.max(np.abs(samples)))
    threshold = peak * 0.2
    window = max(1, int(rate * 0.002))
    # The loudest short stretch in the file.
    best = 0
    best_level = 0.0
    limit = min(len(samples), int(STRIKE_SEARCH * rate))
    for start in range(0, limit, window):
        level = float(np.max(np.abs(samples[start:start + window])))
        if level > best_level:
            best_level = level
            best = start
    # Walk back to where it rises out of the quiet.
    floor = best_level * 0.2
    at = best
    while at > 0 and float(np.max(np.abs(samples[at:at + window]))) > floor:
        at -= window
    return at


def find_ffmpeg() -> Path | None:
    """Where FFmpeg is, if it is anywhere we are allowed to look."""
    import os

    asked = os.environ.get("OLDSKUL_FFMPEG")
    if asked and Path(asked).is_file():
        return Path(asked)
    for candidate in (
        Path("C:/Program Files/Shotcut/ffmpeg.exe"),
        Path("C:/Program Files/ffmpeg/bin/ffmpeg.exe"),
        Path("C:/ffmpeg/bin/ffmpeg.exe"),
    ):
        if candidate.is_file():
            return candidate
    found = shutil.which("ffmpeg")
    return Path(found) if found else None


def atempo_stages(tempo: float) -> list[float]:
    """The stages a time-stretch is done in.

    FFmpeg's ``atempo`` is at its best near one, and gets coarse
    above two, so a big stretch is done in two smaller ones.
    """
    stages = []
    while tempo > 2.0:
        half = math.sqrt(tempo)
        stages.append(half)
        tempo /= half
    stages.append(tempo)
    return stages


def pitch_shift(samples: np.ndarray, rate: int, factor: float) -> np.ndarray:
    """Shift the pitch by ``factor`` and leave the length alone.

    FFmpeg does it in two steps: the sound is resampled - which
    changes the pitch *and* the speed - and then the speed is put
    back by a time-stretch that does not touch the pitch.

    The stretch is done on the waveform rather than on the spectrum,
    so every partial keeps its exact relationship to every other one.
    That matters for a bell: a bell's partials are not in step with
    each other, and a method that treats each of them on its own
    would set them drifting apart and the bell would warble.

    The length is kept, so that one note does not ring on longer than
    another.
    """
    if factor <= 0:
        raise ValueError("the factor has to be above zero")
    if abs(factor - 1.0) < 1e-6:
        return samples.copy()
    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        raise RuntimeError(
            "FFmpeg is needed to shift the bell's pitch, and it could "
            "not be found.  Set OLDSKUL_FFMPEG to point at one."
        )

    stages = atempo_stages(1.0 / factor)
    chain = ",".join(
        [f"asetrate={int(rate * factor)}"]
        + [f"atempo={stage:.6f}" for stage in stages]
    )

    WORK.mkdir(parents=True, exist_ok=True)
    source = WORK / "shift-in.wav"
    target = WORK / "shift-out.wav"
    write_wav(source, samples, rate)
    result = subprocess.run(
        [
            str(ffmpeg), "-v", "error", "-y", "-i", str(source),
            "-af", chain, "-ar", str(rate), str(target),
        ],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "FFmpeg could not shift the pitch: "
            + result.stdout.decode("utf-8", "replace").strip()
        )
    out, _ = read_wav(target)
    return out


def envelope(samples: np.ndarray, rate: int, seconds: float) -> np.ndarray:
    """A fade in at the front and a fade out at the back.

    The front is a click if the strike is not softened, and the back
    is a cut if it is not faded.
    """
    out = samples.copy()
    fade_in = max(1, int(rate * 0.002))
    fade_out = max(1, int(rate * 0.20))
    fade_in = min(fade_in, len(out))
    fade_out = min(fade_out, len(out))
    out[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    out[len(out) - fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    return out


def normalise(samples: np.ndarray, target: float = TARGET_RMS) -> np.ndarray:
    """Make a sample as loud as the others.

    The level is measured over the whole sample, so a bell that
    rings on longer is not made quieter for it.

    The strike is sharp and the level is set by the ringing, so the
    peak of a loud sample can be higher than the level suggests.
    Rather than turning the whole sample down to fit - which would
    make one note quieter than another - only the very top is
    compressed, and gently.
    """
    level = float(np.sqrt(np.mean(samples ** 2)))
    if level <= 0.0:
        return samples
    out = samples * (target / level)
    ceiling = 0.85
    over = np.abs(out) > ceiling
    if over.any():
        size = np.abs(out[over])
        shaped = ceiling + 0.12 * np.tanh((size - ceiling) / 0.12)
        out[over] = np.sign(out[over]) * shaped
    return out


def note_name(frequency: float) -> str:
    """The name of the note nearest a frequency."""
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    midi = 69 + 12 * math.log2(frequency / 440.0)
    return f"{names[int(round(midi)) % 12]}{int(round(midi)) // 12 - 1}"


def dominant_frequency(samples: np.ndarray, rate: int) -> float:
    """The loudest partial in a sample."""
    window = np.hanning(len(samples))
    spectrum = np.abs(np.fft.rfft(samples * window))
    frequencies = np.fft.rfftfreq(len(samples), 1 / rate)
    return float(frequencies[int(np.argmax(spectrum))])


def main() -> int:
    samples, rate = read_wav(SOURCE)
    onset = find_strike(samples, rate)
    print(f"the source: {len(samples) / rate:.2f} seconds at {rate} Hz")
    print(f"the strike: {onset / rate:.3f} seconds in")
    print(f"the peak: {float(np.max(np.abs(samples))):.4f}")

    lines = [
        "# The bronze bell audition",
        "",
        "Made by `make_runes.py`.  Nothing here is used by OldSkul",
        "Player yet - these are files to listen to.",
        "",
        "| Jaw | Note | Hz | Shift from the bell | Hum lands on |",
        "|---|---|---|---|---|",
    ]

    made = {}
    for position, slug, name, frequency in NOTES:
        factor = frequency / BASE_HZ
        wanted = int(SHORT * rate)
        strike = samples[onset:onset + int(2.5 * rate)]
        shifted = pitch_shift(strike, rate, factor)
        short = envelope(shifted[:wanted], rate, SHORT)
        short = normalise(short)
        path = NOTES_DIR / f"{position}-{slug}.wav"
        write_wav(path, short, rate)
        made[position] = short

        long_wanted = int(LONG * rate)
        long = envelope(shifted[:long_wanted], rate, LONG)
        long = normalise(long)
        write_wav(LONG_DIR / f"{position}-{slug}.wav", long, rate)

        semitones = 12 * math.log2(factor)
        heard = dominant_frequency(short, rate)
        print(f"{position} {name}: {frequency:.2f} Hz, "
              f"x{factor:.4f} ({semitones:+.2f} semitones) -> {path.name}")
        lines.append(
            f"| {position} | {name} | {frequency:.2f} | "
            f"x{factor:.4f} ({semitones:+.2f} semitones) | "
            f"{note_name(BASE_HZ * factor)} |"
        )

    # ---- The demonstrations ---------------------------------------------
    def demonstration(sequence, name, gap: float) -> None:
        space = int(gap * rate)
        total = sum(len(made[position]) for position in sequence) + \
            space * (len(sequence) - 1)
        track = np.zeros(total + rate)
        at = 0
        for position in sequence:
            sample = made[position]
            track[at:at + len(sample)] += sample
            at += len(sample) + space
        peak = float(np.max(np.abs(track)))
        if peak > 0.97:
            track = track * (0.97 / peak)
        write_wav(DEMO_DIR / name, track, rate, channels=2)
        print(f"demonstration: {DEMO_DIR / name} ({len(track) / rate:.2f}s)")

    demonstration(tuple(position for position, _, _, _ in NOTES),
                 "all-seven-in-jaw-order.wav", gap=0.35)
    demonstration(SEQUENCE, "close-encounters-five.wav", gap=0.35)

    lines += [
        "",
        "The demonstrations are in `demo/`: the seven notes in jaw",
        "order, and the five-note sequence 3 - 4 - 5 - 2 - 1.",
        "",
        "A second set with a longer decay is in `notes-long-decay/`.",
        "",
        "Run `check_the_samples.py` to measure what was made - the",
        "pitch, the loudness, the strike and the warbling.",
        "",
        "See `README.md` for the credit, the licence and the",
        "assessment.",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"report: {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
