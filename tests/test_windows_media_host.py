"""Tests for the media session as the player uses it.

The integration itself is tested in ``test_windows_media.py``; this
file checks the other half: that the session is wired into the player
the way the tray is, that its commands reach the music, that it keeps
working while the player is in the tray, and that switching between
the presentations does not leave a second session behind.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.playlist.model import Playlist
from oldskul.windows_media import MediaIntegration


class FakeBackend:
    """A media session that records what it was told."""

    def __init__(self) -> None:
        self.now_playing: tuple[str, str, str] | None = None
        self.state: str | None = None
        self.positions: list[tuple[float, float]] = []
        self.closed = False
        self.command_handler = None
        self.seek_handler = None

    def set_now_playing(self, title, artist, album) -> None:
        self.now_playing = (title, artist, album)

    def set_state(self, state) -> None:
        self.state = state

    def set_position(self, seconds, duration) -> None:
        self.positions.append((seconds, duration))

    def set_enabled(self, enabled) -> None:
        pass

    def set_command_handler(self, handler) -> None:
        self.command_handler = handler

    def set_seek_handler(self, handler) -> None:
        self.seek_handler = handler

    def close(self) -> None:
        self.closed = True

    def press(self, command: str) -> None:
        self.command_handler(command)


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def host(qapp, fake_qt, classic_theme, tmp_path, backend):
    """A PresentationHost with a media session."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    settings = Settings()
    media = MediaIntegration(backend)
    host = PresentationHost(
        AudioEngine(),
        Playlist(),
        classic_theme,
        settings,
        SettingsManager(tmp_path / "config.json"),
        media=media,
    )
    yield host
    if host.window is not None:
        host.window.close()


def _settle() -> None:
    from PySide6.QtTest import QTest

    QTest.qWait(50)


# ---- The commands reach the music -----------------------------------------


def test_next_reaches_the_engine(host) -> None:
    next_track = host._engine.next_track
    called: list[bool] = []
    host._engine.next_track = lambda playlist: called.append(True)

    host.media._command_from_windows("next")
    _settle()

    assert called == [True]
    host._engine.next_track = next_track


def test_previous_reaches_the_engine(host) -> None:
    called: list[bool] = []
    host._engine.previous_track = lambda playlist: called.append(True)

    host.media._command_from_windows("previous")
    _settle()

    assert called == [True]


def test_play_reaches_the_engine(host) -> None:
    called: list[bool] = []
    host._engine.play = lambda: called.append(True)

    host.media._command_from_windows("play")
    _settle()

    assert called == [True]


def test_pause_reaches_the_engine(host) -> None:
    called: list[bool] = []
    host._engine.pause = lambda: called.append(True)

    host.media._command_from_windows("pause")
    _settle()

    assert called == [True]


def test_a_seek_reaches_the_engine(host) -> None:
    called: list[float] = []
    host._engine.seek = lambda seconds: called.append(seconds)

    host.media._seek_from_windows(42.0)
    _settle()

    assert called == [42.0]


# ---- What is playing is published -----------------------------------------


def test_a_new_track_is_published(host, backend) -> None:
    from oldskul.audio.player import Track

    host._engine.track_changed.emit(
        Track(path="C:/music/song.mp3", title="A Song",
              artist="A Singer", album="An Album")
    )
    _settle()

    assert backend.now_playing == ("A Song", "A Singer", "An Album")


def test_the_state_is_published(host, backend) -> None:
    host._engine.state_changed.emit("playing")
    _settle()

    assert backend.state == "playing"


def test_the_duration_is_published(host, backend) -> None:
    host._engine.duration_changed.emit(213.0)
    host._engine.position_changed.emit(61.0)
    _settle()

    assert backend.positions[-1] == (61.0, 213.0)


def test_a_track_that_was_already_loaded_is_published(
    qapp, fake_qt, classic_theme, tmp_path, backend
) -> None:
    """The track is loaded before the session exists, usually.

    The session restore loads the track and fires its signal before
    the media session has been made, so the host has to publish what
    is already playing when it starts listening.  A session that knows
    nothing about the track shows nothing in the media flyout.
    """
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine, Track
    from oldskul.settings.manager import Settings, SettingsManager
    from oldskul.windows_media import MediaIntegration

    engine = AudioEngine()
    fixture = Path(__file__).parent / "fixtures" / "tone_1khz.wav"
    assert engine.load(fixture), "the fixture could not be loaded"
    media = MediaIntegration(backend)
    host = PresentationHost(
        engine,
        Playlist(),
        classic_theme,
        Settings(),
        SettingsManager(tmp_path / "config.json"),
        media=media,
    )

    assert backend.now_playing is not None, (
        "the track that was already loaded was never published"
    )
    assert backend.now_playing[0] == "tone_1khz"


def test_the_state_is_published_even_with_nothing_playing(
    qapp, fake_qt, classic_theme, tmp_path, backend
) -> None:
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager
    from oldskul.windows_media import MediaIntegration

    media = MediaIntegration(backend)
    PresentationHost(
        AudioEngine(),
        Playlist(),
        classic_theme,
        Settings(),
        SettingsManager(tmp_path / "config.json"),
        media=media,
    )

    assert backend.state == "stopped"


# ---- One session, whatever the presentation --------------------------------


def test_switching_presentation_keeps_one_session(host) -> None:
    """The session belongs to the player, not to a window."""
    session = host.media

    host.show_classic()
    host.show_skull()
    host.show_classic()

    assert host.media is session, "the session was replaced"


def test_switching_presentation_does_not_publish_twice(
    host, backend
) -> None:
    """A new window must not make a new session."""
    host.show_classic()
    host.show_skull()

    assert backend.closed is False, "the session was closed"


def test_the_session_survives_a_presentation_switch(host) -> None:
    """The commands still work after the window has been replaced."""
    called: list[bool] = []
    host._engine.next_track = lambda playlist: called.append(True)

    host.show_classic()
    host.show_skull()
    host.media._command_from_windows("next")
    _settle()

    assert called == [True]


# ---- The tray -------------------------------------------------------------


def test_the_session_works_while_the_player_is_in_the_tray(
    host, qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """Hiding the player hides the window, not the music or the session."""
    from oldskul.tray import TrayController

    called: list[bool] = []
    host._engine.next_track = lambda playlist: called.append(True)

    host.show_classic()
    host.hide_to_tray()

    host.media._command_from_windows("next")
    _settle()

    assert called == [True], "the session stopped working in the tray"


# ---- The end ---------------------------------------------------------------


def test_shutting_down_releases_the_session(host, backend) -> None:
    host.shutdown()

    assert backend.closed is True
