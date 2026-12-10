"""Cut the horn candidates.

    python experiments/horns/make_the_candidates.py

Three recordings go in, and fifteen candidate excerpts come out.  Each
one is a natural piece of a real horn call, cut where the horn itself
falls quiet, faded gently at the edges, and brought to the same loudness
as everything else in the game.

Nothing here is wired into the player.  These are files to listen to.
"""

from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from look_at_the_source import read_wav
from measure_loudness import ffmpeg, measure, run

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
OUT = HERE / "candidates"

VIKING = SOURCE / "856540__artiom_constantinov__medieval-viking-horn.wav"
DARK = SOURCE / "714562__anderson91santos__war-horn-dark-cinematic-sound-effect.m4a"
WAR = SOURCE / "539956__adharca__war-horn.wav"

# The level the game is already at.  The bronze bell measures -16.2
# LUFS and the shofar -16.7, so the horns are brought to the same place
# and the three instruments sit together.
TARGET_I = -16.0
TARGET_TP = -1.0
TARGET_LRA = 7.0

RATE = 44100


@dataclass
class Candidate:
    """One excerpt, and why it is there."""

    role: str
    letter: str
    slug: str
    source: Path
    start: float
    end: float
    fade_in: float = 0.025
    fade_out: float = 0.120
    note: str = ""

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def name(self) -> str:
        return f"{self.role}-{self.letter}-{self.slug}.wav"

    @property
    def path(self) -> Path:
        return OUT / self.name


# ---------------------------------------------------------------------------
# The calls in each source, found by find_the_calls.py.
#
# The viking horn has thirteen calls with real silence between them:
#
#     1.  0.26 -  3.22   peak 0.943 at 1.61
#     2.  5.12 -  7.74   peak 0.868 at 6.83
#     3.  9.90 - 12.78   peak 0.704 at 10.24
#     4. 14.78 - 17.58   peak 0.704 at 16.39
#     5. 19.52 - 21.82   peak 0.781 at 20.32
#     6. 23.78 - 26.50   peak 0.774 at 24.98
#     7. 27.56 - 28.10   peak 0.553 at 27.77     (a short blast)
#     8. 28.68 - 31.04   peak 0.729 at 30.18
#     9. 32.70 - 35.40   peak 0.603 at 34.97
#    10. 37.38 - 39.98   peak 0.627 at 38.60
#    11. 41.96 - 44.86   peak 0.894 at 43.68
#    12. 46.92 - 49.34   peak 0.529 at 47.30
#    13. 51.36 - 53.36   peak 0.777 at 52.81
#
# The dark cinematic horn is one long swell with no silence in it, from
# 0.38 to 11.60, peaking at 2.13.  The war horn is one short call from
# 0.04 to 4.32, peaking at 0.57, with a long reverberant tail.
# ---------------------------------------------------------------------------

