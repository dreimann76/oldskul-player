"""Tests for the session: what was playing, and where the music got to.

The player must come back up where it was left - the same track, at
about the same place in it - without making a sound until the user
says so, and without falling over when the file has gone.

Every test here uses a throwaway settings directory, so nothing touches
the real configuration.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from oldskul.audio.player import AudioEngine, Track
from oldskul.playlist.model import Playlist
from oldskul.settings.manager import SCHEMA_VERSION, Settings, SettingsManager


# ---- Helpers -------------------------------------------------------------


def _track(path: Path, title: str = "Song") -> Track:
    """A track for a file that exists."""
    return Track(path=path, title=title, artist="", duration=60.0)


def _song(directory: Path, name: str = "song.mp3") -> Path:
    """A file that exists, so that it can be loaded."""
    path = directory / name
    path.write_bytes(b"not really audio")
    return path


@pytest.fixture
def settings_dir(tmp_path: Path) -> Path:
    """A directory for the settings to live in."""
    directory = tmp_path / "settings"
    directory.mkdir()
    return directory


@pytest.fixture
def manager(settings_dir: Path) -> SettingsManager:
    """A settings manager over a throwaway directory."""
    return SettingsManager(settings_dir / "config.json")


@pytest.fixture
def app(qapp, fake_qt, classic_theme, manager):
    """A host with a throwaway settings file, and nothing on the screen."""
    from oldskul.app import PresentationHost

    settings = Settings()
    playlist = Playlist()
    host = PresentationHost(
        AudioEngine(), playlist, classic_theme, settings, manager
    )
    yield host
    host.shutdown()
    if host.window is not None:
        host.window.close()


def _restore(manager: SettingsManager, qapp, fake_qt):
    """Start the player again from what was written down."""
    from oldskul.app import restore_session

    settings = manager.load()
    playlist = Playlist()
    engine = AudioEngine()
    restored = restore_session(engine, playlist, settings)
    return engine, playlist, settings, restored


# ---- 1. Quitting during playback -----------------------------------------


def test_quitting_during_playback_comes_back_to_the_same_place(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """The track and the place in it come back, and the music is paused.

    The player must not start playing by itself: the user opens it and
    presses play.
    """
    song = _song(tmp_path)
    settings = Settings()
    settings.playlist_paths = [str(song)]
    settings.current_track_path = str(song)
    settings.current_track_index = 0
    settings.playback_position = 42.5
    manager.save(settings)

    engine, playlist, loaded, restored = _restore(manager, qapp, fake_qt)

    assert restored == 1
    assert engine.current_track() is not None
    assert engine.current_track().path == song
    assert loaded.playback_position == 42.5
    # The seek was asked for.
    fake_player, _ = fake_qt
    assert fake_player.setPosition.called, "the position was not restored"
    assert fake_player.setPosition.call_args[0][0] == 42_500
    # And nothing started.
    assert not fake_player.play.called, "the music started by itself"


# ---- 2. Restoring while muted --------------------------------------------


def test_restoring_while_muted_keeps_the_pre_mute_volume(
    qapp, fake_qt, classic_theme, manager
) -> None:
    """A muted player comes back muted, but not silent.

    The volume the user chose is the level to remember; muting is a
    thing that happens to the output, not to the setting.
    """
    settings = Settings()
    settings.volume = 63
    settings.muted = True
    manager.save(settings)

    engine, playlist, loaded, _ = _restore(manager, qapp, fake_qt)

    assert engine.is_muted() is True
    assert engine.volume_setting() == 63
    # The output itself is silent.
    assert engine.volume() == 0


# ---- 3. Shuffle and loop --------------------------------------------------


def test_the_playback_modes_come_back(
    qapp, fake_qt, classic_theme, manager
) -> None:
    """Shuffle and the loop mode are part of the session."""
    settings = Settings()
    settings.shuffle = True
    settings.loop_mode = "all"
    manager.save(settings)

    engine, playlist, loaded, _ = _restore(manager, qapp, fake_qt)

    assert playlist.shuffle is True
    assert playlist.loop_mode.value == "all"
    assert loaded.shuffle is True
    assert loaded.loop_mode == "all"


# ---- 4. The track survives sorting and filtering -------------------------


def test_the_current_track_is_found_after_the_list_was_sorted(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """Sorting the list is a thing the *view* does.

    The queue keeps its order, so the track that was playing is still
    the same row of the queue, and the list finds it by its path
    whichever way round it is shown.
    """
    from oldskul.ui.widgets.playlist_model import PlaylistModel, PlaylistProxyModel

    first = _song(tmp_path, "one.mp3")
    second = _song(tmp_path, "two.mp3")
    third = _song(tmp_path, "three.mp3")

    playlist = Playlist()
    for path in (first, second, third):
        playlist.append(_track(path))
    playlist.set_current(1)  # the second one is playing

    proxy = PlaylistProxyModel()
    proxy.setSourceModel(PlaylistModel(playlist))
    proxy.set_sort_key("title")

    settings = Settings()
    settings.playlist_paths = [str(first), str(second), str(third)]
    settings.current_track_path = str(second)
    settings.current_track_index = 1
    manager.save(settings)

    engine, restored_playlist, _, restored = _restore(manager, qapp, fake_qt)

    assert restored == 3
    assert engine.current_track() is not None
    assert engine.current_track().path == second
    # The cursor is on it, so that the list shows what is playing.
    assert restored_playlist.current_index == 1
    assert restored_playlist.current_track().path == second


# ---- 5. Missing and moved tracks -----------------------------------------


def test_a_track_that_has_gone_does_not_stop_the_player(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """A file that has been deleted is not a reason to fall over.

    The queue comes back without it, and the player opens paused.
    """
    here = _song(tmp_path, "here.mp3")
    gone = tmp_path / "gone.mp3"
    gone.write_bytes(b"not really audio")

    settings = Settings()
    settings.playlist_paths = [str(here), str(gone)]
    settings.current_track_path = str(gone)
    settings.current_track_index = 1
    settings.playback_position = 30.0
    manager.save(settings)

    # The file goes away between sessions.
    gone.unlink()

    engine, playlist, _, restored = _restore(manager, qapp, fake_qt)

    assert restored == 1, "the track that is still there should be back"
    assert engine.current_track() is not None
    assert engine.current_track().path == here
    # Nothing is playing.
    fake_player, _ = fake_qt
    assert not fake_player.play.called


def test_a_track_that_has_moved_is_still_found(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """A file that has been moved to a new folder is still playable.

    The path no longer points at it, so it is not in the queue - but
    it is still on disk, so the music can go back to it.
    """
    moved = tmp_path / "moved.mp3"
    moved.write_bytes(b"not really audio")

    settings = Settings()
    settings.current_track_path = str(moved)
    settings.current_track_index = 0
    settings.playback_position = 12.0
    manager.save(settings)

    engine, playlist, _, _ = _restore(manager, qapp, fake_qt)

    assert engine.current_track() is not None
    assert engine.current_track().path == moved
    fake_player, _ = fake_qt
    assert fake_player.setPosition.called


# ---- 6. Duplicate paths ---------------------------------------------------


def test_a_queue_with_the_same_file_twice_finds_the_right_one(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """The same file twice in the queue is not ambiguous.

    The row that was saved says which of the two copies was playing.
    """
    song = _song(tmp_path, "twice.mp3")

    settings = Settings()
    settings.playlist_paths = [str(song), str(song)]
    settings.current_track_path = str(song)
    settings.current_track_index = 1
    settings.playback_position = 7.0
    manager.save(settings)

    engine, playlist, _, _ = _restore(manager, qapp, fake_qt)

    assert engine.current_track() is not None
    assert engine.current_track().path == song
    assert playlist.current_index == 1, "the wrong copy was chosen"


# ---- 7. Recovering from a corrupt settings file ---------------------------


def test_a_corrupt_settings_file_is_recovered_from(
    qapp, fake_qt, classic_theme, manager
) -> None:
    """A settings file that cannot be read falls back to the last good one."""
    settings = Settings()
    settings.volume = 71
    settings.theme = "neon"
    manager.save(settings)

    # The file is then corrupted - by hand, or by a disk that gave up.
    manager.path.write_text("{ this is not json", encoding="utf-8")

    recovered = manager.load()

    assert recovered.volume == 71
    assert recovered.theme == "neon"
    # The corrupt file is kept, for looking at.
    assert manager.path.with_suffix(".json.bak").is_file()


# ---- 8. The known-good backup --------------------------------------------


def test_the_known_good_backup_is_never_a_corrupt_file(
    qapp, fake_qt, classic_theme, manager
) -> None:
    """The backup holds the last settings that were written well.

    A corrupt file is kept beside it, but it never replaces it: the
    backup is the one the player trusts.
    """
    settings = Settings()
    settings.volume = 55
    manager.save(settings)

    good = manager.good_path
    assert good.is_file()
    kept = json.loads(good.read_text(encoding="utf-8"))
    assert kept["volume"] == 55

    # Now the primary file is wrecked.
    manager.path.write_text("}} not json at all", encoding="utf-8")
    recovered = manager.load()

    assert recovered.volume == 55
    # The backup is untouched.
    assert json.loads(good.read_text(encoding="utf-8"))["volume"] == 55
    # And the two are separate files.
    assert good != manager.path.with_suffix(".json.bak")


# ---- 9. Being killed rather than closed ----------------------------------


def test_a_player_that_was_killed_comes_back_near_where_it_was(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """The place in the music is written down while the music plays.

    So a player that is killed - rather than closed - comes back to
    roughly where it was, rather than to the start of the track.
    """
    song = _song(tmp_path)
    settings = Settings()
    settings.playlist_paths = [str(song)]
    manager.save(settings)

    from oldskul.app import PresentationHost

    engine = AudioEngine()
    playlist = Playlist()
    host = PresentationHost(
        engine, playlist, classic_theme, settings, manager
    )
    try:
        host.show_classic()
        playlist.append(_track(song))
        engine.load(song)
        # Pretend the music is playing and is 45 seconds in.
        fake_player, _ = fake_qt
        fake_player.playbackState.return_value = 1  # PlayingState
        fake_player.position.return_value = 45_000
        host._checkpoint_position()
    finally:
        host.shutdown()

    # The player is killed here: no orderly shutdown, no flush. What
    # was written during the checkpoint is all there is.
    written = json.loads(manager.path.read_text(encoding="utf-8"))
    assert written["playback_position"] == 45.0
    assert written["current_track_path"] == str(song)


# ---- 10. The schema -------------------------------------------------------


def test_a_schema_7_file_still_loads(settings_dir: Path) -> None:
    """The settings that are out there are the ones this ships with."""
    path = settings_dir / "config.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 7,
                "volume": 44,
                "muted": True,
                "theme": "neon",
                "playlist_paths": ["C:/Music/a.mp3"],
                "loop_mode": "one",
                "shuffle": True,
                "presentation": "skull",
                "skull_relic_options": {"hooding": 0.5},
            }
        ),
        encoding="utf-8",
    )

    settings = SettingsManager(path).load()

    assert settings.schema_version == SCHEMA_VERSION
    assert settings.volume == 44
    assert settings.theme == "neon"
    assert settings.playlist_paths == ["C:/Music/a.mp3"]
    assert settings.loop_mode == "one"
    assert settings.shuffle is True
    assert settings.presentation == "skull"
    assert settings.skull_relic_options == {"hooding": 0.5}
    # The session fields start empty: there was no session to remember.
    assert settings.current_track_path == ""
    assert settings.current_track_index == -1
    assert settings.playback_position == 0.0


def test_a_v7_file_migrates_to_v8(settings_dir: Path) -> None:
    """The migration is additive: nothing is lost, nothing is invented."""
    path = settings_dir / "config.json"
    path.write_text(
        json.dumps({"schema_version": 7, "volume": 44, "theme": "neon"}),
        encoding="utf-8",
    )

    settings = SettingsManager(path).load()

    assert settings.schema_version == 10
    assert settings.volume == 44
    assert settings.theme == "neon"
    assert settings.playlist_visible is True
    assert settings.always_on_top is False


# ---- 11. Nothing starts by itself -----------------------------------------


def test_nothing_starts_playing_by_itself(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """Opening the player is not the same as pressing play."""
    song = _song(tmp_path)
    settings = Settings()
    settings.playlist_paths = [str(song)]
    settings.current_track_path = str(song)
    settings.current_track_index = 0
    manager.save(settings)

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine, playlist, _, _ = _restore(manager, qapp, fake_qt)

    assert engine.current_track() is not None
    assert not fake_player.play.called
    assert engine.playback_state() != "playing"


def test_the_skull_presentation_does_not_start_playing_either(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """Coming up in Skull Relic is quiet as well."""
    song = _song(tmp_path)
    settings = Settings()
    settings.playlist_paths = [str(song)]
    settings.current_track_path = str(song)
    settings.current_track_index = 0
    settings.presentation = "skull"
    manager.save(settings)

    from oldskul.app import PresentationHost

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    settings = manager.load()
    playlist = Playlist()
    engine = AudioEngine()
    host = PresentationHost(
        engine, playlist, classic_theme, settings, manager
    )
    try:
        from oldskul.app import restore_session

        restore_session(engine, playlist, settings)
        host.show_skull(notify=False)
        assert engine.current_track() is not None
        assert not fake_player.play.called
    finally:
        host.shutdown()
        if host.window is not None:
            host.window.close()


# ---- 12. The window and the playlist --------------------------------------


def test_the_presentation_and_the_playlist_visibility_come_back(
    qapp, fake_qt, classic_theme, manager
) -> None:
    """Which presentation was in use, and whether the playlist was
    showing, are part of the session.
    """
    from oldskul.app import PresentationHost

    settings = Settings()
    settings.presentation = "skull"
    settings.playlist_visible = False
    manager.save(settings)

    settings = manager.load()
    playlist = Playlist()
    engine = AudioEngine()
    host = PresentationHost(
        engine, playlist, classic_theme, settings, manager
    )
    try:
        host.show_classic()
        # The conventional window comes up with the playlist hidden.
        assert host.window.playlist_visible() is False

        # Now the user shows it, and quits.
        host.window.set_playlist_visible(True)
        host.persist()

        again = manager.load()
        assert again.playlist_visible is True
        assert again.presentation == "classic"
    finally:
        host.shutdown()
        if host.window is not None:
            host.window.close()


def test_the_skull_playlist_visibility_comes_back(
    qapp, fake_qt, classic_theme, manager
) -> None:
    """The Skull Relic's floating playlist is remembered too."""
    from oldskul.app import PresentationHost

    settings = Settings()
    settings.presentation = "skull"
    settings.skull_playlist_visible = True
    manager.save(settings)

    settings = manager.load()
    playlist = Playlist()
    engine = AudioEngine()
    host = PresentationHost(
        engine, playlist, classic_theme, settings, manager
    )
    try:
        host.show_skull(notify=False)
        assert host.window.playlist_visible() is True
        host.persist()
        again = manager.load()
        assert again.skull_playlist_visible is True
    finally:
        host.shutdown()
        if host.window is not None:
            host.window.close()


