"""Look at the bronze bell source before making anything of it.

Finds the strikes, says how loud the room is under them, and says
what note the bell is in - because a pitch shift is a ratio, and the
ratio has to start from somewhere.

    python experiments/bronze-bell/look_at_the_source.py
"""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).resolve().parent / "source" / "62587__benboncan__bronze-bell-2.wav"


def read(path: Path):
    """The file, as a float array of one channel."""
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        count = handle.getnframes()
        raw = handle.readframes(count)
    data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        # The two channels of one strike are the same bell in two
        # microphones; averaging them is what a mono sample needs.
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def onsets(samples: np.ndarray, rate: int, threshold: float) -> list[float]:
    """Where the strikes are, in seconds.

    The envelope is followed and a strike is where it jumps.
    """
    hop = 256
    frames = len(samples) // hop
    envelope = np.array([
        np.max(np.abs(samples[i * hop:(i + 1) * hop]))
        for i in range(frames)
    ])
    found = []
    quiet_for = 0
    rising = False
    for index, value in enumerate(envelope):
        if not rising and value > threshold:
            found.append(index * hop / rate)
            rising = True
            quiet_for = 0
        elif rising:
            if value < threshold * 0.4:
                quiet_for += 1
                if quiet_for > rate / hop * 0.15:
                    rising = False
    return found


def note_of(frequency: float) -> str:
    """The nearest note to a frequency."""
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    midi = 69 + 12 * np.log2(frequency / 440.0)
    nearest = int(round(midi))
    cents = (midi - nearest) * 100
    octave = nearest // 12 - 1
    return f"{names[nearest % 12]}{octave} ({cents:+.0f} cents)"


def partials(segment: np.ndarray, rate: int, count: int = 8,
             lowest: float = 0.0) -> list[tuple]:
    """The loudest partials in a stretch of the bell."""
    window = np.hanning(len(segment))
    spectrum = np.abs(np.fft.rfft(segment * window))
    frequencies = np.fft.rfftfreq(len(segment), 1 / rate)
    # The lowest few peaks, which are the bell's own partials.
    peaks = []
    for index in range(2, len(spectrum) - 2):
        if spectrum[index] > spectrum[index - 1] and spectrum[index] > spectrum[index + 1]:
            if frequencies[index] < lowest:
                continue
            peaks.append((spectrum[index], frequencies[index]))
    peaks.sort(reverse=True)
    out = []
    for amplitude, frequency in peaks:
        if any(abs(frequency - f) < 8 for _, f in out):
            continue
        out.append((frequency, amplitude))
        if len(out) >= count:
            break
    out.sort()
    return out


