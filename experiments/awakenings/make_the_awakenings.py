"""Make the two awakening soundtracks.

    python experiments/awakenings/make_the_awakenings.py

Two cinematic tracks, built from the approved material and nothing
else:

* **ColdSkul** - the war horn from ``experiments/horns/reserved/`` over
  the wind-and-blizzard bed, about seven seconds;
* **BurnSkul** - the dark cinematic horn from the same place over the
  ignition-and-embers bed, about twelve and a half seconds.

The horns are the centrepiece, so they are laid down at their own
level and the environment is turned down and gently ducked under them.
Nothing is synthesised, nothing is re-pitched, and neither horn is
shortened: the whole of the dark cinematic swell is there, with its
own progression intact.

The script is the record of the decisions.  Every number that shapes
the result - where each layer starts, how loud it is, how deeply it is
ducked - is a named constant at the top, and the file can be rebuilt
from the sources at any time.
"""

from __future__ import annotations

import math
import os
import re
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SOURCE = HERE / "source"
HORNS = ROOT / "experiments" / "horns" / "reserved"
OUT = HERE / "audio"

#: The rate everything is made at.  The environment beds and the dark
#: cinematic horn are already 48 kHz; the cold war horn is not.
RATE = 48000

#: Where the finished soundtracks are written.
OUTPUTS = {
    "cold": OUT / "coldskul-awakening.wav",
    "burn": OUT / "burnskul-awakening.wav",
}

#: The loudness the finished tracks are brought to, in LUFS.
#:
#: The sounds already in the game are at -16.2 LUFS (the bronze bell)
#: and -16.7 (the shofar), so a cinematic that is dramatic without
#: being painful sits in the same place.
TARGET_I = -16.5

#: The ceiling the true peak is held under, in dBFS.
TARGET_TP = -1.0

#: The level above which the mix is shaped rather than clipped, and the
#: level it is shaped towards.  This is the same pair the game's own
#: sound mixer uses, so a cinematic and a rune sound are shaped alike.
CLIP_LEVEL = 0.7
CLIP_CEILING = 10 ** (TARGET_TP / 20.0)

FFMPEG_CANDIDATES = (
    "C:/Program Files/Shotcut/ffmpeg.exe",
    "C:/Program Files/ffmpeg/bin/ffmpeg.exe",
    "C:/ffmpeg/bin/ffmpeg.exe",
)


# ---- The mix ----------------------------------------------------------------


@dataclass
class Mix:
    """One soundtrack, and how it is put together."""

    name: str
    environment: Path
    horn: Path
    #: When the environment starts, in seconds.
    environment_at: float = 0.0
    #: When the horn starts, in seconds.
    horn_at: float = 0.0
    #: The environment's level, in decibels, before the duck.
    environment_db: float = 0.0
    #: The horn's level, in decibels.
    horn_db: float = 0.0
    #: How far the environment is pulled down under the horn, in
    #: decibels.  Zero means no duck at all.
    duck_db: float = 0.0
    #: The level, in decibels below the horn's own loudest point, at
    #: which the duck lets go altogether.
    duck_floor_db: float = -14.0
    #: How quickly the duck pulls down, and how quickly it lets go.
    duck_attack: float = 0.12
    duck_release: float = 0.50
    #: A fade at the very start and the very end of the whole track.
    edge_fade: float = 0.030
    notes: list[str] = field(default_factory=list)


#: The two soundtracks.
MIXES = (
    Mix(
        name="cold",
        environment=SOURCE / "03_cold_wind_to_blizzard.wav",
        horn=HORNS / "cold-final-war-horn.wav",
        environment_at=0.0,
        horn_at=0.60,
        environment_db=-11.0,
        horn_db=0.0,
        duck_db=3.0,
        notes=[
            "The wind is turned down and the horn is not, so the horn "
            "is above the wind throughout.",
            "The bed is only ducked three decibels, and only while the "
            "horn is loud - the blizzard's own rise and its climax are "
            "left as they were recorded.",
        ],
    ),
    Mix(
        name="burn",
        environment=SOURCE / "07_burn_ignition_to_embers.wav",
        horn=HORNS / "burn-final-cinematic-horn.wav",
        environment_at=0.0,
        horn_at=0.25,
        environment_db=2.0,
        horn_db=0.0,
        duck_db=4.0,
        notes=[
            "The fire is turned up two decibels so that the crackle is "
            "heard under the horn; the ignition is left sharp.",
            "The duck is deeper here because the dark horn is the "
            "centrepiece and it has a much longer body.",
        ],
    ),
)