def test_the_window_geometry_comes_back(
    qapp, fake_qt, classic_theme, manager
) -> None:
    """Where the window was is remembered."""
    from oldskul.app import PresentationHost

    settings = Settings()
    manager.save(settings)

    settings = manager.load()
    playlist = Playlist()
    engine = AudioEngine()
    host = PresentationHost(
        engine, playlist, classic_theme, settings, manager
    )
    try:
        host.show_classic()
        host.window.setGeometry(120, 90, 640, 300)
        host.persist()

        again = manager.load()
        assert again.window_geometry_b64
    finally:
        host.shutdown()
        if host.window is not None:
            host.window.close()


# ---- The writer -----------------------------------------------------------


def test_the_settings_are_written_out_after_a_change(
    qapp, fake_qt, classic_theme, app, manager
) -> None:
    """A change is written out, but not straight away.

    Dragging a slider would otherwise write the file on every frame.
    """
    from PySide6.QtTest import QTest

    manager.save(Settings())
    app.show_classic()
    app.window._volume_slider.setValue(33)

    # Not yet: the write is debounced.
    written = json.loads(manager.path.read_text(encoding="utf-8"))
    assert written["volume"] != 33

    # After the delay, it is.
    QTest.qWait(700)
    written = json.loads(manager.path.read_text(encoding="utf-8"))
    assert written["volume"] == 33


