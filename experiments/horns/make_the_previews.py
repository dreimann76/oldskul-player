"""Put the candidates together into previews to listen to.

    python experiments/horns/make_the_previews.py

Six previews: one for each of the six moments, and one of the whole
set.  Each candidate is separated from the next by a second and a
half of silence, so that they can be told apart by ear, and a cue sheet
says which is which and when it starts.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from make_the_candidates import CANDIDATES, RATE
from look_at_the_source import read_wav

HERE = Path(__file__).resolve().parent
CANDIDATES_DIR = HERE / "candidates"
OUT = HERE / "preview"

#: The silence between two candidates in a preview.
GAP = 1.5

ROLES = [
    ("cold-init", "ColdSkul - the ritual begins"),
    ("cold-stage", "ColdSkul - a stage is done"),
    ("burn-init", "BurnSkul - the ritual begins"),
    ("burn-stage", "BurnSkul - a stage is done"),
    ("cold-final", "ColdSkul - the last stage is done"),
    ("burn-final", "BurnSkul - the last stage is done"),
]


def write_wav(path: Path, samples: np.ndarray) -> None:
    """A WAV file: 44.1 kHz, one channel, sixteen bits.

    The scaling is by 32768 and not by 32767, so that a sample read
    from a file and written back again comes out exactly as it went
    in.  That is what lets the checker compare a preview against the
    candidates it is made of.
    """
    data = np.clip(samples, -1.0, 1.0)
    ints = np.clip(np.round(data * 32768.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(ints.tobytes())


def build(items: list, path: Path) -> list[tuple]:
    """A preview, and where each candidate starts inside it."""
    silence = np.zeros(int(GAP * RATE), dtype=np.float64)
    pieces = []
    cue = []
    clock = 0.0
    for index, candidate in enumerate(items):
        if index:
            pieces.append(silence)
            clock += GAP
        samples, _ = read_wav(candidate.path)
        cue.append((candidate, clock))
        pieces.append(samples)
        clock += len(samples) / RATE
    joined = np.concatenate(pieces)
    write_wav(path, joined)
    return cue


def main() -> int:
    OUT.mkdir(exist_ok=True)
    lines = []

    for role, title in ROLES:
        items = [c for c in CANDIDATES if c.role == role]
        path = OUT / f"{role}.wav"
        cue = build(items, path)
        lines.append(f"\n{path.name}  -  {title}")
        for candidate, start in cue:
            lines.append(
                f"    {start:6.2f}s   {candidate.letter}) {candidate.name}"
                f"   ({candidate.duration:.2f}s)"
            )
            lines.append(f"            {candidate.note}")
        print(f"{path.name:20s}  {len(items)} candidates")

    every = build(CANDIDATES, OUT / "all-the-candidates.wav")
    lines.append("\nall-the-candidates.wav  -  every candidate, in order")
    for candidate, start in every:
        lines.append(f"    {start:6.2f}s   {candidate.name}")
    print(f"{'all-the-candidates.wav':20s}  {len(every)} candidates")

    (OUT / "CUES.txt").write_text(
        "The horn audition previews\n"
        "===========================\n\n"
        "Every candidate is 1.5 seconds apart.  The times below are the\n"
        "start of each one inside its preview.\n"
        + "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    print(f"\n{len(ROLES) + 1} previews and a cue sheet in {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
