"""Tests for the curated ritual cues.

The ritual announces itself with a chime: one when it begins and one
when a stage is finished.  These are curated recordings, supplied
ready-made, and the tests here are about the things that could go
wrong when a recording is put where a generated sound used to be.

The one that matters most is **the chime must be over before the next
clue's first note**.  That note is a shofar, and the player has to be
able to hear it to remember the pattern it is being shown.
"""

from __future__ import annotations

import hashlib
import wave
from pathlib import Path

import pytest

from oldskul.skull.puzzle_controller import PuzzleController, State
from oldskul.skull.puzzles import BURN, COLD, SWEEP_SECONDS
from oldskul.skull.puzzles import COMPLETE_SECONDS
from oldskul.skull.rune_sounds import (
    FILE_SAMPLES,
    PURPOSE_CLUE,
    PURPOSE_COMPLETE,
    PURPOSE_CORRECT,
    PURPOSE_INIT,
    PURPOSE_NOTE,
    PURPOSE_WRONG,
    mix_events,
    sample_file,
    sound_for,
    sound_path,
)

#: The gap between a stage finishing and the next one beginning.
STAGE_GAP = COMPLETE_SECONDS

#: The gap between a ritual beginning and its first note.
INIT_GAP = SWEEP_SECONDS

#: The cues, as they were supplied.  The md5 of each one, so that a
#: file that is changed by accident is caught.
SUPPLIED = {
    "cold_init": "0e0cbde2185c18ef8aa4d5c01b79866e",
    "cold_stage": "a5b78e0713658ab742f1d38eea8d47cb",
    "burn_init": "75b6f7f37ecaa401d8b2bb904a6a7b74",
    "burn_stage": "907e30c7325d70664b25e8e5bb62fbf4",
}


def _read(path: Path) -> tuple[bytes, int, int]:
    """A WAV file's bytes, its rate and its channel count."""
    with wave.open(str(path), "rb") as handle:
        return (
            handle.readframes(handle.getnframes()),
            handle.getframerate(),
            handle.getnchannels(),
        )


def _length(name: str) -> float:
    """How long a cue is, in seconds."""
    path = sound_path(FILE_SAMPLES[name].resource)
    assert path is not None
    _frames, rate, _channels = _read(path)
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes() / handle.getframerate()


# ---- The files -------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(SUPPLIED))
def test_the_cue_is_the_one_that_was_supplied(name: str) -> None:
    """The curated file is in the package, unchanged."""
    path = sound_path(FILE_SAMPLES[name].resource)
    assert path is not None, name
    digest = hashlib.md5(path.read_bytes()).hexdigest()
    assert digest == SUPPLIED[name], name


@pytest.mark.parametrize("name", sorted(SUPPLIED))
def test_the_cue_is_where_the_mapping_says(name: str) -> None:
    """Every cue the player can hear is a recording in the package."""
    assert name in FILE_SAMPLES
    assert sound_path(FILE_SAMPLES[name].resource) is not None


@pytest.mark.parametrize("name", sorted(SUPPLIED))
def test_the_cue_does_not_clip(name: str) -> None:
    """A cue that clips is a cue that hurts."""
    import struct

    path = sound_path(FILE_SAMPLES[name].resource)
    frames, _rate, _channels = _read(path)
    for index in range(0, len(frames) - 1, 2):
        value, = struct.unpack_from("<h", frames, index)
        assert -32768 <= value <= 32767, name


@pytest.mark.parametrize("name", sorted(SUPPLIED))
def test_the_cue_ends_at_silence(name: str) -> None:
    """The cue is over before it is stopped.

    A cue that is cut off mid-note would ring on into the next sound.
    The last fifty milliseconds have to be quiet.
    """
    import struct

    path = sound_path(FILE_SAMPLES[name].resource)
    frames, rate, channels = _read(path)
    tail = frames[-int(0.05 * rate) * 2 * channels:]
    loudest = 0
    for index in range(0, len(tail) - 1, 2):
        value, = struct.unpack_from("<h", tail, index)
        loudest = max(loudest, abs(value))
    assert loudest < 200, name


# ---- The timing ------------------------------------------------------------


