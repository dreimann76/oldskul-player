"""How clearly the horn stands above the environment.

    python experiments/awakenings/measure_the_separation.py

The horn is a tone and the wind and the fire are broadband, so the
question "can the horn be heard over them" is not answered by their
overall loudness.  It is answered by how much of each is at the horn's
own pitch: a tone only has to beat the noise *in its own band* to be
heard.

This measures that, on the exact layers that go into the mix.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from make_the_awakenings import (  # noqa: E402
    MIXES, RATE, build, read_wav, write_wav,
)

#: The range of pitch each horn is searched in, and the width of the
#: band around its pitch that the measurement looks in.
#:
#: The cold war horn is not a steady tone: it starts near 306 Hz and
#: rises to about 408 Hz within its first second, and then stays
#: there.  So the measurement follows the horn rather than looking at
#: a fixed pitch.
HORN_SEARCH = {
    "cold": ((250.0, 500.0), 8.0),
    "burn": ((40.0, 200.0), 6.0),
}


def band_energy(samples: np.ndarray, rate: int, centre: float,
                width: float, start: float, seconds: float) -> float:
    """How much of a stretch of a signal is in a band around a pitch."""
    a = int(start * rate)
    b = min(len(samples), a + int(seconds * rate))
    if b <= a:
        return 0.0
    chunk = samples[a:b, 0]
    if len(chunk) < 64:
        return 0.0
    window = np.hanning(len(chunk))
    spectrum = np.abs(np.fft.rfft(chunk * window))
    frequencies = np.fft.rfftfreq(len(chunk), 1 / rate)
    lowest = np.searchsorted(frequencies, centre - width / 2)
    highest = np.searchsorted(frequencies, centre + width / 2)
    if highest <= lowest:
        return 0.0
    return float(np.sum(spectrum[lowest:highest] ** 2))


def horn_pitch(samples: np.ndarray, rate: int, span: tuple[float, float],
               start: float, seconds: float) -> float:
    """The pitch the horn is sounding at, in a stretch of it."""
    a = int(start * rate)
    b = min(len(samples), a + int(seconds * rate))
    if b <= a:
        return 0.0
    chunk = samples[a:b, 0]
    if len(chunk) < 64:
        return 0.0
    window = np.hanning(len(chunk))
    spectrum = np.abs(np.fft.rfft(chunk * window))
    frequencies = np.fft.rfftfreq(len(chunk), 1 / rate)
    lowest = np.searchsorted(frequencies, span[0])
    highest = np.searchsorted(frequencies, span[1])
    if highest <= lowest:
        return 0.0
    return float(frequencies[lowest + int(np.argmax(spectrum[lowest:highest]))])


def measure(mix, work: Path) -> None:
    track, _measured, stems = build(mix, work)
    span, width = HORN_SEARCH[mix.name]

    print(f"\n=== {mix.name}  ({len(track) / RATE:.2f}s)")
    print("   time    the horn is   horn@band   env@band    ratio")
    worst = None
    step = 0.4
    window = 0.35
    for start in np.arange(0.0, len(track) / RATE - window, step):
        pitch = horn_pitch(stems["horn"], RATE, span, start, window)
        if pitch <= 0:
            continue
        horn = band_energy(stems["horn"], RATE, pitch, width, start, window)
        wind = band_energy(stems["environment"], RATE, pitch, width,
                           start, window)
        if horn <= 0:
            continue
        ratio = horn / wind if wind > 0 else 999.0
        if worst is None or ratio < worst[0]:
            worst = (ratio, start, pitch)
        print(f"  {start:5.2f}s {pitch:10.1f} Hz {horn:11.6f} {wind:9.6f} "
              f"{ratio:8.1f}x")
    if worst:
        print(f"  the worst separation is {worst[0]:.1f}x at {worst[1]:.2f}s "
              f"({worst[2]:.0f} Hz)")


def main() -> int:
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        for mix in MIXES:
            measure(mix, work)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