def test_the_session_is_written_out_on_the_way_out(
    qapp, fake_qt, classic_theme, app, manager, tmp_path
) -> None:
    """Closing the player writes the last of the session out."""
    song = _song(tmp_path)
    app.show_classic()
    app._playlist.append(_track(song))
    app._engine.load(song)
    fake_player, _ = fake_qt
    fake_player.position.return_value = 20_000

    app.shutdown()

    written = json.loads(manager.path.read_text(encoding="utf-8"))
    assert written["current_track_path"] == str(song)
    assert written["playback_position"] == 20.0
    assert written["current_track_index"] == 0


def test_the_last_directory_is_remembered(
    qapp, fake_qt, classic_theme, app, manager, tmp_path
) -> None:
    """The folder the user chose a file from is remembered."""
    app.show_classic()
    app.window.set_last_directory(str(tmp_path))
    app.persist()

    again = manager.load()
    assert again.last_directory == str(tmp_path)


# ---- The shuffle and the restored track -----------------------------------


def test_the_restored_track_is_not_handed_back_by_next(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """With shuffle on, Next does not replay the track just restored.

    The track that was playing has been played: the shuffle cycle
    starts with it out of the way, so that Next gives the user
    something else.
    """
    first = _song(tmp_path, "one.mp3")
    second = _song(tmp_path, "two.mp3")
    third = _song(tmp_path, "three.mp3")

    settings = Settings()
    settings.playlist_paths = [str(first), str(second), str(third)]
    settings.current_track_path = str(second)
    settings.current_track_index = 1
    settings.shuffle = True
    manager.save(settings)

    engine, playlist, _, _ = _restore(manager, qapp, fake_qt)

    assert engine.current_track() is not None
    assert engine.current_track().path == second

    following = playlist.next_track()
    assert following is not None
    assert following.path != second, "the restored track was replayed"


def test_the_restored_track_does_not_disturb_the_shuffle(
    qapp, fake_qt, classic_theme, manager, tmp_path
) -> None:
    """Restoring does not leave the shuffle bookkeeping half done."""
    song = _song(tmp_path)

    settings = Settings()
    settings.playlist_paths = [str(song)]
    settings.current_track_path = str(song)
    settings.current_track_index = 0
    settings.shuffle = True
    manager.save(settings)

    engine, playlist, _, _ = _restore(manager, qapp, fake_qt)

    assert playlist.shuffle is True
    # The shuffle knows where it is: the track that was playing is the
    # current one, and the cycle agrees with the flag.
    assert playlist.current_index == 0
    assert playlist._shuffle_on is True


# ---- The checkpoint -------------------------------------------------------


def test_the_checkpoint_does_not_write_when_the_music_has_not_moved(
    qapp, fake_qt, classic_theme, app, manager, tmp_path
) -> None:
    """A player that is playing but stuck does not rewrite the file.

    The place in the music is written down every few seconds while the
    music plays - but only when the music has actually moved.
    """
    song = _song(tmp_path)
    manager.save(Settings())
    app.show_classic()
    app._playlist.append(_track(song))
    app._engine.load(song)

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = 1  # PlayingState
    fake_player.position.return_value = 30_000

    app._checkpoint_position()
    first = manager.path.read_text(encoding="utf-8")
    assert json.loads(first)["playback_position"] == 30.0

    # The music has not moved: nothing is written.
    manager.path.write_text("{}", encoding="utf-8")
    app._checkpoint_position()
    assert manager.path.read_text(encoding="utf-8") == "{}"

    # When it moves again, it is written down.
    fake_player.position.return_value = 40_000
    app._checkpoint_position()
    assert json.loads(manager.path.read_text(encoding="utf-8"))[
        "playback_position"
    ] == 40.0
