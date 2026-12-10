"""Tests for the rituals: their sounds, their tools and their options.

The rituals are meant to be found rather than advertised, so a good
half of these tests are about what the interface does **not** say:
nothing about them before one has been found, and nothing at all about
the developer's tools unless they have been asked for.
"""

from __future__ import annotations

import pytest

from oldskul.playlist.model import Playlist
from oldskul.skull.puzzle_controller import PuzzleController
from oldskul.skull.puzzle_dev import RitualTools, dev_mode, tools_for
from oldskul.skull.puzzles import BURN, COLD, PUZZLES
from oldskul.skull.rune_sounds import (
    FILE_SAMPLES,
    LEVELS,
    PURPOSE_CLUE,
    PURPOSE_COMPLETE,
    PURPOSE_CORRECT,
    PURPOSE_INIT,
    PURPOSE_NOTE,
    PURPOSE_WRONG,
    SAMPLES,
    Sample,
    render,
    sound_for,
    volume_for_level,
)


# ---- The sounds ------------------------------------------------------------


def test_every_rune_has_a_sound() -> None:
    """Each of the nine runes speaks for itself, in both voices.

    Every rune has a note to be touched and a note to be
    demonstrated, and both of them are recordings.
    """
    from oldskul.skull.rune_regions import ALL_RUNES

    for rune in ALL_RUNES:
        assert sound_for(PURPOSE_NOTE, rune.id) in FILE_SAMPLES, rune.id
        assert sound_for(PURPOSE_CLUE, rune.id) in FILE_SAMPLES, rune.id


def test_the_seven_jaw_runes_have_seven_different_notes() -> None:
    """The player can learn the seven of them by ear."""
    from oldskul.skull.rune_regions import JAW_RUNES

    notes = set()
    for rune in JAW_RUNES:
        notes.add(sound_for(PURPOSE_NOTE, rune.id))
    assert len(notes) == len(JAW_RUNES)


def test_the_bell_and_the_shofar_hold_the_same_note() -> None:
    """The note that is touched and the note that is shown are one note.

    Two instruments, one mapping: a rune is the same note whether the
    player gives it or the skull demonstrates it.
    """
    from oldskul.skull.rune_regions import ALL_RUNES

    for rune in ALL_RUNES:
        bell = sound_for(PURPOSE_NOTE, rune.id)
        shofar = sound_for(PURPOSE_CLUE, rune.id)
        assert bell.startswith("bell_"), rune.id
        assert shofar.startswith("shofar_"), rune.id
        assert bell[len("bell_"):] == shofar[len("shofar_"):], rune.id


def test_the_forehead_shares_its_notes_with_the_jaw() -> None:
    """The two runes of the forehead are notes the instrument knows.

    Raidho has always been the note of jaw five and Dagaz the note of
    jaw three, and they still are - so the forehead needs no notes of
    its own.
    """
    assert sound_for(PURPOSE_NOTE, "raidho") == "bell_jaw_5"
    assert sound_for(PURPOSE_NOTE, "dagaz") == "bell_jaw_3"


def test_the_feedback_has_a_sound() -> None:
    """A wrong answer has its own sound, and so does the end of a stage.

    All of them are recordings now, and the end of a stage is still
    told apart by the ritual.
    """
    assert sound_for(PURPOSE_WRONG, "", COLD) in FILE_SAMPLES
    assert sound_for(PURPOSE_COMPLETE, "", COLD) in FILE_SAMPLES
    assert sound_for(PURPOSE_COMPLETE, "", BURN) in FILE_SAMPLES
    assert (sound_for(PURPOSE_COMPLETE, "", COLD)
            != sound_for(PURPOSE_COMPLETE, "", BURN))


def test_a_ritual_announces_itself() -> None:
    """The beginning of a ritual has its own sound, told apart by the
    ritual."""
    assert sound_for(PURPOSE_INIT, "", COLD) in FILE_SAMPLES
    assert sound_for(PURPOSE_INIT, "", BURN) in FILE_SAMPLES
    assert (sound_for(PURPOSE_INIT, "", COLD)
            != sound_for(PURPOSE_INIT, "", BURN))


