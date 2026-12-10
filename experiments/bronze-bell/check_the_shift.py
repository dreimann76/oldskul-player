"""Is the pitch shifter actually shifting?

A pure tone in, a pure tone out, at the frequency that was asked for.

    python experiments/bronze-bell/check_the_shift.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_runes import RATE, pitch_shift  # noqa: E402


def main() -> int:
    print(f"{'wanted':>9} {'factor':>8} {'measured':>9} {'cents':>8} {'length':>8}")
    for wanted, factor in (
        (440.0, 0.4088),
        (440.0, 0.5457),
        (440.0, 0.6875),
        (440.0, 1.0301),
        (440.0, 1.5),
        (640.0, 0.6125),
    ):
        length = RATE
        t = np.arange(length) / RATE
        wave_in = 0.5 * np.sin(2 * math.pi * wanted * t)
        out = pitch_shift(wave_in, RATE, factor)
        window = np.hanning(len(out))
        spectrum = np.abs(np.fft.rfft(out * window))
        frequencies = np.fft.rfftfreq(len(out), 1 / RATE)
        measured = float(frequencies[int(np.argmax(spectrum))])
        cents = 1200 * math.log2(measured / (wanted * factor))
        print(f"{wanted * factor:>9.2f} {factor:>8.4f} {measured:>9.2f} "
              f"{cents:>+8.1f} {len(out) / RATE:>7.3f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
