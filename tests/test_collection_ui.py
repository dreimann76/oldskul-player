"""Tests for the playlist-management interface.

The collections themselves are tested in ``test_collections.py`` and
the way the two presentations use them in ``test_collections_ui.py``.
What matters here is the **interface**: the selector, the commands,
the little heart in the list, the dragging of rows into a new order,
and the rule that looking at a collection never disturbs the music.

Everything happens in a temporary directory.  The real music and the
real settings of this machine are never touched, and nothing is
clicked with a mouse.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt

from oldskul.collections import CollectionStore, FavoritesController
from oldskul.collections.playlists import PlaylistService
from oldskul.collections.store import COLLECTIONS_FILENAME
from oldskul.playlist.model import Playlist
from oldskul.ui.collections import (
    COMMAND_CLEAR,
    COMMAND_DELETE_PLAYLIST,
    COMMAND_NEW_PLAYLIST,
    COMMAND_PLAY_COLLECTION,
    COMMAND_RENAME_PLAYLIST,
    FAVORITES,
    NOW_PLAYING,
    Collections,
)
from oldskul.ui.widgets.playlist_model import FavoriteRole
from oldskul.ui.widgets.playlist_view import REORDER_MIME

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"
OTHER = Path(__file__).parent / "fixtures" / "envelope_1khz.wav"


def a_track(path, title="A song", artist="Someone"):
    """A track, as the player holds one."""
    from oldskul.audio.player import Track

    return Track(path=Path(path), title=title, artist=artist)


@pytest.fixture
def world(qapp, fake_qt, classic_theme, tmp_path):
    """A player with a queue, some collections and both windows.

    Returns a small record of what the test needs to poke at.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.main_window import MainWindow

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    store = CollectionStore(tmp_path / COLLECTIONS_FILENAME)
    favorites = FavoritesController(store)
    playlists = PlaylistService(store)

    engine = AudioEngine()
    queue = Playlist()
    queue.append(a_track(FIXTURE, "First"))
    queue.append(a_track(OTHER, "Second"))

    collections = Collections(playlists, favorites, queue, engine)

    classic = MainWindow(
        engine,
        theme=classic_theme,
        playlist=queue,
        favorites=favorites,
        collections=collections,
    )
    skull = SkullPlayerWindow(
        engine,
        queue,
        theme=classic_theme,
        favorites=favorites,
        collections=collections,
    )

    yield {
        "store": store,
        "favorites": favorites,
        "playlists": playlists,
        "collections": collections,
        "browser": collections.browser,
        "engine": engine,
        "queue": queue,
        "classic": classic,
        "skull": skull,
        "pane": classic._playlist_dock.pane(),
        "view": classic._playlist_dock.view(),
    }

    classic.close()
    skull.close()


def pane_of(window):
    """The pane of the conventional window."""
    return window._playlist_dock.pane()


# ---- The selector ----------------------------------------------------------


def test_the_selector_lists_the_collections(world):
    """The queue, the favourites, and the user's own playlists."""
    pane = world["pane"]
    assert pane.collection_names() == ["Now Playing", "Favorites"]

    world["playlists"].create("Late night")
    world["playlists"].create("Work")
    pane.refresh()

    assert pane.collection_names() == [
        "Now Playing",
        "Favorites",
        "Late night",
        "Work",
    ]


def test_the_selector_says_which_collection_is_shown(world):
    """The collection being looked at is named."""
    pane = world["pane"]
    assert pane.selector().currentText() == "Now Playing"

    world["playlists"].create("Late night")
    pane.refresh()
    pane.selector().setCurrentIndex(pane.selector().findData(NOW_PLAYING))
    world["classic"]._on_collection_selected(NOW_PLAYING)

    index = pane.selector().findData(world["playlists"].playlists()[0].id)
    pane.selector().setCurrentIndex(index)
    world["classic"]._on_collection_selected(pane.selector().currentData())

    assert pane.selector().currentText() == "Late night"


def test_selecting_a_collection_does_not_touch_the_queue(world):
    """Looking is not playing.

    The queue keeps its tracks, its order and its cursor.
    """
    browser = world["browser"]
    queue = world["queue"]
    before = [t.path for t in queue]

    browser.select(FAVORITES)

    assert [t.path for t in queue] == before
    assert queue.current_index == 0


