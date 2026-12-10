"""Shared pytest fixtures for OldSkul Player.

Forces Qt to run headlessly and provides a session-scoped ``QApplication``
plus a ``fake_qt`` fixture that replaces the real ``QMediaPlayer`` and
``QAudioOutput`` constructors with mocks for unit tests of the audio
engine.
"""

from __future__ import annotations

import os

# These must be set BEFORE any PySide6 import. The oldskul package's
# __init__.py also sets QT_MEDIA_BACKEND, but QT_QPA_PLATFORM is only
# relevant for tests.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def no_sound(monkeypatch):
    """Nothing that runs in the tests may be heard.

    The music is a mock - ``fake_qt`` replaces the player and the
    output - but the sound effects are the other half of it, and the
    relic's voice is a sound effect.  This makes every effect a
    silent one, so that a test run is quiet whatever it does.

    A test that wants to know what was played replaces the effect
    with its own, and that is what the ritual's cue tests do.
    """
    from oldskul.audio import voice as voice_module
    from oldskul.skull import rune_sounds

    class SilentEffect:
        """A sound effect that does not make a sound."""

        def __init__(self, parent=None):
            self._parent = parent
            self._source = MagicMock()
            self._volume = 1.0
            self.played = False

        def setSource(self, source):
            self._source = source

        def source(self):
            return self._source

        def setVolume(self, volume):
            self._volume = volume

        def play(self):
            self.played = True

        def stop(self):
            self.played = False

        def isPlaying(self):
            return self.played

    monkeypatch.setattr(voice_module, "QSoundEffect", SilentEffect)
    monkeypatch.setattr(rune_sounds, "QSoundEffect", SilentEffect)


@pytest.fixture(scope="session")
def qapp():
    """Provide a single QApplication for the whole test session."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def fake_qt(monkeypatch):
    """Replace QMediaPlayer / QAudioOutput with MagicMock classes.

    Returns ``(fake_player, fake_audio)``. ``AudioEngine`` is constructed
    *after* this fixture activates, so the patched classes are used.

    The patches are MagicMock instances themselves so that attribute
    access (e.g. ``QMediaPlayer.PlaybackState.PlayingState``) still works
    in the production code path.
    """
    fake_player_instance = MagicMock(name="QMediaPlayer-instance")
    fake_audio_instance = MagicMock(name="QAudioOutput-instance")

    # The "class" is itself a MagicMock so attribute lookups don't fail.
    # Calling it (i.e. ``QMediaPlayer(parent)``) returns our prepared instance.
    FakePlayerClass = MagicMock(name="QMediaPlayer-class")
    FakePlayerClass.return_value = fake_player_instance
    FakePlayerClass.PlaybackState.PlayingState = 1
    FakePlayerClass.PlaybackState.PausedState = 0
    FakePlayerClass.PlaybackState.StoppedState = 2
    FakePlayerClass.Error.NoError = 0
    FakePlayerClass.Error.NoMedia = 1
    FakePlayerClass.Error.FormatError = 2
    FakePlayerClass.Error.NetworkError = 3
    FakePlayerClass.Error.PermissionError = 4
    FakePlayerClass.Error.UnknownError = 5
    # The media statuses, with the values the real ones have. A test
    # that compares against the real ``QMediaPlayer.MediaStatus`` must
    # mean the same thing as the mock's.
    FakePlayerClass.MediaStatus.NoMedia = 0
    FakePlayerClass.MediaStatus.LoadingMedia = 1
    FakePlayerClass.MediaStatus.LoadedMedia = 2
    FakePlayerClass.MediaStatus.StalledMedia = 3
    FakePlayerClass.MediaStatus.BufferingMedia = 4
    FakePlayerClass.MediaStatus.BufferedMedia = 5
    FakePlayerClass.MediaStatus.EndOfMedia = 6
    FakePlayerClass.MediaStatus.InvalidMedia = 7

    # The player is modelled as a loaded track with no known duration:
    # a test that needs either says so.
    #
    # The media status is the one a *playing* track really has. That is
    # ``BufferedMedia`` and not ``LoadedMedia``: the loaded status is
    # only the moment before it, and a player frozen in it would never
    # be in the state the music is actually in.
    fake_player_instance.mediaStatus.return_value = (
        FakePlayerClass.MediaStatus.BufferedMedia
    )
    fake_player_instance.duration.return_value = 0
    fake_player_instance.position.return_value = 0

    FakeAudioClass = MagicMock(name="QAudioOutput-class")
    FakeAudioClass.return_value = fake_audio_instance
    # The output remembers the volume it was last given, the way the
    # real one does - so that a muted player really does read as
    # silent.
    output_volume = {"value": 0.8}
    fake_audio_instance.setVolume.side_effect = (
        lambda value: output_volume.__setitem__("value", value)
    )
    fake_audio_instance.volume.side_effect = lambda: output_volume["value"]

    monkeypatch.setattr("oldskul.audio.player.QMediaPlayer", FakePlayerClass)
    monkeypatch.setattr("oldskul.audio.player.QAudioOutput", FakeAudioClass)

    return fake_player_instance, fake_audio_instance


@pytest.fixture(scope="session")
def classic_theme():
    """The 'classic' theme as resolved by the production ThemeManager.

    Session-scoped to avoid re-parsing ``theme.json`` for every test.
    """
    from oldskul.ui.theme_manager import ThemeManager

    return ThemeManager().get("classic")
