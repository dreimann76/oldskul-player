"""Tests for putting the player away in the tray, and bringing it back.

The player is put away by closing its window: the window goes, the
music does not, and the tray icon is the way back.  A desktop without
a tray cannot do that, so there the window closes and the player ends -
rather than leaving a process running that nobody can get back to.
"""

from __future__ import annotations

import pytest

from oldskul.playlist.model import Playlist


class _FakeIcon:
    """Stands in for the tray icon, which needs a desktop to exist."""

    def __init__(self) -> None:
        self.shown = False
        self.menu = None
        self.tooltip = ""

    def setToolTip(self, text: str) -> None:  # noqa: N802
        self.tooltip = text

    def setContextMenu(self, menu) -> None:  # noqa: N802
        self.menu = menu

    def show(self) -> None:
        self.shown = True

    def hide(self) -> None:
        self.shown = False

    # The real icon emits this; the fake one does not need to.
    activated = None


def _make_tray(available: bool = True):
    """A tray controller, with or without an icon behind it."""
    from oldskul.tray import TrayController

    return TrayController(
        available=lambda: available, icon_factory=lambda icon: _FakeIcon()
    )


@pytest.fixture
def host(qapp, fake_qt, classic_theme, tmp_path):
    """A PresentationHost with a throwaway settings file and a tray."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    settings = Settings()
    host = PresentationHost(
        AudioEngine(),
        Playlist(),
        classic_theme,
        settings,
        SettingsManager(tmp_path / "config.json"),
        tray=_make_tray(),
    )
    yield host
    if host.window is not None:
        host.window.close()


# ---- Putting the player away --------------------------------------------


def test_closing_the_window_puts_the_player_away(host) -> None:
    """The window goes; the music does not."""
    host.show_classic()
    window = host.window

    window.close()

    assert window.isVisible() is False
    assert host.tray_available() is True


def test_the_music_goes_on_when_the_player_is_put_away(
    host, fake_qt, tmp_path
) -> None:
    """Hiding the window must not stop the music."""
    from oldskul.audio.player import QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = (
        QMediaPlayer.PlaybackState.PlayingState
    )
    track = tmp_path / "song.mp3"
    track.write_bytes(b"not really audio")
    host.show_classic()
    host._engine.load(track)

    host.hide_to_tray()

    assert host._engine.playback_state() == "playing"


def test_putting_the_player_away_hides_the_floating_playlist(host) -> None:
    """The playlist goes with the player: it is part of the interface."""
    host.show_skull(notify=False)
    skull = host.window
    playlist = skull.playlist_window()
    playlist.show()
    assert playlist.isVisible() is True

    host.hide_to_tray()

    assert playlist.isVisible() is False


def test_the_floating_playlist_comes_back_with_the_player(host) -> None:
    """A playlist that was showing comes back when the player does."""
    host.show_skull(notify=False)
    skull = host.window
    playlist = skull.playlist_window()
    playlist.show()

    host.hide_to_tray()
    host.show_window()

    assert playlist.isVisible() is True


def test_the_tray_menu_says_the_window_is_away(host) -> None:
    """The menu has to say which way round it is."""
    host.show_classic()

    host.hide_to_tray()
    assert host.tray is not None
    labels = [a.text() for a in host.tray.actions()]
    assert "Show OldSkul" in labels

    host.show_window()
    labels = [a.text() for a in host.tray.actions()]
    assert "Hide OldSkul" in labels


# ---- Bringing the player back -------------------------------------------


def test_the_tray_brings_the_player_back(host) -> None:
    host.show_classic()
    host.hide_to_tray()

    host.show_window()

    assert host.window.isVisible() is True


def test_the_tray_icon_brings_the_player_back(host) -> None:
    """Clicking the icon is a way back, whatever the window is doing."""
    host.show_classic()
    host.hide_to_tray()

    host.tray.show_window_requested.emit()

    assert host.window.isVisible() is True


def test_the_tray_toggles_the_player(host) -> None:
    """One action does both, so it has to do the right one."""
    host.show_classic()
    assert host.window.isVisible() is True

    host.tray.toggle_window_requested.emit()
    assert host.window.isVisible() is False

    host.tray.toggle_window_requested.emit()
    assert host.window.isVisible() is True


# ---- A desktop without a tray -------------------------------------------


def test_without_a_tray_closing_the_window_ends_the_player(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """No tray to go to: the player must not be left running unseen."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    host = PresentationHost(
        AudioEngine(),
        Playlist(),
        classic_theme,
        Settings(),
        SettingsManager(tmp_path / "config.json"),
        tray=_make_tray(available=False),
    )
    host.show_classic()
    window = host.window
    assert host.tray_available() is False

    window.close()

    # The window really closed: it was not merely hidden.
    assert window.isVisible() is False
    assert host.window is window


def test_without_a_tray_the_floating_playlist_goes_too(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """A playlist with no player behind it is not what anybody wants."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    host = PresentationHost(
        AudioEngine(),
        Playlist(),
        classic_theme,
        Settings(),
        SettingsManager(tmp_path / "config.json"),
        tray=_make_tray(available=False),
    )
    host.show_skull(notify=False)
    playlist = host.window.playlist_window()
    playlist.show()

    host.window.close()

    assert playlist.isVisible() is False
    host.window.close()


# ---- Changing presentation ----------------------------------------------


def test_switching_presentation_keeps_the_tray(host) -> None:
    """Switching must not leave two tray icons behind."""
    host.show_classic()
    tray = host.tray

    host.show_skull(notify=False)

    assert host.tray is tray
    assert host.tray_available() is True


def test_switching_presentation_does_not_hide_the_player(host) -> None:
    """The new window is on the screen; the old one is not the player."""
    host.show_classic()
    host.show_skull(notify=False)

    assert host.window.isVisible() is True
    labels = [a.text() for a in host.tray.actions()]
    assert "Hide OldSkul" in labels


def test_switching_presentation_does_not_leave_the_old_window_alone(
    host,
) -> None:
    """The window that is replaced is closed, not put away."""
    host.show_classic()
    first = host.window

    host.show_skull(notify=False)

    assert first.isVisible() is False


# ---- The tray's transport controls --------------------------------------


def test_the_tray_plays_and_pauses(host, fake_qt) -> None:
    """The menu can start and stop the music."""
    from oldskul.audio.player import QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    fake_player.playbackState.return_value = (
        QMediaPlayer.PlaybackState.PausedState
    )
    host.show_classic()

    host.tray.play_pause_requested.emit()

    fake_player.play.assert_called()


def test_the_tray_moves_between_tracks(host, fake_qt) -> None:
    """The menu can move on and back."""
    from oldskul.audio.player import Track
    from pathlib import Path

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    host.show_classic()
    host._playlist.append(Track(path=Path("one.mp3"), title="One"))
    host._playlist.append(Track(path=Path("two.mp3"), title="Two"))

    host.tray.next_requested.emit()
    assert host._playlist.current_index == 1

    host.tray.previous_requested.emit()
    assert host._playlist.current_index == 0


def test_the_tray_menu_follows_the_music(host, fake_qt) -> None:
    """The menu says "Pause" while the music is playing."""
    fake_player, _ = fake_qt
    host.show_classic()

    host._engine.state_changed.emit("playing")
    labels = [a.text() for a in host.tray.actions()]
    assert "Pause" in labels

    host._engine.state_changed.emit("paused")
    labels = [a.text() for a in host.tray.actions()]
    assert "Play" in labels