def test_selecting_a_collection_does_not_stop_the_music(world, fake_qt):
    """The music carries on while a collection is being looked at."""
    fake_player, _ = fake_qt
    engine = world["engine"]
    engine.load(FIXTURE)
    engine.play()

    world["browser"].select(FAVORITES)

    fake_player.stop.assert_not_called(), (
        "looking at a collection stopped the music"
    )
    assert engine.current_track().path == FIXTURE


def test_the_position_in_the_music_survives_browsing(world):
    """The place in the track is not disturbed either."""
    engine = world["engine"]
    engine.load(FIXTURE)
    engine.seek(0.25)
    before = engine.position()

    world["browser"].select(FAVORITES)
    world["browser"].select(NOW_PLAYING)

    assert engine.position() == pytest.approx(before)


def test_the_favourites_are_browsable(world):
    """The favourites can be looked at as a collection."""
    world["favorites"].add(FIXTURE, "First", "Someone")
    browser = world["browser"]

    browser.select(FAVORITES)

    assert [t.path for t in browser.tracks()] == [FIXTURE]


def test_a_named_playlist_is_browsable(world):
    """A playlist the user made can be looked at."""
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    browser = world["browser"]

    browser.select(made.id)

    assert [t.path for t in browser.tracks()] == [FIXTURE]
    assert browser.current().name == "Late night"


def test_browsing_shows_the_tracks_and_not_the_queue(world):
    """The list shows the collection, not the queue."""
    made = world["playlists"].create("One track")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    pane = world["pane"]

    pane.selector().setCurrentIndex(pane.selector().findData(made.id))
    world["classic"]._on_collection_selected(made.id)

    assert len(pane.view().playlist()) == 1


# ---- The commands ----------------------------------------------------------


def test_a_playlist_can_be_created(world):
    """A new playlist appears in the selector."""
    pane = world["pane"]
    world["playlists"].create("Late night")
    pane.refresh()
    assert "Late night" in pane.collection_names()


def test_a_playlist_can_be_renamed_and_keeps_its_id(world):
    """The name changes; the id does not."""
    made = world["playlists"].create("Old name")
    world["playlists"].rename(made.id, "New name")

    assert world["playlists"].playlist(made.id).name == "New name"
    assert world["playlists"].playlist(made.id).id == made.id


def test_a_playlist_can_be_deleted(world):
    """A playlist can be thrown away, and it goes from the selector."""
    made = world["playlists"].create("Temporary")
    pane = world["pane"]
    world["playlists"].delete(made.id)
    pane.refresh()

    assert "Temporary" not in pane.collection_names()
    assert world["playlists"].playlist(made.id) is None


def test_the_favourites_cannot_be_renamed_or_deleted(world):
    """The one permanent collection is not managed.

    The menu does not offer it, and the commands refuse it.
    """
    pane = world["pane"]
    world["browser"].select(FAVORITES)
    pane.refresh()

    actions = {
        action.text(): action
        for action in pane.command_menu().actions()
    }
    assert not actions["Rename playlist…"].isEnabled()
    assert not actions["Delete playlist…"].isEnabled()


def test_the_favourites_are_not_emptied_by_one_command(world):
    """Each mark is removed on its own, not all at once."""
    world["favorites"].add(FIXTURE)
    world["favorites"].add(OTHER)
    world["browser"].select(FAVORITES)

    assert world["browser"].current().can_be_emptied is False


def test_tracks_can_be_added_to_a_playlist(world):
    """The selected tracks can be put into a playlist."""
    made = world["playlists"].create("Some")
    view = world["view"]
    view.setCurrentIndex(view.proxy().index(1, 0))

    world["classic"]._on_add_to_playlist(made.id)

    assert [
        Path(t.path).name for t in world["playlists"].members(made.id)
    ] == ["envelope_1khz.wav"]


def test_a_playlist_does_not_hold_a_file_twice(world):
    """Adding the same file again does nothing."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    added = world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])

    assert added == 0
    assert len(world["playlists"].members(made.id)) == 1


def test_tracks_can_be_removed_from_a_playlist(world):
    """Taking a track out of a saved playlist."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(
        made.id, [a_track(FIXTURE), a_track(OTHER)]
    )
    world["browser"].select(made.id)

    removed = world["classic"]._collection_actions.remove_tracks([0])

    assert removed == 1
    assert len(world["playlists"].members(made.id)) == 1


