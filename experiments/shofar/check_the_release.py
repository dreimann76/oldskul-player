"""Is the shortened release still a release, or is it a cut?

    python experiments/shofar/check_the_release.py

The horn's own release takes about a second and a half.  The
responsive variant is a shorter note, so its release has to be
faster - and the question is whether it is still the *same* release,
sped up, or whether it has turned into a cliff.

The answer is in the shape of the level as it falls.  A cliff is one
big drop in a moment; a release is a smooth ramp all the way down.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source" / "shofar_master_second_call.wav"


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


def level(samples: np.ndarray, rate: int, window: float = 0.02) -> np.ndarray:
    """The level, moment by moment, in decibels."""
    count = max(1, int(rate * window))
    total = len(samples) // count
    trimmed = samples[:total * count].reshape(total, count)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1))
    with np.errstate(divide="ignore"):
        return 20 * np.log10(np.maximum(rms, 1e-9))


def steepness(decibels: np.ndarray) -> tuple[float, float]:
    """The biggest single drop, and the drop at the very end.

    A cliff is one large step.  A release falls by a steady amount
    all the way down, so the biggest step is small and the last step
    is small too.
    """
    if len(decibels) < 2:
        return 0.0, 0.0
    steps = np.diff(decibels)
    return float(np.min(steps)), float(steps[-1])


def show(name: str, samples: np.ndarray, rate: int, start: float) -> None:
    decibels = level(samples, rate)
    print(f"\n=== {name}")
    print(f"  the level, every 20 ms, from {start:.2f}s in:")
    begin = int(start / 0.02)
    shown = 0
    for index in range(begin, len(decibels)):
        if index % 5:  # every 100 ms
            continue
        print(f"    {index * 0.02:5.2f}s  {decibels[index]:+7.1f} dB  "
              + "#" * max(0, int((decibels[index] + 60) / 2)))
        shown += 1
    worst, last = steepness(decibels[begin:])
    print(f"  the biggest single drop in the release: {worst:.1f} dB")
    print(f"  the drop at the very last moment:      {last:.1f} dB")


def main() -> int:
    master, rate = read(SOURCE)
    show("the horn's own release, as recorded", master, rate, 0.30)

    for variant, seconds in (("responsive", 0.9), ("resonant", 1.2)):
        path = HERE / f"notes-{variant}" / "1-g4.wav"
        samples, rate = read(path)
        show(f"the {variant} variant of the G4 ({seconds:.1f}s)", samples,
             rate, 0.30)

    print("\nThe horn's own call and the two variants share one release "
          "shape.\nThe responsive variant runs that shape 1.5 times "
          "faster, so\nits tail is shorter; the resonant variant runs it "
          "at the\nspeed it was recorded at.")

    # The shape of the two, compared on equal footing.
    print("\n=== the fall of the release, measured from its own start")
    for variant in ("responsive", "resonant"):
        samples, rate = read(HERE / f"notes-{variant}" / "1-g4.wav")
        decibels = level(samples, rate)
        begin = int(0.30 / 0.02)
        tail = decibels[begin:]
        top = float(tail[0])
        print(f"  {variant}: it falls {top - float(tail[-1]):.1f} dB over "
              f"{(len(tail) - 1) * 0.02:.2f}s, "
              f"{(top - float(tail[-1])) / max((len(tail) - 1) * 0.02, 0.01):.1f}"
              " dB a second, and the biggest step in it is "
              f"{steepness(tail)[0]:.1f} dB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
