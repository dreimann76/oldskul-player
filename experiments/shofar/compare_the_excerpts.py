"""How the gentle excerpt differs from the master call, and what shape
its release is.

    python experiments/shofar/compare_the_excerpts.py

The responsive variant has to be cut short and let go of naturally.
The shape of that letting-go can be taken from the excerpt that was
made to sound natural, rather than invented.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
MASTER = SOURCE / "shofar_master_second_call.wav"
GENTLE = SOURCE / "shofar_gentle_short_1p2s.wav"
MEDIUM = Path.home() / "Downloads" / "shofar_gentle_medium_1p7s.wav"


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


def main() -> int:
    master, rate = read(MASTER)
    gentle, _ = read(GENTLE)
    medium, _ = read(MEDIUM) if MEDIUM.is_file() else (None, rate)

    print(f"the master call: {len(master) / rate:.3f}s")
    print(f"the gentle excerpt: {len(gentle) / rate:.3f}s")
    if medium is not None:
        print(f"the medium excerpt: {len(medium) / rate:.3f}s")

    # Is the gentle excerpt the same sound, shaped?
    same = min(len(master), len(gentle))
    head = master[:same]
    difference = float(np.max(np.abs(head - gentle[:same])))
    print(f"\nthe largest difference over their common length: {difference:.5f}")

    # The release shape of the gentle excerpt: the level at each
    # moment, against the level the master had there.
    print("\n  moment   master's rms   gentle's rms   the ratio")
    for moment in np.arange(0.0, min(1.2, len(gentle) / rate), 0.1):
        a = int(moment * rate)
        b = a + int(0.05 * rate)
        master_rms = float(np.sqrt(np.mean(master[a:b] ** 2)))
        gentle_rms = float(np.sqrt(np.mean(gentle[a:b] ** 2)))
        ratio = gentle_rms / master_rms if master_rms else 0.0
        print(f"  {moment:5.2f}s     {master_rms:.4f}         {gentle_rms:.4f}"
              f"        {ratio:.3f}")

    # Where does the gentle excerpt's release actually begin?
    print("\n  the last moment the gentle excerpt is at its loudest:")
    window = int(0.05 * rate)
    levels = []
    for start in range(0, len(gentle) - window, window):
        levels.append(float(np.sqrt(np.mean(gentle[start:start + window] ** 2))))
    loudest = int(np.argmax(levels))
    print(f"    {loudest * 0.05:.2f}s in, at {levels[loudest]:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
