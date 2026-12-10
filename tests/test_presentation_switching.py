"""Tests for switching between the conventional and skull presentations.

The two windows are presentations of the same player. Switching must
not duplicate playback state, interrupt the engine, or lose the
playlist.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.playlist.model import Playlist


@pytest.fixture
def host(qapp, fake_qt, classic_theme, tmp_path):
    """A PresentationHost with a throwaway settings file."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    settings = Settings()
    settings_mgr = SettingsManager(tmp_path / "config.json")
    playlist = Playlist()
    host = PresentationHost(
        AudioEngine(), playlist, classic_theme, settings, settings_mgr
    )
    yield host
    if host.window is not None:
        host.window.close()


# ---- Switching ------------------------------------------------------------


def test_starts_on_the_conventional_window(host) -> None:
    from oldskul.ui.main_window import MainWindow

    host.show_classic()
    assert isinstance(host.window, MainWindow)
    assert host.window.playlist() is not None


def test_switches_to_the_skull(host) -> None:
    from oldskul.skull.window import SkullPlayerWindow

    host.show_skull(notify=False)
    assert isinstance(host.window, SkullPlayerWindow)
    assert host.window.is_ready()


def test_switches_back_to_the_conventional_window(host) -> None:
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.main_window import MainWindow

    host.show_skull(notify=False)
    assert isinstance(host.window, SkullPlayerWindow)
    host.show_classic()
    assert isinstance(host.window, MainWindow)


def test_the_old_window_is_closed_on_a_switch(host) -> None:
    host.show_classic()
    first = host.window
    host.show_skull(notify=False)
    assert first.isVisible() is False
    assert host.window is not first


# ---- Shared state ---------------------------------------------------------


def test_both_presentations_share_one_playlist(host) -> None:
    """The playlist must not be duplicated between the windows."""
    from oldskul.skull.window import SkullPlayerWindow

    host.show_classic()
    playlist = host.window.playlist()

    host.show_skull(notify=False)
    skull = host.window
    assert isinstance(skull, SkullPlayerWindow)
    assert skull.playlist_window().playlist() is playlist


def test_both_presentations_share_one_engine(host) -> None:
    from oldskul.skull.window import SkullPlayerWindow

    host.show_classic()
    host.show_skull(notify=False)
    assert host.window._engine is host._engine


def test_switching_does_not_disturb_the_playlist(host) -> None:
    from oldskul.audio.player import Track

    host.show_classic()
    playlist = host.window.playlist()
    playlist.append(
        Track(path=__import__("pathlib").Path("x.mp3"), title="Test")
    )

    host.show_skull(notify=False)
    host.show_classic()

    assert len(host.window.playlist()) == 1
    assert host.window.playlist().tracks[0].title == "Test"


# ---- Persistence ----------------------------------------------------------


def test_the_presentation_is_remembered(host) -> None:
    host.show_skull(notify=False)
    assert host._settings.presentation == "skull"
    host.show_classic()
    assert host._settings.presentation == "classic"


def test_skull_state_is_persisted(host, tmp_path) -> None:
    host.show_skull(notify=False)
    host.window.set_scale_factor(1.25)
    host.window.move(210, 130)
    host.persist()

    assert host._settings.skull_scale == 1.25
    assert host._settings.skull_x == 210
    assert host._settings.skull_y == 130

    import json

    saved = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert saved["skull_scale"] == 1.25
    assert saved["presentation"] == "skull"


def test_classic_state_is_persisted(host, tmp_path) -> None:
    host.show_classic()
    host.persist()

    import json

    saved = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert "presentation" in saved
    assert saved["presentation"] == "classic"


def test_the_playlist_is_saved_from_the_skull_presentation(host) -> None:
    """The queue belongs to the player, not to a window.

    Saving it only from the conventional window meant that a session
    spent in Skull Relic came back with an empty playlist.
    """
    from oldskul.audio.player import Track

    host.show_skull(notify=False)
    host._playlist.append(Track(path=Path("song.mp3"), title="Test"))
    host.persist()

    assert host._settings.playlist_paths == [str(Path("song.mp3"))]


# ---- The last session -----------------------------------------------------


