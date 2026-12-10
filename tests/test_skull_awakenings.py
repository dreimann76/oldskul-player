"""Tests for the awakenings: the soundtracks, the modes and the cinematic.

The cinematic is the part with the most moving pieces.  The music has
to fade out, be paused, stay paused while the horn sounds, come back
and fade in again - and the player has to be able to interrupt any of
it.  Most of these are therefore about the *sequence* rather than about
the sound.

The soundtracks themselves are checked for what they are: the approved
files, decoded with the right amplitude and the right polarity.
"""

from __future__ import annotations

import hashlib
import struct
import subprocess
import wave
from contextlib import contextmanager
from pathlib import Path

import pytest

from oldskul.skull.cinematic import (
    FADE_IN,
    FADE_OUT,
    HOLD,
    LIGHT_TIMELINES,
    RUNE_TIMELINES,
    SETTLE,
    SOUNDTRACKS,
    TIMELINES,
    AwakeningCinematic,
    Phase,
    soundtrack_path,
)
from oldskul.skull.palette import (
    ALIEN,
    BLIZZARD,
    INFERNO,
    MODE_LABELS,
    MODES,
    PALETTES,
    STANDARD,
    RelicPalette,
    palette_for,
)

#: The approved soundtracks: digest, seconds, rate, channels, bytes of depth.
APPROVED = {
    "coldskul": ("94f9840f8c6266e211c7db0a20c947b2", 7.65, 48000, 2, 3),
    "burnskul": ("e23d706c2f36af6e9a2cba8e8378ba02", 12.70, 48000, 2, 2),
}


# ---- The soundtracks -------------------------------------------------------


@pytest.mark.parametrize("mode", sorted(APPROVED))
def test_the_soundtrack_is_the_approved_one(mode: str) -> None:
    """The file that ships is the file that was approved."""
    path = soundtrack_path(mode)
    assert path is not None, mode
    assert hashlib.md5(path.read_bytes()).hexdigest() == APPROVED[mode][0], mode


@pytest.mark.parametrize("mode", sorted(APPROVED))
def test_the_soundtrack_is_the_right_shape(mode: str) -> None:
    """Its length, its rate, its channels and its depth."""
    path = soundtrack_path(mode)
    assert path is not None, mode
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        frames = handle.getnframes()
    _digest, seconds, want_rate, want_channels, want_width = APPROVED[mode]
    assert rate == want_rate, mode
    assert channels == want_channels, mode
    assert width == want_width, mode
    assert frames / rate == pytest.approx(seconds, abs=0.02), mode


def test_both_soundtracks_are_in_the_package() -> None:
    """Each mode has a soundtrack, and it is a file."""
    for mode in MODES:
        if mode == STANDARD:
            continue
        assert mode in SOUNDTRACKS, mode
        assert soundtrack_path(mode) is not None, mode