def test_a_correct_answer_adds_no_sound_of_its_own() -> None:
    """The note that was just given is the confirmation.

    The bell note of the rune is played when the rune is selected, and
    nothing is stacked on top of it.
    """
    assert sound_for(PURPOSE_CORRECT, "jaw3", COLD) is None


def test_an_unknown_rune_has_no_sound() -> None:
    assert sound_for(PURPOSE_NOTE, "nowhere") is None
    assert sound_for(PURPOSE_NOTE, "") is None


def test_the_generated_cascade_is_retired() -> None:
    """The cascade that used to end a stage is gone.

    Nothing is generated at the moment: every sound the rituals make
    is a recording.
    """
    assert SAMPLES == {}
    assert "cold_complete" not in FILE_SAMPLES
    assert "burn_complete" not in FILE_SAMPLES


def test_the_sound_is_made_of_the_right_length() -> None:
    """A made sound is as long as it says it is."""
    sample = Sample("one", 440.0, ((1.0, 1.0),), 0.25, 0.1)
    data = render(sample, rate=8000)
    assert len(data) == int(8000 * sample.seconds) * 2


def test_the_sound_does_not_leave_the_range() -> None:
    """A sound that clips is a sound that hurts."""
    import struct

    sample = Sample("one", 587.3, ((1.0, 1.0), (2.76, 0.45)), 1.4, 0.34,
                     0.70, strikes=((0.13, 784.0), (0.26, 987.8)))
    data = render(sample, rate=8000)
    for index in range(0, len(data) - 1, 2):
        value, = struct.unpack_from("<h", data, index)
        assert -32768 <= value <= 32767


def test_the_levels_are_known() -> None:
    assert volume_for_level("off") == 0.0
    assert volume_for_level("low") < volume_for_level("medium")
    assert volume_for_level("medium") < volume_for_level("high")
    # An unknown level is read as the middle one, so that a settings
    # file edited by hand does not leave the player with no sound.
    assert volume_for_level("nonsense") == LEVELS["medium"]


def test_a_sample_is_made_and_kept(tmp_path) -> None:
    """The sound is written out once, and not made again."""
    from oldskul.skull.rune_sounds import sample_path, write_sample

    sample = Sample("one", 587.3, ((1.0, 1.0),), 1.4, 0.34, 0.70)
    path = write_sample(sample, tmp_path)
    assert path is not None
    assert path.is_file()
    assert path == sample_path(sample, tmp_path)

    stamp = path.stat().st_mtime_ns
    again = write_sample(sample, tmp_path)
    assert again == path
    assert path.stat().st_mtime_ns == stamp


def test_a_quick_click_does_not_make_a_new_sound(monkeypatch, tmp_path) -> None:
    """Fifty clicks are one effect being restarted, not fifty effects.

    The effect is made when the sound is first wanted and kept, so
    that the sound card is not opened again for every tap.
    """
    import oldskul.skull.rune_sounds as rune_sounds

    made: list = []

    class FakeEffect:
        def __init__(self, parent=None) -> None:
            made.append(self)
            self.plays = 0
            self.volume = 0.0

        def setSource(self, url) -> None:
            self.source = url

        def setVolume(self, volume) -> None:
            self.volume = volume

        def play(self) -> None:
            self.plays += 1

    monkeypatch.setattr(rune_sounds, "QSoundEffect", FakeEffect)
    monkeypatch.setattr(rune_sounds, "CACHE_DIR", tmp_path)

    sounds = rune_sounds.RuneSounds()
    for _ in range(50):
        sounds.play("cold_stage")

    assert len(made) == 1, "the sound was made again"
    assert made[0].plays == 50


def test_the_sounds_can_be_turned_off(monkeypatch, tmp_path) -> None:
    import oldskul.skull.rune_sounds as rune_sounds

    made: list = []

    class FakeEffect:
        def __init__(self, parent=None) -> None:
            made.append(self)

        def setSource(self, url) -> None:
            pass

        def setVolume(self, volume) -> None:
            pass

        def play(self) -> None:
            pass

    monkeypatch.setattr(rune_sounds, "QSoundEffect", FakeEffect)
    monkeypatch.setattr(rune_sounds, "CACHE_DIR", tmp_path)

    sounds = rune_sounds.RuneSounds(enabled=False)
    assert sounds.play("cold_jaw_1") is False
    assert made == []