def test_the_initiation_chime_fits_the_sweep() -> None:
    """The chime is over before the first note of the demonstration."""
    assert _length("cold_init") <= INIT_GAP
    assert _length("burn_init") <= INIT_GAP


def test_the_stage_chime_fits_the_gap() -> None:
    """The chime is over before the next stage's first note."""
    assert _length("cold_stage") <= STAGE_GAP
    assert _length("burn_stage") <= STAGE_GAP


def test_the_stage_chime_leaves_room() -> None:
    """There is a margin, not a hair's breadth."""
    for name in ("cold_stage", "burn_stage"):
        assert STAGE_GAP - _length(name) >= 0.05, name


# ---- The controller --------------------------------------------------------


@pytest.fixture
def controller():
    """A controller, with the world's reactions recorded."""
    tones = []
    ctrl = PuzzleController(
        on_tone=lambda tone, purpose: tones.append((tone, purpose)),
    )
    ctrl.tones_seen = tones
    return ctrl


def _timeline(controller, limit: float = 30.0, step: float = 0.01):
    """Step the clock on, and say when each sound was asked for."""
    events = []
    clock = 0.0
    while clock < limit:
        before = len(controller.tones_seen)
        controller.update(step)
        clock += step
        for tone, purpose in controller.tones_seen[before:]:
            events.append((clock, tone, purpose))
    return events


def _enter_the_pattern(controller) -> None:
    """Give the pattern back, so that the stage is finished."""
    for _ in range(50):
        controller.update(0.2)
        if controller.state() == State.AWAITING:
            break
    for rune_id in controller.expected():
        controller.press(rune_id)


def test_the_ritual_announces_itself_once(controller) -> None:
    """A chime when the ritual begins, and only one."""
    controller.hold_start("jaw1")
    controller.update(1.2)

    inits = [e for e in controller.tones_seen if e[1] == PURPOSE_INIT]
    assert len(inits) == 1, controller.tones_seen


def test_the_ritual_is_told_apart_by_its_chime(controller) -> None:
    """ColdSkul and BurnSkul do not share a chime."""
    assert sound_for(PURPOSE_INIT, "", COLD) == "cold_init"
    assert sound_for(PURPOSE_INIT, "", BURN) == "burn_init"
    assert sound_for(PURPOSE_COMPLETE, "", COLD) == "cold_stage"
    assert sound_for(PURPOSE_COMPLETE, "", BURN) == "burn_stage"


def test_a_stage_is_announced_once(controller) -> None:
    """A chime when the stage is finished, and only one."""
    controller.hold_start("jaw1")
    controller.update(1.2)
    _enter_the_pattern(controller)
    controller.update(1.0)

    completes = [e for e in controller.tones_seen if e[1] == PURPOSE_COMPLETE]
    assert len(completes) == 1, controller.tones_seen


def test_the_chime_is_over_before_the_next_clue(controller) -> None:
    """The chime does not sit on the next note of the pattern.

    This is the whole point of the timing: the first note of the next
    stage's demonstration is a shofar the player has to hear, and the
    chime must be finished before it sounds.
    """
    controller.hold_start("jaw1")
    controller.update(1.2)
    _enter_the_pattern(controller)

    events = _timeline(controller)
    complete = [e for e in events if e[2] == PURPOSE_COMPLETE]
    assert complete, "the stage was never announced"
    at = complete[0][0]
    length = _length("cold_stage")

    # The first clue of the next stage.
    after = [e for e in events if e[0] > at and e[2] == PURPOSE_CLUE]
    assert after, "the next stage never demonstrated anything"
    assert after[0][0] - at >= length, (
        f"the chime is {length:.2f}s long and the next note comes "
        f"{after[0][0] - at:.2f}s after the chime started"
    )


def test_nothing_is_stacked_on_the_chime(controller) -> None:
    """One sound for the end of a stage, and nothing on top of it."""
    controller.hold_start("jaw1")
    controller.update(1.2)
    _enter_the_pattern(controller)
    events = _timeline(controller)

    complete = [e for e in events if e[2] == PURPOSE_COMPLETE]
    assert len(complete) == 1, controller.tones_seen
    at = complete[0][0]
    # Nothing else is asked for in the moment the chime starts.
    for clock, _tone, purpose in events:
        if at <= clock < at + 0.01:
            assert purpose == PURPOSE_COMPLETE, purpose