def _decode_24(path: Path) -> list[float]:
    """A 24-bit WAV file, read the way the mixer reads it."""
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        raw = handle.readframes(handle.getnframes())
    values = []
    for index in range(len(raw) // 3):
        at = index * 3
        value = raw[at] | (raw[at + 1] << 8) | (raw[at + 2] << 16)
        if value & 0x800000:
            value -= 0x1000000
        values.append(value / 8388608.0)
    left = values[0::channels]
    right = values[1::channels]
    return [(a + b) / 2.0 for a, b in zip(left, right)]


def test_the_cold_soundtrack_decodes_with_the_right_amplitude_and_polarity(
    tmp_path,
) -> None:
    """The 24-bit ColdSkul soundtrack is read correctly.

    Twenty-four bits is three bytes, little-endian, with the sign in the
    top bit, and a mistake in any of that is either a wrong pitch or a
    sound played backwards.  So the reading is compared with FFmpeg's
    own: the two must agree, and they must agree in *sign*.
    """
    from oldskul.skull.recording import find_ffmpeg

    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        pytest.skip("FFmpeg is not there to compare the decoding with")

    path = soundtrack_path("coldskul")
    assert path is not None

    reference = tmp_path / "reference.wav"
    subprocess.run(
        [str(ffmpeg), "-v", "error", "-y", "-i", str(path),
         "-ac", "1", "-c:a", "pcm_s16le", str(reference)],
        check=True,
    )
    with wave.open(str(reference), "rb") as handle:
        count = handle.getnframes()
        theirs = [
            value / 32768.0
            for value in struct.unpack("<%dh" % count, handle.readframes(count))
        ]

    mine = _decode_24(path)
    assert len(mine) == len(theirs)

    peak_mine = max(abs(value) for value in mine)
    peak_theirs = max(abs(value) for value in theirs)
    assert peak_mine == pytest.approx(peak_theirs, rel=0.002)

    rms_mine = (sum(v * v for v in mine) / len(mine)) ** 0.5
    rms_theirs = (sum(v * v for v in theirs) / len(theirs)) ** 0.5
    assert rms_mine == pytest.approx(rms_theirs, rel=0.002)

    # And the sign: the two must not be mirror images of each other.
    dot = sum(a * b for a, b in zip(mine, theirs))
    norm = (sum(a * a for a in mine) ** 0.5) * (
        sum(b * b for b in theirs) ** 0.5
    )
    assert dot / norm > 0.999, "the polarity is wrong"


def test_the_mixer_can_read_a_twenty_four_bit_soundtrack(
    tmp_path, monkeypatch
) -> None:
    """The mixer reads the approved soundtrack, which is 24-bit."""
    from oldskul.skull import rune_sounds

    monkeypatch.setitem(
        rune_sounds.FILE_SAMPLES,
        "awakening",
        rune_sounds.FileSample(
            "awakening", SOUNDTRACKS["coldskul"]
        ),
    )
    mixed = rune_sounds.mix_events([("awakening", 0.0, 0.5)], 1.0, tmp_path)
    assert mixed is not None
    with wave.open(str(mixed), "rb") as handle:
        frames = handle.readframes(handle.getnframes())
    values = struct.unpack("<%dh" % (len(frames) // 2), frames)
    assert max(abs(value) for value in values) > 0, "the mix is silent"
    assert max(abs(value) for value in values) < 32767, "the mix is clipping"


# ---- The modes -------------------------------------------------------------


def test_there_are_three_modes() -> None:
    """The options offer three, and the relic has four looks.

    AlienSkul is a look the relic wears - it is earned by winning the
    Third Encounter - but it is not offered in the ordinary options:
    the selector that offers it is a later increment.
    """
    assert MODES == (STANDARD, BLIZZARD, INFERNO)
    assert set(MODE_LABELS) >= set(MODES)
    assert set(PALETTES) == set(MODES) | {ALIEN}
    assert ALIEN not in MODES, "the ordinary options must not offer it"
    assert ALIEN not in MODE_LABELS or MODE_LABELS[ALIEN] == "AlienSkul"


def test_the_modes_look_different() -> None:
    """Blizzard is not Inferno, and neither is the standard look."""
    standard = PALETTES[STANDARD]
    blizzard = PALETTES[BLIZZARD]
    inferno = PALETTES[INFERNO]
    assert standard.key != blizzard.key
    assert standard.key != inferno.key
    assert blizzard.key != inferno.key
    assert blizzard.bronze_grade != inferno.bronze_grade
    assert blizzard.shadow != inferno.shadow
    # The standard look leaves the bronze alone.
    assert standard.bronze_grade == (1.0, 1.0, 1.0)
    # And it does not pull the music's colour anywhere.
    assert standard.key_amount == 0.0


def test_the_blizzard_is_cold_and_the_inferno_is_hot() -> None:
    blizzard = PALETTES[BLIZZARD]
    inferno = PALETTES[INFERNO]
    assert blizzard.key[2] > blizzard.key[0], "the blizzard is not blue"
    assert inferno.key[0] > inferno.key[2], "the inferno is not red"


def test_an_unknown_mode_is_the_standard_look() -> None:
    assert palette_for("nonsense") is PALETTES[STANDARD]
    assert palette_for("") is PALETTES[STANDARD]


def test_two_palettes_can_be_blended() -> None:
    """A mode is reached by moving from one look to another."""
    standard = PALETTES[STANDARD]
    blizzard = PALETTES[BLIZZARD]
    halfway = RelicPalette.blend(standard, blizzard, 0.5)
    assert halfway.shadow != standard.shadow
    assert halfway.shadow != blizzard.shadow
    assert halfway.key_amount == pytest.approx(
        (standard.key_amount + blizzard.key_amount) / 2
    )
    # The ends are the ends.
    assert RelicPalette.blend(standard, blizzard, 0.0).shadow == standard.shadow
    assert RelicPalette.blend(standard, blizzard, 1.0).shadow == blizzard.shadow


def test_a_blend_is_never_outside_its_two_ends() -> None:
    """A blend that goes past its ends is a mistake, not a style."""
    standard = PALETTES[STANDARD]
    inferno = PALETTES[INFERNO]
    beyond = RelicPalette.blend(standard, inferno, 1.4)
    assert beyond.heart_core == inferno.heart_core
    under = RelicPalette.blend(standard, inferno, -0.5)
    assert under.heart_core == standard.heart_core


def test_the_tint_pulls_the_music_towards_the_key() -> None:
    """The light still follows the music; the key only pulls it."""
    from PySide6.QtGui import QColor

    palette = PALETTES[BLIZZARD]
    music = QColor(255, 40, 40)
    tinted = palette.tint(music)
    assert tinted.blueF() > music.blueF(), "it did not pull towards the key"
    assert tinted.redF() < music.redF(), "it did not pull towards the key"
    # The standard look leaves it alone.
    assert PALETTES[STANDARD].tint(music) == music


def test_the_grade_keeps_the_bronze_where_it_was() -> None:
    """A grade of one on each channel changes nothing."""
    standard = PALETTES[STANDARD]
    assert standard.grade(120, 90, 60) == (120, 90, 60)
    # And a grade never takes a channel out of range.
    inferno = PALETTES[INFERNO]
    assert all(0 <= channel <= 255 for channel in inferno.grade(255, 255, 255))


# ---- The cinematic ---------------------------------------------------------


class FakeEngine:
    """An engine that says what it is told to say, and remembers."""

    def __init__(self, state: str = "playing", position: float = 12.0):
        self.state = state
        self.position_seconds = position
        self.gain_value = 1.0
        self.calls: list[tuple] = []

    def playback_state(self) -> str:
        return self.state

    def position(self) -> float:
        return self.position_seconds

    def set_gain(self, gain: float) -> None:
        self.gain_value = gain
        self.calls.append(("gain", gain))

    def gain(self) -> float:
        return self.gain_value

    def pause(self) -> None:
        self.state = "paused"
        self.calls.append(("pause",))

    def play(self) -> None:
        self.state = "playing"
        self.calls.append(("play",))

    def seek(self, seconds: float) -> None:
        self.position_seconds = seconds
        self.calls.append(("seek", seconds))

    @contextmanager
    def internal(self):
        self.calls.append(("internal",))
        yield


@pytest.fixture
def cinematic(fake_qt):
    """A cinematic whose soundtrack is a fake player."""
    fake_player, _fake_audio = fake_qt
    fake_player.position.return_value = 0
    fake_player.duration.return_value = 7_650_000
    engine = FakeEngine()
    player = AwakeningCinematic(engine)
    return player, engine, fake_player


def _run(cinematic, seconds: float, step: float = 0.02) -> None:
    """Turn the cinematic's clock."""
    for _ in range(int(seconds / step) + 1):
        cinematic.update(step)


def test_the_cinematic_fades_the_music_out_and_pauses_it(cinematic) -> None:
    """The music goes quiet over the fade and is then paused."""
    player, engine, _fake = cinematic
    assert player.start("coldskul", soundtrack_path("coldskul")) is True
    assert player.phase() is Phase.FADING_OUT

    _run(player, FADE_OUT / 2)
    assert 0.0 < engine.gain() < 1.0, "the music has not started to fade"
    assert engine.state == "playing", "the music was paused too early"

    _run(player, FADE_OUT)
    assert engine.gain() == 0.0, "the music is still audible"
    assert engine.state == "paused", "the music was not paused"
    assert player.phase() is Phase.HOLDING


def test_the_cinematic_holds_before_the_awakening(cinematic) -> None:
    """There is a moment of stillness before the horn."""
    player, _engine, fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT)
    assert player.phase() is Phase.HOLDING
    assert not fake.play.called, "the soundtrack started during the hold"

    _run(player, HOLD)
    assert player.phase() is Phase.PLAYING
    assert fake.play.called, "the soundtrack never started"


def test_the_music_stays_paused_for_the_whole_awakening(cinematic) -> None:
    """The music is not brought back while the horn is still sounding."""
    player, engine, fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert engine.state == "paused"

    fake.position.return_value = 3_500_000
    _run(player, 0.5)
    assert player.phase() is Phase.PLAYING
    assert engine.state == "paused", "the music came back too early"


def test_the_cinematic_brings_the_music_back(cinematic) -> None:
    """The music is faded back in when the awakening is over."""
    player, engine, fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert engine.state == "paused"

    # The soundtrack reaches its end.
    fake.position.return_value = 7_650_000
    _run(player, 0.1)
    assert player.phase() is Phase.SETTLING

    _run(player, SETTLE)
    assert player.phase() is Phase.FADING_IN
    assert engine.state == "playing", "the music was not resumed"

    _run(player, FADE_IN)
    assert engine.gain() == 1.0, "the music did not come back"
    assert player.phase() is Phase.IDLE


def test_the_music_comes_back_where_it_left_off(cinematic) -> None:
    """The music resumes at the place it was paused, not at the start."""
    player, engine, fake = cinematic
    engine.position_seconds = 47.5
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)

    fake.position.return_value = 7_650_000
    _run(player, 0.1 + SETTLE)
    assert ("seek", 47.5) in engine.calls, "the position was not kept"


def test_a_ritual_finished_with_the_music_already_paused(cinematic) -> None:
    """A cinematic runs even when there is no music to fade out."""
    player, engine, fake = cinematic
    engine.state = "paused"
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert player.phase() is Phase.PLAYING

    engine.calls.clear()
    fake.position.return_value = 7_650_000
    _run(player, 0.1 + SETTLE + FADE_IN)
    assert ("play",) not in engine.calls, "the music was started"


def test_the_cinematic_never_changes_the_listening_level(cinematic) -> None:
    """The fade is a gain and not a change of level."""
    player, engine, _fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT / 2)
    assert engine.gain() < 1.0
    assert not hasattr(engine, "set_volume"), "the engine has no set_volume"


