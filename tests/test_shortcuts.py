"""Tests for the keys the player answers to.

Both presentations answer the same keys, so that the player feels like
one program whichever interface is up.  The only difference is
``Ctrl+J``: the conventional interface has a visualiser to show and
hide, where the Skull has the relic's own controls.

The keys are tested by driving the slots the shortcuts are wired to,
rather than by pressing keys - which would need a desktop.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.playlist.loop_mode import LoopMode
from oldskul.playlist.model import Playlist
from oldskul.ui.shortcuts import (
    SEEK_STEP,
    VOLUME_STEP,
    change_volume,
    cycle_repeat,
    install_shortcuts,
    seek_relative,
    toggle_mute,
    toggle_shuffle,
)


# ---- The shared behaviour ------------------------------------------------


def test_seeking_moves_the_playhead(fake_qt, qapp) -> None:
    engine = _loaded_engine()
    engine._player.position.return_value = 30_000
    engine._player.duration.return_value = 200_000

    seek_relative(engine, SEEK_STEP)

    engine._player.setPosition.assert_called_with(35_000)


def test_seeking_backwards_moves_the_playhead(fake_qt, qapp) -> None:
    engine = _loaded_engine()
    engine._player.position.return_value = 30_000
    engine._player.duration.return_value = 200_000

    seek_relative(engine, -SEEK_STEP)

    engine._player.setPosition.assert_called_with(25_000)


def test_seeking_stops_at_the_start(fake_qt, qapp) -> None:
    engine = _loaded_engine()
    engine._player.position.return_value = 1_000
    engine._player.duration.return_value = 200_000

    seek_relative(engine, -SEEK_STEP)

    engine._player.setPosition.assert_called_with(0)


def test_seeking_stops_at_the_end(fake_qt, qapp) -> None:
    engine = _loaded_engine()
    engine._player.position.return_value = 199_000
    engine._player.duration.return_value = 200_000

    seek_relative(engine, SEEK_STEP)

    # The engine keeps a hair short of the end: seeking exactly to the
    # end would run straight into the next track.
    engine._player.setPosition.assert_called_with(199_950)


def test_seeking_with_no_track_does_nothing(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()  # nothing loaded

    seek_relative(engine, SEEK_STEP)

    assert not engine._player.setPosition.called


def test_the_volume_moves(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    engine.set_volume(50)

    value = change_volume(engine, VOLUME_STEP)

    assert value == 55
    assert engine.volume_setting() == 55


def test_the_volume_stops_at_the_top(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    engine.set_volume(98)

    value = change_volume(engine, VOLUME_STEP)

    assert value == 100


def test_the_volume_stops_at_the_bottom(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    engine.set_volume(2)

    value = change_volume(engine, -VOLUME_STEP)

    assert value == 0


def test_the_volume_moves_the_level_that_was_chosen(fake_qt, qapp) -> None:
    """Not the level that can be heard: while muted that is zero.

    Moving the level that can be heard would mean the first press of
    the volume key unmutes at nothing at all.
    """
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    engine.set_volume(80)
    engine.set_muted(True)

    value = change_volume(engine, VOLUME_STEP)

    assert value == 85
    assert engine.volume_setting() == 85


def test_raising_the_volume_takes_the_mute_off(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    engine.set_volume(50)
    engine.set_muted(True)

    change_volume(engine, VOLUME_STEP)

    assert engine.is_muted() is False


def test_the_mute_toggles(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()

    assert toggle_mute(engine) is True
    assert engine.is_muted() is True
    assert toggle_mute(engine) is False
    assert engine.is_muted() is False


def test_the_repeat_mode_goes_round(fake_qt, qapp) -> None:
    playlist = Playlist()
    playlist.loop_mode = LoopMode.OFF

    assert cycle_repeat(playlist) == LoopMode.ALL
    assert cycle_repeat(playlist) == LoopMode.ONE
    assert cycle_repeat(playlist) == LoopMode.OFF


def test_the_shuffle_toggles(fake_qt, qapp) -> None:
    playlist = Playlist()

    assert toggle_shuffle(playlist) is True
    assert playlist.shuffle is True
    assert toggle_shuffle(playlist) is False
    assert playlist.shuffle is False


def _track():
    """A track, for a playlist that must not be empty."""
    from pathlib import Path

    from oldskul.audio.player import Track

    return Track(path=Path("C:/music/song.mp3"), title="A Song")


def _loaded_engine():
    """An engine with a track in it.

    The seek helpers do nothing without a track: seeking in an empty
    player would only confuse the bar.
    """
    from oldskul.audio.player import AudioEngine

    fixture = Path(__file__).parent / "fixtures" / "tone_1khz.wav"
    engine = AudioEngine()
    assert engine.load(fixture), "the fixture could not be loaded"
    return engine


# ---- The Classic window ---------------------------------------------------


@pytest.fixture
def classic(qapp, fake_qt, classic_theme):
    """A MainWindow with a throwaway playlist."""
    from oldskul.audio.player import AudioEngine
    from oldskul.ui.main_window import MainWindow

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    yield window, engine
    window.close()


def test_the_classic_answers_the_shared_keys(classic) -> None:
    window, engine = classic
    from PySide6.QtGui import QShortcut

    shortcuts = {
        s.key().toString() for s in window.findChildren(QShortcut)
    }
    assert "Ctrl+M" in shortcuts
    assert "Ctrl+S" in shortcuts
    assert "Ctrl+R" in shortcuts
    assert "Ctrl+Left" in shortcuts
    assert "Ctrl+Right" in shortcuts
    assert "Left" in shortcuts
    assert "Right" in shortcuts
    assert "Up" in shortcuts
    assert "Down" in shortcuts
    assert "Space" in shortcuts


def test_the_classic_next_moves_on(classic) -> None:
    window, engine = classic
    called: list[bool] = []
    engine.next_track = lambda playlist: called.append(True)
    window._playlist.append(_track())

    window._on_next_shortcut()

    assert called == [True]


def test_the_classic_previous_goes_back(classic) -> None:
    window, engine = classic
    called: list[bool] = []
    engine.previous_track = lambda playlist: called.append(True)
    window._playlist.append(_track())

    window._on_prev_shortcut()

    assert called == [True]


def test_the_classic_shuffle_shortcut_turns_it_on(classic) -> None:
    window, engine = classic

    window._on_shuffle_shortcut()

    assert window._playlist.shuffle is True
    assert window._shuffle_action.isChecked() is True


def test_the_classic_repeat_shortcut_goes_round(classic) -> None:
    window, engine = classic

    window._on_repeat_shortcut()

    assert window._playlist.loop_mode == LoopMode.ALL
    assert window._loop_actions[LoopMode.ALL].isChecked() is True


def test_the_classic_visualizer_key_is_its_own(classic) -> None:
    """The conventional interface has a visualiser to show and hide.

    The Skull has none, so the same key opens the relic's controls
    there instead.  The two are not the same feature.
    """
    window, engine = classic

    assert window._spectrum_dock is not None
    labels: list[str] = []
    for action in window.menuBar().actions():
        labels.append(action.text())
        menu = action.menu()
        if menu is not None:
            labels.extend(entry.text() for entry in menu.actions())
    assert any("Visualizer" in label for label in labels), (
        "the conventional interface has no visualiser entry"
    )


# ---- The Skull window -----------------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A SkullPlayerWindow with a throwaway playlist."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    playlist = Playlist()
    window = SkullPlayerWindow(engine, playlist, theme=classic_theme)
    yield window, engine, playlist
    window.close()


def test_the_skull_answers_the_shared_keys(skull) -> None:
    window, engine, playlist = skull
    from PySide6.QtGui import QShortcut

    shortcuts = {
        s.key().toString() for s in window.findChildren(QShortcut)
    }
    assert "Ctrl+M" in shortcuts
    assert "Ctrl+S" in shortcuts
    assert "Ctrl+R" in shortcuts
    assert "Ctrl+Left" in shortcuts
    assert "Ctrl+Right" in shortcuts
    assert "Ctrl+J" in shortcuts
    assert "Left" in shortcuts
    assert "Right" in shortcuts
    assert "Up" in shortcuts
    assert "Down" in shortcuts
    assert "Space" in shortcuts


def test_the_skull_relic_key_opens_the_relic_controls(skull) -> None:
    """The Skull has no visualiser; the relic is worth adjusting."""
    window, engine, playlist = skull
    opened: list[bool] = []
    window.show_relic_options = lambda: opened.append(True)

    window._on_relic_shortcut()

    assert opened == [True]


def test_the_skull_relic_key_closes_them_again(skull) -> None:
    """A panel that opens and cannot be dismissed is a panel with to
    be closed by the mouse."""
    window, engine, playlist = skull

    window._on_relic_shortcut()
    dialog = window._options_dialog
    assert dialog is not None, "the controls were not opened"
    assert dialog.isVisible() is True

    window._on_relic_shortcut()

    assert dialog.isVisible() is False


def test_the_skull_relic_key_opens_them_again(skull) -> None:
    """Open, close, open: the key is a toggle, not a one-way door."""
    window, engine, playlist = skull

    window._on_relic_shortcut()
    window._on_relic_shortcut()
    window._on_relic_shortcut()

    assert window._options_dialog.isVisible() is True


def test_the_skull_next_moves_on(skull) -> None:
    window, engine, playlist = skull
    called: list[bool] = []
    engine.next_track = lambda pl: called.append(True)
    playlist.append(_track())

    window._on_next_shortcut()

    assert called == [True]


def test_the_skull_previous_goes_back(skull) -> None:
    window, engine, playlist = skull
    called: list[bool] = []
    engine.previous_track = lambda pl: called.append(True)
    playlist.append(_track())

    window._on_previous_shortcut()

    assert called == [True]


def test_the_skull_shuffle_shortcut_turns_it_on(skull) -> None:
    window, engine, playlist = skull

    window._on_shuffle_shortcut()

    assert playlist.shuffle is True


def test_the_skull_repeat_shortcut_goes_round(skull) -> None:
    window, engine, playlist = skull

    window._on_repeat_shortcut()

    assert playlist.loop_mode == LoopMode.ALL


def test_the_skull_mute_shortcut_mutes(skull) -> None:
    window, engine, playlist = skull

    window._on_mute_shortcut()

    assert engine.is_muted() is True


def test_the_skull_seek_shortcut_moves_the_playhead(skull) -> None:
    window, engine, playlist = skull
    engine.load(Path(__file__).parent / "fixtures" / "tone_1khz.wav")
    engine._player.position.return_value = 30_000
    engine._player.duration.return_value = 200_000

    window._on_seek_shortcut(SEEK_STEP)

    engine._player.setPosition.assert_called_with(35_000)


def test_the_skull_volume_shortcut_moves_the_volume(skull) -> None:
    window, engine, playlist = skull
    engine.set_volume(50)

    window._on_volume_shortcut(VOLUME_STEP)

    assert engine.volume_setting() == 55
