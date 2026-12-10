"""Where the calls are, and where each one naturally ends.

    python experiments/horns/find_the_calls.py

The three recordings are three different animals:

* the viking horn is a series of separate calls with real silence
  between them, so each call can be cut out whole;
* the dark cinematic horn is one long swell with no silence in it, so it
  has to be trimmed and faded rather than cut;
* the war horn is a single short call with a lot of room on it.

This finds the exact edges of each, and the point at which each call
falls away on its own, so that the excerpts end where the horn ends
rather than where a cut was made.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from look_at_the_source import SOURCES, envelope, read_any


def smooth(values: np.ndarray, width: int) -> np.ndarray:
    """A moving average, so that one loud sample does not make a call."""
    if width < 1:
        return values
    kernel = np.ones(width) / width
    return np.convolve(values, kernel, mode="same")


def segments(levels, threshold: float, minimum: float):
    """The stretches that are louder than ``threshold``."""
    found = []
    start = None
    for time, level in levels:
        if level >= threshold:
            if start is None:
                start = time
        else:
            if start is not None:
                found.append((start, time))
                start = None
    if start is not None:
        found.append((start, levels[-1][0]))
    return [piece for piece in found if piece[1] - piece[0] >= minimum]


def describe(name: str, path: Path, threshold: float) -> None:
    samples, rate = read_any(path)
    length = len(samples) / rate
    print(f"\n=== {name}")

    # A tenth of a second is too coarse to find the edge of a call;
    # a fiftieth is right.
    step = rate // 50
    levels = []
    for index in range(0, len(samples) - step, step):
        chunk = samples[index:index + step]
        peak = float(np.max(np.abs(chunk)))
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        levels.append((index / rate, peak, rms))

    rms = np.array([item[2] for item in levels])
    times = np.array([item[0] for item in levels])
    smoothed = smooth(rms, 5)  # 100 ms

    floor = float(smoothed.max()) * 0.05
    print(f"  the loudest 100 ms is {smoothed.max():.4f}; the floor used is "
          f"{floor:.4f}")

    calls = segments([(t, s) for t, s in zip(times, smoothed)], floor, 0.3)
    print(f"  {len(calls)} calls:")
    for index, (start, end) in enumerate(calls, 1):
        inside = samples[int(start * rate):int(end * rate)]
        if not len(inside):
            continue
        peak_at = start + float(np.argmax(np.abs(inside))) / rate
        peak = float(np.max(np.abs(inside)))
        # Where the call has fallen to a tenth of its own peak: that is
        # as far as the horn's own sound carries.
        tenth = peak * 0.1
        low = np.abs(inside) < tenth
        tail = low[-1] if low.any() else 0
        quiet_at = start + len(inside) / rate - tail / rate
        print(f"    {index:2d}.  {start:6.2f}s to {end:6.2f}s  "
              f"({end - start:.2f}s)  peak {peak:.3f} at {peak_at:.2f}s  "
              f"a tenth down at {quiet_at:.2f}s")

    print(f"  the file is {length:.2f}s long")


def main() -> int:
    describe("the viking horn (artiom_constantinov)",
             SOURCES["the viking horn (artiom_constantinov)"], 0.05)
    describe("the dark cinematic horn (anderson91santos)",
             SOURCES["the dark cinematic horn (anderson91santos)"], 0.05)
    describe("the war horn (adharca)",
             SOURCES["the war horn (adharca)"], 0.05)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