def test_a_cancellation_never_resumes_the_music(cinematic) -> None:
    """A cancelled cinematic leaves the music where the player left it."""
    player, engine, _fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert engine.state == "paused"

    engine.calls.clear()
    player.cancel()
    assert player.phase() is Phase.IDLE
    assert engine.gain() == 1.0, "the gain was not put back"
    assert ("play",) not in engine.calls, "the music was resumed"


def test_a_cancellation_during_the_fade_puts_the_gain_back(cinematic) -> None:
    """Cancelling half way through the fade is still a clean stop."""
    player, engine, _fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT / 2)
    assert engine.gain() < 1.0
    player.cancel()
    assert engine.gain() == 1.0
    assert player.phase() is Phase.IDLE


def test_a_cancellation_in_the_middle_of_the_awakening(cinematic) -> None:
    """The horn is stopped and the music is not brought back."""
    player, engine, fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    fake.position.return_value = 3_500_000
    _run(player, 0.5)
    assert player.phase() is Phase.PLAYING

    engine.calls.clear()
    player.cancel()
    assert player.phase() is Phase.IDLE
    assert engine.gain() == 1.0
    assert ("play",) not in engine.calls
    assert fake.stop.called, "the soundtrack was not stopped"


def test_cancelling_when_nothing_is_running_does_nothing(cinematic) -> None:
    """A cancellation outside a cinematic is not an error."""
    player, engine, _fake = cinematic
    player.cancel()
    assert player.phase() is Phase.IDLE
    assert engine.gain() == 1.0


