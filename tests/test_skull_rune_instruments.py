"""The rune instruments: the recordings, and how they are chosen.

The rune sounds are no longer made - they are played back.  A rune
that is touched sounds a short bronze bell, and the skull's
demonstration of a pattern sounds a shofar at the same pitch.  These
tests are about the recordings themselves and about the one place
that decides which of them is played.

Nothing here is about how the sounds are heard: that is a matter for
listening.  What is checked here is that the files are the ones that
were auditioned, that they hold the notes they are named after, and
that nothing about them would click or crack.
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

import pytest

from oldskul.skull.rune_sounds import (
    FILE_SAMPLES,
    JAW_NOTES,
    PURPOSE_CLUE,
    PURPOSE_COMPLETE,
    PURPOSE_CORRECT,
    PURPOSE_NOTE,
    PURPOSE_WRONG,
    sound_for,
    sound_path,
)

#: How far a note may be from the one it is named after, in cents.
#: A quarter of a cent is the threshold of hearing; a quarter of a
#: tone is a long way past it.
TOLERANCE_CENTS = 25.0


def read(path: Path) -> tuple[list[float], int]:
    """A WAV file, as one channel of floats.

    Twenty-four bits is three bytes, little-endian, with the sign in
    the top bit: the ColdSkul soundtrack is twenty-four bits and the
    rest are sixteen.
    """
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        frames = handle.readframes(handle.getnframes())
    if width == 3:
        count = len(frames) // (3 * channels)
        data = []
        for index in range(count * channels):
            at = index * 3
            value = (
                frames[at] | (frames[at + 1] << 8) | (frames[at + 2] << 16)
            )
            if value & 0x800000:
                value -= 0x1000000
            data.append(value)
        values = [value / 8388608.0 for value in data]
    elif width == 2:
        data = struct.unpack(
            "<%dh" % (len(frames) // 2), frames[:len(frames) // 2 * 2]
        )
        values = [value / 32768.0 for value in data]
    else:
        raise AssertionError(f"{path.name} is {width * 8}-bit")
    if channels > 1:
        values = [
            sum(values[i:i + channels]) / channels
            for i in range(0, len(values), channels)
        ]
    return values, rate


def goertzel(samples: list[float], rate: int, frequency: float) -> float:
    """How much of a sound is at one frequency."""
    total = len(samples)
    k = int(0.5 + total * frequency / rate)
    omega = 2.0 * math.pi * k / total
    coefficient = 2.0 * math.cos(omega)
    s1 = s2 = 0.0
    for value in samples:
        s0 = value + coefficient * s1 - s2
        s2 = s1
        s1 = s0
    real = s1 - s2 * math.cos(omega)
    imaginary = s2 * math.sin(omega)
    return math.sqrt(real * real + imaginary * imaginary) / total


def near_note(path: Path, wanted: float) -> float:
    """The strongest partial close to a pitch.

    A bell is inharmonic and its loudest partial is not its note, so
    the search is kept near the pitch being looked for.  What matters
    is that the note is *there*, not that it is the loudest thing in
    the sound.
    """
    values, rate = read(path)
    # The steady part of the note, and no more of it than is needed.
    step = max(1, rate // 8000)
    values = values[::step]
    rate = rate // step
    length = len(values) / rate
    chunk = values[int(0.35 * length * rate):int(0.85 * length * rate)]
    if len(chunk) < 512:
        chunk = values[:512]
    best = 0.0
    found = wanted
    frequency = wanted - 30.0
    while frequency <= wanted + 30.0:
        strength = goertzel(chunk, rate, frequency)
        if strength > best:
            best = strength
            found = frequency
        frequency += 0.5
    return found


def cents(measured: float, wanted: float) -> float:
    return 1200.0 * math.log2(measured / wanted)


def rise_of(path: Path, frequency: float = 0.0) -> float:
    """How long the sound takes to reach its level, in seconds.

    With no pitch it measures the whole sound; with one it measures
    that pitch alone.
    """
    values, rate = read(path)
    step = max(1, rate // 200)
    levels = []
    for index in range(0, len(values) - step, step):
        chunk = values[index:index + step]
        if frequency:
            levels.append(goertzel(chunk, rate, frequency))
        else:
            levels.append(math.sqrt(sum(v * v for v in chunk) / len(chunk)))
    if not levels:
        return 0.0
    peak = max(levels)
    if peak <= 0:
        return 0.0
    high = next((i for i, l in enumerate(levels) if l >= peak * 0.9), None)
    if high is None:
        return 0.0
    low = 0
    for index in range(high, -1, -1):
        if levels[index] <= peak * 0.1:
            low = index
            break
    return (high - low) * step / rate


# ---- The files --------------------------------------------------------------


def test_every_recording_is_where_the_table_says() -> None:
    """The shipped files are the ones the table points at."""
    for name, sample in FILE_SAMPLES.items():
        path = sound_path(sample.resource)
        assert path is not None, f"{name}: {sample.resource} is not there"
        assert path.is_file(), name


def test_every_note_of_both_instruments_is_there() -> None:
    """Seven notes, two instruments, fourteen files."""
    for position, slug, _frequency in JAW_NOTES:
        for instrument in ("bell", "shofar"):
            name = f"{instrument}_jaw_{position}"
            assert name in FILE_SAMPLES, name
            assert FILE_SAMPLES[name].resource == f"{instrument}/{position}-{slug}.wav"


def test_the_bell_notes_are_short_and_the_shofar_notes_are_the_responsive_set() -> None:
    """The bell is the short set and the shofar is the 0.90 second set."""
    for position, slug, _frequency in JAW_NOTES:
        bell, rate = read(sound_path(f"bell/{position}-{slug}.wav"))
        assert len(bell) / rate == pytest.approx(0.5, abs=0.02)
        shofar, rate = read(sound_path(f"shofar/{position}-{slug}.wav"))
        assert len(shofar) / rate == pytest.approx(0.9, abs=0.02)


def test_the_samples_start_and_end_at_silence() -> None:
    """A file that starts or ends on a step is a file that clicks."""
    for position, slug, _frequency in JAW_NOTES:
        for instrument in ("bell", "shofar"):
            values, _rate = read(sound_path(f"{instrument}/{position}-{slug}.wav"))
            assert abs(values[0]) < 1e-4, f"{instrument} {position}"
            assert abs(values[-1]) < 1e-4, f"{instrument} {position}"


def test_the_samples_do_not_clip() -> None:
    """A sound that clips is a sound that hurts."""
    for name, sample in FILE_SAMPLES.items():
        values, _rate = read(sound_path(sample.resource))
        highest = max(abs(value) for value in values)
        assert highest <= 1.0, name
        assert highest > 0.05, f"{name} is silent"


def test_the_damped_sound_is_short_and_quiet() -> None:
    """A wrong answer is a dead knock, not a note."""
    values, rate = read(sound_path("wrong/damped-metal.wav"))
    assert len(values) / rate < 0.3
    highest = max(abs(value) for value in values)
    assert highest < 0.4, "the damped sound is as loud as a note"
    assert abs(values[0]) < 1e-4
    assert abs(values[-1]) < 1e-4


def test_the_damped_sound_has_no_ring() -> None:
    """It is damped: it is over long before the note would be.

    A note that rings for half a second would still be ringing when
    the player tried again, and the mistake would not be a mistake
    but a note.
    """
    values, rate = read(sound_path("wrong/damped-metal.wav"))
    window = int(rate * 0.02)
    level = math.sqrt(
        sum(v * v for v in values[-window:]) / window
    )
    assert level < 0.05, f"the damped sound is still ringing at {level:.3f}"


def test_the_bell_answers_at_once() -> None:
    """A struck bell is heard at once.

    The strike is there within a few milliseconds of the touch, so
    the rune answers the player straight away.  The *note* under the
    strike takes rather longer to come up - the hum of a bell is not
    there at the first instant - but the sound is.
    """
    for position, slug, _wanted in JAW_NOTES:
        attack = rise_of(sound_path(f"bell/{position}-{slug}.wav"))
        assert attack < 0.05, f"the bell's {slug} takes {attack * 1000:.0f} ms"


def test_the_shofar_takes_its_time() -> None:
    """A horn cannot answer at once: it has to be blown up to its note.

    This is the horn's nature and it is worth knowing: the note is
    not there in the first moments, so a player who taps quickly
    hears the shofar a little late.
    """
    for position, slug, _wanted in JAW_NOTES:
        attack = rise_of(sound_path(f"shofar/{position}-{slug}.wav"))
        assert attack > 0.05, f"the shofar's {slug} takes only {attack * 1000:.0f} ms"


# ---- The notes --------------------------------------------------------------


@pytest.mark.parametrize("position,slug,wanted", JAW_NOTES)
def test_the_bell_holds_the_note_it_is_named_after(position, slug, wanted):
    """The bell note is in tune with the note it stands for."""
    measured = near_note(sound_path(f"bell/{position}-{slug}.wav"), wanted)
    assert abs(cents(measured, wanted)) < TOLERANCE_CENTS, (
        f"the bell's {slug} is {cents(measured, wanted):+.1f} cents out"
    )


@pytest.mark.parametrize("position,slug,wanted", JAW_NOTES)
def test_the_shofar_holds_the_note_it_is_named_after(position, slug, wanted):
    """The shofar note is in tune with the note it stands for."""
    measured = near_note(sound_path(f"shofar/{position}-{slug}.wav"), wanted)
    assert abs(cents(measured, wanted)) < TOLERANCE_CENTS, (
        f"the shofar's {slug} is {cents(measured, wanted):+.1f} cents out"
    )


@pytest.mark.parametrize("position,slug,wanted", JAW_NOTES)
def test_the_two_instruments_hold_the_same_note(position, slug, wanted):
    """The note that is touched and the note that is shown are one note.

    This is the whole point of the two instruments being built on one
    mapping: the player hears the same note in both, so the pattern
    the skull demonstrates is the pattern they have to give.
    """
    bell = near_note(sound_path(f"bell/{position}-{slug}.wav"), wanted)
    shofar = near_note(sound_path(f"shofar/{position}-{slug}.wav"), wanted)
    assert abs(cents(bell, shofar)) < TOLERANCE_CENTS, (
        f"{slug}: the bell is at {bell:.1f} Hz and the shofar at "
        f"{shofar:.1f} Hz"
    )


# ---- The table --------------------------------------------------------------


def test_a_selection_is_the_bell_and_a_demonstration_is_the_shofar() -> None:
    """The two moments have the two instruments."""
    for position, _slug, _wanted in JAW_NOTES:
        assert sound_for(PURPOSE_NOTE, f"jaw{position}") == f"bell_jaw_{position}"
        assert sound_for(PURPOSE_CLUE, f"jaw{position}") == f"shofar_jaw_{position}"


def test_a_wrong_answer_is_the_damped_sound() -> None:
    assert sound_for(PURPOSE_WRONG, "jaw1") == "wrong_damped"


def test_a_correct_answer_is_the_note_that_was_just_given() -> None:
    """Nothing is stacked on the note."""
    assert sound_for(PURPOSE_CORRECT, "jaw1") is None


def test_the_end_of_a_stage_is_a_chime() -> None:
    """The end of a stage is a recorded chime, told apart by ritual."""
    cold = sound_for(PURPOSE_COMPLETE, "", "coldskul")
    burn = sound_for(PURPOSE_COMPLETE, "", "burnskul")
    assert cold in FILE_SAMPLES
    assert burn in FILE_SAMPLES
    assert cold != burn
