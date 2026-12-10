"""Tests for the player while it is in the tray.

Two things have to keep working while the window is out of sight:

* the session is still written down, so that a player that is put away
  and then killed comes back to roughly where it was; and
* a demo that is being recorded is tidied up rather than left running
  with nowhere to draw.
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

    activated = None


def _make_tray(available: bool = True):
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


# ---- The session while the player is away --------------------------------


def test_the_session_is_still_written_while_hidden(
    host, fake_qt, tmp_path
) -> None:
    """The place in the music must be remembered even in the tray.

    The player is written down now and then while the music plays, so
    that a player that is killed rather than closed comes back to
    roughly where it was.  That has to go on when the window is out of
    sight.
    """
    import json

    from oldskul.audio.player import QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = (
        QMediaPlayer.PlaybackState.PlayingState
    )
    fake_player.position.return_value = 90_000
    track = tmp_path / "song.mp3"
    track.write_bytes(b"not really audio")

    host.show_classic()
    host._engine.load(track)
    host._engine.play()

    host.hide_to_tray()
    assert host.window.isVisible() is False

    # The checkpoint that remembers the place in the music.
    host._checkpoint_position()

    config = tmp_path / "config.json"
    saved = json.loads(config.read_text(encoding="utf-8"))
    assert saved["current_track_path"] == str(track)
    assert saved["playback_position"] == 90.0


def test_the_checkpoint_timer_keeps_running_while_hidden(host) -> None:
    """The writer belongs to the player, not to the window."""
    host.show_classic()

    host.hide_to_tray()

    assert host._writer._ticker.isActive() is True


def test_the_music_is_remembered_when_the_player_is_quit(
    host, fake_qt, tmp_path
) -> None:
    """Quitting from the tray writes the session out too."""
    import json

    from oldskul.audio.player import QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = (
        QMediaPlayer.PlaybackState.PlayingState
    )
    fake_player.position.return_value = 45_000
    track = tmp_path / "song.mp3"
    track.write_bytes(b"not really audio")

    host.show_classic()
    host._engine.load(track)
    host._engine.play()

    host.quit()

    config = tmp_path / "config.json"
    saved = json.loads(config.read_text(encoding="utf-8"))
    assert saved["current_track_path"] == str(track)
    assert saved["playback_position"] == 45.0


# ---- A demo while the player is away -------------------------------------


def test_a_recording_is_given_up_when_the_player_is_hidden(
    host, fake_qt
) -> None:
    """A recording of a window that is not on screen is not wanted.

    The recorder takes an FFmpeg process and a temporary file with it.
    Neither should be left behind, and the recording of a hidden window
    would never be finished anyway.
    """
    host.show_skull(notify=False)
    skull = host.window
    recorder = skull._recorder

    cancelled = []
    recording = {"on": True}
    recorder.is_recording = lambda: recording["on"]
    recorder.cancel = lambda: cancelled.append(True)

    host.hide_to_tray()

    assert cancelled == [True]


def test_a_recording_is_given_up_when_the_window_is_closed(
    host, fake_qt
) -> None:
    """Closing the window to put it in the tray ends the recording."""
    host.show_skull(notify=False)
    skull = host.window
    recorder = skull._recorder

    cancelled = []
    recording = {"on": True}
    recorder.is_recording = lambda: recording["on"]
    recorder.cancel = lambda: cancelled.append(True)

    skull.close()

    assert cancelled == [True]


def test_quitting_gives_up_a_recording(host, fake_qt) -> None:
    """Quitting leaves no recorder running behind."""
    host.show_skull(notify=False)
    skull = host.window
    recorder = skull._recorder

    cancelled = []
    recording = {"on": True}
    recorder.is_recording = lambda: recording["on"]
    recorder.cancel = lambda: cancelled.append(True)

    host.quit()

    assert cancelled == [True]


# ---- Quitting ------------------------------------------------------------


def test_quitting_stops_the_music(host, fake_qt) -> None:
    """The music does not go on playing after the player has gone."""
    fake_player, _ = fake_qt
    host.show_classic()

    host.quit()

    assert fake_player.stop.called


def test_quitting_closes_the_window(host, fake_qt) -> None:
    """The window goes, rather than being put away in the tray."""
    host.show_classic()
    window = host.window

    host.quit()

    assert window.isVisible() is False
    assert host.window is None


def test_quitting_writes_the_session_only_once(
    host, fake_qt, tmp_path
) -> None:
    """The place in the music must not be lost by a second write.

    The session is written out before the music stops.  If something
    wrote it again afterwards, it would say the music had stopped -
    which is not what happened, and the player would come back to the
    beginning of the track.
    """
    import json

    from oldskul.audio.player import QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = (
        QMediaPlayer.PlaybackState.PlayingState
    )
    fake_player.position.return_value = 75_000
    track = tmp_path / "song.mp3"
    track.write_bytes(b"not really audio")

    host.show_classic()
    host._engine.load(track)
    host._engine.play()

    host.quit()

    config = tmp_path / "config.json"
    saved = json.loads(config.read_text(encoding="utf-8"))
    assert saved["playback_position"] == 75.0
