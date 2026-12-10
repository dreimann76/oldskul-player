"""Measure the demonstrations, and how the two instruments compare.

    python experiments/shofar/check_the_demonstrations.py

The thing that matters about a run of notes is not that each note is
right but that they can be *told apart*.  So this measures how many
onsets can be picked out of a run, and how much the overlapping tails
build the level up - which is what "muddy" means.

The level is measured twice.  The RMS is read out of the waveform
here, but the loudness that a listener actually hears is the EBU R128
figure, and that is measured by FFmpeg's own ``ebur128`` filter, so
that the bell and the horn can be put on the same scale.
"""

from __future__ import annotations

import re
import subprocess
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BELL = HERE.parent / "bronze-bell"
DEMO = HERE / "demo"

#: The gap between the notes in a demonstration, in seconds.  The
#: same as the bell's demonstrations use.
GAP = 0.35

#: The tighter gap, for the test of overlapping tails.
FAST_GAP = 0.18

#: The pause between the two halves of a comparison, in seconds.
PAUSE = 1.2

NOTES = (
    (1, "g4"),
    (2, "c4"),
    (3, "d5"),
    (4, "e5"),
    (5, "c5"),
    (6, "a4"),
    (7, "f4"),
)

#: The five-note sequence, by jaw position.
SEQUENCE = (3, 4, 5, 2, 1)


def find_ffmpeg() -> Path | None:
    import os
    import shutil

    asked = os.environ.get("OLDSKUL_FFMPEG")
    if asked and Path(asked).is_file():
        return Path(asked)
    for candidate in (
        Path("C:/Program Files/Shotcut/ffmpeg.exe"),
        Path("C:/Program Files/ffmpeg/bin/ffmpeg.exe"),
        Path("C:/ffmpeg/bin/ffmpeg.exe"),
    ):
        if candidate.is_file():
            return candidate
    found = shutil.which("ffmpeg")
    return Path(found) if found else None


def read(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        raw = handle.readframes(handle.getnframes())
    data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def onsets(samples: np.ndarray, rate: int) -> list[float]:
    """Where the notes can be told apart, in seconds.

    The level is followed, and a note is where it rises.
    """
    window = max(1, rate // 200)
    level = np.sqrt(np.convolve(samples ** 2, np.ones(window) / window,
                                mode="same"))
    if len(level) == 0 or level.max() <= 0:
        return []
    quiet = level.max() * 0.25
    found = []
    index = 0
    while index < len(level):
        if level[index] > quiet:
            found.append(index / rate)
            # Skip past this note's tail before looking for the next.
            index += int(rate * 0.25)
            while index < len(level) and level[index] > quiet * 0.6:
                index += 1
        else:
            index += 1
    return found


def loudness(path: Path) -> tuple[float, float]:
    """The integrated loudness and the true peak, in LUFS and dBTP.

    This is the EBU R128 measurement, made by FFmpeg's own filter.
    It is the fairest way to say whether one instrument is louder
    than the other, because it does not care how the peak is shaped.
    """
    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        return 0.0, 0.0
    result = subprocess.run(
        [str(ffmpeg), "-nostats", "-i", str(path),
         "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120,
    )
    text = result.stdout.decode("utf-8", "replace")
    integrated = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", text)
    peak = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", text)
    return (float(integrated[-1]) if integrated else 0.0,
            float(peak[-1]) if peak else 0.0)


def offsets(folder: Path, order, gap: float) -> list[tuple[int, float]]:
    """Where each note starts in a run of them, in seconds.

    The notes are laid end to end with a gap between them, so the
    place of each one is known exactly - which is what lets the level
    of each note be measured on its own.
    """
    places = []
    at = 0.0
    for position in order:
        path = folder / f"{position}-{slug(position)}.wav"
        with wave.open(str(path), "rb") as handle:
            length = handle.getnframes() / handle.getframerate()
        places.append((position, at))
        at += length + gap
    return places


def slug(position: int) -> str:
    for number, name in NOTES:
        if number == position:
            return name
    raise KeyError(position)


def build_up(samples: np.ndarray, rate: int, places) -> float:
    """How much the overlapping tails raise the level, in decibels.

    The level of the first note against the level of the last: a
    rising level is the muddiness.

    The level is read from just after the attack - the horn takes a
    fifth of a second to speak, so the very start of a note says
    nothing about how loud it is.
    """
    levels = []
    for _, start in places:
        begin = int((start + 0.22) * rate)
        end = int((start + 0.35) * rate)
        chunk = samples[begin:end]
        if len(chunk):
            levels.append(float(np.sqrt(np.mean(chunk ** 2))))
    if len(levels) < 2 or levels[0] <= 1e-6 or levels[-1] <= 1e-6:
        return 0.0
    return 20 * np.log10(levels[-1] / levels[0])


def report(name: str, path: Path, expected: int, places=None) -> None:
    if not path.is_file():
        print(f"  {name}: MISSING")
        return
    samples, rate = read(path)
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples ** 2)))
    found = onsets(samples, rate)
    integrated, true_peak = loudness(path)
    build = build_up(samples, rate, places) if places else 0.0
    print(f"  {name}")
    print(f"    {len(samples) / rate:5.2f}s  {len(found)} notes told apart "
          f"of {expected}  rms {rms:.3f}  peak {peak:.3f}")
    print(f"    loudness {integrated:+.1f} LUFS  true peak {true_peak:+.1f} dBTP"
          + (f"  level build-up {build:+.1f} dB" if places else ""))