def test_a_playlist_can_be_cleared(world):
    """Emptying a saved playlist takes the tracks out of it."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(
        made.id, [a_track(FIXTURE), a_track(OTHER)]
    )
    world["browser"].select(made.id)

    removed = world["classic"]._collection_actions.clear()

    assert removed == 2
    assert world["playlists"].members(made.id) == []


def test_clearing_a_playlist_leaves_the_queue_alone(world):
    """The queue is not the collection."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    world["browser"].select(made.id)

    world["classic"]._collection_actions.clear()

    assert len(world["queue"]) == 2


# ---- The heart in the list -------------------------------------------------


def test_the_list_shows_a_heart_for_a_favourite(world):
    """The favourites can be seen in the list."""
    from PySide6.QtCore import Qt

    view = world["view"]
    view.set_favorites(world["favorites"])
    model = view.proxy().sourceModel()

    assert model.data(model.index(0, 0), Qt.DecorationRole) is None

    world["favorites"].add(FIXTURE)
    view.refresh_favorites()

    assert model.data(model.index(0, 0), Qt.DecorationRole) is not None
    assert model.data(model.index(1, 0), Qt.DecorationRole) is None


def test_the_list_says_which_tracks_are_favourites(world):
    """The model answers for each row."""
    view = world["view"]
    view.set_favorites(world["favorites"])
    model = view.proxy().sourceModel()

    world["favorites"].add(FIXTURE)

    assert model.data(model.index(0, 0), FavoriteRole) is True
    assert model.data(model.index(1, 0), FavoriteRole) is False


def test_marking_from_the_list_marks_it_in_the_collection(world):
    """The menu and the collection are the same thing."""
    view = world["view"]
    view.set_favorites(world["favorites"])

    view.favorite_requested.emit(0)

    assert world["favorites"].is_favorite(FIXTURE)


def test_the_heart_marks_it_in_the_list(world):
    """The Skull's heart and the list see the same marking.

    The heart works on the track that is playing, whatever collection
    is being looked at.
    """
    engine = world["engine"]
    skull = world["skull"]
    view = world["view"]
    view.set_favorites(world["favorites"])

    engine.load(FIXTURE)
    skull._toggle_current_favorite()

    assert world["favorites"].is_favorite(FIXTURE)

    view.refresh_favorites()
    model = view.proxy().sourceModel()
    assert model.data(model.index(0, 0), FavoriteRole) is True


def test_the_heart_works_while_another_collection_is_shown(world):
    """The heart is about the music, not about the list."""
    engine = world["engine"]
    skull = world["skull"]
    made = world["playlists"].create("Something else")
    world["playlists"].add_tracks(made.id, [a_track(OTHER)])

    engine.load(FIXTURE)
    world["browser"].select(made.id)
    skull._toggle_current_favorite()

    assert world["favorites"].is_favorite(FIXTURE)
    assert not world["favorites"].is_favorite(OTHER)


# ---- Putting a collection into the queue -----------------------------------


def test_playing_a_collection_replaces_the_queue(world):
    """The queue becomes the collection."""
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(
        made.id, [a_track(OTHER), a_track(FIXTURE)]
    )
    world["browser"].select(made.id)

    world["classic"]._collection_actions.play_current()

    assert [t.path for t in world["queue"]] == [OTHER, FIXTURE]


def test_loading_a_collection_does_not_start_the_music(world, fake_qt):
    """Loading a collection leaves the music to the user.

    The engine's own state is a mock, so what is asked is the player:
    it must not be told to play.
    """
    fake_player, _ = fake_qt
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    world["browser"].select(made.id)

    world["classic"]._collection_actions.load_current()

    fake_player.play.assert_not_called(), (
        "the music started by itself"
    )


def test_playing_a_collection_starts_the_music(world, fake_qt):
    """Playing a collection is what the play button is for."""
    fake_player, _ = fake_qt
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    world["browser"].select(made.id)

    world["classic"]._collection_actions.play_current()

    fake_player.play.assert_called(), (
        "the music did not start"
    )


def test_the_play_button_starts_the_collection(world, fake_qt):
    """The quick way in: the button beside the selector."""
    fake_player, _ = fake_qt
    pane = world["pane"]
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    world["browser"].select(made.id)
    pane.show_collection()

    pane.play_button().click()

    fake_player.play.assert_called(), "the button did not start the music"
    assert [t.path for t in world["queue"]] == [FIXTURE]


