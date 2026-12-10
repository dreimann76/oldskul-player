"""The developer's panel: the shortcut, the settings, and what is kept apart.

The panel is opened by a key, and **only** by that key: there is no
environment variable to set, nothing to install and nothing to write
down.  These tests are about that, about the settings being
remembered, and about the developer's settings never touching what
the player has found.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.playlist.model import Playlist
from oldskul.settings.developer import (
    BY_KEY,
    KNOBS,
    DeveloperSettingsManager,
)
from oldskul.skull.puzzle_controller import TIMINGS


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, tmp_path, monkeypatch):
    """A Skull Relic window, with a place to keep the settings."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    manager = DeveloperSettingsManager(tmp_path / "config.json")
    # The environment variable is not how the panel is opened, and
    # the tests prove that: it is not set here at all.
    monkeypatch.delenv("OLDSKUL_RITUAL_DEV", raising=False)

    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=classic_theme, developer_settings=manager,
    )
    yield window, manager
    window.close()


# ---- The gate ---------------------------------------------------------------


def test_the_shortcut_opens_the_panel_without_any_configuration(
    qapp, fake_qt, classic_theme, monkeypatch
) -> None:
    """The key is the whole of the gate.

    There is no environment variable to set, no registry entry to
    make and nothing to install: the key opens the panel, and the
    panel has everything it has always had.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    monkeypatch.delenv("OLDSKUL_RITUAL_DEV", raising=False)
    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    try:
        window._on_developer_shortcut()

        assert window._developer_panel is not None, "the panel did not open"
        assert window._developer_panel.isVisible()
        # And the tools are in it, so that the difficulty can be
        # changed.
        assert window._developer_panel._tools is not None
    finally:
        window.close()


def test_the_shortcut_opens_the_panel_with_the_environment(skull) -> None:
    """The key opens the panel whether the environment says so or not."""
    window, _manager = skull

    window._on_developer_shortcut()

    assert window._developer_panel is not None, "the panel did not open"
    assert window._developer_panel.isVisible()


def test_the_panel_is_not_in_the_context_menu(skull) -> None:
    """Nothing in the ordinary interface mentions the panel.

    It is opened by a key and not by a menu, and no menu says that it
    is there.
    """
    from PySide6.QtWidgets import QMenu

    window, _manager = skull

    menu = QMenu(window)
    window._fill_context_menu(menu)
    labels = [action.text() for action in menu.actions()]
    joined = " ".join(labels).lower()

    assert "panel" not in joined, labels
    assert "developer" not in joined, labels
    menu.deleteLater()


def test_the_options_do_not_offer_the_panel(skull) -> None:
    """The ordinary options do not offer it either.

    The options have the developer's *tools* in them, which is how
    the encounter's difficulty is changed; the panel is a different
    thing and is not offered there.
    """
    window, _manager = skull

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
    joined = " ".join(labels).lower()

    assert "panel" not in joined, labels


# ---- The settings ----------------------------------------------------------


def test_the_settings_are_remembered_between_runs(tmp_path) -> None:
    """A developer's settings survive a restart, in their own file."""
    manager = DeveloperSettingsManager(tmp_path / "config.json")
    settings = manager.load()
    settings.set("encounter.input_timeout", "4.5")
    settings.set("coldskul.clue_step", "0.3")
    manager.save()

    again = DeveloperSettingsManager(tmp_path / "config.json").load()

    assert again.get("encounter.input_timeout") == 4.5
    assert again.get("coldskul.clue_step") == 0.3


def test_the_settings_are_in_their_own_file(tmp_path) -> None:
    """The developer's settings are not in the player's file."""
    manager = DeveloperSettingsManager(tmp_path / "config.json")
    manager.load().set("encounter.input_timeout", "4.5")
    manager.save()

    assert manager.path.name == "developer.json"
    assert manager.path.is_file()
    assert not (tmp_path / "config.json").exists(), (
        "the player's file was written to"
    )


