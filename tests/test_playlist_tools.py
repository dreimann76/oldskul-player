"""Tests for the playlist's tools: finding, ordering and pruning it.

The list the user sees may be filtered and sorted; the music plays in
the order the playlist holds. Everything that goes back to the player
is translated, so a track that is playing stays the track that is
playing however the list is arranged.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from oldskul.audio.player import AudioEngine, Track
from oldskul.playlist.model import Playlist
from oldskul.ui.playlist_actions import PlaylistActions
from oldskul.ui.widgets.playlist_model import (
    CurrentTrackRole,
    PlaylistModel,
    PlaylistProxyModel,
)
from oldskul.ui.widgets.playlist_view import PlaylistView


def _track(title: str, artist: str = "", name: str = "") -> Track:
    """A track that is not on the disk."""
    return Track(
        path=Path(name or f"{title}.mp3"),
        title=title,
        artist=artist,
        duration=60.0,
    )


def _playlist(*titles: str) -> Playlist:
    playlist = Playlist()
    for title in titles:
        playlist.append(_track(title))
    return playlist


# ---- Finding -------------------------------------------------------------


def test_the_filter_finds_by_title_artist_or_file_name(qapp) -> None:
    """A track can be found by any of the three."""
    playlist = Playlist()
    playlist.append(_track("Alpha", artist="Beta", name="gamma.mp3"))
    playlist.append(_track("Delta", artist="Epsilon", name="zeta.mp3"))
    view = PlaylistView()
    view.set_playlist(playlist)
    proxy = view.proxy()

    proxy.set_filter_text("alpha")
    assert proxy.rowCount() == 1
    proxy.set_filter_text("epsilon")
    assert proxy.rowCount() == 1
    proxy.set_filter_text("gamma")
    assert proxy.rowCount() == 1

    proxy.set_filter_text("")
    assert proxy.rowCount() == 2


def test_the_filter_is_not_case_sensitive(qapp) -> None:
    playlist = _playlist("Alpha")
    view = PlaylistView()
    view.set_playlist(playlist)

    view.proxy().set_filter_text("ALPHA")
    assert view.proxy().rowCount() == 1


def test_an_empty_filter_shows_everything(qapp) -> None:
    playlist = _playlist("a", "b", "c")
    view = PlaylistView()
    view.set_playlist(playlist)

    view.proxy().set_filter_text("   ")
    assert view.proxy().rowCount() == 3


# ---- Ordering ------------------------------------------------------------


def test_sorting_does_not_change_the_playback_order(qapp) -> None:
    """The list is shown in another order; the music is not."""
    playlist = _playlist("Zebra", "Apple", "Mango")
    view = PlaylistView()
    view.set_playlist(playlist)
    proxy = view.proxy()

    proxy.set_sort_key("title")

    # What is shown...
    shown = [proxy.data(proxy.index(row, 0)) for row in range(proxy.rowCount())]
    assert shown == ["Apple", "Mango", "Zebra"]
    # ...and what will play.
    assert [track.title for track in playlist] == ["Zebra", "Apple", "Mango"]


def test_sorting_by_artist_and_duration(qapp) -> None:
    playlist = Playlist()
    playlist.append(
        Track(path=Path("one.mp3"), title="one", artist="Zoe", duration=60.0)
    )
    playlist.append(
        Track(path=Path("two.mp3"), title="two", artist="Adam", duration=120.0)
    )
    playlist.append(Track(path=Path("three.mp3"), title="three", duration=9.0))
    view = PlaylistView()
    view.set_playlist(playlist)
    proxy = view.proxy()

    proxy.set_sort_key("artist")
    shown = [proxy.data(proxy.index(row, 0)) for row in range(proxy.rowCount())]
    assert shown.index("two") < shown.index("one"), shown

    proxy.set_sort_key("duration")
    shown = [proxy.data(proxy.index(row, 0)) for row in range(proxy.rowCount())]
    assert shown == ["three", "one", "two"], shown


def test_the_playlist_order_is_the_order_it_is_played_in(qapp) -> None:
    """Going back to the playlist's own order undoes the sorting."""
    playlist = _playlist("Zebra", "Apple")
    view = PlaylistView()
    view.set_playlist(playlist)
    proxy = view.proxy()

    proxy.set_sort_key("title")
    proxy.set_sort_key("playlist")

    shown = [proxy.data(proxy.index(row, 0)) for row in range(proxy.rowCount())]
    assert shown == ["Zebra", "Apple"]


def test_the_playing_track_stays_stable_when_the_list_is_sorted(qapp) -> None:
    """The track that is playing is marked wherever it has moved to."""
    playlist = _playlist("Zebra", "Apple", "Mango")
    playlist.set_current(0)  # Zebra is playing
    view = PlaylistView()
    view.set_playlist(playlist)
    proxy = view.proxy()

    proxy.set_sort_key("title")

    source = proxy.sourceModel()
    row = proxy.mapFromSource(source.index(0, 0)).row()
    assert row == 2, "Zebra should now be the third row"
    assert proxy.data(proxy.index(row, 0), CurrentTrackRole) is True


