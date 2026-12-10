"""The beating that makes a horn sound like a horn.

    python experiments/shofar/check_the_beating.py

A real horn does not speak on one pitch.  It speaks on three lines a
couple of hertz apart - 711.44, 714.29 and 716.01 Hz in this
recording - and those lines beat against each other.  That beating is
the brass shimmer, and it is a good part of what tells a listener
that the sound is a horn and not a synthesiser.

Pitching a horn down spreads those lines *apart*, because resampling
moves every frequency by the same factor, and so the beating slows
down.  In the lowest notes the shimmer may become a slow drift.  That
is what this measures.

The measurement is made on the shifted horn *before* its release is
applied, because that is the whole of the note and it gives the
spectrum the room it needs.  The release is a curve on the level and
does not change the pitch of anything, so the beating is the same in
the finished sample.
"""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from make_runes import HORN_HZ, NOTES, pitch_shift, read_wav  # noqa: E402

SOURCE = HERE / "source" / "shofar_master_second_call.wav"

#: Where the steady part of the call is, in seconds.  The attack is
#: over by a fifth of a second and the release is not wanted.
STEADY = (0.30, 2.05)

#: How wide a band around the note is looked at, in hertz.
BAND = 40.0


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
    else:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def spectrum_of(samples: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    window = np.hanning(len(samples))
    power = np.abs(np.fft.rfft(samples * window)) ** 2
    frequencies = np.fft.rfftfreq(len(samples), 1 / rate)
    return frequencies, power


def lines(frequencies: np.ndarray, power: np.ndarray, centre: float,
          span: float = BAND) -> list[float]:
    """The separate lines near a pitch."""
    band = (frequencies > centre - span) & (frequencies < centre + span)
    if not band.any():
        return []
    heights = power[band]
    where = frequencies[band]
    found = []
    for index in range(1, len(heights) - 1):
        if heights[index] > heights[index - 1] and \
                heights[index] >= heights[index + 1]:
            if heights[index] > heights.max() * 0.03:
                found.append(float(where[index]))
    found.sort()
    if not found:
        return []
    # Keep the lines that are close together - those are the ones
    # that beat against each other - and throw away the rest.
    clusters = [[found[0]]]
    for frequency in found[1:]:
        if frequency - clusters[-1][-1] < 8.0:
            clusters[-1].append(frequency)
        else:
            clusters.append([frequency])
    strongest = max(clusters, key=lambda group: len(group))
    return [round(f, 2) for f in strongest]


def band_width(frequencies: np.ndarray, power: np.ndarray,
               centre: float, span: float = BAND) -> float:
    """How wide the note's band is, in hertz.

    The equivalent noise bandwidth: the width of a flat band that
    would carry the same power as this lumpy one.  It is a steady
    measure, where picking out the lines one by one is not - a note
    whose lines are too close together to be separated still has a
    perfectly good width.
    """
    band = (frequencies > centre - span) & (frequencies < centre + span)
    if not band.any():
        return 0.0
    heights = power[band]
    resolution = frequencies[1] - frequencies[0]
    peak = float(heights.max())
    if peak <= 0:
        return 0.0
    return float(heights.sum() / peak * resolution)


def main() -> int:
    source, rate = read_wav(SOURCE)
    steady = source[int(STEADY[0] * rate):int(STEADY[1] * rate)]
    frequencies, power = spectrum_of(steady, rate)
    found = lines(frequencies, power, HORN_HZ)
    source_width = band_width(frequencies, power, HORN_HZ)
    spacing = (found[-1] - found[0]) / max(1, len(found) - 1)
    print(f"the horn's own lines: {found}")
    print(f"  {len(steady) / rate:.2f}s of sound looked at, so lines this "
          f"close are {1 / (len(steady) / rate):.2f} Hz apart at best")
    print(f"  the lines found are {spacing:.2f} Hz apart, so they "
          f"beat {spacing:.2f} times a second")
    print("  (which lines are visible changes from run to run, because "
          "they beat\n   against each other and so grow and fade in "
          "turn)")
    print(f"  the width of the note's band: {source_width:.2f} Hz")

    print(f"\n{'jaw':>3} {'note':>5} {'wanted':>8} {'shift':>8} "
          f"{'band':>7} {'should be':>10} {'beat':>7}")
    for position, slug, name, wanted in NOTES:
        factor = wanted / HORN_HZ
        shifted = pitch_shift(source, rate, factor)
        steady = shifted[int(STEADY[0] * rate):int(STEADY[1] * rate)]
        frequencies, power = spectrum_of(steady, rate)
        width = band_width(frequencies, power, wanted)
        expected = source_width * factor
        print(f"{position:>3} {slug:>5} {wanted:>8.2f} x{factor:.4f} "
              f"{width:>7.2f} {expected:>10.2f} {spacing * factor:>7.2f}")

    print("\nThe band should come out at the source's width times the "
          "shift,\nwhich is what a resampling does to every frequency at "
          "once.  If it\ndoes, then the beating slows by the same factor - "
          "and in the\nlowest notes it falls below about one time a "
          "second, where a\nshimmer becomes a slow drift.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