def test_a_reset_puts_the_settings_back(tmp_path) -> None:
    """There is a way back to what they were."""
    manager = DeveloperSettingsManager(tmp_path / "config.json")
    settings = manager.load()
    settings.set("encounter.input_timeout", "4.5")
    manager.save()

    manager.reset()
    again = DeveloperSettingsManager(tmp_path / "config.json").load()

    assert again.get("encounter.input_timeout") == BY_KEY[
        "encounter.input_timeout"
    ].default


def test_a_value_that_is_nonsense_is_refused(tmp_path) -> None:
    """A number that makes no sense is refused, and says so."""
    manager = DeveloperSettingsManager(tmp_path / "config.json")
    settings = manager.load()

    with pytest.raises(ValueError):
        settings.set("encounter.input_timeout", "soon")
    with pytest.raises(ValueError):
        settings.set("encounter.input_timeout", "9999")
    with pytest.raises(ValueError):
        settings.set("encounter.round_lengths", "")

    assert settings.get("encounter.input_timeout") == 3.0, (
        "the setting was changed anyway"
    )


def test_every_knob_has_a_default() -> None:
    """The table and the defaults cannot disagree."""
    for knob in KNOBS:
        assert knob.key in BY_KEY
        assert knob.default is not None
        if knob.kind == "number":
            assert knob.low <= float(knob.default) <= knob.high


# ---- The panel and the game ------------------------------------------------


def test_the_panel_gives_the_settings_to_the_encounter(skull) -> None:
    """What the panel sets is what the encounter is played at."""
    window, manager = skull
    window._on_developer_shortcut()
    panel = window._developer_panel

    panel._fields["encounter.round_lengths"].setText("3, 4")
    panel._set_knob("encounter.round_lengths")
    panel._fields["encounter.failures_allowed"].setText("5")
    panel._set_knob("encounter.failures_allowed")
    panel._fields["encounter.input_timeout"].setText("6.0")
    panel._set_knob("encounter.input_timeout")
    panel._fields["encounter.inter_round"].setText("1.0")
    panel._set_knob("encounter.inter_round")

    encounter = window._encounter
    assert encounter.round_lengths == (3, 4)
    assert encounter.failures_allowed == 5
    assert encounter.input_timeout == 6.0
    assert encounter.inter_round == 1.0


def test_the_panel_gives_the_settings_to_the_rituals(skull) -> None:
    """The rituals are played at the timings the panel has."""
    window, manager = skull
    window._on_developer_shortcut()
    panel = window._developer_panel

    panel._fields["coldskul.clue_step"].setText("0.25")
    panel._set_knob("coldskul.clue_step")

    assert TIMINGS["coldskul"].clue_step_seconds == 0.25
    # And the other ritual is left alone.
    assert TIMINGS["burnskul"].clue_step_seconds != 0.25


def test_the_developers_settings_do_not_touch_the_players_progress(
    skull,
) -> None:
    """What the player has found is not the developer's business.

    The panel's settings are a way of playing the game, and they
    cannot unlock a ritual or change what the relic is wearing.
    """
    window, manager = skull
    window._puzzle.mark_unlocked("coldskul")
    window.set_relic_mode("coldskul")

    window._on_developer_shortcut()
    panel = window._developer_panel
    panel._fields["encounter.input_timeout"].setText("6.0")
    panel._set_knob("encounter.input_timeout")

    state = window.puzzle_state()
    assert state["coldskul_unlocked"] is True, "a ritual was taken away"
    assert state["relic_mode"] == "coldskul", "the look was taken away"

    # And the player's own file is not written to.
    assert not manager.path.with_name("config.json").exists()


def test_the_panel_starts_a_ritual_and_the_encounter(skull) -> None:
    """The actions do what they say."""
    window, manager = skull
    window._on_developer_shortcut()
    panel = window._developer_panel

    panel._start_ritual("coldskul")
    assert window._puzzle.puzzle() is not None, "the ritual did not start"
    assert window._puzzle.puzzle().key == "coldskul"

    panel._start_the_encounter()
    assert window._encounter.is_busy(), "the encounter did not start"


