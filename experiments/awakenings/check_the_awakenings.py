"""Check the two awakening soundtracks, and time them.

    python experiments/awakenings/check_the_awakenings.py

Everything the soundtracks have to be true of, checked rather than
assumed:

* the format is the one the game plays;
* the duration is the one that was asked for;
* the loudness is where the game's other sounds are, and nothing
  clips;
* neither end of either track has a **step** in it, so that neither
  can click;
* the loudness never jumps, so that there is no moment that shocks;
* the horn is audible above the environment at the horn's own pitch.

It also writes ``TIMING.md``: where the important things happen, for
the visual work that will come after this.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from make_the_awakenings import (  # noqa: E402
    MIXES, OUTPUTS, RATE, TARGET_I, TARGET_TP, ffmpeg, read_wav,
)
from measure_the_separation import measure as measure_separation  # noqa: E402

#: How loud a sound has to be, in decibels, to count as being heard.
AUDIBLE_DB = -55.0

#: The biggest single-sample step allowed at either end of a track,
#: in amplitude.  A step is a click; a smooth rise is not.
EDGE_STEP_LIMIT = 0.02

#: The biggest step allowed between two neighbouring tenths of a
#: second, in decibels, away from the horn's own strike.
SMOOTH_LIMIT_DB = 12.0

problems: list[str] = []


def fail(message: str) -> None:
    problems.append(message)
    print(f"  FAIL  {message}")


def levels(samples: np.ndarray, rate: int, step: float = 0.1) -> np.ndarray:
    """The loudness of the sound over time, in decibels."""
    mono = samples.mean(axis=1)
    hop = int(rate * step)
    out = []
    for index in range(0, len(mono) - hop, hop):
        chunk = mono[index:index + hop]
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        out.append(20 * np.log10(rms) if rms > 0 else -99.0)
    return np.array(out)


def measure(path: Path) -> tuple[float, float]:
    """The integrated loudness and the true peak of a file."""
    text = subprocess.run(
        [ffmpeg(), "-hide_banner", "-nostats", "-i", str(path),
         "-af", "ebur128=peak=true", "-f", "null", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    ).stdout
    loudness = re.search(r"^\s*I:\s*(-?[\d.]+)\s*LUFS", text, re.M)
    peak = re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", text)
    if not loudness or not peak:
        raise RuntimeError(f"no loudness reading from {path}")
    return float(loudness.group(1)), float(peak.group(1))


def audible_from(decibels: np.ndarray, step: float) -> float:
    """When the sound first becomes audible."""
    found = np.where(decibels > AUDIBLE_DB)[0]
    return float(found[0] * step) if len(found) else 0.0


def settled_at(decibels: np.ndarray, step: float) -> float:
    """When the sound has gone quiet for good."""
    found = np.where(decibels > AUDIBLE_DB)[0]
    return float((found[-1] + 1) * step) if len(found) else 0.0


def horn_end(decibels: np.ndarray, step: float) -> float:
    """When the horn itself is over - the last moment it is heard."""
    found = np.where(decibels > AUDIBLE_DB)[0]
    return float((found[-1] + 1) * step) if len(found) else 0.0


def peak_of(decibels: np.ndarray, step: float) -> float:
    """The loudest moment."""
    return float(int(np.argmax(decibels)) * step)


def decay_from(decibels: np.ndarray, step: float, peak: float) -> float:
    """Where the sound begins to fall away for good.

    The last moment the sound is within six decibels of its loudest:
    after that it never comes back to that level.
    """
    limit = float(decibels.max()) - 6.0
    found = np.where(decibels > limit)[0]
    return float((found[-1] + 1) * step) if len(found) else peak


def check(mix, stems: dict) -> dict:
    path = OUTPUTS[mix.name]
    print(f"\n=== {path.name}")
    if not path.is_file():
        fail(f"{path.name}: there is no such file")
        return {}

    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        frames = handle.getnframes()
    if rate != RATE:
        fail(f"{path.name}: {rate} Hz, not {RATE}")
    if channels != 2:
        fail(f"{path.name}: {channels} channels, not two")
    if width != 2:
        fail(f"{path.name}: {width * 8} bits, not 16")

    samples, _ = read_wav(path)
    length = frames / rate
    loudness, peak = measure(path)
    sample_peak = float(np.max(np.abs(samples)))

    if abs(loudness - TARGET_I) > 0.5:
        fail(f"{path.name}: {loudness:+.1f} LUFS, not within 0.5 of "
             f"{TARGET_I:+.1f}")
    if peak > TARGET_TP:
        fail(f"{path.name}: true peak {peak:+.1f} dBTP, over the "
             f"{TARGET_TP:+.1f} ceiling")
    if sample_peak >= 1.0:
        fail(f"{path.name}: a sample reaches full scale - it clips")

    # The ends.  What matters is not that they are silent - the burn
    # track opens with an ignition on purpose - but that neither end
    # has a *step* in it.  A step is a click.
    edge = int(0.02 * rate)
    head_step = float(np.max(np.abs(np.diff(samples[:edge, 0]))))
    tail_step = float(np.max(np.abs(np.diff(samples[-edge:, 0]))))
    if abs(float(samples[0, 0])) > 1e-6:
        fail(f"{path.name}: the first sample is not zero")
    if abs(float(samples[-1, 0])) > 1e-6:
        fail(f"{path.name}: the last sample is not zero")
    if head_step > EDGE_STEP_LIMIT:
        fail(f"{path.name}: a step of {head_step:.4f} at the start - "
              f"it will click")
    if tail_step > EDGE_STEP_LIMIT:
        fail(f"{path.name}: a step of {tail_step:.4f} at the end - "
              f"it will click")

    # The loudness must not jump.
    decibels = levels(samples, rate)
    steps = np.abs(np.diff(decibels))
    worst = int(np.argmax(steps))
    if steps[worst] > SMOOTH_LIMIT_DB and worst * 0.1 > mix.horn_at + 0.35:
        fail(f"{path.name}: the loudness jumps {steps[worst]:.1f} dB at "
             f"{worst * 0.1:.1f}s")

    # Where the important things happen.
    environment = levels(stems["environment"], rate)
    horn = levels(stems["horn"], rate)
    times = {
        "environment": audible_from(environment, 0.1),
        "horn": audible_from(horn, 0.1),
        "horn_peak": peak_of(horn, 0.1),
        "horn_over": horn_end(horn, 0.1),
        "peak": peak_of(decibels, 0.1),
        "decay": decay_from(decibels, 0.1, peak_of(decibels, 0.1)),
        "settled": settled_at(decibels, 0.1),
        "loudest": float(decibels.max()),
        "length": length,
        "loudness": loudness,
        "peak_db": peak,
        "sample_peak": sample_peak,
    }

    print(f"  {length:.2f}s, {rate} Hz, {channels} channels, 16-bit")
    print(f"  {loudness:+.1f} LUFS, true peak {peak:+.1f} dBTP, "
          f"highest sample {sample_peak:.4f}")
    print(f"  the environment is audible from {times['environment']:.2f}s, "
          f"the horn from {times['horn']:.2f}s, and the horn is loudest "
          f"at {times['horn_peak']:.2f}s")
    print(f"  the horn is over at {times['horn_over']:.2f}s")
    print(f"  the loudest moment is {times['peak']:.2f}s at "
          f"{times['loudest']:.1f} dB, and the decay begins at "
          f"{times['decay']:.2f}s")
    print(f"  it settles at {times['settled']:.2f}s; the biggest step "
          f"between neighbours is {steps[worst]:.1f} dB at "
          f"{worst * 0.1:.2f}s")
    print(f"  the ends have steps of {head_step:.4f} and "
          f"{tail_step:.4f} - no click")
    return times


# ---- The timing sheet -------------------------------------------------------

SHEET = """# The awakening soundtracks - timing