def test_activating_a_row_plays_the_right_track(qapp) -> None:
    """A row on the screen is translated back to the playlist's own row."""
    from PySide6.QtCore import Qt

    playlist = _playlist("Zebra", "Apple")
    view = PlaylistView()
    view.set_playlist(playlist)
    proxy = view.proxy()
    proxy.set_sort_key("title")

    seen: list = []
    view.track_activated.connect(seen.append)

    # The first row on the screen is "Apple", which is the second track.
    view.doubleClicked.emit(proxy.index(0, 0))
    assert seen == [1]


# ---- Removing ------------------------------------------------------------


def test_removing_several_tracks(qapp) -> None:
    """The tracks go, and the rest keep their order."""
    playlist = _playlist("a", "b", "c", "d")
    engine = AudioEngine()
    actions = PlaylistActions(playlist, engine)

    assert actions.remove([0, 2]) == 2
    assert [track.title for track in playlist] == ["b", "d"]


def test_removing_nothing_does_nothing(qapp) -> None:
    playlist = _playlist("a")
    engine = AudioEngine()
    actions = PlaylistActions(playlist, engine)

    assert actions.remove([]) == 0
    assert len(playlist) == 1


def test_removing_the_playing_track_stops_the_playback(
    qapp, tmp_path: Path
) -> None:
    """Nothing is left pointing at a file that is no longer in the queue."""
    path = tmp_path / "song.mp3"
    path.write_bytes(b"x")
    engine = AudioEngine()
    engine.load(path)

    playlist = Playlist()
    playlist.append(Track.from_file(path))
    playlist.set_current(0)

    actions = PlaylistActions(playlist, engine)
    assert actions.remove([0]) == 1

    assert engine.current_track() is None, "the player is still on it"
    assert playlist.current_index == -1
    assert len(playlist) == 0


def test_removing_another_track_keeps_the_playback(qapp, tmp_path: Path) -> None:
    """Taking a different track away does not disturb what is playing."""
    path = tmp_path / "song.mp3"
    path.write_bytes(b"x")
    other = tmp_path / "other.mp3"
    other.write_bytes(b"x")

    engine = AudioEngine()
    engine.load(path)
    playlist = Playlist()
    playlist.append(Track.from_file(path))
    playlist.append(Track.from_file(other))
    playlist.set_current(0)

    actions = PlaylistActions(playlist, engine)
    assert actions.remove([1]) == 1

    assert engine.current_track() is not None, "the playback was disturbed"
    assert playlist.current_index == 0


def test_clearing_the_playlist(qapp, tmp_path: Path) -> None:
    """Emptying the queue stops the playback and clears the cursor."""
    path = tmp_path / "song.mp3"
    path.write_bytes(b"x")
    engine = AudioEngine()
    engine.load(path)
    playlist = Playlist()
    playlist.append(Track.from_file(path))
    playlist.append(_track("another"))

    actions = PlaylistActions(playlist, engine)
    assert actions.clear() == 2

    assert len(playlist) == 0
    assert playlist.current_index == -1
    assert engine.current_track() is None


def test_the_shuffle_history_is_forgotten_when_the_list_changes(qapp) -> None:
    """The history points at tracks by their number, and they have moved."""
    playlist = _playlist("a", "b", "c")
    playlist.shuffle = True
    playlist.set_current(0)
    playlist.next_track()
    playlist.next_track()
    assert playlist._history, "the history should have something in it"

    PlaylistActions(playlist, AudioEngine()).remove([0])

    assert playlist._history == []
    assert playlist._played == []
    # And nothing points outside the list.
    for index in playlist._history:
        assert 0 <= index < len(playlist)


# ---- The view's rows -----------------------------------------------------


def test_the_view_reports_the_selected_playlist_rows(qapp) -> None:
    """A row on the screen is reported as the playlist's own row."""
    from PySide6.QtCore import QItemSelectionModel

    playlist = _playlist("Zebra", "Apple", "Mango")
    view = PlaylistView()
    view.set_playlist(playlist)
    proxy = view.proxy()
    proxy.set_sort_key("title")

    selection = view.selectionModel()
    selection.select(proxy.index(0, 0), QItemSelectionModel.Select)
    selection.select(proxy.index(2, 0), QItemSelectionModel.Select)

    # The first row on the screen is "Apple" (playlist row 1) and the
    # third is "Zebra" (playlist row 0).
    assert sorted(view.selected_rows()) == [0, 1]