# ---- Giving the music back ------------------------------------------------


def test_the_music_can_be_given_back_during_the_awakening(cinematic) -> None:
    """A player who asks for the music gets it, and the awakening goes on.

    The awakening took the music away for the transformation.  A
    player who asks for it back is not saying no to the relic, and the
    transformation is a reward that has already been earned: it is
    not thrown away because the player wanted their music.
    """
    player, engine, _fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert engine.state == "paused", "the music was not taken away"
    assert engine.gain() == 0.0, "the music was not taken away"

    # The player asks for the music: the engine starts it, and then
    # the awakening is told.
    engine.play()
    assert player.release_the_music() is True
    assert engine.gain() == 1.0, "the music cannot be heard"
    assert player.phase() is not Phase.IDLE, "the awakening was cancelled"
    assert player.phase() is Phase.PLAYING


def test_the_awakening_still_finishes_when_the_music_is_given_back(
    cinematic,
) -> None:
    """The transformation happens, even with the music playing under it."""
    player, engine, fake = cinematic
    finished: list[str] = []
    player.completed.connect(finished.append)

    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    engine.play()
    player.release_the_music()

    fake.position.return_value = 7_650_000
    _run(player, 9.0)
    assert finished == ["coldskul"], "the transformation did not happen"


def test_giving_the_music_back_during_the_fade_abandons_the_fade(
    cinematic,
) -> None:
    """A player who asks for the music half way through the fade keeps it."""
    player, engine, _fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT / 2)
    assert 0.0 < engine.gain() < 1.0, "the music is not fading"

    assert player.release_the_music() is True
    assert engine.gain() == 1.0, "the music is still fading"
    assert player.phase() is Phase.HOLDING

    # And the fade does not start again.
    _run(player, FADE_OUT)
    assert engine.gain() == 1.0, "the music was taken away again"