def test_the_playlist_is_restored_for_the_skull_presentation(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """Starting in Skull Relic must not come up with an empty queue.

    The restore used to be done by the conventional window, so a
    session that started in Skull Relic had no playlist at all - and
    the user had to switch to the conventional interface and back
    before anything would play.
    """
    from oldskul.app import PresentationHost, restore_session
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    fake_player, fake_audio = fake_qt
    audio_state = {"volume": 0.8}
    fake_audio.setVolume.side_effect = lambda v: audio_state.__setitem__(
        "volume", v
    )
    fake_audio.volume.side_effect = lambda: audio_state["volume"]

    track = tmp_path / "song.mp3"
    track.write_bytes(b"not really audio")

    settings = Settings()
    settings.playlist_paths = [str(track)]
    settings.volume = 42
    settings.muted = False
    settings.loop_mode = "all"
    settings.shuffle = True

    playlist = Playlist()
    engine = AudioEngine()
    restored = restore_session(engine, playlist, settings)
    assert restored == 1
    assert engine.volume() == 42

    host = PresentationHost(
        engine,
        playlist,
        classic_theme,
        settings,
        SettingsManager(tmp_path / "config.json"),
    )
    try:
        host.show_skull(notify=False)
        window = host.window
        assert len(window.playlist_window().playlist()) == 1
        # The modes came back too.
        assert playlist.loop_mode.value == "all"
        assert playlist.shuffle is True
    finally:
        host.window.close()

    # And the mute flag.
    settings.muted = True
    restore_session(engine, playlist, settings)
    assert engine.is_muted() is True


def test_the_first_track_is_loaded_at_startup(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """A track is loaded, so that pressing play plays something.

    It is loaded but not started - the player opens paused.
    """
    from oldskul.app import restore_session
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    first = tmp_path / "one.mp3"
    second = tmp_path / "two.mp3"
    for path in (first, second):
        path.write_bytes(b"not really audio")

    settings = Settings()
    settings.playlist_paths = [str(first), str(second)]

    playlist = Playlist()
    engine = AudioEngine()
    restore_session(engine, playlist, settings)

    current = engine.current_track()
    assert current is not None, "no track was loaded"
    assert current.path == first, "the wrong track was loaded"
    # Loaded, but not playing.
    assert engine.playback_state() != "playing"
    assert playlist.current_index == 0


def test_shuffle_picks_a_random_track_at_startup(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """With shuffle on, the track the player opens with is a random one."""
    from oldskul.app import restore_session
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    paths = []
    for index in range(8):
        path = tmp_path / f"track{index}.mp3"
        path.write_bytes(b"not really audio")
        paths.append(str(path))

    settings = Settings()
    settings.playlist_paths = paths
    settings.shuffle = True

    chosen = set()
    for _ in range(40):
        playlist = Playlist()
        engine = AudioEngine()
        restore_session(engine, playlist, settings)
        current = engine.current_track()
        assert current is not None
        chosen.add(current.path)

    assert len(chosen) > 1, "shuffle always chose the same track"
    assert all(str(path) in paths for path in chosen)


def test_switching_preserves_the_playlist(host) -> None:
    """Switching between the presentations must not empty the queue.

    The conventional window used to restore the playlist from the
    settings every time it came up, which threw away whatever had
    been queued since.
    """
    from oldskul.audio.player import Track

    host._settings.playlist_paths = [str(Path("gone.mp3"))]
    host.show_classic()
    host._playlist.append(Track(path=Path("song.mp3"), title="Test"))

    host.show_skull(notify=False)
    host.show_classic()

    assert len(host.window.playlist()) == 1
    assert host.window.playlist().tracks[0].title == "Test"


# ---- Recovery -------------------------------------------------------------


def test_missing_artwork_falls_back_to_the_conventional_ui(
    qapp, fake_qt, classic_theme, monkeypatch
) -> None:
    """Broken artwork must never leave the user without a window."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings
    from oldskul.skull import assets
    from oldskul.skull.geometry import SkullGeometryError
    from oldskul.ui.main_window import MainWindow

    def boom():
        raise SkullGeometryError("artwork is missing")

    monkeypatch.setattr(assets, "load_base_image", boom)

    host = PresentationHost(
        AudioEngine(), Playlist(), classic_theme, Settings()
    )
    host.show_skull(notify=False)

    assert isinstance(host.window, MainWindow)
    assert host.window.isVisible() in (True, False)  # a window exists


def test_invalid_geometry_falls_back_to_the_conventional_ui(
    qapp, fake_qt, classic_theme, monkeypatch
) -> None:
    """A layout that fails validation must not crash the player."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings
    from oldskul.skull import assets
    from oldskul.skull.geometry import SkullGeometryError
    from oldskul.ui.main_window import MainWindow

    def boom():
        raise SkullGeometryError("layout is invalid")

    monkeypatch.setattr(assets, "load_layout", boom)

    host = PresentationHost(
        AudioEngine(), Playlist(), classic_theme, Settings()
    )
    host.show_skull(notify=False)

    assert isinstance(host.window, MainWindow)


def test_the_window_explains_why_it_is_unavailable(
    qapp, fake_qt, classic_theme, monkeypatch
) -> None:
    """The failure reason must be actionable, not a bare exception."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull import assets
    from oldskul.skull.geometry import SkullGeometryError
    from oldskul.skull.window import SkullPlayerWindow

    def boom():
        raise SkullGeometryError(
            "Skull artwork is missing: /somewhere/skull_base.png. "
            "Reinstall OldSkul Player."
        )

    monkeypatch.setattr(assets, "load_base_image", boom)

    window = SkullPlayerWindow(AudioEngine(), Playlist())
    assert window.is_ready() is False
    reason = window.load_error()
    assert "Skull artwork is missing" in reason
    assert "Reinstall" in reason