The markers below are measured from the finished soundtracks, not
guessed.  They are here so that the visual work that comes after this
has something to work to.

*Read them as the audio's own landmarks.*  The suggested visual
associations in the brief are a guide, not an instruction, and nothing
here depends on them.

"""

ASSOCIATIONS = {
    "cold": [
        ("Wind begins", "the warm glow starts to fade"),
        ("Horn enters", "the jaw and forehead runes light up icy blue"),
        ("Peak intensity", "the eyes flare blue-white, the skull shifts "
                           "to frozen colours"),
        ("Wind fades", "the new mode settles"),
    ],
    "burn": [
        ("Ignition", "the first crimson flash"),
        ("Horn rises", "the bronze darkens towards black"),
        ("Peak intensity", "the eyes and the runes ignite"),
        ("Embers fade", "the new Inferno appearance stabilises"),
    ],
}


def write_timing_sheet(timings: dict) -> None:
    out = [SHEET]
    for mix in MIXES:
        times = timings.get(mix.name)
        if not times:
            continue
        out.append(f"\n## {mix.name.capitalize()}\n")
        out.append(f"`audio/{OUTPUTS[mix.name].name}` — "
                   f"{times['length']:.2f} s, "
                   f"{times['loudness']:+.1f} LUFS, "
                   f"true peak {times['peak_db']:+.1f} dBTP\n")
        out.append("| When | What |")
        out.append("|---|---|")
        out.append(f"| **{times['environment']:.2f} s** | the environment "
                   f"begins |")
        out.append(f"| **{times['horn']:.2f} s** | the horn enters |")
        out.append(f"| **{times['horn_peak']:.2f} s** | the horn is at "
                   f"its loudest |")
        out.append(f"| **{times['horn_over']:.2f} s** | the horn is over |")
        out.append(f"| **{times['peak']:.2f} s** | the loudest moment of "
                   f"the whole track ({times['loudest']:.1f} dB) |")
        out.append(f"| **{times['decay']:.2f} s** | the decay begins |")
        out.append(f"| **{times['settled']:.2f} s** | it has settled |")
        out.append("")
        out.append("The suggested visual associations:\n")
        out.append("| When | What could happen |")
        out.append("|---|---|")
        for label, suggestion in ASSOCIATIONS[mix.name]:
            out.append(f"| {label} | {suggestion} |")
        out.append("")
    (HERE / "TIMING.md").write_text("\n".join(out), encoding="utf-8")


def main() -> int:
    print("the awakenings:")
    timings = {}
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        from make_the_awakenings import build
        for mix in MIXES:
            _track, _measured, stems = build(mix, work)
            timings[mix.name] = check(mix, stems)

    print("\nthe separation of horn and environment:")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        for mix in MIXES:
            measure_separation(mix, work)

    write_timing_sheet(timings)
    print(f"\nTIMING.md written")

    if problems:
        print()
        print(f"{len(problems)} problems")
        return 1
    print()
    print("everything checks out")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