def test_giving_the_music_back_outside_an_awakening_does_nothing(
    cinematic,
) -> None:
    """There is no music to give back when nothing is running."""
    player, engine, _fake = cinematic
    assert player.release_the_music() is False
    assert engine.gain() == 1.0


# ---- What the cinematic announces -----------------------------------------


def test_the_fade_and_the_pause_are_announced(cinematic) -> None:
    """The music's fade is announced when it begins.

    A recorder cannot see a fade by watching the music's position: it
    can only see that the music has stopped, which is too late to put
    the fade in the right place.  So the fade is announced, and the
    pause is announced when it happens.
    """
    player, _engine, _fake = cinematic
    fades = []
    pauses = []
    player.music_fading_out.connect(fades.append)
    player.music_paused.connect(lambda: pauses.append(True))

    player.start("coldskul", soundtrack_path("coldskul"))
    assert fades == [FADE_OUT], "the fade was not announced"
    assert not pauses, "the music was announced as stopped too early"

    _run(player, FADE_OUT)
    assert pauses == [True], "the music stopping was not announced"


def test_the_music_coming_back_is_announced(cinematic) -> None:
    """The music's coming back is announced, with where it went.

    The position is the one the music was paused at, so that a
    recording has the right part of the music.
    """
    player, _engine, _fake = cinematic
    resumes = []
    player.music_resumed.connect(
        lambda position, fade: resumes.append((position, fade))
    )
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)

    fake = player._player
    fake.position.return_value = 7_650_000
    _run(player, 0.1)
    _run(player, SETTLE)
    assert resumes == [(12.0, FADE_IN)], "the music coming back was not said"


def test_the_soundtrack_is_announced_when_it_sounds(cinematic) -> None:
    """The horn is announced when it begins to sound.

    Not when it is loaded: a soundtrack that was loaded and never
    played is not in the recording at all.
    """
    player, _engine, _fake = cinematic
    started = []
    player.soundtrack_started.connect(
        lambda mode, volume, seconds: started.append((mode, volume, seconds))
    )
    player.set_soundtrack_volume(0.5)
    player.start("coldskul", soundtrack_path("coldskul"))
    assert not started, "the horn was announced before it sounded"

    _run(player, FADE_OUT + HOLD)
    assert started == [("coldskul", 0.5, player.duration())]


def test_a_soundtrack_of_unknown_length_has_its_approved_length(
    cinematic,
) -> None:
    """A soundtrack whose length is not known yet is announced anyway.

    A recording that begins in the middle of an awakening sees the
    file before it has finished loading, and the length of the
    approved mix is the right answer until the file says otherwise.
    """
    player, _engine, fake = cinematic
    fake.duration.return_value = 0
    started = []
    player.soundtrack_started.connect(
        lambda mode, volume, seconds: started.append((mode, volume, seconds))
    )
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert started == [("coldskul", 1.0, 7.65)]


def test_a_cancelled_awakening_announces_the_horn_being_cut(cinematic) -> None:
    """The horn is announced as cut short when the cinematic is cancelled."""
    player, _engine, _fake = cinematic
    stopped = []
    player.soundtrack_stopped.connect(lambda: stopped.append(True))
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert not stopped, "the horn was cut before it began"

    player.cancel()
    assert stopped == [True], "the horn being cut was not announced"


