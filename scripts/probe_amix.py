"""What does this FFmpeg's amix actually do?

FFmpeg 4.2 has no ``normalize`` option on ``amix``: it always divides
by the sum of the weights.  The question is whether the weights can
be used to get a plain sum instead.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

FFMPEG = Path("C:/Program Files/Shotcut/ffmpeg.exe")


def run(args: list[str]) -> str:
    result = subprocess.run(
        [str(FFMPEG), "-hide_banner", *args],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    return result.stdout.decode("utf-8", "replace")


def levels(graph: str) -> tuple[float, float]:
    """The mean and the maximum volume of a filter graph."""
    text = run([
        "-v", "info",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=660:duration=1",
        "-filter_complex", graph + ",volumedetect", "-f", "null", "-",
    ])
    mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", text)
    peak = re.search(r"max_volume:\s*(-?[\d.]+) dB", text)
    return (
        float(mean.group(1)) if mean else float("nan"),
        float(peak.group(1)) if peak else float("nan"),
    )


def main() -> int:
    print("one sine:          ", levels("anull"))
    for weights in ("1 1", "2 2", "4 4"):
        mean, peak = levels(
            f"[0:a][1:a]amix=inputs=2:weights='{weights}':dropout_transition=0"
        )
        print(f"amix weights '{weights}': {mean:.2f} dB mean, {peak:.2f} dB max")
    print()
    print("two sines summed by hand (both channels):")
    mean, peak = levels(
        "[0:a][1:a]amix=inputs=2:weights='2 2':dropout_transition=0,"
        "alimiter=limit=0.95:level=disabled"
    )
    print(f"  with the limiter: {mean:.2f} dB mean, {peak:.2f} dB max")
    print()
    print("alimiter options:")
    print(run(["-h", "filter=alimiter"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