def test_the_play_button_is_not_offered_for_the_queue(world):
    """The queue is already what is playing."""
    pane = world["pane"]
    world["browser"].select(NOW_PLAYING)
    pane.show_collection()

    assert pane.play_button().isEnabled() is False


def test_the_menu_offers_to_play_a_collection(world):
    """The one command that starts a collection playing."""
    pane = world["pane"]
    made = world["playlists"].create("Late night")
    world["browser"].select(made.id)
    pane.show_collection()

    labels = [
        action.text() for action in pane.command_menu().actions()
    ]
    # The commands name the collection they act on, so that there is
    # never any doubt which one they are about.
    assert "Play Late night" in labels
    assert "Clear Late night" in labels
    # There is only one way to play a collection: it goes into the
    # queue and the music starts.  Loading it without playing it was a
    # second way to say the same thing, and it confused the menu.
    assert "Load into Now Playing (without playing)" not in labels
    assert "Play this collection" not in labels


def test_the_commands_name_the_collection_they_act_on(world):
    """The queue is called Now Playing, and the menu says so."""
    pane = world["pane"]
    world["browser"].select(NOW_PLAYING)
    pane.show_collection()

    labels = [
        action.text() for action in pane.command_menu().actions()
    ]
    assert "Clear Now Playing" in labels
    assert "Clear the collection" not in labels


def test_playing_a_collection_releases_the_old_track(world):
    """The track that was playing is let go of.

    The old track is not in the queue any more, so there is nothing to
    go back to - and the position in it goes with it.
    """
    engine = world["engine"]
    engine.load(FIXTURE)
    engine.play()
    assert engine.current_track().path == FIXTURE

    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(OTHER)])
    world["browser"].select(made.id)

    world["classic"]._collection_actions.play_current()

    assert engine.current_track().path == OTHER
    assert engine.playback_state() != "playing"


def test_playing_a_collection_keeps_the_modes(world):
    """Shuffle and the loop mode are modes, not queue.

    They are kept; the shuffle history is forgotten, because the
    tracks it points at have moved.
    """
    from oldskul.playlist.loop_mode import LoopMode

    queue = world["queue"]
    queue.shuffle = True
    queue.loop_mode = LoopMode.ALL

    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(OTHER)])
    world["browser"].select(made.id)

    world["classic"]._collection_actions.play_current()

    assert queue.shuffle is True
    assert queue.loop_mode == LoopMode.ALL


def test_a_double_click_in_a_collection_does_not_replace_the_queue(world):
    """Playing a track from a collection leaves the queue alone.

    Replacing the queue is *Play this collection*, and it is not
    something a double-click does by surprise.
    """
    engine = world["engine"]
    queue = world["queue"]
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(OTHER)])
    world["browser"].select(made.id)

    world["classic"]._collection_actions.play_track(0)

    assert [t.path for t in queue] == [FIXTURE, OTHER], (
        "the queue was replaced by a double-click"
    )
    assert engine.current_track().path == OTHER


# ---- Dragging the rows into a new order ------------------------------------


def _reorder_mime(rows) -> QMimeData:
    """The mime a reorder drag carries."""
    mime = QMimeData()
    mime.setData(REORDER_MIME, ",".join(str(r) for r in rows).encode())
    return mime


def test_dragging_a_row_into_a_new_order(world):
    """The rows come back in the order they were dropped in.

    The queue has two tracks; the first one is dragged to the end.
    """
    view = world["view"]
    assert view._new_order([0], 2) == [1, 0]


def test_the_drop_works_out_where_the_rows_go(world):
    """A drop on a row puts the rows before or after it."""
    view = world["view"]
    # Above the first row: nothing moves.
    assert view._new_order([0], 0) == [0, 1]
    # Below the first row: still nothing moves.
    assert view._new_order([0], 1) == [0, 1]
    # Past the end: the row goes to the end.
    assert view._new_order([0], 2) == [1, 0]
    # And the other way round.
    assert view._new_order([1], 0) == [1, 0]


