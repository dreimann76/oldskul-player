"""Make the shofar rune samples, the two variants, and the comparisons.

A sound-design script and nothing more: it does not touch OldSkul
Player, it does not replace any of the game's sounds, and it is not
part of the build.  It writes WAV files into this folder for
listening.

The source is Sauron974's "small shofar" on Freesound, and the
excerpts in ``source/`` are cuts from it.  See README.md for the
credit and the licence.

    python experiments/shofar/make_runes.py

**Two variants**, from the same two seconds of horn:

* **Responsive** - the attack as it is, let go of over the last
  half second in the shape of the natural release.
* **Resonant** - the same attack and the natural release, but with
  more of the horn's sustain left in it.

**The release shape is taken from the supplied gentle excerpt**, not
invented: that excerpt is the master's own first 1.2 s with a gradual
release applied, so the curve can be measured and used as it is.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
NOTES_RESPONSIVE = HERE / "notes-responsive"
NOTES_RESONANT = HERE / "notes-resonant"
DEMO = HERE / "demo"
WORK = HERE / "build"
REPORT = HERE / "REPORT.md"

#: The bell's own audition, for the comparison.
BELL = HERE.parent / "bronze-bell"

RATE = 44100

#: The horn's pitch, in hertz.  The call has three closely spaced
#: lines at 712, 714 and 716 Hz - the beating of a real horn - and
#: this is the middle of them.
HORN_HZ = 714.0

#: The seven notes, by jaw position.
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

#: How long each variant is, in seconds.
RESPONSIVE_SECONDS = 0.9
RESONANT_SECONDS = 1.2

#: Where the natural release begins in the master call, in seconds.
RELEASE_STARTS = 0.30

#: How loud the samples are made.  The same as the bell's, so that the
#: comparison is a fair one.
TARGET_RMS = 0.14

#: The gap between notes in a demonstration, in seconds.  The bell's
#: demonstrations use this.
GAP = 0.35

#: The tighter gap, for the test of overlapping tails.
FAST_GAP = 0.18


@dataclass
class Variant:
    """One shape of the horn."""

    name: str
    seconds: float
    folder: Path


VARIANTS = (
    Variant("responsive", RESPONSIVE_SECONDS, NOTES_RESPONSIVE),
    Variant("resonant", RESONANT_SECONDS, NOTES_RESONANT),
)


# ---- Reading and writing ---------------------------------------------------


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """A WAV file, as one channel of floats, whatever its depth."""
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        raw = handle.readframes(handle.getnframes())
    if width == 3:
        data = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        value = data[:, 0] | (data[:, 1] << 8) | (data[:, 2] << 16)
        value = np.where(value & 0x800000, value - 0x1000000, value)
        data = value.astype(np.float64) / 8388608.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float64) / 2147483648.0
    else:
        raise ValueError(f"{path.name} is {width * 8}-bit")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def write_wav(path: Path, samples: np.ndarray, rate: int,
              channels: int = 1, depth: int = 16) -> None:
    """Write a WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    if depth == 16:
        data = (clipped * 32767.0).astype("<i2")
    elif depth == 32:
        data = (clipped * 2147483647.0).astype("<i4")
    else:
        raise ValueError(depth)
    if channels > 1:
        data = np.repeat(data[:, None], channels, axis=1).reshape(-1)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(depth // 8)
        handle.setframerate(rate)
        handle.writeframes(data.tobytes())


def write_float_wav(path: Path, samples: np.ndarray, rate: int) -> None:
    """A working file, in floats, so nothing is lost on the way."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(4)
        handle.setframerate(rate)
        handle.writeframes((np.clip(samples, -1.0, 1.0) * 2147483647.0)
                          .astype("<i4").tobytes())


# ---- The horn --------------------------------------------------------------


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
    so every harmonic keeps its exact relationship to every other
    one.  A horn is a harmonic tone - its partials are at one, two
    and three times its note - and a spectral method would set them
    drifting apart.
    """
    if factor <= 0:
        raise ValueError("the factor has to be above zero")
    if abs(factor - 1.0) < 1e-6:
        return samples.copy()
    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        raise RuntimeError(
            "FFmpeg is needed to shift the horn's pitch, and it could "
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
    write_float_wav(source, samples, rate)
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


def loudness_lufs(path: Path) -> float:
    """How loud a file is, in LUFS.

    The EBU R128 measure, by FFmpeg's own filter.  This is what a
    listener hears, and it is the only fair way to say whether one
    instrument is louder than the other - the RMS does not know that
    a bell's strike is a spike and a horn's note is a swell.
    """
    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        return 0.0
    result = subprocess.run(
        [str(ffmpeg), "-nostats", "-i", str(path),
         "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120,
    )
    text = result.stdout.decode("utf-8", "replace")
    found = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", text)
    return float(found[-1]) if found else 0.0


def envelope(samples: np.ndarray, window: int) -> np.ndarray:
    """How loud the sound is, moment by moment.

    A moving average of the absolute value, taken with running sums
    so that the ends of the file are not treated differently from the
    middle.
    """
    total = len(samples)
    if total == 0:
        return np.zeros(0)
    running = np.concatenate([[0.0], np.cumsum(np.abs(samples))])
    half = max(1, window // 2)
    index = np.arange(total)
    low = np.clip(index - half, 0, total)
    high = np.clip(index + half, 0, total)
    return (running[high] - running[low]) / np.maximum(high - low, 1)


def release_curve(master: np.ndarray, gentle: np.ndarray, rate: int) -> np.ndarray:
    """The shape of the natural release, measured from the excerpt.

    The gentle excerpt is the master's own first stretch of sound
    with a gradual release applied to it, so the ratio between the
    two - moment by moment - *is* the release.
    """
    length = min(len(master), len(gentle))
    window = max(2, int(rate * 0.02))
    master_env = envelope(master[:length], window)
    gentle_env = envelope(gentle[:length], window)
    curve = np.ones(length)
    safe = master_env > 1e-5
    curve[safe] = gentle_env[safe] / master_env[safe]
    # Where the master is silent the ratio means nothing, and the
    # excerpt is silent there too.
    curve = np.clip(curve, 0.0, 1.0)
    return curve


def apply_release_in_place(samples: np.ndarray, curve: np.ndarray) -> np.ndarray:
    """Let the sound go, with the curve as it is."""
    length = min(len(samples), len(curve))
    out = samples.copy()
    out[:length] *= curve[:length]
    return out


def apply_release(samples: np.ndarray, curve: np.ndarray, rate: int,
                   start: float, seconds: float) -> np.ndarray:
    """Let the sound go over the tail, in the shape of the curve.

    The curve is the shape of the horn's own release.  A shorter
    note lets go sooner, so the shape is squeezed into the time that
    is left - which is what a shorter blow does.
    """
    wanted = int(seconds * rate)
    out = samples[:wanted].copy()
    if len(out) < wanted:
        out = np.pad(out, (0, wanted - len(out)))
    begins = int(start * rate)
    if begins >= len(out):
        return out
    # The shape of the release, from where it begins to the end.
    shape = curve[begins:len(curve)]
    if len(shape) < 2:
        return out
    points = np.linspace(0, len(shape) - 1, len(out) - begins)
    out[begins:] *= np.interp(points, np.arange(len(shape)), shape)
    return out


def finish_edges(samples: np.ndarray, rate: int) -> np.ndarray:
    """Soften the two ends of the sample.

    The horn's own opening is already gentle, but the release is
    measured as an envelope and the very last moment of it does not
    quite reach nothing - so the tail is faded out properly here.
    Without that the file ends on a step, and a step is a click.
    """
    out = samples.copy()
    fade_in = max(1, int(rate * 0.002))
    fade_out = max(1, int(rate * 0.015))
    if len(out) > fade_in + fade_out:
        out[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
        out[len(out) - fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    return out


def normalise(samples: np.ndarray, target: float = TARGET_RMS) -> np.ndarray:
    """Make a sample as loud as the others, without clipping.

    The level is measured over the whole sample.  Where the peak
    would reach full scale it is compressed gently rather than
    cutting off, so that one note is not quieter than another.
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


# ---- Demonstrations --------------------------------------------------------


def sequence(notes: dict, order, gap: float) -> np.ndarray:
    """A run of notes, with a gap between them."""
    rate = RATE
    space = int(gap * rate)
    total = sum(len(notes[position]) for position in order) + \
        space * (len(order) - 1)
    track = np.zeros(total)
    at = 0
    for position in order:
        sample = notes[position]
        track[at:at + len(sample)] += sample
        at += len(sample) + space
    return track


def demonstration(path: Path, track: np.ndarray) -> None:
    """Save a demonstration, quietly enough not to clip."""
    peak = float(np.max(np.abs(track)))
    if peak > 0.97:
        track = track * (0.97 / peak)
    write_wav(path, track, RATE, channels=2)


def main() -> int:
    master, rate = read_wav(SOURCE / "shofar_master_second_call.wav")
    gentle, _ = read_wav(SOURCE / "shofar_gentle_short_1p2s.wav")
    print(f"the master call: {len(master) / rate:.3f} seconds")
    print(f"the gentle excerpt: {len(gentle) / rate:.3f} seconds")

    curve = release_curve(master, gentle, rate)

    # The shape, checked against the excerpt it came from.
    rebuilt = apply_release_in_place(master, curve)[:len(gentle)]
    same = min(len(rebuilt), len(gentle))
    error = float(np.max(np.abs(rebuilt[:same] - gentle[:same])))
    print(f"the release shape reproduces the gentle excerpt to {error:.4f}")

    lines = [
        "# The shofar audition",
        "",
        "Made by `make_runes.py`.  Nothing here is used by OldSkul",
        "Player yet - these are files to listen to.",
        "",
        "| Variant | Jaw | Note | Hz | Shift from the horn |",
        "|---|---|---|---|---|",
    ]

    for variant in VARIANTS:
        print(f"\n--- the {variant.name} variant, "
              f"{variant.seconds:.2f} seconds")
        notes = {}
        for position, slug, name, frequency in NOTES:
            factor = frequency / HORN_HZ
            shifted = pitch_shift(master, rate, factor)
            shaped = apply_release(
                shifted, curve, rate, RELEASE_STARTS, variant.seconds
            )
            sample = normalise(finish_edges(shaped, rate))
            write_wav(variant.folder / f"{position}-{slug}.wav", sample, RATE)
            notes[position] = sample
            semitones = 12 * math.log2(factor)
            print(f"  {position} {name}: {frequency:.2f} Hz, x{factor:.4f} "
                  f"({semitones:+.2f} semitones)")
            lines.append(
                f"| {variant.name} | {position} | {name} | {frequency:.2f} | "
                f"x{factor:.4f} ({semitones:+.2f} semitones) |"
            )
        variant.notes = notes

    # ---- The demonstrations ---------------------------------------------
    bell = {}
    for position, slug, _, _ in NOTES:
        samples, _ = read_wav(BELL / "notes" / f"{position}-{slug}.wav")
        bell[position] = samples

    for variant in VARIANTS:
        demonstration(
            DEMO / f"{variant.name}-all-seven-in-jaw-order.wav",
            sequence(variant.notes, tuple(p for p, _, _, _ in NOTES), GAP),
        )
        demonstration(
            DEMO / f"{variant.name}-close-encounters-five.wav",
            sequence(variant.notes, SEQUENCE, GAP),
        )
        demonstration(
            DEMO / f"{variant.name}-fast-five-overlapping.wav",
            sequence(variant.notes, SEQUENCE, FAST_GAP),
        )
        print(f"\ndemonstrations made for the {variant.name} variant")

    # ---- The comparisons -------------------------------------------------
    order = tuple(p for p, _, _, _ in NOTES)
    pause = int(1.2 * RATE)
    WORK.mkdir(parents=True, exist_ok=True)
    for variant in VARIANTS:
        bell_track = sequence(bell, order, GAP)
        horn_track = sequence(variant.notes, order, GAP)
        together = np.concatenate([
            bell_track, np.zeros(pause), horn_track
        ])
        demonstration(
            DEMO / f"ab-all-seven-bell-then-{variant.name}.wav", together
        )
        bell_five = sequence(bell, SEQUENCE, GAP)
        horn_five = sequence(variant.notes, SEQUENCE, GAP)
        demonstration(
            DEMO / f"ab-close-encounters-bell-then-{variant.name}.wav",
            np.concatenate([bell_five, np.zeros(pause), horn_five]),
        )

        # And again, with the two halves at exactly the same loudness.
        # The two instruments do not have the same shape - the bell
        # is a strike and the horn is a swell - so a comparison at
        # the same RMS is not quite fair.  These are matched on the
        # EBU R128 loudness instead, which is what is heard.
        for label, bell_half, horn_half in (
            ("all-seven", bell_track, horn_track),
            ("close-encounters", bell_five, horn_five),
        ):
            bell_file = WORK / f"{label}-bell.wav"
            horn_file = WORK / f"{label}-horn.wav"
            demonstration(bell_file, bell_half)
            demonstration(horn_file, horn_half)
            bell_lufs = loudness_lufs(bell_file)
            horn_lufs = loudness_lufs(horn_file)
            gain = bell_lufs - horn_lufs
            matched = np.concatenate([
                bell_half, np.zeros(pause), horn_half * (10 ** (gain / 20.0))
            ])
            demonstration(
                DEMO / f"ab-{label}-level-matched-{variant.name}.wav", matched
            )
            print(f"  the {label} comparison: the bell {bell_lufs:.1f} LUFS, "
                  f"the horn {horn_lufs:.1f} LUFS, the horn turned "
                  f"{gain:+.1f} dB to match")
        print(f"comparisons made against the {variant.name} variant")

    lines += [
        "",
        "The demonstrations are in `demo/`: the seven notes in jaw",
        "order, the five-note sequence 3 - 4 - 5 - 2 - 1, a faster",
        "run of the same five, and the comparisons against the",
        "bronze bell - each of them once as it is and once with the",
        "two instruments at exactly the same loudness.",
        "",
        "Run `check_the_samples.py` to measure the notes, and",
        "`check_the_demonstrations.py` to measure the runs.",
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
