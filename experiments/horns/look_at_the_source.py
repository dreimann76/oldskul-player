"""What the three horn recordings actually are.

    python experiments/horns/look_at_the_source.py

The envelope of each source, in tenths of a second, so that the calls
inside them can be found rather than guessed at; and the pitch and
partials of the loudest steady stretch of each, so that the excerpts are
cut from something understood.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"

SOURCES = {
    "the viking horn (artiom_constantinov)":
        SOURCE / "856540__artiom_constantinov__medieval-viking-horn.wav",
    "the dark cinematic horn (anderson91santos)":
        SOURCE / "714562__anderson91santos__war-horn-dark-cinematic-sound-effect.m4a",
    "the war horn (adharca)":
        SOURCE / "539956__adharca__war-horn.wav",
}

FFMPEG_CANDIDATES = (
    "C:/Program Files/Shotcut/ffmpeg.exe",
    "C:/Program Files/ffmpeg/bin/ffmpeg.exe",
    "C:/ffmpeg/bin/ffmpeg.exe",
)


def ffmpeg() -> str:
    asked = os.environ.get("OLDSKUL_FFMPEG")
    if asked and Path(asked).is_file():
        return asked
    for candidate in FFMPEG_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return "ffmpeg"


def read_wav(path: Path) -> tuple[np.ndarray, int]:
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
    return data, rate


def read_any(path: Path) -> tuple[np.ndarray, int]:
    """Read a source, decoding it with FFmpeg if it is not a WAV."""
    if path.suffix.lower() == ".wav":
        return read_wav(path)
    with tempfile.TemporaryDirectory() as work:
        out = Path(work) / "decoded.wav"
        subprocess.run(
            [ffmpeg(), "-v", "error", "-y", "-i", str(path),
             "-ac", "1", "-c:a", "pcm_s16le", str(out)],
            check=True,
        )
        return read_wav(out)


def note_name(frequency: float) -> str:
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    midi = 69 + 12 * np.log2(frequency / 440.0)
    nearest = int(round(midi))
    return f"{names[nearest % 12]}{nearest // 12 - 1} ({(midi - nearest) * 100:+.0f}c)"


def envelope(samples: np.ndarray, rate: int, hop: float = 0.1):
    """The peak level in each hop, and where it is."""
    step = int(rate * hop)
    levels = []
    for index in range(0, len(samples) - step, step):
        chunk = samples[index:index + step]
        levels.append((index / rate, float(np.max(np.abs(chunk)))))
    return levels


def quiet_gaps(levels, threshold: float = 0.02):
    """The stretches that are quiet enough to be a gap between calls."""
    gaps = []
    start = None
    for time, level in levels:
        if level < threshold:
            if start is None:
                start = time
        else:
            if start is not None:
                gaps.append((start, time))
                start = None
    if start is not None:
        gaps.append((start, levels[-1][0]))
    return [gap for gap in gaps if gap[1] - gap[0] >= 0.15]


def partials(samples: np.ndarray, rate: int, centre: float, span: float = 0.5):
    """The strongest partials of the stretch around ``centre``."""
    middle = samples[int((centre - span / 2) * rate):int((centre + span / 2) * rate)]
    if len(middle) < 1024:
        return [], []
    window = np.hanning(len(middle))
    spectrum = np.abs(np.fft.rfft(middle * window))
    frequencies = np.fft.rfftfreq(len(middle), 1 / rate)
    top = np.argsort(spectrum)[-10:][::-1]
    base = frequencies[top[0]]
    return frequencies[top], spectrum[top] / spectrum[top[0]]


def profile(name: str, path: Path) -> None:
    samples, rate = read_any(path)
    length = len(samples) / rate
    peak = float(np.max(np.abs(samples)))
    print(f"\n=== {name}")
    print(f"  {path.name}")
    print(f"  {length:.3f} seconds, {rate} Hz, peak {peak:.4f}")
    print(f"  the peak is at {int(np.argmax(np.abs(samples))) / rate * 1000:.0f} ms")

    levels = envelope(samples, rate)
    print("  the shape:")
    for time, level in levels:
        print(f"    {time:5.1f}s  peak {level:.4f}  " + "#" * int(level * 60))

    gaps = quiet_gaps(levels)
    print("  the quiet stretches (0.15 s or more):")
    for start, end in gaps:
        print(f"    {start:6.2f}s to {end:6.2f}s  ({end - start:.2f}s)")

    # The loudest stretch, and what it is made of.
    best = max(levels, key=lambda item: item[1])
    frequencies, ratios = partials(samples, rate, best[0] + 0.05)
    if len(frequencies):
        print(f"  the loudest stretch is at {best[0]:.1f}s; its partials:")
        for frequency, ratio in zip(frequencies, ratios):
            if ratio < 0.03:
                continue
            print(f"    {frequency:8.1f} Hz  {ratio:5.3f}  {note_name(frequency)}")
        base = frequencies[0]
        print("    ratios to the strongest: "
              + ", ".join(f"{f / base:.3f}" for f in sorted(frequencies)))


def main() -> int:
    for name, path in SOURCES.items():
        profile(name, path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
