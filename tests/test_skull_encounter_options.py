"""The Third Encounter's difficulty, in the developer's panel.

The encounter's difficulty is changed in the developer's panel, and
only there: the ordinary options say nothing about the encounter at
all.  These tests are about the controls themselves: that they show
the difficulty the encounter is at, that they change it, and that a
value that makes no sense is refused and said so.
"""

from __future__ import annotations

import pytest

from oldskul.playlist.model import Playlist
from oldskul.skull.encounter import ROUND_LENGTHS


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, tmp_path, monkeypatch):
    """A skull window with the developer's panel available."""
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.developer import DeveloperSettingsManager
    from oldskul.skull.window import SkullPlayerWindow

    monkeypatch.setenv("OLDSKUL_RITUAL_DEV", "1")
    fake_player, _fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    manager = DeveloperSettingsManager(tmp_path / "config.json")
    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=classic_theme, developer_settings=manager,
    )
    yield window, manager
    window.close()


@pytest.fixture
def panel(skull):
    """The developer's panel."""
    window, _manager = skull
    window._on_developer_shortcut()
    yield window._developer_panel
    window._developer_panel.close()


def test_the_panel_shows_the_difficulty(panel) -> None:
    """The boxes show what the encounter is being played at."""
    assert panel._fields["encounter.round_lengths"].text() == ", ".join(
        str(length) for length in ROUND_LENGTHS
    )
    assert float(
        panel._fields["encounter.failures_allowed"].text()
    ) == float(panel._window._encounter.failures_allowed)


def test_the_panel_sets_the_difficulty(panel) -> None:
    """The buttons set the encounter's difficulty."""
    encounter = panel._window._encounter

    panel._fields["encounter.round_lengths"].setText("4, 5, 6")
    panel._set_knob("encounter.round_lengths")
    assert encounter.round_lengths == (4, 5, 6)

    panel._fields["encounter.failures_allowed"].setText("5")
    panel._set_knob("encounter.failures_allowed")
    assert encounter.failures_allowed == 5


def test_the_panel_says_when_the_difficulty_is_nonsense(panel) -> None:
    """A value that makes no sense is refused, and said so."""
    encounter = panel._window._encounter

    panel._fields["encounter.round_lengths"].setText("six")
    panel._set_knob("encounter.round_lengths")

    assert encounter.round_lengths == ROUND_LENGTHS, "it was changed anyway"
    assert "not changed" in panel._state_label.text()
    # And the box is put back to what the encounter is being played at.
    assert panel._fields["encounter.round_lengths"].text() == ", ".join(
        str(length) for length in ROUND_LENGTHS
    )


def test_the_ordinary_options_do_not_offer_the_difficulty(skull) -> None:
    """The encounter's rules are not part of the ordinary interface.

    A player is not shown the rounds, and cannot change them: the
    conversation is a secret, and the options do not give it away.
    """
    from PySide6.QtWidgets import QGroupBox, QLineEdit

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

    for word in ("rounds", "mistakes", "encounter", "developer"):
        assert word not in joined, word
    assert not dialog.findChildren(QLineEdit), "there is a box to type in"
    assert not [
        box
        for box in dialog.findChildren(QGroupBox)
        if box.title() in ("Developer tools", "Rituals", "Appearance")
    ], "there is a group that should not be there"
