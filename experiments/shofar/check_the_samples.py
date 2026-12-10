"""Measure the shofar samples, and the bronze bell beside them.

    python experiments/shofar/check_the_samples.py

The horn is measured for the things a horn can go wrong with when it
is tuned: the pitch, the attack (which is slow, and gets slower when
the sound is stretched), the harmonics (a horn is a harmonic tone -
one, two, three - and that is what has to survive), the level, and
the ends of the file.
"""

from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BELL = HERE.parent / "bronze-bell"
SOURCE = HERE / "source" / "shofar_master_second_call.wav"

RATE = 8000

NOTES = (
    (1, "g4", 392.00),
    (2, "c4", 261.63),
    (3, "d5", 587.33),
    (4, "e5", 659.26),
    (5, "c5", 523.25),
    (6, "a4", 440.00),
    (7, "f4", 349.23),
)

VARIANTS = ("responsive", "resonant")


def read(path: Path) -> tuple[np.ndarray, int]:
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
    else:
        raise ValueError(width)
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def cents_error(measured: float, wanted: float) -> float:
    if measured <= 0:
        return 999.0
    return 1200 * math.log2(measured / wanted)


def fundamental(samples: np.ndarray, rate: int) -> float:
    """The lowest strong partial of a tone."""
    chunk = samples
    if len(chunk) < 1024:
        return 0.0
    window = np.hanning(len(chunk))
    spectrum = np.abs(np.fft.rfft(chunk * window))
    frequencies = np.fft.rfftfreq(len(chunk), 1 / rate)
    band = (frequencies > 80) & (frequencies < 2000)
    if not band.any():
        return 0.0
    where = frequencies[band]
    strength = spectrum[band]
    index = int(np.argmax(strength))
    return float(where[index])


def harmonics(samples: np.ndarray, rate: int, base: float) -> list[float]:
    """How strong the second and third partials are against the first.

    A horn is a harmonic tone: its partials are at one, two and three
    times its note.  That is the character, and it is what a pitch
    shift has to leave alone.
    """
    chunk = samples
    window = np.hanning(len(chunk))
    spectrum = np.abs(np.fft.rfft(chunk * window))
    frequencies = np.fft.rfftfreq(len(chunk), 1 / rate)
    resolution = frequencies[1] - frequencies[0]

    def strength_at(frequency: float) -> float:
        centre = int(round(frequency / resolution))
        half = max(1, int(round(8.0 / resolution)))
        if centre - half < 0 or centre + half >= len(spectrum):
            return 0.0
        return float(spectrum[centre - half:centre + half].max())

    first = strength_at(base)
    if first <= 0:
        return [0.0, 0.0]
    return [
        strength_at(base * 2) / first,
        strength_at(base * 3) / first,
    ]


def rise_time(samples: np.ndarray, rate: int) -> float:
    """How long the sound takes to reach nine tenths of its level.

    A horn's attack is slow, and that is its character.  But a slow
    attack that has been stretched by a pitch shift is a slow attack
    that feels late, and that is what this measures.
    """
    if len(samples) < 64:
        return 0.0
    window = max(1, rate // 200)
    levels = np.sqrt(np.convolve(
        samples ** 2, np.ones(window) / window, mode="same"
    ))
    peak = float(np.max(levels))
    if peak <= 0:
        return 0.0
    reached = np.argmax(levels >= peak * 0.9)
    return reached / rate * 1000.0


def ends(samples: np.ndarray) -> tuple[float, float, float, float]:
    """The first and last samples, and the steps into and out of them."""
    if len(samples) < 4:
        return 0.0, 0.0, 0.0, 0.0
    front = float(np.max(np.abs(np.diff(samples[:64]))))
    back = float(np.max(np.abs(np.diff(samples[-64:]))))
    return float(abs(samples[0])), float(abs(samples[-1])), front, back


def report(label: str, folder: Path, base: float, source_harmonics) -> None:
    print(f"\n=== the {label} variant")
    print(f"{'jaw':>3} {'note':>5} {'wanted':>8} {'measured':>9} {'cents':>7} "
          f"{'2nd':>6} {'3rd':>6} {'rise':>7} {'rms':>6} {'peak':>6} "
          f"{'first':>7} {'last':>7}")
    worst_cents = 0.0
    for position, slug, wanted in NOTES:
        path = folder / f"{position}-{slug}.wav"
        if not path.is_file():
            print(f"{position:>3} {slug}: MISSING")
            continue
        samples, rate = read(path)
        measured = fundamental(samples, rate)
        error = cents_error(measured, wanted)
        second, third = harmonics(samples, rate, wanted)
        rise = rise_time(samples, rate)
        rms = float(np.sqrt(np.mean(samples ** 2)))
        peak = float(np.max(np.abs(samples)))
        first, last, _, _ = ends(samples)
        worst_cents = max(worst_cents, abs(error))
        print(f"{position:>3} {slug:>5} {wanted:>8.2f} {measured:>9.2f} "
              f"{error:>+7.1f} {second:>6.3f} {third:>6.3f} {rise:>6.0f}m "
              f"{rms:>6.3f} {peak:>6.3f} {first:>7.4f} {last:>7.4f}")
    print(f"  the worst pitch error: {worst_cents:.1f} cents")
    print(f"  the horn's own partials: 2nd {source_harmonics[0]:.3f}, "
          f"3rd {source_harmonics[1]:.3f}")


def main() -> int:
    # The horn's own character, as the yardstick.
    source, rate = read(SOURCE)
    base = fundamental(source[int(0.4 * 44100):int(0.9 * 44100)], 44100)
    source_harmonics = harmonics(source[int(0.4 * 44100):int(0.9 * 44100)],
                                 44100, base)
    print(f"the horn: {base:.2f} Hz, "
          f"the 2nd partial {source_harmonics[0]:.3f} of the first, "
          f"the 3rd {source_harmonics[1]:.3f}")
    print(f"  its own rise: {rise_time(source[:int(0.5 * 44100)], 44100):.0f} ms")

    for variant in VARIANTS:
        report(variant, HERE / f"notes-{variant}", 0.0, source_harmonics)

    # The bell, for the comparison.
    print("\n=== the bronze bell, for comparison")
    for position, slug, wanted in NOTES:
        path = BELL / "notes" / f"{position}-{slug}.wav"
        samples, rate = read(path)
        measured = fundamental(samples, rate)
        rise = rise_time(samples, rate)
        rms = float(np.sqrt(np.mean(samples ** 2)))
        print(f"{position:>3} {slug:>5} {wanted:>8.2f} {measured:>9.2f} "
              f"{cents_error(measured, wanted):>+7.1f}          "
              f"{rise:>6.0f}m {rms:>6.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
