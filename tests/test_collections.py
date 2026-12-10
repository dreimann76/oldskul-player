"""Tests for the saved collections: the favourites and the playlists.

These are the player's own work, so the tests are mostly about whether
the work survives: a restart, a drive that is not connected, a file
that has been corrupted, and the two presentations disagreeing with
each other.

Everything here happens in a temporary directory.  The real
collections of the player running on this machine are never touched.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from oldskul.collections import (
    CollectionStore,
    FavoritesController,
    PlaylistService,
)
from oldskul.collections.paths import same_path
from oldskul.collections.store import (
    COLLECTIONS_FILENAME,
    collections_path_for,
    default_collections_path,
)

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"


# ---- Fixtures --------------------------------------------------------------


@pytest.fixture
def store(tmp_path) -> CollectionStore:
    """A store in a temporary directory."""
    return CollectionStore(tmp_path / COLLECTIONS_FILENAME)


@pytest.fixture
def favorites(store) -> FavoritesController:
    """The favourites, over a temporary store."""
    return FavoritesController(store)


@pytest.fixture
def playlists(store) -> PlaylistService:
    """The named playlists, over a temporary store."""
    return PlaylistService(store)


def a_track(path, title="A song", artist="Someone"):
    """A track, as the player holds one."""
    from oldskul.audio.player import Track

    return Track(path=Path(path), title=title, artist=artist)


# ---- Where the file lives --------------------------------------------------


def test_the_collections_are_not_in_the_settings(tmp_path):
    """The collections have a file of their own.

    The settings are written often, and they are the player's business.
    The collections are the user's own work, and they are kept apart.
    """
    config = tmp_path / "config.json"
    path = collections_path_for(config)

    assert path.name == COLLECTIONS_FILENAME
    assert path.parent == config.parent, (
        "the collections should live beside the settings, not in them"
    )
    assert path != config


def test_the_default_path_is_beside_the_settings():
    """The default is the same folder as the settings."""
    assert default_collections_path().name == COLLECTIONS_FILENAME


# ---- The favourites --------------------------------------------------------


def test_a_favourite_is_written_down_and_read_back(store, tmp_path):
    """A favourite survives the player being closed and started again."""
    controller = FavoritesController(store)
    controller.add(FIXTURE, "Tone", "Tester")

    assert store.path.is_file(), "the favourite was not written down"

    # A new controller, reading the same file: the start of a new
    # sitting.
    again = FavoritesController(CollectionStore(store.path))
    assert again.is_favorite(FIXTURE), "the favourite did not survive"
    assert again.count() == 1


def test_a_favourite_is_kept_in_a_file_of_its_own(store):
    """The collections are not written into the settings."""
    controller = FavoritesController(store)
    controller.add(FIXTURE)

    text = store.path.read_text(encoding="utf-8")
    data = json.loads(text)
    assert "favorites" in data
    assert "playlists" in data
    assert "volume" not in data, (
        "the settings do not belong in the collections file"
    )


def test_the_same_file_is_the_same_track(favorites, tmp_path):
    """Two ways of naming one file are one favourite."""
    other = tmp_path / "Music" / ".." / "Music" / "song.mp3"
    other.parent.mkdir(parents=True, exist_ok=True)

    favorites.add(FIXTURE)
    assert favorites.is_favorite(FIXTURE)
    assert favorites.is_favorite(str(FIXTURE).replace("\\", "/")), (
        "the same file was not recognised"
    )
    assert same_path(FIXTURE, str(FIXTURE).replace("\\", "/"))


def test_a_track_that_is_marked_twice_is_marked_once(favorites):
    """Marking a favourite again does not make a second one."""
    assert favorites.add(FIXTURE) is True
    assert favorites.add(FIXTURE) is False
    assert favorites.count() == 1


def test_two_entries_for_one_file_share_the_marking(favorites):
    """The marking is on the file, not on the row."""
    favorites.add(FIXTURE)
    assert favorites.is_favorite(str(FIXTURE).upper())
    assert len(favorites.paths()) == 1


def test_toggling_marks_and_unmarks(favorites):
    """The toggle answers with the state afterwards."""
    assert favorites.toggle(FIXTURE) is True
    assert favorites.is_favorite(FIXTURE)
    assert favorites.toggle(FIXTURE) is False
    assert not favorites.is_favorite(FIXTURE)


def test_the_favourites_are_in_a_stable_order(favorites):
    """The order they were marked in is the order they come back in."""
    first = FIXTURE
    second = FIXTURE.with_name("second.mp3")
    favorites.add(first)
    favorites.add(second)

    assert [Path(p).name for p in favorites.paths()] == [
        "tone_1khz.wav",
        "second.mp3",
    ]


def test_removing_a_favourite_leaves_the_queue_alone(favorites):
    """Unmarking a track does not take it out of the queue."""
    from oldskul.playlist.model import Playlist

    queue = Playlist()
    queue.append(a_track(FIXTURE))

    favorites.add(FIXTURE)
    favorites.remove(FIXTURE)

    assert len(queue) == 1, "the queue lost a track"
    assert not favorites.is_favorite(FIXTURE)


def test_removing_a_favourite_leaves_the_playlists_alone(
    favorites, playlists
):
    """Unmarking a track does not take it out of a saved playlist."""
    made = playlists.create("Kept")
    playlists.add_tracks(made.id, [a_track(FIXTURE)])
    favorites.add(FIXTURE)

    favorites.remove(FIXTURE)

    assert len(playlists.members(made.id)) == 1, (
        "the playlist lost a track"
    )


def test_a_favourite_survives_a_missing_file(favorites, tmp_path):
    """A drive that is not connected does not empty the favourites.

    The path is kept exactly as it was, so that the collection still
    says what it said when the drive comes back.
    """
    gone = tmp_path / "unplugged" / "song.mp3"
    favorites.add(gone, "A song", "Someone")

    again = FavoritesController(CollectionStore(favorites.store.path))
    assert again.is_favorite(gone), "the favourite was dropped"
    assert again.favorites()[0].path == str(gone)


def test_a_favourite_that_is_not_there_is_not_added(favorites):
    """An empty path is not a track."""
    assert favorites.add("") is False
    assert favorites.count() == 0


def test_a_track_or_a_path_can_be_marked(favorites):
    """Either may be given, and both name the same track.

    The collections are told about files; how the caller happens to
    hold on to one is its own business.
    """
    track = a_track(FIXTURE)

    assert favorites.add(track) is True
    assert favorites.is_favorite(track) is True
    assert favorites.is_favorite(FIXTURE) is True
    assert favorites.is_favorite(str(FIXTURE)) is True
    assert favorites.count() == 1

    assert favorites.toggle(track) is False
    assert favorites.is_favorite(FIXTURE) is False


def test_a_track_or_a_path_can_be_put_in_a_playlist(playlists):
    """Either may be given to a playlist too."""
    made = playlists.create("Either")
    track = a_track(FIXTURE)

    assert playlists.add_tracks(made.id, [track]) == 1
    assert playlists.add_tracks(made.id, [str(FIXTURE)]) == 0, (
        "the same file was added twice"
    )
    assert len(playlists.members(made.id)) == 1
    assert playlists.members(made.id)[0].title == "A song"


def test_the_favourites_tell_their_listeners(favorites):
    """A listener hears about a change."""
    heard = []
    favorites.add_listener(lambda: heard.append(True))

    favorites.add(FIXTURE)
    assert heard, "the listener was not told"

    heard.clear()
    favorites.remove(FIXTURE)
    assert heard, "the listener was not told about the removal"


# ---- The named playlists ---------------------------------------------------


def test_a_playlist_is_made_and_kept(playlists, store):
    """A named playlist is written down and read back."""
    made = playlists.create("Late night")
    assert made.name == "Late night"

    again = PlaylistService(CollectionStore(store.path))
    assert [p.name for p in again.playlists()] == ["Late night"]
    assert again.playlists()[0].id == made.id


def test_a_playlist_has_an_id_of_its_own(playlists):
    """Two playlists made at once do not collide."""
    one = playlists.create("One")
    other = playlists.create("Two")
    assert one.id != other.id


def test_renaming_a_playlist_keeps_its_id(playlists, store):
    """The name can change; the id does not."""
    made = playlists.create("Old name")
    assert playlists.rename(made.id, "New name")

    again = PlaylistService(CollectionStore(store.path))
    kept = again.playlist(made.id)
    assert kept is not None, "the playlist was lost by being renamed"
    assert kept.name == "New name"
    assert kept.id == made.id


def test_deleting_a_playlist(playlists, store):
    """A playlist can be thrown away."""
    made = playlists.create("Temporary")
    assert playlists.delete(made.id)
    assert playlists.playlist(made.id) is None
    assert PlaylistService(CollectionStore(store.path)).playlists() == []


def test_deleting_a_playlist_leaves_the_favourites_alone(playlists, favorites):
    """The favourites are a collection of their own."""
    made = playlists.create("Temporary")
    playlists.add_tracks(made.id, [a_track(FIXTURE)])
    favorites.add(FIXTURE)

    playlists.delete(made.id)
    assert favorites.is_favorite(FIXTURE), "the favourite was lost"


def test_a_playlist_holds_its_tracks_in_order(playlists):
    """The order the tracks were added in is the order they keep."""
    made = playlists.create("In order")
    first = a_track(FIXTURE)
    second = a_track(FIXTURE.with_name("second.mp3"))
    third = a_track(FIXTURE.with_name("third.mp3"))

    playlists.add_tracks(made.id, [first, second, third])
    assert [Path(t.path).name for t in playlists.members(made.id)] == [
        "tone_1khz.wav",
        "second.mp3",
        "third.mp3",
    ]


def test_a_playlist_does_not_hold_a_file_twice(playlists):
    """A saved playlist holds each file once.

    The queue in front of the player may repeat itself; a saved
    playlist does not.
    """
    made = playlists.create("No repeats")
    added = playlists.add_tracks(
        made.id, [a_track(FIXTURE), a_track(FIXTURE)]
    )
    assert added == 1, "the file was added twice"
    assert len(playlists.members(made.id)) == 1


def test_the_queue_may_hold_a_file_twice(playlists):
    """Now Playing is a queue, and a queue may repeat itself."""
    from oldskul.playlist.model import Playlist

    queue = Playlist()
    queue.append(a_track(FIXTURE))
    queue.append(a_track(FIXTURE))
    assert len(queue) == 2


def test_tracks_can_be_taken_out_of_a_playlist(playlists):
    """A track can be removed from a saved playlist."""
    made = playlists.create("Some")
    playlists.add_tracks(
        made.id,
        [a_track(FIXTURE), a_track(FIXTURE.with_name("second.mp3"))],
    )
    removed = playlists.remove_tracks(made.id, [FIXTURE])
    assert removed == 1
    assert len(playlists.members(made.id)) == 1


def test_a_playlist_can_be_put_in_another_order(playlists):
    """The order of a playlist can be changed."""
    made = playlists.create("Reordered")
    first = a_track(FIXTURE)
    second = a_track(FIXTURE.with_name("second.mp3"))
    third = a_track(FIXTURE.with_name("third.mp3"))
    playlists.add_tracks(made.id, [first, second, third])

    playlists.reorder(
        made.id,
        [str(third.path), str(first.path), str(second.path)],
    )
    assert [Path(t.path).name for t in playlists.members(made.id)] == [
        "third.mp3",
        "tone_1khz.wav",
        "second.mp3",
    ]


def test_a_playlist_keeps_its_order_across_a_restart(playlists, store):
    """The order is part of what is saved."""
    made = playlists.create("Kept")
    second = FIXTURE.with_name("second.mp3")
    playlists.add_tracks(made.id, [a_track(FIXTURE), a_track(second)])
    playlists.reorder(made.id, [str(second), str(FIXTURE)])

    again = PlaylistService(CollectionStore(store.path))
    assert [Path(t.path).name for t in again.members(made.id)] == [
        "second.mp3",
        "tone_1khz.wav",
    ]


def test_a_playlist_keeps_a_file_that_is_not_there(playlists, tmp_path):
    """A drive that is not connected does not empty the playlist."""
    gone = tmp_path / "unplugged" / "song.mp3"
    made = playlists.create("Away")
    playlists.add_tracks(made.id, [a_track(gone, "A song", "Someone")])

    assert [t.path for t in playlists.members(made.id)] == [str(gone)]
    assert playlists.members(made.id)[0].title == "A song"


# ---- Loading a playlist into Now Playing -----------------------------------


def test_loading_a_playlist_does_not_start_the_music(playlists, fake_qt):
    """Loading is explicit, and it does not play anything."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist

    fake_player, fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine = AudioEngine()
    queue = Playlist()
    made = playlists.create("To load")
    playlists.add_tracks(made.id, [a_track(FIXTURE)])

    playlists.load_into_now_playing(made.id, queue, engine)

    assert len(queue) == 1, "the queue was not filled"
    assert engine.playback_state() != "playing", (
        "the music started by itself"
    )
    fake_player.play.assert_not_called()


