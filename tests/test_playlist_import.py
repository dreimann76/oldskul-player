"""Tests for bringing files and folders into the playlist.

The importer is the one place where files are chosen, scanned and put
away, and both presentations use it.  What matters:

* a folder is scanned **recursively**;
* the tracks go into the collection that is being shown - the queue in
  front of the player, or one of the user's own playlists;
* the favorites cannot be added to, because they are marks put on
  tracks and not a list;
* the user is told what happened.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from oldskul.collections import CollectionStore, FavoritesController
from oldskul.collections.playlists import PlaylistService
from oldskul.collections.store import COLLECTIONS_FILENAME
from oldskul.playlist.model import Playlist
from oldskul.ui.collection_actions import CollectionActions
from oldskul.ui.collections import FAVORITES, NOW_PLAYING, Collections
from oldskul.ui.playlist_import import PlaylistImporter

FIXTURES = Path(__file__).parent / "fixtures"
TONE = FIXTURES / "tone_1khz.wav"
ENVELOPE = FIXTURES / "envelope_1khz.wav"


def a_track(path, title="A song"):
    """A track, as the player holds one."""
    from oldskul.audio.player import Track

    return Track(path=Path(path), title=title, artist="Someone")


def wait_for_scan(importer, timeout_ms: int = 10000) -> None:
    """Wait for the import's scan to finish."""
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    importer.scanned.connect(loop.quit)
    importer.failed.connect(loop.quit)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()


@pytest.fixture
def music(tmp_path):
    """A folder of music with a folder of music inside it."""
    root = tmp_path / "music"
    (root / "inner").mkdir(parents=True)
    shutil.copy(TONE, root / "one.wav")
    shutil.copy(ENVELOPE, root / "inner" / "two.wav")
    shutil.copy(TONE, root / "inner" / "three.wav")
    (root / "notes.txt").write_text("not music", encoding="utf-8")
    return root


@pytest.fixture
def world(qapp, tmp_path):
    """A queue, some collections, and an importer for them."""
    store = CollectionStore(tmp_path / COLLECTIONS_FILENAME)
    favorites = FavoritesController(store)
    playlists = PlaylistService(store)
    queue = Playlist()
    collections = Collections(playlists, favorites, queue)
    actions = CollectionActions(collections)
    importer = PlaylistImporter(queue, None, actions=actions)
    return {
        "queue": queue,
        "collections": collections,
        "actions": actions,
        "importer": importer,
        "playlists": playlists,
        "favorites": favorites,
    }


# ---- Where the tracks go ---------------------------------------------------


def test_the_tracks_go_into_the_queue(world, music) -> None:
    """Now Playing is the queue in front of the player."""
    world["importer"].import_paths([music])
    wait_for_scan(world["importer"])

    assert len(world["queue"]) == 3


def test_the_tracks_go_into_the_playlist_that_is_open(world, music) -> None:
    """The collection being shown is the one that is added to."""
    made = world["playlists"].create("Road Trip")
    world["collections"].browser.select(made.id)

    world["importer"].import_paths([music])
    wait_for_scan(world["importer"])

    assert len(world["queue"]) == 0, "the queue was not touched"
    assert len(world["playlists"].members(made.id)) == 3


def test_the_favorites_cannot_be_added_to(world, music) -> None:
    """The favorites are marks on tracks, not a list."""
    world["collections"].browser.select(FAVORITES)

    messages: list[str] = []
    world["importer"].message.connect(messages.append)
    world["importer"].import_paths([music])
    wait_for_scan(world["importer"])

    assert len(world["queue"]) == 0
    assert len(world["favorites"]) == 0
    assert any("favorites" in message for message in messages), messages


def test_the_collection_is_remembered_from_the_start(world, music) -> None:
    """The tracks land where the user was looking when they asked.

    The scan takes a moment, and the user may look at another
    collection while it runs.  The collection they asked for is the one
    that gets them.
    """
    made = world["playlists"].create("Road Trip")
    world["collections"].browser.select(made.id)

    world["importer"].import_paths([music])
    # The user looks at something else while the scan runs.
    world["collections"].browser.select(NOW_PLAYING)
    wait_for_scan(world["importer"])

    assert len(world["playlists"].members(made.id)) == 3
    assert len(world["queue"]) == 0


# ---- The scan --------------------------------------------------------------


def test_a_folder_is_scanned_recursively(world, music) -> None:
    """The files under the folder are found, however deep they are."""
    world["importer"].import_paths([music])
    wait_for_scan(world["importer"])

    paths = {track.path.name for track in world["queue"]}
    assert paths == {"one.wav", "two.wav", "three.wav"}


def test_the_files_that_are_not_music_are_left_out(world, music) -> None:
    world["importer"].import_paths([music])
    wait_for_scan(world["importer"])

    names = {track.path.name for track in world["queue"]}
    assert "notes.txt" not in names


def test_a_file_may_be_imported_on_its_own(world) -> None:
    world["importer"].import_paths([TONE])
    wait_for_scan(world["importer"])

    assert len(world["queue"]) == 1