CANDIDATES: list[Candidate] = [
    # -- ColdSkul: the ritual opens with a short, natural horn call ------
    #
    # The gap between the ritual beginning and the first note of the
    # demonstration is SWEEP_SECONDS, 1.6 seconds.  A call longer than
    # that runs on into the first clue note.
    Candidate(
        role="cold-init", letter="a", slug="short-blast",
        source=VIKING, start=27.54, end=28.48, fade_out=0.200,
        note="the short blast the player made between two long calls; "
             "a whole call, and the shortest one in the recording",
    ),
    Candidate(
        role="cold-init", letter="b", slug="rising",
        source=VIKING, start=0.26, end=1.74, fade_out=0.350,
        note="the first call in the recording, up to the moment it is "
             "loudest",
    ),
    Candidate(
        role="cold-init", letter="c", slug="whole-call",
        source=VIKING, start=51.34, end=53.44, fade_out=0.300,
        note="the last call in the recording, whole, with its own ending",
    ),

    # -- ColdSkul: the stage is done, a restrained ceremonial phrase -----
    #
    # The gap between one stage finishing and the next one beginning is
    # COMPLETE_SECONDS, 1.4 seconds.
    Candidate(
        role="cold-stage", letter="a", slug="one-call",
        source=VIKING, start=9.78, end=12.86, fade_out=0.300,
        note="a single call, let go the way the horn lets go",
    ),
    Candidate(
        role="cold-stage", letter="b", slug="the-pair",
        source=VIKING, start=27.54, end=30.98, fade_out=0.350,
        note="the recording's own two-blast phrase: the short call and "
             "the long one that follows it",
    ),
    Candidate(
        role="cold-stage", letter="c", slug="the-war-horn",
        source=WAR, start=0.04, end=1.40, fade_in=0.080, fade_out=0.350,
        note="the war horn and its room, cut short so that it finishes "
             "inside the gap",
    ),

    # -- BurnSkul: the ritual opens with a shortened dark horn call ------
    #
    # The dark horn is one swell with no silence in it, so it can only
    # be shortened from the front: these are three lengths of the same
    # natural call.
    Candidate(
        role="burn-init", letter="a", slug="short",
        source=DARK, start=0.30, end=1.45, fade_out=0.400,
        note="the dark horn, from its own attack, cut short",
    ),
    Candidate(
        role="burn-init", letter="b", slug="medium",
        source=DARK, start=0.30, end=1.90, fade_out=0.400,
        note="the same call, a little longer",
    ),
    Candidate(
        role="burn-init", letter="c", slug="to-the-peak",
        source=DARK, start=0.30, end=2.40, fade_out=0.400,
        note="the same call, through its peak",
    ),

    # -- BurnSkul: the stage is done, heavier and more ominous -----------
    Candidate(
        role="burn-stage", letter="a", slug="from-the-attack",
        source=DARK, start=0.30, end=3.20, fade_out=0.400,
        note="the swell from its attack through its peak",
    ),
    Candidate(
        role="burn-stage", letter="b", slug="the-heavy-body",
        source=DARK, start=1.10, end=4.10, fade_in=0.120, fade_out=0.400,
        note="the heavy middle of the swell, cut out of it, with no rise",
    ),
    Candidate(
        role="burn-stage", letter="c", slug="the-war-horn",
        source=WAR, start=0.04, end=2.70, fade_in=0.080, fade_out=0.450,
        note="the war horn and its room - a rougher and older-sounding "
             "horn than the dark one",
    ),

    # -- The last puzzle of the frost ritual: something atmospheric ------
    #
    # Nothing follows the last stage, so nothing is cut short here.
    Candidate(
        role="cold-final", letter="a", slug="one-long-call",
        source=VIKING, start=0.26, end=3.30, fade_out=0.300,
        note="the viking horn at full length",
    ),
    Candidate(
        role="cold-final", letter="b", slug="two-calls",
        source=VIKING, start=0.26, end=7.92, fade_out=0.300,
        note="the first two calls of the recording, with the real silence "
             "between them left in",
    ),
    Candidate(
        role="cold-final", letter="c", slug="the-war-horn",
        source=WAR, start=0.04, end=4.34, fade_in=0.080, fade_out=0.500,
        note="the war horn whole, with the reverberance it was recorded "
             "with",
    ),

    # -- The last puzzle of the dark ritual: a fuller dark section ------
    Candidate(
        role="burn-final", letter="a", slug="the-peak",
        source=DARK, start=0.30, end=3.60, fade_out=0.500,
        note="the dark horn through its peak",
    ),
    Candidate(
        role="burn-final", letter="b", slug="the-body",
        source=DARK, start=0.30, end=6.60, fade_out=0.500,
        note="the whole body of the swell",
    ),
    Candidate(
        role="burn-final", letter="c", slug="the-whole-swell",
        source=DARK, start=0.30, end=12.20, fade_out=0.500,
        note="the whole thing, through its long tail",
    ),
]

#: The gap each role has to fit into, and where it comes from.
#:
#: The ritual begins with a sweep across the jaw (SWEEP_SECONDS), and
#: the demonstration starts after it.  One stage ends and the next
#: begins COMPLETE_SECONDS later.
GAPS: dict[str, float] = {
    "cold-init": 1.6,
    "cold-stage": 1.4,
    "burn-init": 1.6,
    "burn-stage": 1.4,
    "cold-final": 0.0,
    "burn-final": 0.0,
}