def test_a_cancellation_during_the_fade_announces_the_fade_is_over(
    cinematic,
) -> None:
    """A fade that is abandoned is said to be abandoned.

    The gain goes back to where it was, so the fade is not there any
    more, and a recording that has put one in has to be told.
    """
    player, _engine, _fake = cinematic
    abandoned = []
    player.music_fade_abandoned.connect(lambda: abandoned.append(True))
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT / 2)

    player.cancel()
    assert abandoned == [True], "the abandoned fade was not announced"


def test_the_soundtrack_follows_the_level_of_the_other_effects(
    cinematic,
) -> None:
    """The horn is a sound effect, and it is given their level."""
    player, _engine, fake = cinematic
    player.set_soundtrack_volume(0.25)
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert player._output is not None
    assert player._output.volume() == pytest.approx(0.25)


def test_a_missing_soundtrack_starts_nothing(cinematic) -> None:
    """A ritual with no soundtrack is still a finished ritual."""
    player, engine, _fake = cinematic
    assert player.start("coldskul", Path("nowhere.wav")) is False
    assert player.phase() is Phase.IDLE
    assert engine.state == "playing", "the music was disturbed"


def test_a_second_awakening_replaces_the_first(cinematic) -> None:
    """Only one awakening runs at a time."""
    player, engine, fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT / 2)
    engine.calls.clear()
    player.start("burnskul", soundtrack_path("burnskul"))
    assert player.mode() == "burnskul"
    assert engine.gain() == 1.0, "the gain was not put back"


def test_the_transformation_follows_the_soundtrack(cinematic) -> None:
    """What is seen is locked to what is heard."""
    player, _engine, fake = cinematic
    player.start("coldskul", soundtrack_path("coldskul"))
    _run(player, FADE_OUT + HOLD)
    assert player.blend() < 0.01, "the relic changed before the horn"

    fake.position.return_value = 3_500_000
    assert player.blend() > 0.5, "the blizzard has not taken hold"
    assert player.rune_light() > 0.5, "the runes are not lit"
    assert player.light() > 0.5, "the relic is not lit"

    fake.position.return_value = 7_650_000
    assert player.blend() == pytest.approx(1.0)


def test_the_timelines_are_ordered() -> None:
    """Every timeline goes forwards, and starts at nothing."""
    for timelines in (TIMELINES, LIGHT_TIMELINES, RUNE_TIMELINES):
        for mode, timeline in timelines.items():
            times = [moment for moment, _amount in timeline]
            assert times == sorted(times), mode
            assert timeline[0][1] == 0.0, mode


def test_the_transformation_timeline_ends_where_the_relic_is_fully_changed() -> None:
    """Only the transformation itself ends at one.

    The light and the runes do not: the relic settles rather than
    blazing, and the runes are still burning when the music has gone.
    """
    for mode, timeline in TIMELINES.items():
        assert timeline[-1][1] == 1.0, mode
    for timelines in (LIGHT_TIMELINES, RUNE_TIMELINES):
        for mode, timeline in timelines.items():
            assert timeline[-1][1] < 1.0, mode


def test_the_timelines_end_where_the_soundtracks_end() -> None:
    """The transformation is over when the soundtrack is."""
    for mode, timeline in TIMELINES.items():
        approved = APPROVED.get(mode)
        if approved is None:
            continue
        assert timeline[-1][0] == pytest.approx(approved[1], abs=0.05), mode


# ---- The window ------------------------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window
    window.close()