# ---- What the user is told -------------------------------------------------


def test_the_user_is_told_what_was_added(world, music) -> None:
    messages: list[str] = []
    world["importer"].message.connect(messages.append)

    world["importer"].import_paths([music])
    wait_for_scan(world["importer"])

    assert any("Added 3" in message for message in messages), messages
    assert any("Now Playing" in message for message in messages), messages


def test_the_user_is_told_when_things_were_already_there(world, music) -> None:
    """Adding a folder that is already in the queue is worth saying.

    It is the difference between a song appearing twice and the user
    knowing why.
    """
    world["queue"].append(a_track(music / "one.wav"))
    messages: list[str] = []
    world["importer"].message.connect(messages.append)

    world["importer"].import_paths([music])
    wait_for_scan(world["importer"])

    assert any("already" in message for message in messages), messages


def test_the_user_is_told_when_nothing_was_found(world, tmp_path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    messages: list[str] = []
    world["importer"].message.connect(messages.append)

    world["importer"].import_paths([empty])
    wait_for_scan(world["importer"])

    assert any("No audio files" in message for message in messages), messages


# ---- The button on the playlist pane ---------------------------------------


@pytest.fixture
def pane(qapp, world):
    """A pane showing the collections."""
    from oldskul.ui.widgets import PlaylistPane

    widget = PlaylistPane()
    widget.set_collections(world["collections"])
    return widget


def _add_actions(pane):
    return {action.text(): action for action in pane.add_menu().actions()}


def test_the_pane_offers_to_add_files_and_a_folder(pane) -> None:
    actions = _add_actions(pane)
    assert "Add files…" in actions
    assert "Add folder…" in actions


def test_the_pane_says_what_was_asked_for(pane) -> None:
    """Choosing an entry asks for that thing."""
    asked: list[str] = []
    pane.import_requested.connect(asked.append)

    _add_actions(pane)["Add files…"].trigger()
    _add_actions(pane)["Add folder…"].trigger()

    assert asked == ["files", "folder"]


def test_the_pane_offers_to_make_a_new_playlist(pane) -> None:
    commands: list[str] = []
    pane.command_requested.connect(lambda name, argument: commands.append(name))

    _add_actions(pane)["New playlist…"].trigger()

    assert commands == ["new_playlist"]


def test_the_pane_will_not_add_to_the_favorites(pane, world) -> None:
    """The favorites are marks on tracks, so there is nowhere to add."""
    world["collections"].browser.select(FAVORITES)
    pane.refresh()

    actions = _add_actions(pane)
    assert not actions["Add files…"].isEnabled()
    assert not actions["Add folder…"].isEnabled()
    assert not pane.add_button().isEnabled()


def test_the_pane_will_add_to_a_playlist(pane, world) -> None:
    made = world["playlists"].create("Road Trip")
    world["collections"].browser.select(made.id)
    pane.refresh()

    actions = _add_actions(pane)
    assert actions["Add files…"].isEnabled()
    assert actions["Add folder…"].isEnabled()
    assert pane.add_button().isEnabled()


def test_the_pane_says_what_happened(pane) -> None:
    """The pane has a status line, because the skull has no status bar."""
    pane.set_status("Added 12 item(s) to Road Trip")
    assert "Added 12" in pane.status_text()


def test_the_pane_says_nothing_when_there_is_nothing_to_say(pane) -> None:
    pane.set_status("")
    assert pane.status_text() == ""


# ---- Through the Skull Relic -----------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, world):
    """A Skull Relic window, looking at the same collections."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine,
        world["queue"],
        theme=classic_theme,
        collections=world["collections"],
    )
    yield window
    window.close()


def test_the_skull_asks_the_importer_for_what_was_asked_for(
    skull, monkeypatch
) -> None:
    """The floating playlist window's button reaches the importer."""
    asked: list[str] = []
    monkeypatch.setattr(
        skull._importer, "choose_files", lambda: asked.append("files")
    )
    monkeypatch.setattr(
        skull._importer, "choose_folder", lambda: asked.append("folder")
    )

    window = skull.playlist_window()
    window.import_requested.emit("files")
    window.import_requested.emit("folder")

    assert asked == ["files", "folder"]


def test_the_skull_imports_into_the_playlist_that_is_open(
    skull, world, music
) -> None:
    """The music goes into the collection the relic is showing."""
    made = world["playlists"].create("Road Trip")
    world["collections"].browser.select(made.id)
    skull.playlist_window()

    skull._importer.import_paths([music])
    wait_for_scan(skull._importer)

    assert len(world["playlists"].members(made.id)) == 3
    assert len(world["queue"]) == 0


def test_the_skull_says_what_it_did(skull, world, music) -> None:
    """The relic has no status bar, so the playlist window says it."""
    skull.playlist_window()

    skull._importer.import_paths([music])
    wait_for_scan(skull._importer)

    status = skull.playlist_window().pane().status_text()
    assert "Added 3" in status, status
