"""Check the horn candidates and the previews.

    python experiments/horns/check_the_candidates.py

Everything the audition has to be true of, checked rather than
assumed:

* every candidate is where it should be, at the length it should be,
  in the format the game uses;
* every candidate is at the same loudness, and none of them is close
  to clipping;
* every candidate starts and ends at silence, so that none of them
  clicks when it is played;
* every preview contains exactly the candidates it should, in the
  right order, with silence between them and nothing overlapping;
* the previews are themselves within bounds.

It exits non-zero if anything is wrong, so it can be used as a check.
"""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

from make_the_candidates import CANDIDATES, GAPS, RATE, TARGET_I, TARGET_TP
from make_the_previews import GAP, OUT, ROLES
from look_at_the_source import read_wav
from measure_loudness import measure

HERE = Path(__file__).resolve().parent
CANDIDATES_DIR = HERE / "candidates"

#: How far the loudness may wander from the target.
LOUDNESS_TOLERANCE = 0.5

#: The level the very start and the very end of a candidate must be
#: below, so that playing it cannot click.  -40 dBFS: a step of a
#: hundredth of full scale at the edge of a file is inaudible, and the
#: horn's own fast attack is allowed to be heard through it.
EDGE_LIMIT = 0.01

problems: list[str] = []


def fail(message: str) -> None:
    problems.append(message)
    print(f"  FAIL  {message}")


def check_candidate(candidate) -> None:
    path = candidate.path
    name = candidate.name
    if not path.is_file():
        fail(f"{name}: there is no such file")
        return

    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        frames = handle.getnframes()
    if rate != RATE:
        fail(f"{name}: {rate} Hz, not {RATE}")
    if channels != 1:
        fail(f"{name}: {channels} channels, not one")
    if width != 2:
        fail(f"{name}: {width * 8} bits, not 16")
    length = frames / rate
    if abs(length - candidate.duration) > 0.02:
        fail(f"{name}: {length:.2f}s, not the {candidate.duration:.2f}s it was cut as")

    samples, _ = read_wav(path)
    loudness, peak = measure(path)
    if abs(loudness - TARGET_I) > LOUDNESS_TOLERANCE:
        fail(f"{name}: {loudness:+.1f} LUFS, not within "
             f"{LOUDNESS_TOLERANCE} of {TARGET_I:+.1f}")
    if peak > TARGET_TP:
        fail(f"{name}: true peak {peak:+.1f} dBTP, over the {TARGET_TP:+.1f} ceiling")
    if float(np.max(np.abs(samples))) >= 1.0:
        fail(f"{name}: a sample reaches full scale - it clips")

    # The ends.  A sample at the very edge of the file that is not
    # silent is a click waiting to happen.
    edge = int(0.005 * rate)
    head = float(np.max(np.abs(samples[:edge])))
    tail = float(np.max(np.abs(samples[-edge:])))
    if head > EDGE_LIMIT:
        fail(f"{name}: starts at {head:.4f}, not silent")
    if tail > EDGE_LIMIT:
        fail(f"{name}: ends at {tail:.4f}, not silent")

    # And the step at the very first and very last sample.
    if abs(float(samples[0])) > 1e-4 or abs(float(samples[-1])) > 1e-4:
        fail(f"{name}: the first or last sample is not zero")

    gap = GAPS[candidate.role]
    over = length - gap if gap else 0.0
    print(f"  {name:34s} {length:5.2f}s  {loudness:+6.1f} LUFS  "
          f"{peak:+6.1f} dBTP  "
          + (f"fits the {gap:.1f}s gap" if gap and over <= 0
             else f"runs {over:.2f}s past the {gap:.1f}s gap" if gap
             else "nothing follows it"))


def check_preview(role: str, items) -> None:
    path = OUT / f"{role}.wav"
    if not path.is_file():
        fail(f"{path.name}: there is no such file")
        return
    preview, rate = read_wav(path)

    loudness, peak = measure(path)
    if peak > TARGET_TP:
        fail(f"{path.name}: true peak {peak:+.1f} dBTP, over the ceiling")
    if float(np.max(np.abs(preview))) >= 1.0:
        fail(f"{path.name}: a sample reaches full scale - it clips")

    clock = 0.0
    for index, candidate in enumerate(items):
        if index:
            between = preview[int(clock * rate):int((clock + GAP) * rate)]
            loud = float(np.max(np.abs(between))) if len(between) else 1.0
            if loud > EDGE_LIMIT:
                fail(f"{path.name}: the gap before {candidate.letter} is not "
                     f"silent ({loud:.4f}) - two candidates overlap")
            clock += GAP
        samples, _ = read_wav(candidate.path)
        cut = preview[int(clock * rate):int(clock * rate) + len(samples)]
        if len(cut) != len(samples):
            fail(f"{path.name}: {candidate.letter} does not fit in the preview")
        elif not np.array_equal(cut, samples):
            worst = float(np.max(np.abs(cut - samples))) if len(cut) else 1.0
            fail(f"{path.name}: {candidate.letter} is not the sample that was "
                 f"cut (worst difference {worst:.6f})")
        clock += len(samples) / rate

    trailing = preview[int(clock * rate):]
    loud = float(np.max(np.abs(trailing))) if len(trailing) else 0.0
    if loud > EDGE_LIMIT:
        fail(f"{path.name}: the tail after the last candidate is not silent")
    print(f"  {path.name:20s} {len(items)} candidates, all present and "
          f"silent between")


def main() -> int:
    print("the candidates:")
    for candidate in CANDIDATES:
        check_candidate(candidate)

    print("\nthe previews:")
    for role, _ in ROLES:
        check_preview(role, [c for c in CANDIDATES if c.role == role])

    every = OUT / "all-the-candidates.wav"
    if not every.is_file():
        fail("all-the-candidates.wav: there is no such file")
    else:
        print(f"  {every.name:20s} {len(CANDIDATES)} candidates")

    cues = OUT / "CUES.txt"
    if not cues.is_file():
        fail("CUES.txt: there is no such file")
    else:
        text = cues.read_text(encoding="utf-8")
        missing = [c.name for c in CANDIDATES if c.name not in text]
        if missing:
            fail(f"CUES.txt does not mention: {', '.join(missing)}")
        else:
            print(f"  {cues.name:20s} every candidate is in it")

    # Nothing in the candidates folder that is not a candidate.  A file
    # left over from an earlier set would be heard by mistake.
    wanted = {c.name for c in CANDIDATES}
    strays = sorted(
        path.name for path in CANDIDATES_DIR.glob("*.wav")
        if path.name not in wanted
    )
    if strays:
        fail(f"the candidates folder holds files that are not candidates: "
             f"{', '.join(strays)}")
    else:
        print(f"  the candidates folder  {len(wanted)} files, and no others")

    print()
    if problems:
        print(f"{len(problems)} problems")
        return 1
    print("everything checks out")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