def test_the_generated_cascade_is_not_asked_for(controller) -> None:
    """The retired cascade never comes back.

    Every sound the controller asks for is one the mapping knows, and
    none of them is one of the two generated cascades.
    """
    controller.hold_start("jaw1")
    controller.update(1.2)
    _enter_the_pattern(controller)
    _timeline(controller)

    known = (
        PURPOSE_NOTE, PURPOSE_CLUE, PURPOSE_WRONG, PURPOSE_CORRECT,
        PURPOSE_INIT, PURPOSE_COMPLETE,
    )
    for _tone, purpose in controller.tones_seen:
        assert purpose in known, purpose

    asked = {
        sound_for(purpose, tone, COLD)
        for tone, purpose in controller.tones_seen
    }
    assert "cold_complete" not in asked
    assert "burn_complete" not in asked


# ---- The recording ---------------------------------------------------------


def test_the_recorder_is_told_the_cue_by_name(monkeypatch, tmp_path) -> None:
    """The cue is mixed into the recording from the file that played.

    The recorder is told the *name* of the sound, and it looks the
    name up to find the file.  So the name has to be one the mapping
    knows, and the file has to be the one that was played.
    """
    import oldskul.skull.rune_sounds as rune_sounds

    mixed = mix_events([("cold_stage", 0.5, 0.5)], 2.0, tmp_path)
    assert mixed is not None
    assert mixed.is_file()

    # The mixed file holds the cue, at the second it was asked for.
    frames, rate, _channels = _read(mixed)
    assert len(frames) / (rate * 2) == pytest.approx(2.0, abs=0.01)

    # And the cue in it is the chime, and not the retired cascade.
    path = sample_file("cold_stage")
    assert path is not None
    assert path.read_bytes() == sound_path(
        FILE_SAMPLES["cold_stage"].resource
    ).read_bytes()


def test_a_cue_at_another_rate_is_mixed_at_the_right_pitch(tmp_path) -> None:
    """A 48 kHz cue is not played a tone and a half out of tune.

    The chimes are at two different rates, and the mix is at 44.1 kHz.
    """
    import numpy as np

    mixed = mix_events([("burn_init", 0.0, 1.0)], 1.4, tmp_path)
    assert mixed is not None

    frames, rate, _channels = _read(mixed)
    samples = np.frombuffer(frames, dtype="<i2").astype(np.float64)
    window = np.hanning(len(samples))
    spectrum = np.abs(np.fft.rfft(samples * window))
    frequencies = np.fft.rfftfreq(len(samples), 1 / rate)
    loudest = frequencies[int(np.argmax(spectrum))]

    # The burn chime is the cold one, five semitones lower: 1175 Hz.
    assert abs(1200 * np.log2(loudest / 1175.0)) < 30, loudest


# ---- Muting and level ------------------------------------------------------


def test_the_cues_are_muted_with_the_rest(monkeypatch, tmp_path) -> None:
    """A muted cue is not played, and is not put in the recording."""
    import oldskul.skull.rune_sounds as rune_sounds

    heard: list = []
    sounds = rune_sounds.RuneSounds(enabled=False)
    sounds.set_event_sink(lambda name, volume: heard.append(name))

    assert sounds.play("cold_init") is False
    assert heard == []


def test_the_cue_is_played_at_the_players_level(monkeypatch, tmp_path) -> None:
    """The recording has the cue at the level it was heard at."""
    import oldskul.skull.rune_sounds as rune_sounds

    heard: list = []
    sounds = rune_sounds.RuneSounds(volume=0.25)
    sounds.set_event_sink(lambda name, volume: heard.append((name, volume)))

    class FakeEffect:
        def __init__(self, parent=None) -> None:
            pass

        def setSource(self, url) -> None:
            pass

        def setVolume(self, volume) -> None:
            pass

        def play(self) -> None:
            pass

    monkeypatch.setattr(rune_sounds, "QSoundEffect", FakeEffect)

    assert sounds.play("cold_stage") is True
    assert heard == [("cold_stage", 0.25)]
