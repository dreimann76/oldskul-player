"""Measuring loudness the way the recorder does.

    python experiments/horns/measure_loudness.py <file>...

``ebur128`` is the filter that is used, rather than ``loudnorm``,
because it only *reports*: it never changes the sound.  And it reports
the integrated loudness and the true peak - the peak as a listener
hears it, which is not the same as the highest sample in the file.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

FFMPEG_CANDIDATES = (
    "C:/Program Files/Shotcut/ffmpeg.exe",
    "C:/Program Files/ffmpeg/bin/ffmpeg.exe",
    "C:/ffmpeg/bin/ffmpeg.exe",
)


def ffmpeg() -> str:
    """The FFmpeg to use: the one asked for, or the first one there is."""
    asked = os.environ.get("OLDSKUL_FFMPEG")
    if asked and Path(asked).is_file():
        return asked
    for candidate in FFMPEG_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return "ffmpeg"


def run(args: list[str]) -> str:
    """Run something, and return everything it printed.

    FFmpeg writes its filter reports to stderr, so both streams are
    returned together.
    """
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"{args[0]} failed ({result.returncode}):\n{result.stderr[-2000:]}"
        )
    return result.stdout + result.stderr


def measure(path: Path) -> tuple[float, float]:
    """The integrated loudness in LUFS and the true peak in dBTP."""
    text = run([
        ffmpeg(), "-hide_banner", "-nostats", "-i", str(path),
        "-af", "ebur128=peak=true", "-f", "null", "-",
    ])
    loudness = re.search(r"^\s*I:\s*(-?[\d.]+)\s*LUFS", text, re.M)
    peak = re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", text)
    if not loudness or not peak:
        raise RuntimeError(f"no loudness reading from {path}")
    return float(loudness.group(1)), float(peak.group(1))


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    for name in sys.argv[1:]:
        path = Path(name)
        loudness, peak = measure(path)
        print(f"{path.name:36s} {loudness:+6.1f} LUFS   {peak:+6.1f} dBTP")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