def main() -> int:
    print("the demonstrations")
    for variant in ("responsive", "resonant"):
        folder = HERE / f"notes-{variant}"
        all_seven = offsets(folder, [n for n, _ in NOTES], GAP)
        five = offsets(folder, SEQUENCE, GAP)
        fast = offsets(folder, SEQUENCE, FAST_GAP)
        report(f"{variant}: all seven in jaw order",
               DEMO / f"{variant}-all-seven-in-jaw-order.wav", 7, all_seven)
        report(f"{variant}: the five-note sequence",
               DEMO / f"{variant}-close-encounters-five.wav", 5, five)
        report(f"{variant}: the fast five, tails overlapping",
               DEMO / f"{variant}-fast-five-overlapping.wav", 5, fast)

    print("\nthe comparisons against the bronze bell")
    bell_all = offsets(BELL / "notes", [n for n, _ in NOTES], GAP)
    bell_five = offsets(BELL / "notes", SEQUENCE, GAP)
    report("the bell: all seven in jaw order",
           BELL / "demo" / "all-seven-in-jaw-order.wav", 7, bell_all)
    report("the bell: the five-note sequence",
           BELL / "demo" / "close-encounters-five.wav", 5, bell_five)
    for variant in ("responsive", "resonant"):
        folder = HERE / f"notes-{variant}"
        # The comparison is the bell, a pause, then the horn.  The
        # places of the notes are the bell's, then the horn's own
        # shifted along by the length of the bell's half.
        horn_all = offsets(folder, [n for n, _ in NOTES], GAP)
        shift = sum(p + 1 for p, _ in bell_all) * GAP + \
            sum(length_of(folder, n) for n, _ in NOTES) + PAUSE
        horn_five = offsets(folder, SEQUENCE, GAP)
        shift_five = sum(p + 1 for p, _ in bell_five) * GAP + \
            sum(length_of(folder, n) for n in SEQUENCE) + PAUSE
        report(f"the bell then the {variant} horn: all seven",
               DEMO / f"ab-all-seven-bell-then-{variant}.wav", 14,
               bell_all + [(p, t + shift) for p, t in horn_all])
        report(f"the bell then the {variant} horn: the five",
               DEMO / f"ab-close-encounters-bell-then-{variant}.wav", 10,
               bell_five + [(p, t + shift_five) for p, t in horn_five])
        report(f"the bell then the {variant} horn: all seven, level matched",
               DEMO / f"ab-all-seven-level-matched-{variant}.wav", 14,
               bell_all + [(p, t + shift) for p, t in horn_all])
        report(f"the bell then the {variant} horn: the five, level matched",
               DEMO / f"ab-close-encounters-level-matched-{variant}.wav", 10,
               bell_five + [(p, t + shift_five) for p, t in horn_five])
    return 0


def length_of(folder: Path, position: int) -> float:
    with wave.open(str(folder / f"{position}-{slug(position)}.wav"), "rb") as h:
        return h.getnframes() / h.getframerate()


if __name__ == "__main__":
    raise SystemExit(main())