def test_a_changed_sound_is_made_again(tmp_path) -> None:
    """Two sounds that differ are two files."""
    from oldskul.skull.rune_sounds import sample_path, write_sample

    one = Sample("x", 440.0, ((1.0, 1.0),), 0.2, 0.1)
    two = Sample("x", 440.0, ((1.0, 1.0),), 0.2, 0.5)
    write_sample(one, tmp_path)
    write_sample(two, tmp_path)
    assert sample_path(one, tmp_path) != sample_path(two, tmp_path)


# ---- The developer's tools -------------------------------------------------


def test_the_tools_are_there_when_they_are_asked_for() -> None:
    """The tools are the developer's, and are there when they are wanted.

    The developer's panel is the only door to them, and it is opened
    by a key, so there is nothing to set before the player is
    started.
    """
    tools = tools_for(PuzzleController())
    assert isinstance(tools, RitualTools)


def test_the_environment_variable_still_says_so(monkeypatch) -> None:
    """The variable is how the headless tests say that they are wanted.

    It is not needed to open the developer's panel, and nothing in
    the player reads it to decide whether the panel may be opened.
    """
    monkeypatch.delenv("OLDSKUL_RITUAL_DEV", raising=False)
    assert dev_mode() is False

    monkeypatch.setenv("OLDSKUL_RITUAL_DEV", "1")
    assert dev_mode() is True


def test_the_tools_can_start_and_jump() -> None:
    controller = PuzzleController()
    tools = RitualTools(controller)

    assert tools.start(COLD) is True
    assert tools.jump(3) is True
    assert controller.stage().name == "The Frozen Seal"
    assert tools.stages() == len(PUZZLES[COLD].stages)


def test_the_tools_can_show_the_clue_again() -> None:
    controller = PuzzleController()
    tools = RitualTools(controller)
    tools.start(COLD)

    assert tools.replay() is True


def test_the_tools_can_show_the_end() -> None:
    controller = PuzzleController()
    tools = RitualTools(controller)
    tools.start(COLD)

    assert tools.complete() is True
    assert controller.lit_runes(), "nothing was lit"


def test_showing_the_end_does_not_find_the_ritual() -> None:
    """The preview is a preview: it is not a reward."""
    controller = PuzzleController()
    tools = RitualTools(controller)
    tools.start(COLD)
    tools.complete()

    assert controller.is_unlocked(COLD) is False


def test_the_tools_can_reset() -> None:
    controller = PuzzleController()
    controller.mark_unlocked(COLD)
    tools = RitualTools(controller)

    tools.reset()

    assert controller.is_unlocked(COLD) is False
    assert controller.state().value == "idle"


def test_the_tools_say_where_the_ritual_is() -> None:
    controller = PuzzleController()
    tools = RitualTools(controller)
    tools.start(COLD)

    text = tools.state()
    assert "ColdSkul" in text
    assert "state:" in text


# ---- The options -----------------------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window
    window.close()


def _sounds_box(window):
    """The sounds part of the options, if it is there."""
    from PySide6.QtWidgets import QGroupBox

    window.show_relic_options()
    dialog = window._options_dialog
    for box in dialog.findChildren(QGroupBox):
        if box.title() == "Sounds":
            return box
    return None


def _button_type():
    from PySide6.QtWidgets import QPushButton

    return QPushButton


def _option_labels(window):
    """Every word the options put on the screen."""
    window.show_relic_options()
    dialog = window._options_dialog
    labels = []
    for child in dialog.findChildren(object):
        text = getattr(child, "text", None)
        if callable(text):
            try:
                labels.append(str(text()))
            except TypeError:
                continue
    return " ".join(labels)