def test_the_settings_are_applied_when_the_player_starts(
    qapp, fake_qt, classic_theme, tmp_path, monkeypatch
) -> None:
    """A developer's settings are remembered, and the game is played at them.

    They are not only written down: the next run of the player is
    played at them.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    manager = DeveloperSettingsManager(tmp_path / "config.json")
    settings = manager.load()
    settings.set("encounter.input_timeout", "4.5")
    settings.set("encounter.failures_allowed", "4")
    settings.set("encounter.inter_round", "1.25")
    settings.set("coldskul.clue_step", "0.3")
    manager.save()

    monkeypatch.setenv("OLDSKUL_RITUAL_DEV", "1")
    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=classic_theme, developer_settings=manager,
    )
    try:
        encounter = window._encounter
        assert encounter.input_timeout == 4.5, "the clock was not set"
        assert encounter.failures_allowed == 4, "the mistakes were not set"
        assert encounter.inter_round == 1.25, "the moment was not set"
        assert TIMINGS["coldskul"].clue_step_seconds == 0.3, (
            "the ritual's timings were not set"
        )
    finally:
        window.close()


# ---- The debug overlay ------------------------------------------------------


def test_the_debug_overlay_is_in_the_developers_panel(skull) -> None:
    """The overlay is a developer's tool, and it is in the panel."""
    from PySide6.QtWidgets import QCheckBox

    window, _manager = skull
    window._on_developer_shortcut()
    panel = window._developer_panel

    boxes = {
        box.text(): box
        for box in panel.findChildren(QCheckBox)
    }
    assert "Debug Overlay" in boxes, "the overlay is not in the panel"
    assert boxes["Debug Overlay"].isChecked() is False


def test_the_debug_overlay_turns_on_and_off(skull) -> None:
    """The box does what it says."""
    from PySide6.QtWidgets import QCheckBox

    window, _manager = skull
    window._on_developer_shortcut()
    panel = window._developer_panel
    box = next(
        box for box in panel.findChildren(QCheckBox)
        if box.text() == "Debug Overlay"
    )

    box.setChecked(True)
    assert window.debug_overlay_enabled() is True, "the overlay did not come on"

    box.setChecked(False)
    assert window.debug_overlay_enabled() is False, "the overlay did not go off"


def test_the_debug_overlay_is_put_out_with_the_panel(skull) -> None:
    """The overlay does not stay on after the developer is done.

    It is a development aid and not a look the player should find
    afterwards.
    """
    from PySide6.QtWidgets import QCheckBox

    window, _manager = skull
    window._on_developer_shortcut()
    panel = window._developer_panel
    box = next(
        box for box in panel.findChildren(QCheckBox)
        if box.text() == "Debug Overlay"
    )
    box.setChecked(True)
    assert window.debug_overlay_enabled() is True

    panel.close()

    assert window.debug_overlay_enabled() is False, (
        "the overlay is still on after the panel was closed"
    )


def test_the_panel_shows_the_overlay_that_is_on(skull) -> None:
    """The box says what is true, and not what was true last time."""
    from PySide6.QtWidgets import QCheckBox

    window, _manager = skull
    window.set_debug_overlay(True)

    window._on_developer_shortcut()
    panel = window._developer_panel
    box = next(
        box for box in panel.findChildren(QCheckBox)
        if box.text() == "Debug Overlay"
    )

    assert box.isChecked() is True


def test_the_developer_shortcut_is_the_agreed_one(skull) -> None:
    """The panel is opened with Ctrl+Shift+F12.

    The old key had Alt in it as well; this is the one that was agreed.
    """
    from PySide6.QtGui import QShortcut

    window, _manager = skull

    keys = {
        shortcut.key().toString()
        for shortcut in window.findChildren(QShortcut)
    }
    assert "Ctrl+Shift+F12" in keys, sorted(keys)
    assert "Ctrl+Shift+Alt+F12" not in keys
