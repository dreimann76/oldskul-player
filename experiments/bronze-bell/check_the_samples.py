"""Measure the seven bronze bell samples, so that the assessment of
them is not a guess.

    python experiments/bronze-bell/check_the_samples.py

It looks at four things a pitch shifter can go wrong with:

* **the pitch** - is the bell's hum actually at the note it should be;
* **warbling** - a phase vocoder puts sidebands around every partial,
  and they are heard as a waver;
* **the attack** - a smeared strike does not sound struck;
* **clicks and clipping** - at the edges, and in the level.
"""

from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NOTES_DIR = HERE / "notes"
SOURCE = HERE / "source" / "62587__benboncan__bronze-bell-2.wav"

#: The notes, by jaw position, with the frequency each should be at.
NOTES = (
    (1, "g4", 392.00),
    (2, "c4", 261.63),
    (3, "d5", 587.33),
    (4, "e5", 659.26),
    (5, "c5", 523.25),
    (6, "a4", 440.00),
    (7, "f4", 349.23),
)

#: How far the hum may stray from the note, in cents.
TOLERANCE = 60.0


def read(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        raw = handle.readframes(handle.getnframes())
    data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def hum(samples: np.ndarray, rate: int) -> tuple[float, float]:
    """The bell's hum: the strongest mode in the low part of the range.

    The hum is the mode that rings on longest, so it is measured a
    little after the strike rather than on it.
    """
    start = int(0.15 * rate)
    chunk = samples[start:start + int(0.3 * rate)]
    if len(chunk) < int(0.1 * rate):
        return 0.0, 0.0
    window = np.hanning(len(chunk))
    spectrum = np.abs(np.fft.rfft(chunk * window))
    frequencies = np.fft.rfftfreq(len(chunk), 1 / rate)
    band = (frequencies > 80) & (frequencies < 1400)
    if not band.any():
        return 0.0, 0.0
    where = frequencies[band]
    strength = spectrum[band]
    index = int(np.argmax(strength))
    # How sharp is it?  A single mode is narrow; a smear is wide.
    near = np.abs(where - where[index]) < 25.0
    peak = float(strength[index])
    total = float(np.sum(strength[near]))
    width = float(np.sum(near)) * (where[1] - where[0]) if len(where) > 1 else 0.0
    return float(where[index]), (total / peak if peak else 0.0) * width


def cents_error(measured: float, wanted: float) -> float:
    """How far off a pitch is, in cents."""
    if measured <= 0:
        return 999.0
    return 1200 * math.log2(measured / wanted)


def hum_width(samples: np.ndarray, rate: int, around: float) -> float:
    """How wide the hum is, in hertz.

    A bell's hum is a *doubled* partial - two modes a few hertz apart
    - so it is never a single line.  What matters is whether the
    shift has smeared it further than it was, which is heard as the
    bell wavering.

    The width is the energy around the peak, divided by the peak:
    the equivalent noise bandwidth of the mode.
    """
    chunk = samples[:int(0.4 * rate)]
    if len(chunk) < 1024:
        return 0.0
    window = np.hanning(len(chunk))
    spectrum = np.abs(np.fft.rfft(chunk * window))
    frequencies = np.fft.rfftfreq(len(chunk), 1 / rate)
    resolution = frequencies[1] - frequencies[0]
    centre = int(round(around / resolution))
    half = max(2, int(round(20.0 / resolution)))
    if centre - half < 0 or centre + half >= len(spectrum):
        return 0.0
    window_bins = spectrum[centre - half:centre + half]
    peak = float(window_bins.max())
    if peak <= 0:
        return 0.0
    return float(np.sum(window_bins)) / peak * resolution


def attack_time(samples: np.ndarray, rate: int) -> float:
    """How long the strike takes to reach its peak, in milliseconds."""
    peak = int(np.argmax(np.abs(samples)))
    return peak / rate * 1000.0


def edges(samples: np.ndarray, rate: int) -> tuple[float, float]:
    """How the sample begins and ends.

    A click is a step at the very edge.  Both ends are faded to
    silence, so the first and the last samples are at nothing and the
    step into and out of the sound is small.
    """
    front = float(np.max(np.abs(np.diff(samples[:int(0.002 * rate)])))) \
        if len(samples) > 64 else 0.0
    back = float(np.max(np.abs(np.diff(samples[-int(0.002 * rate):])))) \
        if len(samples) > 64 else 0.0
    return front, back


def ends(samples: np.ndarray) -> tuple[float, float]:
    """The first and the last sample of a file."""
    if len(samples) < 2:
        return 0.0, 0.0
    return float(abs(samples[0])), float(abs(samples[-1]))


def main() -> int:
    # The source's own hum, as the yardstick: the shift should not
    # make the mode wider than the bell's own doubled partial.
    source, source_rate = read(SOURCE)
    strike = int(0.587 * source_rate)
    source_width = hum_width(source[strike:], source_rate, 640.0)
    source_attack = attack_time(source[strike:], source_rate)
    print(f"the source: the hum is {source_width:.1f} Hz wide, and the "
          f"strike takes {source_attack:.1f} ms to reach its peak")
    print()
    print(f"{'jaw':>3} {'note':>5} {'wanted':>8} {'measured':>9} "
          f"{'cents':>7} {'width':>7} {'vs src':>7} {'attack':>7} "
          f"{'rms':>6} {'peak':>6} {'step in':>8} {'step out':>8} "
          f"{'first':>7} {'last':>7}")
    worst_cents = 0.0
    widest = 0.0
    for position, slug, wanted in NOTES:
        path = NOTES_DIR / f"{position}-{slug}.wav"
        if not path.is_file():
            print(f"{position:>3} {slug}: MISSING")
            continue
        samples, rate = read(path)
        measured, _ = hum(samples, rate)
        error = cents_error(measured, wanted)
        width = hum_width(samples, rate, measured)
        rise = attack_time(samples, rate)
        rms = float(np.sqrt(np.mean(samples ** 2)))
        peak = float(np.max(np.abs(samples)))
        front, back = edges(samples, rate)
        first, last = ends(samples)
        # What the width *should* be: an ideal shift scales the bell's
        # own mode by the same factor as the note.
        expected_width = source_width * (wanted / 640.0)
        worst_cents = max(worst_cents, abs(error))
        widest = max(widest, width / expected_width)
        print(f"{position:>3} {slug:>5} {wanted:>8.2f} {measured:>9.2f} "
              f"{error:>+7.1f} {width:>7.1f} {width / expected_width:>7.2f} "
              f"{rise:>6.1f}m {rms:>6.3f} {peak:>6.3f} {front:>8.4f} "
              f"{back:>8.4f} {first:>7.4f} {last:>7.4f}")

    print()
    print(f"the worst pitch error: {worst_cents:.1f} cents "
          f"(the tolerance is {TOLERANCE:.0f})")
    print(f"the widest mode, against the source's: {widest:.2f} times")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