def decode(source: Path, work: Path) -> Path:
    """A source, decoded to the rate and depth the game uses."""
    target = work / (source.stem + ".wav")
    run([
        ffmpeg(), "-hide_banner", "-v", "error", "-y", "-i", str(source),
        "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(target),
    ])
    return target


def trim(decoded: Path, candidate: Candidate, work: Path) -> Path:
    """The excerpt, cut and faded, before it is brought to its level.

    The cut is made inside the filter chain rather than with a seek,
    and the timestamps are put back to zero afterwards.  That matters:
    a seek leaves the frames with the timestamps they had in the
    original recording, and ``afade`` counts its fades in *those*
    timestamps - so a fade meant for the first two seconds of the
    excerpt would land somewhere else entirely, and would silence the
    whole thing.
    """
    target = work / (candidate.name.replace(".wav", "-trimmed.wav"))
    fade_out_at = max(0.0, candidate.duration - candidate.fade_out)
    filters = (
        f"atrim=start={candidate.start:.3f}:end={candidate.end:.3f},"
        "asetpts=N/SR/TB,"
        f"afade=t=in:st=0:d={candidate.fade_in:.3f},"
        f"afade=t=out:st={fade_out_at:.3f}:d={candidate.fade_out:.3f}"
    )
    run([
        ffmpeg(), "-hide_banner", "-v", "error", "-y", "-i", str(decoded),
        "-af", filters, "-c:a", "pcm_s16le", str(target),
    ])
    return target


def normalise(trimmed: Path, candidate: Candidate) -> tuple[float, float, float, float, bool]:
    """The excerpt, brought to the level the game is at.

    A plain gain, measured rather than guessed: the loudness of the
    trimmed excerpt is read, and the difference between that and the
    target is applied.  Nothing else touches the sound - unless the
    result would be too close to full scale, in which case a true-peak
    limiter is put in, working on a 4x oversampled signal so that it
    limits what a listener actually hears rather than what the samples
    say.
    """
    before, _ = measure(trimmed)
    gain = TARGET_I - before
    filters = f"volume={gain:.3f}dB"

    run([
        ffmpeg(), "-hide_banner", "-v", "error", "-y", "-i", str(trimmed),
        "-af", filters, "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le",
        str(candidate.path),
    ])
    after, peak = measure(candidate.path)

    limited = False
    if peak > TARGET_TP:
        limit = 10 ** (TARGET_TP / 20.0)
        filters = (
            f"volume={gain:.3f}dB,"
            "aresample=176400,"
            f"alimiter=limit={limit:.4f}:level=disabled:attack=5:release=50,"
            "aresample=44100"
        )
        run([
            ffmpeg(), "-hide_banner", "-v", "error", "-y", "-i", str(trimmed),
            "-af", filters, "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le",
            str(candidate.path),
        ])
        after, peak = measure(candidate.path)
        limited = True
    return before, after, peak, gain, limited


def true_peak(path: Path) -> float:
    """The highest sample in the file, in dBFS."""
    samples, _ = read_wav(path)
    peak = float(np.max(np.abs(samples)))
    if peak <= 0:
        return -99.0
    return 20 * np.log10(peak)


def main() -> int:
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        decoded = {
            path: decode(path, work)
            for path in (VIKING, DARK, WAR)
        }
        for candidate in CANDIDATES:
            trimmed = trim(decoded[candidate.source], candidate, work)
            before, after, peak, gain, limited = normalise(trimmed, candidate)
            samples, rate = read_wav(candidate.path)
            sample_peak = float(np.max(np.abs(samples)))
            flag = "  (limited)" if limited else ""
            gap = GAPS[candidate.role]
            if gap:
                over = candidate.duration - gap
                fits = "fits" if over <= 0 else f"over by {over:.2f}s"
            else:
                fits = ""
            print(f"{candidate.name:34s}  {candidate.duration:5.2f}s  "
                  f"{before:+.1f} -> {after:+.1f} LUFS  "
                  f"true peak {peak:+.1f} dBTP  sample peak {sample_peak:.3f}"
                  f"  {fits}{flag}")
    print(f"\n{len(CANDIDATES)} candidates in {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