# ---- Reading and writing ----------------------------------------------------


def ffmpeg() -> str:
    asked = os.environ.get("OLDSKUL_FFMPEG")
    if asked and Path(asked).is_file():
        return asked
    for candidate in FFMPEG_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return "ffmpeg"


def run(args: list[str]) -> str:
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"{args[0]} failed ({result.returncode}):\n{result.stderr[-2000:]}"
        )
    return result.stdout + result.stderr


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """A WAV file as float samples, one row per frame."""
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        raw = handle.readframes(handle.getnframes())
    if width == 3:
        data = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        value = (data[:, 0] | (data[:, 1] << 8) | (data[:, 2] << 16))
        value = np.where(value & 0x800000, value - 0x1000000, value)
        data = value.astype(np.float64) / 8388608.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    else:
        raise ValueError(f"{path.name} is {width * 8}-bit")
    if channels > 1:
        data = data.reshape(-1, channels)
    else:
        data = data.reshape(-1, 1)
    return data, rate


def resample(path: Path, work: Path) -> Path:
    """A source at the rate the mix is made at."""
    target = work / (path.stem + f"-{RATE}.wav")
    run([
        ffmpeg(), "-hide_banner", "-v", "error", "-y", "-i", str(path),
        "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s16le", str(target),
    ])
    return target