def test_the_view_can_select_several_tracks(qapp) -> None:
    """The list takes a multiple selection."""
    from PySide6.QtWidgets import QAbstractItemView

    view = PlaylistView()
    view.set_playlist(_playlist("a", "b"))
    assert view.selectionMode() == QAbstractItemView.ExtendedSelection


# ---- The keyboard --------------------------------------------------------


def test_the_list_claims_the_navigation_keys(qapp) -> None:
    """The list takes Up and Down from the window's shortcuts.

    The window's shortcuts are application-wide, so the list has to
    claim the keys itself - otherwise the volume changes while the
    user is moving the selection.
    """
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    view = PlaylistView()
    for key in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End):
        event = QKeyEvent(
            QEvent.Type.ShortcutOverride, key, Qt.NoModifier
        )
        view.event(event)
        assert event.isAccepted(), f"the list did not claim {key}"

    # A key the list does not use is left for the window.
    event = QKeyEvent(
        QEvent.Type.ShortcutOverride, Qt.Key_Space, Qt.NoModifier
    )
    view.event(event)
    assert not event.isAccepted()


def test_the_volume_shortcuts_are_still_there(
    qapp, fake_qt, classic_theme
) -> None:
    """The volume shortcuts are still the window's, and still there."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QShortcut

    from oldskul.ui.main_window import MainWindow

    window = MainWindow(AudioEngine(), theme=classic_theme)
    keys = {
        shortcut.key().toString()
        for shortcut in window.findChildren(QShortcut)
    }
    assert "Down" in keys and "Up" in keys, keys


def test_the_arrow_keys_move_the_selection_when_the_list_has_focus(
    qapp, fake_qt, classic_theme
) -> None:
    """The selection moves when the list has the keyboard."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from oldskul.ui.main_window import MainWindow

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._playlist.extend([_track("a"), _track("b"), _track("c")])
    window._sync_playlist_view()
    view = window._playlist_dock.view()
    view.setFocus()

    QTest.keyClick(view, Qt.Key_Down)

    assert view.current_playlist_row() == 1, "the selection did not move"


def test_delete_removes_the_selected_tracks(
    qapp, fake_qt, classic_theme
) -> None:
    """Delete takes the selection out of the playlist."""
    from PySide6.QtCore import QItemSelectionModel, Qt
    from PySide6.QtTest import QTest

    from oldskul.ui.main_window import MainWindow

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._playlist.extend([_track("a"), _track("b"), _track("c")])
    window._sync_playlist_view()
    view = window._playlist_dock.view()
    view.setFocus()

    selection = view.selectionModel()
    selection.select(view.proxy().index(0, 0), QItemSelectionModel.Select)
    selection.select(view.proxy().index(1, 0), QItemSelectionModel.Select)

    QTest.keyClick(view, Qt.Key_Delete)

    assert len(window.playlist()) == 1


def test_enter_plays_the_selected_track(
    qapp, fake_qt, classic_theme, tmp_path: Path
) -> None:
    """Enter plays the track the cursor is on."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from oldskul.ui.main_window import MainWindow

    path = tmp_path / "a.mp3"
    path.write_bytes(b"x")
    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._playlist.append(Track.from_file(path))
    window._sync_playlist_view()
    view = window._playlist_dock.view()
    view.setFocus()

    QTest.keyClick(view, Qt.Key_Return)

    assert engine.current_track() is not None


# ---- The model's cost ----------------------------------------------------


def test_adding_a_thousand_tracks_tells_the_view_once(qapp) -> None:
    """A thousand tracks are added in one go, not a thousand times.

    The model used to be rebuilt from scratch for every track, which
    cost a full repaint of the list each time.
    """
    playlist = Playlist()
    model = PlaylistModel(playlist)

    inserted: list = []
    model.rowsInserted.connect(
        lambda parent, first, last: inserted.append((first, last))
    )
    resets: list = []
    model.modelReset.connect(lambda: resets.append(True))

    began = time.perf_counter()
    for index in range(1000):
        playlist.append(_track(f"track {index}"))
    model.sync()
    took = time.perf_counter() - began

    assert model.rowCount() == 1000
    assert inserted == [(0, 999)], "the view was told more than once"
    assert not resets, "the model was reset"
    assert took < 5.0, f"adding a thousand tracks took {took:.1f}s"


def test_the_model_follows_a_removal(qapp) -> None:
    """A track taken away is taken away from the view as well."""
    playlist = _playlist("a", "b", "c")
    view = PlaylistView()
    view.set_playlist(playlist)

    playlist.remove_at(1)
    view.sync()

    assert view.proxy().sourceModel().rowCount() == 2
    assert view.proxy().rowCount() == 2


def test_the_model_follows_an_insertion(qapp) -> None:
    playlist = _playlist("a", "b")
    view = PlaylistView()
    view.set_playlist(playlist)

    playlist.insert(0, _track("new"))
    view.sync()

    assert view.proxy().sourceModel().rowCount() == 3
    assert view.proxy().rowCount() == 3


# ---- M3U -----------------------------------------------------------------


def test_an_m3u_still_loads_and_saves(qapp, tmp_path: Path) -> None:
    """The playlist's tools do not disturb the M3U support."""
    from oldskul.playlist.m3u import export_m3u, import_m3u

    music = tmp_path / "music"
    music.mkdir()
    (music / "one.mp3").write_bytes(b"x")
    (music / "two.mp3").write_bytes(b"x")
    source = tmp_path / "list.m3u"
    source.write_text(
        "\n".join(
            ["#EXTM3U", str(music / "one.mp3"), str(music / "two.mp3")]
        ),
        encoding="utf-8",
    )

    playlist = Playlist()
    for track in import_m3u(source):
        playlist.append(track)

    assert len(playlist) == 2

    out = tmp_path / "out.m3u"
    export_m3u(out, list(playlist))
    again = import_m3u(out)
    assert [str(track.path) for track in again] == [
        str(track.path) for track in playlist
    ]