def test_loading_a_playlist_replaces_the_queue(playlists, fake_qt):
    """The queue becomes the playlist."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine = AudioEngine()
    queue = Playlist()
    queue.append(a_track(FIXTURE.with_name("old.mp3")))

    made = playlists.create("New")
    playlists.add_tracks(made.id, [a_track(FIXTURE)])

    playlists.load_into_now_playing(made.id, queue, engine)
    assert [t.path.name for t in queue] == ["tone_1khz.wav"]


def test_loading_a_playlist_leaves_the_favourites_alone(playlists, favorites):
    """Loading a playlist does not change what is marked."""
    from oldskul.playlist.model import Playlist

    made = playlists.create("To load")
    playlists.add_tracks(made.id, [a_track(FIXTURE)])
    favorites.add(FIXTURE.with_name("other.mp3"))

    playlists.load_into_now_playing(made.id, Playlist())
    assert favorites.count() == 1
    assert favorites.is_favorite(FIXTURE.with_name("other.mp3"))


# ---- The queue is not disturbed by looking at the collections --------------


def test_looking_at_the_collections_does_not_touch_the_queue(
    favorites, playlists
):
    """Browsing the collections must not replace Now Playing."""
    from oldskul.playlist.model import Playlist

    queue = Playlist()
    queue.append(a_track(FIXTURE))
    playing = queue.current_track()

    favorites.add(FIXTURE)
    favorites.favorites()
    favorites.paths()
    favorites.is_favorite(FIXTURE)

    made = playlists.create("Looked at")
    playlists.add_tracks(made.id, [a_track(FIXTURE.with_name("other.mp3"))])
    playlists.playlists()
    playlists.members(made.id)

    assert len(queue) == 1, "the queue was changed"
    assert queue.current_track() is playing, "the cursor was moved"


# ---- A file that has been corrupted -----------------------------------------


def test_a_corrupt_collections_file_is_recovered(store):
    """A file that cannot be read falls back on the known-good copy."""
    controller = FavoritesController(store)
    controller.add(FIXTURE)

    assert store.good_path.is_file(), (
        "there was no known-good copy to fall back on"
    )

    store.path.write_text("{ this is not json", encoding="utf-8")

    again = FavoritesController(CollectionStore(store.path))
    assert again.is_favorite(FIXTURE), (
        "the known-good copy was not used"
    )
    assert store.path.with_name(store.path.name + ".bak").is_file(), (
        "the unreadable file was not set aside"
    )


def test_a_corrupt_file_with_no_known_good_copy_starts_empty(store):
    """With nothing to fall back on, the collections start empty.

    The player must still start.
    """
    store.path.write_text("not json at all", encoding="utf-8")

    controller = FavoritesController(CollectionStore(store.path))
    assert controller.count() == 0


def test_a_file_of_the_wrong_shape_is_set_aside(store):
    """A file that is not a table is not read as one."""
    controller = FavoritesController(store)
    controller.add(FIXTURE)
    store.path.write_text("[1, 2, 3]", encoding="utf-8")

    again = FavoritesController(CollectionStore(store.path))
    assert again.is_favorite(FIXTURE), "the known-good copy was not used"


def test_malformed_entries_are_dropped(store):
    """A file with rubbish in it keeps the parts that are good."""
    data = {
        "schema_version": 1,
        "favorites": [
            {"path": str(FIXTURE), "title": "Good", "artist": "Someone"},
            "not an entry at all",
            {"title": "No path"},
            {"path": 42},
        ],
        "playlists": [
            {"id": "pl_good", "name": "Good", "tracks": []},
            {"name": "No id"},
            "not a playlist",
        ],
    }
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text(json.dumps(data), encoding="utf-8")

    controller = FavoritesController(CollectionStore(store.path))
    assert controller.count() == 1
    assert controller.favorites()[0].title == "Good"

    playlists = PlaylistService(CollectionStore(store.path))
    assert [p.id for p in playlists.playlists()] == ["pl_good"]


def test_a_newer_file_is_not_read(store):
    """A file from a later version is left alone.

    The player does not know what it says, so it does not guess; it
    sets it aside and carries on.
    """
    store.path.write_text(
        json.dumps({"schema_version": 99, "favorites": []}),
        encoding="utf-8",
    )
    controller = FavoritesController(CollectionStore(store.path))
    assert controller.count() == 0
    assert store.path.with_name(store.path.name + ".bak").is_file()


def test_the_write_is_atomic(store):
    """No half-written file is left behind."""
    controller = FavoritesController(store)
    controller.add(FIXTURE)

    leftovers = list(store.path.parent.glob("*.tmp"))
    assert not leftovers, "a temporary file was left behind: %s" % leftovers


# ---- The settings are not disturbed -----------------------------------------


def test_the_settings_are_still_read(tmp_path):
    """The collections do not change how the settings are kept.

    A settings file written by the current version is read as it was,
    and the collections live in a file of their own.
    """
    from oldskul.settings.manager import SettingsManager

    config = tmp_path / "config.json"
    manager = SettingsManager(config)
    manager.save()
    assert config.is_file()

    settings = SettingsManager(config).load()
    assert settings.volume == 80

    collections = collections_path_for(config)
    assert not collections.exists(), (
        "reading the settings wrote the collections file"
    )


def test_an_old_settings_file_is_still_read(tmp_path):
    """A schema-v9 settings file is read as it was."""
    from oldskul.settings.manager import SCHEMA_VERSION, SettingsManager

    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "volume": 42,
                "playlist_paths": [str(FIXTURE)],
                "presentation": "skull",
            }
        ),
        encoding="utf-8",
    )

    settings = SettingsManager(config).load()
    assert settings.volume == 42
    assert settings.playlist_paths == [str(FIXTURE)]
    assert settings.presentation == "skull"