def main() -> int:
    samples, rate = read(SOURCE)
    print(f"the file: {len(samples) / rate:.2f} seconds at {rate} Hz")
    print(f"peak: {np.max(np.abs(samples)):.4f}")

    peak = float(np.max(np.abs(samples)))
    print("\nthe shape of the file, loudest in each half second:")
    step = rate // 2
    bars = []
    for index in range(0, len(samples) - step, step):
        level = float(np.max(np.abs(samples[index:index + step])))
        bars.append(level)
        print(f"  {index / rate:6.1f}s  {level:.4f}  " + "#" * int(level * 90))

    for fraction in (0.25, 0.1, 0.05, 0.02):
        strikes = onsets(samples, rate, peak * fraction)
        print(f"\nstrikes above {fraction:.0%} of the peak: {len(strikes)}")
        if fraction == 0.25:
            for at in strikes:
                print(f"  {at:7.3f}s")

    # The room under the bell: the quietest stretch between strikes.
    if len(strikes) > 1:
        gaps = []
        for index in range(len(strikes) - 1):
            start = int(strikes[index] * rate) + rate // 2
            end = int(strikes[index + 1] * rate)
            if end > start + rate // 4:
                gaps.append(float(np.max(np.abs(samples[start:end]))))
        if gaps:
            print(f"\nthe loudest quiet moment between strikes: {max(gaps):.4f}")
            print(f"the quietest: {min(gaps):.4f}")

    # The first strike, in detail.
    if strikes:
        at = strikes[0]
        start = int(at * rate)
        # A short window right after the attack: the bell's own
        # partials, before the room has answered.
        segment = samples[start:start + int(0.15 * rate)]
        print(f"\nthe strike, at {at:.3f}s, in the first 150 ms:")
        for frequency, amplitude in partials(segment, rate, count=14,
                                             lowest=60.0):
            print(f"  {frequency:8.1f} Hz  {amplitude:8.2f}  {note_of(frequency)}")
        base = partials(segment, rate, count=14, lowest=60.0)
        if base:
            lowest = base[0][0]
            print(f"\n  ratios to the lowest partial: " + ", ".join(
                f"{f / lowest:.3f}" for f, _ in base
            ))
            print(f"  the lowest partial is {note_of(lowest)}")

        # Every peak in the range, not only the loudest ones: a bell's
        # low partials are often much quieter than its high ones, and
        # they are what the note is made of.
        window = np.hanning(len(segment))
        spectrum = np.abs(np.fft.rfft(segment * window))
        frequencies = np.fft.rfftfreq(len(segment), 1 / rate)
        strongest = float(np.max(spectrum))
        print("\n  every peak from 60 Hz to 3 kHz:")
        for index in range(2, len(spectrum) - 2):
            frequency = frequencies[index]
            if not (60.0 <= frequency <= 3000.0):
                continue
            if spectrum[index] <= spectrum[index - 1]:
                continue
            if spectrum[index] <= spectrum[index + 1]:
                continue
            if spectrum[index] < strongest * 0.01:
                continue
            print(f"    {frequency:8.1f} Hz  {spectrum[index] / strongest:6.3f}  "
                  f"{note_of(frequency)}")

        # How long each mode rings.  A bell's lowest mode - the hum -
        # is the one that lasts longest, and it is what the bell is
        # really in.
        print("\n  how long each mode rings:")
        for frequency, _ in partials(segment, rate, count=10, lowest=60.0):
            if frequency > 1200:
                continue
            life = _life(samples, rate, at, frequency)
            print(f"    {frequency:8.1f} Hz  rings for {life:6.2f} s")

        # What the bell sounds like once it has settled.  The attack
        # is all high modes; the note a listener hears is in what
        # rings on afterwards.
        for moment in (0.0, 0.5, 2.0, 6.0):
            start = int((at + moment) * rate)
            chunk = samples[start:start + int(0.4 * rate)]
            if len(chunk) < int(0.1 * rate):
                continue
            window = np.hanning(len(chunk))
            spectrum = np.abs(np.fft.rfft(chunk * window))
            frequencies = np.fft.rfftfreq(len(chunk), 1 / rate)
            band = (frequencies > 60) & (frequencies < 8000)
            strength = spectrum[band]
            where = frequencies[band]
            total = float(np.sum(strength))
            centre = float(np.sum(where * strength) / total) if total else 0.0
            top = np.argsort(strength)[-3:][::-1]
            print(f"\n  {moment:.1f}s after the strike:")
            print(f"    the loudest modes: " + ", ".join(
                f"{where[i]:.0f} Hz ({strength[i] / (total / len(strength)):.1f})"
                for i in top
            ))
            print(f"    the centre of the energy: {centre:.0f} Hz  {note_of(centre)}")
    return 0


def _life(samples: np.ndarray, rate: int, at: float, frequency: float) -> float:
    """How long a mode is still audible, in seconds."""
    # A narrow band around the mode, taken a little at a time.
    width = 8.0
    start = int(at * rate)
    end = min(len(samples), start + int(rate * 20))
    segment = samples[start:end]
    if len(segment) < rate:
        return 0.0
    window = np.hanning(int(rate * 0.25))
    step = int(rate * 0.25)
    frequencies = np.fft.rfftfreq(len(window), 1 / rate)
    picked = (frequencies > frequency - width) & (frequencies < frequency + width)
    if not picked.any():
        return 0.0
    loudest = 0.0
    last = 0.0
    for index in range(0, len(segment) - len(window), step):
        chunk = segment[index:index + len(window)]
        spectrum = np.abs(np.fft.rfft(chunk * window))
        level = float(np.max(spectrum[picked]))
        if level > loudest:
            loudest = level
        if level > loudest * 0.02:
            last = index / rate
    return last


if __name__ == "__main__":
    raise SystemExit(main())