def test_the_options_say_nothing_about_the_rituals(skull) -> None:
    """The player has to find them; the interface does not give it away.

    Nothing is said about the rituals, the conversation, the
    appearances or the secrets - not before something has been found,
    and not afterwards.
    """
    assert "ritual" not in _option_labels(skull).lower()

    skull.puzzle_controller().mark_unlocked(COLD)

    labels = _option_labels(skull).lower()
    for secret in ("coldskul", "burnskul", "alienskul", "ritual"):
        assert secret not in labels, secret
    for secret in ("forget", "replay", "appearance", "secret"):
        assert secret not in labels, secret


def test_the_sounds_are_offered_to_everybody(skull) -> None:
    """The sound of the engraving is a preference, and it is there."""
    assert _sounds_box(skull) is not None


def test_the_sounds_can_be_turned_off(skull) -> None:
    from PySide6.QtWidgets import QCheckBox

    box = _sounds_box(skull)
    checkbox = box.findChildren(QCheckBox)[0]
    checkbox.setChecked(False)

    assert skull.puzzle_state()["rune_sounds_enabled"] is False


def test_the_level_of_the_sounds_can_be_changed(skull) -> None:
    from PySide6.QtWidgets import QComboBox

    box = _sounds_box(skull)
    combo = box.findChildren(QComboBox)[0]
    combo.setCurrentText("High")

    assert skull.puzzle_state()["rune_sounds_level"] == "high"


def test_a_ritual_is_played_through_the_window(skull) -> None:
    """The ritual is played by the window, and not by a menu.

    The options do not offer it: the ritual is found by playing the
    game, and the interface does not give the game away.
    """
    from oldskul.skull.puzzle_controller import State

    skull.puzzle_controller().mark_unlocked(COLD)

    assert skull.start_ritual(COLD) is True

    assert skull.puzzle_controller().state() == State.INITIATING
    assert skull.puzzle_state()["coldskul_unlocked"] is True


# ---- Remembering -----------------------------------------------------------


def test_what_was_found_is_remembered(tmp_path) -> None:
    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    manager = SettingsManager(path)
    manager.settings.coldskul_unlocked = True
    manager.settings.rune_sounds_level = "high"
    manager.save(manager.settings)

    again = SettingsManager(path)
    again.load()
    assert again.settings.coldskul_unlocked is True
    assert again.settings.rune_sounds_level == "high"
    assert again.settings.burnskul_unlocked is False
    assert again.settings.rune_sounds_enabled is True


def test_a_hand_edited_level_is_read_as_the_middle_one(tmp_path) -> None:
    """A settings file edited by hand does not break the player."""
    import json

    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    path.write_text(json.dumps({"rune_sounds_level": "loud"}))
    manager = SettingsManager(path)
    assert manager.settings.rune_sounds_level == "medium"


# ---- The host --------------------------------------------------------------


@pytest.fixture
def host(qapp, fake_qt, classic_theme, tmp_path):
    """A PresentationHost with a throwaway settings file."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    settings = Settings()
    settings_mgr = SettingsManager(tmp_path / "config.json")
    host = PresentationHost(
        AudioEngine(), Playlist(), classic_theme, settings, settings_mgr
    )
    yield host
    if host.window is not None:
        host.window.close()


def test_the_host_remembers_what_was_found(host) -> None:
    host._settings.coldskul_unlocked = True
    assert host._unlocked_runes() == ["coldskul"]


def test_the_host_gives_the_skull_what_was_found(host) -> None:
    """A ritual that was found is still there after a restart."""
    host._settings.coldskul_unlocked = True
    host._settings.burnskul_unlocked = True

    host.show_skull(notify=False)

    assert host.window.unlocked_puzzles() == ["coldskul", "burnskul"]


def test_the_host_writes_down_what_was_found(host) -> None:
    host._save_puzzle_state(
        {
            "coldskul_unlocked": True,
            "burnskul_unlocked": False,
            "rune_sounds_enabled": False,
            "rune_sounds_level": "low",
        }
    )

    assert host._settings.coldskul_unlocked is True
    assert host._settings.burnskul_unlocked is False
    assert host._settings.rune_sounds_enabled is False
    assert host._settings.rune_sounds_level == "low"