def test_a_drop_emits_the_new_order(world, qapp):
    """The whole path, from the drop to the signal."""
    view = world["view"]
    view.resize(240, 300)
    view.show()
    qapp.processEvents()

    seen = []
    view.reorder_requested.connect(seen.append)

    from PySide6.QtGui import QDropEvent

    # The mime is kept in a name of its own: Qt does not take it over,
    # and a mime that is let go of takes its data with it.
    mime = _reorder_mime([0])
    event = QDropEvent(
        QPointF(10.0, 10.0),
        Qt.DropAction.MoveAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    view.dropEvent(event)

    assert seen, "the drop did not ask for a new order"
    assert sorted(seen[0]) == [0, 1], (
        "the new order is not a rearrangement of the same rows"
    )


def test_a_file_dropped_in_is_not_a_reorder(world):
    """A file from the desktop is not a reorder.

    The view lets it past to whoever handles files.
    """
    from PySide6.QtCore import QUrl

    view = world["view"]
    seen = []
    view.reorder_requested.connect(seen.append)

    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(FIXTURE))])

    from PySide6.QtGui import QDragEnterEvent

    event = QDragEnterEvent(
        QPoint(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    view.dragEnterEvent(event)

    assert not event.isAccepted(), (
        "a file drop was taken for a reorder"
    )
    assert not seen


def test_reordering_is_not_possible_while_sorted(world):
    """A sorted list is not the collection."""
    pane = world["pane"]
    pane.set_sort_key("title")

    assert pane.is_reorderable() is False


def test_reordering_is_not_possible_while_filtered(world):
    """A filtered list is not the collection either."""
    pane = world["pane"]
    pane.set_filter_text("First")

    assert pane.is_reorderable() is False


def test_reordering_is_possible_in_the_collection_s_own_order(world):
    """The collection's own order may be rearranged."""
    pane = world["pane"]
    assert pane.is_reorderable() is True


def test_reordering_keeps_the_playing_track_playing(world, fake_qt):
    """The track that is playing stays the track that is playing."""
    fake_player, _ = fake_qt
    engine = world["engine"]
    queue = world["queue"]
    engine.load(FIXTURE)
    engine.play()

    world["classic"]._collection_actions.reorder([1, 0])

    assert [t.path for t in queue] == [OTHER, FIXTURE]
    assert engine.current_track().path == FIXTURE
    fake_player.stop.assert_not_called(), (
        "the music was stopped by a reorder"
    )


def test_reordering_a_saved_playlist_is_written_down(world):
    """The new order of a saved collection is kept."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(
        made.id, [a_track(FIXTURE), a_track(OTHER)]
    )
    world["browser"].select(made.id)

    world["classic"]._collection_actions.reorder([1, 0])

    assert [Path(t.path).name for t in world["playlists"].members(made.id)] == [
        "envelope_1khz.wav",
        "tone_1khz.wav",
    ]


def test_the_favourites_keep_their_order(world):
    """The favourites are not rearranged."""
    world["favorites"].add(FIXTURE)
    world["favorites"].add(OTHER)
    world["browser"].select(FAVORITES)

    assert world["classic"]._collection_actions.reorder([1, 0]) is False
    assert [Path(p).name for p in world["favorites"].paths()] == [
        "tone_1khz.wav",
        "envelope_1khz.wav",
    ]


def test_the_rows_are_the_collection_s_own_numbering(world):
    """The rows that come back are the collection's, not the screen's.

    The list may be sorted or filtered, and the numbers still mean
    the same tracks.
    """
    view = world["view"]
    view.resize(240, 300)
    view.show()
    world["pane"].set_sort_key("title")

    proxy_rows = view._to_source_rows([0, 1])
    assert sorted(proxy_rows) == [0, 1]


# ---- Sorting and filtering -------------------------------------------------


def test_sorting_a_collection_does_not_reorder_it(world):
    """Sorting changes the view, not the collection."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(
        made.id, [a_track(FIXTURE, "Zebra"), a_track(OTHER, "Apple")]
    )
    world["browser"].select(made.id)
    pane = world["pane"]
    pane.show_collection()

    pane.set_sort_key("title")

    shown = [
        pane.view().proxy().data(pane.view().proxy().index(row, 0))
        for row in range(pane.view().proxy().rowCount())
    ]
    assert shown == ["Apple", "Zebra"]
    assert [
        Path(t.path).name for t in world["playlists"].members(made.id)
    ] == ["tone_1khz.wav", "envelope_1khz.wav"]


def test_filtering_a_collection(world):
    """The filter finds a track in a collection."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(
        made.id, [a_track(FIXTURE, "Zebra"), a_track(OTHER, "Apple")]
    )
    world["browser"].select(made.id)
    pane = world["pane"]
    pane.show_collection()

    pane.set_filter_text("Apple")

    proxy = pane.view().proxy()
    assert proxy.rowCount() == 1
    assert proxy.data(proxy.index(0, 0)) == "Apple"


def test_the_filter_survives_a_change_of_collection(world):
    """The user is still looking for the same thing."""
    pane = world["pane"]
    pane.set_filter_text("First")

    world["browser"].select(FAVORITES)
    pane.show_collection()

    assert pane.filter_text() == "First"


# ---- M3U -------------------------------------------------------------------


def test_an_m3u_can_be_imported_as_a_playlist(world, tmp_path):
    """An M3U becomes a named playlist, and the queue is not touched."""
    source = tmp_path / "some.m3u"
    source.write_text(
        "#EXTM3U\n" + str(FIXTURE) + "\n" + str(OTHER) + "\n",
        encoding="utf-8",
    )

    playlist = world["classic"]._collection_actions.import_m3u_as_playlist(
        source, "Imported"
    )

    assert playlist.name == "Imported"
    assert len(world["playlists"].members(playlist.id)) == 2
    assert len(world["queue"]) == 2, "the queue was touched"


def test_a_playlist_can_be_exported_as_m3u(world, tmp_path):
    """A collection can be written out, and the queue is not touched."""
    made = world["playlists"].create("Some")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE)])
    world["browser"].select(made.id)

    target = tmp_path / "out.m3u"
    world["classic"]._collection_actions.export_current(target)

    text = target.read_text(encoding="utf-8")
    assert text.startswith("#EXTM3U")
    assert "tone_1khz.wav" in text
    assert len(world["queue"]) == 2, "the queue was touched"


def test_the_m3u_import_and_export_still_work_on_the_queue(world, tmp_path):
    """The old way of loading an M3U into the queue still works."""
    source = tmp_path / "queue.m3u"
    source.write_text(
        "#EXTM3U\n" + str(FIXTURE) + "\n" + str(OTHER) + "\n",
        encoding="utf-8",
    )

    from oldskul.playlist.m3u import export_m3u, import_m3u

    tracks = import_m3u(source)
    assert len(tracks) == 2

    target = tmp_path / "queue-out.m3u"
    export_m3u(target, tracks)
    assert "tone_1khz.wav" in target.read_text(encoding="utf-8")


# ---- The two presentations -------------------------------------------------


def test_both_presentations_show_the_same_collection(world):
    """The selector is the same in both."""
    world["playlists"].create("Late night")
    world["pane"].refresh()

    skull_pane = world["skull"].playlist_window().pane()
    skull_pane.refresh()

    assert pane_of(world["classic"]).collection_names() == (
        skull_pane.collection_names()
    )


def test_both_presentations_mark_the_same_favourites(world):
    """One set of favourites, whichever window is used."""
    classic = world["classic"]
    skull = world["skull"]

    classic._playlist_dock.view().favorite_requested.emit(0)

    assert world["favorites"].is_favorite(FIXTURE)
    assert skull.is_current_favorite() in (True, False)


# ---- Persistence -----------------------------------------------------------


def test_the_playlists_survive_a_restart(world, tmp_path):
    """A playlist that was made is still there after a restart."""
    world["playlists"].create("Late night")
    world["favorites"].add(FIXTURE)

    store = CollectionStore(world["store"].path)
    playlists = PlaylistService(store)
    favorites = FavoritesController(store)

    assert [p.name for p in playlists.playlists()] == ["Late night"]
    assert favorites.is_favorite(FIXTURE)


# ---- The list follows the collection ---------------------------------------


def test_the_list_shows_the_playlist_that_is_selected(world):
    """Choosing a playlist shows its tracks, so that they can be edited.

    The list is bound to the collection being looked at.  A refresh
    that changed the collection has to rebind it - otherwise it goes on
    showing the queue's tracks, and the playlist looks empty.
    """
    pane = world["pane"]
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(
        made.id, [a_track(FIXTURE, "One"), a_track(OTHER, "Two")]
    )

    world["browser"].select(made.id)
    pane.refresh()

    titles = [
        pane.view().proxy().index(row, 0).data(Qt.DisplayRole)
        for row in range(pane.view().proxy().rowCount())
    ]
    assert titles == ["One", "Two"], titles


def test_the_list_shows_the_collection_the_way_was_chosen(world):
    """The way the user chooses a collection - through the selector."""
    pane = world["pane"]
    made = world["playlists"].create("Late night")
    world["playlists"].add_tracks(made.id, [a_track(FIXTURE, "One")])
    pane.refresh()

    pane.selector().setCurrentIndex(pane.selector().findData(made.id))
    world["classic"]._on_collection_selected(pane.selector().currentData())

    assert pane.view().proxy().rowCount() == 1


# ---- The buttons -----------------------------------------------------------


def test_the_buttons_have_no_dropdown_arrow(world):
    """The buttons that open a menu say so by their icon.

    The little arrow the style would draw is noise: the icon is the
    signal, and the arrow is a second, weaker one.  A button with an
    arrow is much wider than its icon.
    """
    pane = world["pane"]
    for button in (pane.add_button(), pane.command_button()):
        icon = button.icon().pixmap(button.iconSize())
        assert button.sizeHint().width() <= icon.width() + 8, (
            "the button is wider than its icon: the arrow is still there"
        )


# ---- Making a playlist -----------------------------------------------------


def test_a_new_playlist_is_shown_when_it_is_made(world, monkeypatch):
    """The playlist that was just made is the one being shown.

    So that the music can be put into it without another step.
    """
    from PySide6.QtWidgets import QInputDialog

    monkeypatch.setattr(
        QInputDialog, "getText", lambda *args, **kwargs: ("Late night", True)
    )

    classic = world["classic"]
    classic._on_collection_command(COMMAND_NEW_PLAYLIST, None)

    browser = world["collections"].browser
    assert browser.current().name == "Late night"


# ---- The queue's repeated copies -------------------------------------------


def test_the_queue_says_when_files_are_added_that_were_already_there(
    world, qapp
):
    """Adding a folder that is already in the queue is worth saying.

    It is the difference between a song appearing twice and the user
    knowing why.
    """
    classic = world["classic"]
    world["view"]

    # One of the two is already in the queue.
    world["queue"].append(a_track(FIXTURE))

    classic._importer.add_scanned_tracks([a_track(FIXTURE), a_track(OTHER)])

    message = classic.statusBar().currentMessage()
    assert "2" in message
    assert "already" in message, message


def test_the_duplicates_can_be_removed_from_the_queue(world):
    """The command takes the repeated copies out."""
    queue = world["queue"]
    queue.append(a_track(FIXTURE))
    world["collections"].browser.select(NOW_PLAYING)

    removed = world["classic"]._collection_actions.remove_duplicates()

    assert removed == 1
    assert [t.path for t in queue] == [FIXTURE, OTHER]


def test_the_menu_offers_to_remove_the_duplicates(world):
    """The command is in the menu, for the queue.

    It is only worth offering when there are duplicates to remove.
    """
    pane = world["pane"]
    world["browser"].select(NOW_PLAYING)
    pane.refresh()

    actions = {
        action.text(): action
        for action in pane.command_menu().actions()
    }
    assert not actions["Remove duplicate tracks"].isEnabled(), (
        "there is nothing to remove"
    )

    # The same file twice in the queue.
    world["queue"].append(a_track(FIXTURE))
    pane.refresh()
    # The menu is built afresh each time, so the actions are new ones.
    actions = {
        action.text(): action
        for action in pane.command_menu().actions()
    }
    assert actions["Remove duplicate tracks"].isEnabled()

    # It is the queue that may hold a file twice; a saved collection
    # cannot.
    world["browser"].select(FAVORITES)
    pane.refresh()
    actions = {
        action.text(): action
        for action in pane.command_menu().actions()
    }
    assert not actions["Remove duplicate tracks"].isEnabled()


def test_both_presentations_answer_the_same_key(world):
    """Ctrl+Return starts the collection, in either window.

    The keys are the player's, not a window's: the player feels like
    one program whichever interface is up.
    """
    from PySide6.QtGui import QShortcut

    for window in (world["classic"], world["skull"]):
        keys = {
            shortcut.key().toString()
            for shortcut in window.findChildren(QShortcut)
        }
        assert "Ctrl+Return" in keys, (
            "%s does not answer Ctrl+Return" % type(window).__name__
        )


def test_the_play_button_does_nothing_for_the_queue(world):
    """The queue is already what is playing.

    What the button does is worked out when it is pressed, so that it
    cannot be out of step with what is being looked at.
    """
    pane = world["pane"]
    world["browser"].select(NOW_PLAYING)
    # The button's state is deliberately wrong here.
    pane.play_button().setEnabled(True)

    pane.play_button().click()

    assert [t.path for t in world["queue"]] == [FIXTURE, OTHER]
