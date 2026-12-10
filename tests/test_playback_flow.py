"""Tests for the playback flow.

Picking a track should start it, and a track that plays to its end
should move on to the next one. Both of those are engine behaviours,
so both presentations get them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.audio.player import AudioEngine, Track
from oldskul.playlist.model import Playlist


@pytest.fixture
def engine(fake_qt, qapp):
    """An engine whose player accepts a source, so play() is real."""
    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    return AudioEngine(), fake_player


def _make(tmp_path: Path, name: str) -> Track:
    """A track backed by a real (empty) file, so it can be loaded."""
    path = tmp_path / f"{name}.mp3"
    path.write_bytes(b"")
    return Track(path=path, title=name, duration=100.0)


def _playlist(tmp_path: Path, *names: str) -> Playlist:
    playlist = Playlist()
    for name in names:
        playlist.append(_make(tmp_path, name))
    return playlist


# ---- Picking a track ------------------------------------------------------


def test_next_track_plays_it(engine, tmp_path) -> None:
    eng, player = engine
    playlist = _playlist(tmp_path, "one", "two")
    resolved = eng.next_track(playlist)
    assert resolved is not None
    assert resolved.title == "two"
    player.play.assert_called()


def test_previous_track_plays_it(engine, tmp_path) -> None:
    eng, player = engine
    playlist = _playlist(tmp_path, "one", "two")
    playlist.current_index = 1
    resolved = eng.previous_track(playlist)
    assert resolved is not None
    assert resolved.title == "one"
    player.play.assert_called()


def test_the_end_of_the_playlist_stops(engine, tmp_path) -> None:
    """The last track ends the playback rather than wrapping."""
    eng, player = engine
    playlist = _playlist(tmp_path, "one")
    exhausted = []
    eng.playlist_exhausted.connect(lambda: exhausted.append(True))
    assert eng.next_track(playlist) is None
    assert exhausted == [True]
    player.stop.assert_called()


# ---- A track that ends ----------------------------------------------------


def test_a_finished_track_advances(engine, tmp_path) -> None:
    from oldskul.audio import player as player_module

    eng, player = engine
    playlist = _playlist(tmp_path, "one", "two")
    eng.set_playlist(playlist)
    eng.load(playlist.tracks[0].path)

    end_of_media = player_module.QMediaPlayer.MediaStatus.EndOfMedia
    eng._on_media_status(end_of_media)

    assert eng.current_track() is not None
    assert eng.current_track().title == "two"
    player.play.assert_called()


def test_a_finished_track_does_nothing_without_a_playlist(engine, tmp_path) -> None:
    from oldskul.audio import player as player_module

    eng, player = engine
    playlist = _playlist(tmp_path, "one")
    eng.load(playlist.tracks[0].path)
    player.reset_mock()

    end_of_media = player_module.QMediaPlayer.MediaStatus.EndOfMedia
    eng._on_media_status(end_of_media)

    assert eng.current_track().title == "one"
    player.play.assert_not_called()


def test_another_status_does_not_advance(engine, tmp_path) -> None:
    from oldskul.audio import player as player_module

    eng, player = engine
    playlist = _playlist(tmp_path, "one", "two")
    eng.set_playlist(playlist)
    eng.load(playlist.tracks[0].path)
    player.reset_mock()

    eng._on_media_status(player_module.QMediaPlayer.MediaStatus.LoadedMedia)

    assert eng.current_track().title == "one"
    player.play.assert_not_called()


def test_the_engine_keeps_the_playlist_it_was_given(engine, tmp_path) -> None:
    eng, _ = engine
    playlist = _playlist(tmp_path, "one")
    eng.set_playlist(playlist)
    assert eng._playlist is playlist


# ---- The play request that arrives too early -------------------------------


def test_a_play_requested_before_the_media_is_ready_is_honoured(
    engine, tmp_path
) -> None:
    """Qt drops a play request for a source that is still loading.

    The engine has to remember the request and carry it out when the
    media arrives - otherwise a track picked from the playlist never
    starts playing.
    """
    from oldskul.audio import player as player_module

    eng, player = engine
    _playlist(tmp_path, "one")
    eng.load(_playlist(tmp_path, "one").tracks[0].path)
    player.reset_mock()

    eng.play()
    assert player.play.called

    # The media arrives; the pending request goes out again.
    eng._play_pending = True
    eng._on_media_status(player_module.QMediaPlayer.MediaStatus.LoadedMedia)
    assert player.play.call_count >= 2


def test_a_loaded_media_does_not_restart_a_finished_track(engine, tmp_path) -> None:
    """Reaching the end must not be undone by the media status."""
    from oldskul.audio import player as player_module

    eng, player = engine
    playlist = _playlist(tmp_path, "one")
    eng.set_playlist(playlist)
    eng.load(playlist.tracks[0].path)
    player.reset_mock()

    eng._on_media_status(player_module.QMediaPlayer.MediaStatus.LoadedMedia)
    player.play.assert_not_called()


def test_pausing_cancels_a_pending_play(engine, tmp_path) -> None:
    from oldskul.audio import player as player_module

    eng, player = engine
    eng.load(_playlist(tmp_path, "one").tracks[0].path)
    # The media is still loading, so the play request has to wait for
    # it - and a pause takes it back.
    player.mediaStatus.return_value = (
        player_module.QMediaPlayer.MediaStatus.LoadingMedia
    )
    eng.play()
    assert eng._play_pending is True
    eng.pause()
    assert eng._play_pending is False


# ---- The playlist window ---------------------------------------------------


def test_double_clicking_a_track_plays_it(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine = AudioEngine()
    playlist = _playlist(tmp_path, "one")
    window = SkullPlayerWindow(engine, playlist, theme=classic_theme)
    try:
        window._on_playlist_track_activated(0)
        assert engine.current_track() is not None
        fake_player.play.assert_called()
    finally:
        window.close()


def test_double_clicking_a_track_plays_it_in_the_classic_window(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    from oldskul.ui.main_window import MainWindow

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine = AudioEngine()
    playlist = _playlist(tmp_path, "one")
    window = MainWindow(engine, theme=classic_theme, playlist=playlist)
    try:
        window._on_playlist_track_activated(0)
        assert engine.current_track() is not None
        fake_player.play.assert_called()
    finally:
        window.close()