class StubPlayer:
    """The soundtrack's player, stood in for."""

    def __init__(self, duration: float) -> None:
        self._duration = int(duration * 1000)
        self._position = 0

    def setSource(self, _source) -> None:      # noqa: N802 - Qt's name
        self._position = 0

    def setPosition(self, position: int) -> None:   # noqa: N802
        self._position = int(position)

    def play(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def position(self) -> int:
        return self._position

    def duration(self) -> int:
        return self._duration

    def mediaStatus(self):      # noqa: N802 - Qt's name
        return 5       # BufferedMedia: the soundtrack is there

    def at(self, seconds: float) -> None:
        self._position = int(seconds * 1000)


class StubRecorder:
    """A recorder that remembers what it was told."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def is_recording(self) -> bool:
        return True

    def note_music_fading_out(self, fade: float) -> None:
        self.calls.append(("fade", fade))

    def note_music_paused(self) -> None:
        self.calls.append(("pause",))

    def note_music_fade_abandoned(self) -> None:
        self.calls.append(("abandoned",))

    def note_music_resumed(self, position: float, fade: float) -> None:
        self.calls.append(("resume", position, fade))

    def add_event(self, name, volume, duration=None) -> None:
        self.calls.append(("sound", name, volume, duration))

    def cut_event(self, name, at) -> None:
        self.calls.append(("cut", name, at))

    # ---- The rest of the recorder, which the window asks about -----------

    def capture(self, _picture) -> None:
        pass

    def cancel(self) -> None:
        pass

    def stop(self, allow_silent: bool = False):
        return None

    def elapsed(self) -> float:
        return 0.0

    def frames(self) -> int:
        return 0

    def dropped_events(self) -> int:
        return 0

    def repeated_frames(self) -> int:
        return 0

    def has_sound(self) -> bool:
        return True

    def has_music(self) -> bool:
        return True

    def ffmpeg_path(self) -> str:
        return ""

    def framing(self):
        return None

    def set_framing(self, _framing) -> None:
        pass

    def playback_broke(self):
        return None

    def video_time(self) -> float:
        return 0.0


def test_the_window_tells_the_recorder_what_the_cinematic_does(
    skull, fake_qt
) -> None:
    """Everything the cinematic does is told to the recorder.

    A recording made across an awakening has to have the same sound
    in it as the awakening did, and the recorder can only put in what
    it is told about.
    """
    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    # The mocked player has to remember whether it is playing, or the
    # cinematic cannot tell that the music was stopped and put back.
    playing = {"value": True}
    fake_player.playbackState.side_effect = (
        lambda: 1 if playing["value"] else 0
    )
    fake_player.play.side_effect = lambda: playing.__setitem__("value", True)
    fake_player.pause.side_effect = lambda: playing.__setitem__("value", False)
    recorder = StubRecorder()
    skull._recorder = recorder
    stub = StubPlayer(7.65)
    skull._cinematic._player = stub
    skull._cinematic._output = None
    assert skull._cinematic.start("coldskul", soundtrack_path("coldskul"))
    for _ in range(45):
        skull._cinematic.update(0.02)
    stub.at(7.65)
    for _ in range(45):
        skull._cinematic.update(0.02)

    kinds = [call[0] for call in recorder.calls]
    assert kinds[:2] == ["fade", "pause"], kinds
    assert "sound" in kinds, "the soundtrack was not told about"
    assert "resume" in kinds, "the music coming back was not told about"

    sound = [call for call in recorder.calls if call[0] == "sound"][0]
    assert sound[1] == "coldskul_awakening", sound
    assert sound[3] == pytest.approx(7.65), sound


def test_a_cancelled_awakening_puts_the_relics_own_look_back(skull) -> None:
    """A relic caught half way through a change goes back to its look.

    The renderer is holding a palette from the middle of the change
    when the awakening is cancelled, and the relic has to be put back
    into the look it had - otherwise it is left in a look of its own,
    which is not one of the three.
    """
    stub = StubPlayer(7.65)
    skull._cinematic._player = stub
    skull._cinematic._output = None
    assert skull._cinematic.start("coldskul", soundtrack_path("coldskul"))
    for _ in range(45):
        skull._cinematic.update(0.02)
    stub.at(3.5)

    skull._active_palette()
    assert skull._renderer.palette() is not skull._palette, (
        "the relic was not changing"
    )

    skull._cinematic.cancel()
    skull._active_palette()
    assert skull._renderer.palette() is skull._palette, (
        "the relic was left in a look of its own"
    )


def test_the_relic_wears_the_mode_it_is_in(skull) -> None:
    """Choosing a mode puts that mode's palette on the relic."""
    skull.set_relic_mode("coldskul")
    assert skull.relic_mode() == "coldskul"
    assert skull._renderer.palette() is skull._palette

    skull.set_relic_mode("burnskul")
    assert skull._renderer.palette() is skull._palette
    assert skull._renderer.palette().name == "burnskul"


def test_an_unknown_mode_is_the_standard_look(skull) -> None:
    skull.set_relic_mode("nonsense")
    assert skull.relic_mode() == "standard"
    assert skull._renderer.palette().name == "standard"


def test_asking_for_the_music_does_not_throw_the_awakening_away(
    skull, fake_qt
) -> None:
    """A player who asks for the music keeps the awakening.

    The relic took the music away for the transformation, so a player
    who asks for it back is asking for what the relic took - not
    saying no to the relic.  The transformation is a reward that has
    already been earned, and it is not thrown away because the player
    wanted their music.
    """
    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    stub = StubPlayer(7.65)
    skull._cinematic._player = stub
    skull._cinematic._output = None
    assert skull._cinematic.start("coldskul", soundtrack_path("coldskul"))
    for _ in range(45):
        skull._cinematic.update(0.02)
    assert skull._cinematic.is_busy()

    skull._on_playback_command("play")

    assert skull._cinematic.is_busy(), "the awakening was cancelled"
    assert skull._engine.gain() == 1.0, "the music cannot be heard"


def test_a_stop_still_throws_the_awakening_away(skull, fake_qt) -> None:
    """A player who stops the music means it, and the awakening ends.

    This is the other side of the rule above: a stop is the player
    saying no, and no is taken at once.
    """
    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    stub = StubPlayer(7.65)
    skull._cinematic._player = stub
    skull._cinematic._output = None
    assert skull._cinematic.start("coldskul", soundtrack_path("coldskul"))

    skull._on_playback_command("stop")

    assert not skull._cinematic.is_busy(), "the awakening went on"



def test_forgetting_the_rituals_puts_the_relic_back(skull) -> None:
    """A full reset clears the unlocks, and the look with them."""
    skull._puzzle.mark_unlocked("coldskul")
    skull.set_relic_mode("coldskul")
    skull.reset_puzzle_progress()
    assert skull.relic_mode() == "standard"
    assert skull._renderer.palette().name == "standard"
    assert skull.puzzle_unlocked("coldskul") is False


# ---- The engine's own commands ---------------------------------------------


@pytest.fixture
def engine(fake_qt):
    """An engine with a player that has a track in it."""
    fake_player, fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    from oldskul.audio.player import AudioEngine

    return AudioEngine(), fake_player, fake_audio


def test_the_engine_announces_the_players_commands(engine) -> None:
    """A stop, a pause and a play are announced."""
    audio, _fake, _out = engine
    heard: list[str] = []
    audio.command_issued.connect(heard.append)

    audio.stop()
    audio.pause()
    audio.play()
    assert heard == ["stop", "pause", "play"]


def test_the_engine_does_not_announce_its_own_operations(engine) -> None:
    """A cinematic pausing the music does not cancel itself."""
    audio, _fake, _out = engine
    heard: list[str] = []
    audio.command_issued.connect(heard.append)

    with audio.internal():
        audio.pause()
        audio.play()
    assert heard == [], "the engine announced its own business"


def test_a_track_change_announces_the_change_not_the_play(engine) -> None:
    """Changing track is one command, not two."""
    from oldskul.playlist.model import Playlist

    audio, _fake, _out = engine
    heard: list[str] = []
    audio.command_issued.connect(heard.append)

    audio.next_track(Playlist())
    assert "next" in heard
    assert "play" not in heard, "the play that went with it was announced"


def test_the_engine_has_a_gain_that_leaves_the_level_alone(engine) -> None:
    """The gain is a multiplier and not a level."""
    audio, _fake, _out = engine
    audio.set_volume(40)
    assert audio.listening_level() == 40
    audio.set_gain(0.5)
    assert audio.listening_level() == 40, "the level was changed"
    assert audio.volume_setting() == 40, "the saved level was changed"
    audio.set_gain(1.0)
    assert audio.gain() == 1.0


def test_a_muted_player_stays_muted_under_a_gain(engine) -> None:
    """The mute wins over the cinematic's fade."""
    audio, _fake, fake_audio = engine
    audio.set_volume(60)
    audio.set_muted(True)
    audio.set_gain(0.5)
    assert fake_audio.volume() == 0.0, "the mute did not win"
    audio.set_muted(False)
    # The gain is still in place, so the level is half of what it was.
    assert fake_audio.volume() == pytest.approx(0.3)
    audio.set_gain(1.0)
    assert fake_audio.volume() == pytest.approx(0.6)
