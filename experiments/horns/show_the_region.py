"""The fine shape of a stretch of a source.

    python experiments/horns/show_the_region.py <name> <start> <end>

Where ``name`` is one of the keys in ``look_at_the_source.SOURCES``.  The
level is printed every twenty milliseconds, so that the place a call
falls away on its own can be found, and an excerpt can be ended there
rather than at an arbitrary cut.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from look_at_the_source import SOURCES, read_any


def show(name: str, start: float, end: float) -> None:
    path = SOURCES[name]
    samples, rate = read_any(path)
    step = rate // 50
    print(f"{name}, {start:.2f}s to {end:.2f}s")
    index = int(start * rate)
    stop = int(end * rate)
    while index < stop:
        chunk = samples[index:index + step]
        if not len(chunk):
            break
        peak = float(np.max(np.abs(chunk)))
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        print(f"  {index / rate:6.3f}s  peak {peak:.4f}  rms {rms:.4f}  "
              + "#" * int(peak * 60))
        index += step


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        for key in SOURCES:
            print(f"  {key}")
        return 2
    name = sys.argv[1]
    start = float(sys.argv[2])
    end = float(sys.argv[3])
    show(name, start, end)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
