"""Put the rune samples into the package, where the player can reach them.

    python scripts/make_the_rune_samples.py

The player does not make its rune sounds: it plays recordings.  This
script puts those recordings where the running app can find them:

    src/oldskul/skull/assets/skull_relic/sounds/
        bell/1-g4.wav .. 7-f4.wav      the short bronze bell notes
        shofar/1-g4.wav .. 7-f4.wav    the responsive shofar notes
        wrong/damped-metal.wav         the sound of a wrong answer

The bell notes and the shofar notes come from the two auditions:

* ``experiments/bronze-bell/notes/`` - Benboncan's "Bronze Bell 2",
  licensed CC BY 4.0.  The short set, not the long decay.
* ``experiments/shofar/notes-responsive/`` - Sauron974's "Small
  Shofar", licensed CC0 1.0.  The 0.90 second responsive set.

Both sets use the same seven notes, so the same rune is the same note
in either instrument.

The damped sound for a wrong answer is made here, out of the bell: it
is the bell's low note with the ring taken out of it, so that it reads
as a dead knock rather than as a note.  It is not a sample from
anywhere else.

Nothing here runs at build time.  The files are committed, and this
script is how they are made again if the auditions change.
"""

from __future__ import annotations

import math
import shutil
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SOUNDS = ROOT / "src" / "oldskul" / "skull" / "assets" / "skull_relic" / "sounds"

BELL = ROOT / "experiments" / "bronze-bell" / "notes"
SHOFAR = ROOT / "experiments" / "shofar" / "notes-responsive"

#: The seven notes, by jaw position.
NOTES = (
    (1, "g4"),
    (2, "c4"),
    (3, "d5"),
    (4, "e5"),
    (5, "c5"),
    (6, "a4"),
    (7, "f4"),
)

#: The note the damped sound is made from.
DAMPED_FROM = (2, "c4")

#: How quickly the ring is taken out of the bell, in seconds.  This is
#: the time constant of the decay: after it, the sound is a third of
#: what it was.
DAMPING = 0.030

#: How long the damped sound is, in seconds.
DAMPED_SECONDS = 0.22

#: How loud the damped sound is, at its peak.  It is feedback, not a
#: note, and it must not be louder than one.
DAMPED_PEAK = 0.28

#: The corner of the low-pass that takes the brightness out of the
#: strike, in hertz.  Without it the damped sound is a bright tick.
DAMPED_CUTOFF = 900.0


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """A WAV file, as one channel of floats."""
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
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    else:
        raise ValueError(f"{path.name} is {width * 8}-bit")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def write_wav(path: Path, samples: np.ndarray, rate: int) -> None:
    """Write a WAV file, 16-bit mono."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(data.tobytes())


def low_pass(samples: np.ndarray, rate: int, cutoff: float) -> np.ndarray:
    """Take the brightness out of a sound.

    A one-pole filter, run forwards and backwards so that it does not
    add any phase of its own.
    """
    alpha = 1.0 - math.exp(-2.0 * math.pi * cutoff / rate)
    out = np.empty_like(samples)
    state = 0.0
    for index, value in enumerate(samples):
        state += alpha * (value - state)
        out[index] = state
    out = out[::-1].copy()
    state = 0.0
    for index, value in enumerate(out):
        state += alpha * (value - state)
        out[index] = state
    return out[::-1].copy()


def damped(samples: np.ndarray, rate: int) -> np.ndarray:
    """A struck note with the ring taken out of it."""
    total = int(DAMPED_SECONDS * rate)
    out = samples[:total].copy()
    if len(out) < total:
        out = np.pad(out, (0, total - len(out)))
    out = low_pass(out, rate, DAMPED_CUTOFF)
    times = np.arange(len(out)) / rate
    out *= np.exp(-times / DAMPING)
    # The last moment is faded, so that the file does not end on a
    # step - and a step is a click.
    fade = max(1, int(rate * 0.020))
    out[len(out) - fade:] *= np.linspace(1.0, 0.0, fade)
    peak = float(np.max(np.abs(out)))
    if peak > 0:
        out *= DAMPED_PEAK / peak
    return out


def main() -> int:
    for folder in ("bell", "shofar", "wrong"):
        target = SOUNDS / folder
        if target.is_dir():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)

    for position, slug in NOTES:
        name = f"{position}-{slug}.wav"
        shutil.copyfile(BELL / name, SOUNDS / "bell" / name)
        shutil.copyfile(SHOFAR / name, SOUNDS / "shofar" / name)
    print(f"the seven bell notes and the seven shofar notes are in place")

    position, slug = DAMPED_FROM
    source = BELL / f"{position}-{slug}.wav"
    samples, rate = read_wav(source)
    out = damped(samples, rate)
    write_wav(SOUNDS / "wrong" / "damped-metal.wav", out, rate)
    print(
        f"the damped sound is made from the bell's {slug.upper()} note: "
        f"{len(out) / rate:.2f}s, peak {float(np.max(np.abs(out))):.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