def test_a_filtered_and_sorted_playlist_still_saves_in_order(
    qapp, tmp_path: Path
) -> None:
    """What is saved is the queue, not what happens to be on the screen."""
    from oldskul.playlist.m3u import export_m3u

    playlist = _playlist("Zebra", "Apple")
    view = PlaylistView()
    view.set_playlist(playlist)
    view.proxy().set_sort_key("title")

    out = tmp_path / "out.m3u"
    export_m3u(out, list(playlist))

    text = out.read_text(encoding="utf-8")
    assert "Zebra" in text
    assert text.index("Zebra") < text.index("Apple")


# ---- The row under the pointer ---------------------------------------------


def test_the_context_menu_is_about_the_row_under_the_pointer(qapp) -> None:
    """Right-clicking a row means that row, not the keyboard cursor.

    The cursor may well be somewhere else - the user may have
    right-clicked a row without clicking it - and the thing they asked
    for is the thing they pointed at.  Getting this wrong showed the
    properties of one track while the pointer was on another.
    """
    playlist = _playlist("a", "b", "c")
    view = PlaylistView()
    view.set_playlist(playlist)
    view.resize(200, 200)
    view.show()
    qapp.processEvents()

    # The cursor is on the first row; the pointer is on the third.
    view.setCurrentIndex(view.proxy().index(0, 0))
    qapp.processEvents()

    index = view.proxy().index(2, 0)
    menu = view._build_context_menu(view.visualRect(index).center())

    properties = [a for a in menu.actions() if a.text() == "Properties…"]
    assert properties, [a.text() for a in menu.actions()]

    asked = []
    view.properties_requested.connect(asked.append)
    properties[0].trigger()

    assert asked == [2], asked


def test_the_keyboard_still_asks_about_the_cursor(qapp) -> None:
    """Enter plays the row the cursor is on, not the pointer's."""
    playlist = _playlist("a", "b", "c")
    view = PlaylistView()
    view.set_playlist(playlist)

    played = []
    view.track_activated.connect(played.append)
    view.setCurrentIndex(view.proxy().index(1, 0))

    view._play_row()

    assert played == [1], played


# ---- The track that is playing ----------------------------------------------


def test_the_playing_track_is_drawn_in_the_accent_colour(qapp) -> None:
    """The row of the track that is playing is marked.

    It is drawn in the accent colour, so that it can be found in a
    list of a hundred without hunting for the cursor.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor

    playlist = _playlist("a", "b", "c")
    playlist.set_current(1)
    model = PlaylistModel(playlist)
    model.set_current_colour("#ffb000")

    current = model.index(1, 0).data(Qt.ForegroundRole)
    assert current is not None
    assert QColor(current).name() == "#ffb000"

    other = model.index(2, 0).data(Qt.ForegroundRole)
    assert other is None


def test_the_playing_track_is_marked_wherever_it_is(qapp) -> None:
    """A saved collection has no cursor, so the file is matched instead."""
    from PySide6.QtCore import Qt

    playlist = _playlist("a", "b", "c")
    model = PlaylistModel(playlist)
    model.set_current_colour("#ffb000")
    model.set_current_path(str(playlist[2].path))

    assert model.index(2, 0).data(Qt.ForegroundRole) is not None
    assert model.index(0, 0).data(Qt.ForegroundRole) is None


def test_the_view_passes_the_accent_colour_to_the_model(qapp) -> None:
    """The colour comes from the theme, so a skin brings its own."""
    from oldskul.ui.theme_manager import ThemeManager

    theme = ThemeManager().get("classic")
    view = PlaylistView(theme=theme)
    view.set_playlist(_playlist("a", "b"))

    assert view._model is not None
    assert view._model._current_colour == theme.colors.accent