def write_wav(path: Path, data: np.ndarray, rate: int = RATE) -> None:
    """A WAV file: 48 kHz, two channels, sixteen bits."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(data, -1.0, 1.0)
    ints = np.clip(np.round(clipped * 32768.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(data.shape[1])
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(ints.tobytes())


# ---- The duck ----------------------------------------------------------------


def envelope(data: np.ndarray, rate: int, window: float = 0.02) -> np.ndarray:
    """The loudness of a signal over time, in decibels, per sample."""
    mono = data.mean(axis=1)
    step = max(1, int(rate * window))
    count = len(mono) // step
    levels = np.array([
        float(np.sqrt(np.mean(mono[index * step:(index + 1) * step] ** 2)))
        for index in range(count)
    ])
    with np.errstate(divide="ignore"):
        decibels = 20 * np.log10(np.maximum(levels, 1e-9))
    if len(decibels):
        decibels -= decibels.max()
    # Straight out to every sample.
    stretched = np.interp(
        np.arange(len(mono)), np.arange(len(decibels)) * step, decibels
    )
    return stretched


def duck_curve(horn_db: np.ndarray, rate: int, depth: float,
               floor_db: float, attack: float, release: float) -> np.ndarray:
    """How far the environment is pulled down, in decibels, per sample.

    The horn's own level is normalised so that its loudest moment is
    zero.  The pull grows as the horn comes up to its loudest and lets
    go as it fades away, so the environment is pushed down only while
    the horn is at its best - the environment's own shape is left alone.

    It is smoothed with different times for the two directions, so that
    it moves gently and never pumps.
    """
    if depth <= 0.0:
        return np.zeros(len(horn_db))

    # How much of the full pull is wanted at each moment.
    want = np.clip((horn_db - floor_db) / (0.0 - floor_db), 0.0, 1.0) * depth

    # One-pole smoothing, in decibels: down quickly, up slowly.
    out = np.empty_like(want)
    current = 0.0
    down = math.exp(-1.0 / max(1.0, rate * attack))
    up = math.exp(-1.0 / max(1.0, rate * release))
    for index in range(len(want)):
        target = want[index]
        if target < current:
            current = target + (current - target) * down
        else:
            current = target + (current - target) * up
        out[index] = current
    return out


# ---- Building one track -----------------------------------------------------


def build(mix: Mix, work: Path) -> tuple[np.ndarray, dict]:
    """One soundtrack, and what was measured on the way."""
    environment, _ = read_wav(resample(mix.environment, work))
    horn, _ = read_wav(resample(mix.horn, work))

    total = int(max(
        mix.environment_at + len(environment) / RATE,
        mix.horn_at + len(horn) / RATE,
    ) * RATE)
    track = np.zeros((total, 2), dtype=np.float64)

    # The horn, at its own level, placed where it belongs.
    horn_gain = 10 ** (mix.horn_db / 20.0)
    horn_start = int(mix.horn_at * RATE)
    horn_track = np.zeros((total, 2), dtype=np.float64)
    horn_track[horn_start:horn_start + len(horn)] = horn * horn_gain

    # The environment, at its own level, placed where it belongs.
    environment_gain = 10 ** (mix.environment_db / 20.0)
    environment_start = int(mix.environment_at * RATE)

    # The duck: the environment is pulled down while the horn is loud.
    # The curve is worked out over the whole track - the horn's own
    # place in it is already counted - and then taken for the part of
    # it that the environment occupies.
    reduction = duck_curve(
        envelope(horn_track, RATE),
        RATE,
        mix.duck_db,
        mix.duck_floor_db,
        mix.duck_attack,
        mix.duck_release,
    )
    here = reduction[environment_start:environment_start + len(environment)]
    ducked = environment * (10 ** (-here / 20.0))[:, None] * environment_gain

    track[environment_start:environment_start + len(ducked)] += ducked
    track += horn_track

    # A fade at each end of the whole track, so that it cannot click.
    edge = max(1, int(mix.edge_fade * RATE))
    fade = np.ones(total)
    fade[:edge] = np.linspace(0.0, 1.0, edge)
    fade[-edge:] = np.linspace(1.0, 0.0, edge)
    track *= fade[:, None]

    # The peaks are shaped rather than cut off.
    shaped = shape_peaks(track)
    measured = {
        "shaped": int(np.sum(np.abs(track) > CLIP_LEVEL)),
        "after": float(np.max(np.abs(shaped))),
    }
    stems = {"environment": ducked, "horn": horn_track}
    return shaped, measured, stems


def shape_peaks(track: np.ndarray) -> np.ndarray:
    """The peaks of a mix are shaped, not clipped.

    This is the same shaping the game's own sound mixer uses: nothing
    below -3 dBFS is touched at all, and what is above it is drawn
    towards a ceiling that leaves room for the encode that follows.
    """
    out = track.copy()
    for column in range(out.shape[1]):
        values = out[:, column]
        loud = np.abs(values) > CLIP_LEVEL
        if not loud.any():
            continue
        size = np.abs(values[loud])
        over = (size - CLIP_LEVEL) / (1.0 - CLIP_LEVEL)
        shaped = CLIP_LEVEL + (CLIP_CEILING - CLIP_LEVEL) * np.tanh(over)
        values[loud] = np.sign(values[loud]) * shaped
        out[:, column] = values
    return out


def measure(path: Path) -> tuple[float, float]:
    """The integrated loudness and the true peak of a file."""
    text = run([
        ffmpeg(), "-hide_banner", "-nostats", "-i", str(path),
        "-af", "ebur128=peak=true", "-f", "null", "-",
    ])
    loudness = re.search(r"^\s*I:\s*(-?[\d.]+)\s*LUFS", text, re.M)
    peak = re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", text)
    if not loudness or not peak:
        raise RuntimeError(f"no loudness reading from {path}")
    return float(loudness.group(1)), float(peak.group(1))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        for mix in MIXES:
            target = OUTPUTS[mix.name]
            track, measured, stems = build(mix, work)
            if os.environ.get("OLDSKUL_WRITE_STEMS"):
                for name, stem in stems.items():
                    stem_start = int(mix.environment_at * RATE)
                    write_wav(work / f"{mix.name}-{name}.wav", stem)
            write_wav(target, track)
            before, peak_before = measure(target)

            # Bring it to the level the game is at.
            gain = TARGET_I - before
            track = track * (10 ** (gain / 20.0))
            write_wav(target, track)
            after, peak_after = measure(target)

            # If that brought it too close to full scale, take it back
            # to the ceiling by shaping the peak once more.
            if peak_after > TARGET_TP:
                track = shape_peaks(track)
                write_wav(target, track)
                after, peak_after = measure(target)

            length = len(track) / RATE
            print(f"{target.name:28s} {length:6.2f}s  {after:+6.1f} LUFS  "
                  f"{peak_after:+6.1f} dBTP  "
                  f"(shaped {measured['shaped']} samples)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
