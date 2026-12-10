"""What the shofar actually is.

    python experiments/shofar/look_at_the_source.py

The horn's attack, its pitch, its harmonics and its noise floor, so
that the seven notes are made from something understood rather than
from something guessed.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source" / "223368__sauron974__small-shofar.wav"
MASTER = HERE / "source" / "shofar_master_second_call.wav"
GENTLE = HERE / "source" / "shofar_gentle_short_1p2s.wav"


def read(path: Path) -> tuple[np.ndarray, int, int]:
    """A WAV file, as one channel of floats, whatever its depth."""
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        raw = handle.readframes(handle.getnframes())
    if width == 3:
        # 24-bit is three bytes, little-endian, with the sign in the
        # top bit.
        data = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        value = (data[:, 0] | (data[:, 1] << 8) | (data[:, 2] << 16))
        value = np.where(value & 0x800000, value - 0x1000000, value)
        data = value.astype(np.float64) / 8388608.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    else:
        raise ValueError(f"{path.name} is {width * 8}-bit")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate, width * 8


def note_name(frequency: float) -> str:
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    midi = 69 + 12 * np.log2(frequency / 440.0)
    nearest = int(round(midi))
    return f"{names[nearest % 12]}{nearest // 12 - 1} ({(midi - nearest) * 100:+.0f}c)"


def profile(name: str, path: Path) -> None:
    samples, rate, depth = read(path)
    length = len(samples) / rate
    peak = float(np.max(np.abs(samples)))
    print(f"\n=== {name}")
    print(f"  {length:.3f} seconds, {rate} Hz, {depth}-bit, peak {peak:.4f}")

    # The shape, in tenths of a second.
    step = rate // 10
    print("  the shape:")
    for index in range(0, len(samples) - step, step):
        level = float(np.max(np.abs(samples[index:index + step])))
        rms = float(np.sqrt(np.mean(samples[index:index + step] ** 2)))
        print(f"    {index / rate:5.1f}s  peak {level:.4f}  rms {rms:.4f}  "
              + "#" * int(level * 60))

    # The attack: how long from the start of the sound to its peak.
    attack_at = int(np.argmax(np.abs(samples)))
    print(f"  the peak is at {attack_at / rate * 1000:.1f} ms")
    print(f"  the quietest stretch: {np.min(np.abs(samples)):.6f}")

    # The pitch, taken from the steady part.
    middle = samples[int(0.4 * rate):int(0.9 * rate)]
    if len(middle) > 1024:
        window = np.hanning(len(middle))
        spectrum = np.abs(np.fft.rfft(middle * window))
        frequencies = np.fft.rfftfreq(len(middle), 1 / rate)
        top = np.argsort(spectrum)[-8:][::-1]
        print("  the strongest partials:")
        for index in top:
            if spectrum[index] < spectrum[top[0]] * 0.02:
                continue
            print(f"    {frequencies[index]:8.1f} Hz  {spectrum[index] / spectrum[top[0]]:5.3f}"
                  f"  {note_name(frequencies[index])}")
        base = frequencies[top[0]]
        print("  ratios to the strongest:")
        print("    " + ", ".join(
            f"{frequencies[i] / base:.3f}" for i in sorted(top, key=lambda i: frequencies[i])
        ))


def main() -> int:
    profile("the original", SOURCE)
    profile("the master call", MASTER)
    profile("the gentle 1.2 s excerpt", GENTLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
