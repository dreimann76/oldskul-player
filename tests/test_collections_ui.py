"""Tests for the collections as the two presentations use them.

The collections themselves are tested in ``test_collections.py``. What
matters here is that the conventional window and the Skull Relic are
looking at the same collection, and that a marking made in one of
them is still there when the player is started again.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.collections import CollectionStore, FavoritesController
from oldskul.collections.store import COLLECTIONS_FILENAME

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"

#: A second real file, so that a second track can be loaded.
OTHER_FIXTURE = Path(__file__).parent / "fixtures" / "envelope_1khz.wav"


def a_track(path, title="A song", artist="Someone"):
    """A track, as the player holds one."""
    from oldskul.audio.player import Track

    return Track(path=Path(path), title=title, artist=artist)


# ---- The two presentations -------------------------------------------------


def test_both_presentations_share_one_set_of_favourites(
    qapp, fake_qt, classic_theme, tmp_path
):
    """The conventional window and the Skull Relic agree.

    One player, one set of favourites - a track marked in one is
    marked in the other.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.main_window import MainWindow

    store = CollectionStore(tmp_path / COLLECTIONS_FILENAME)
    favorites = FavoritesController(store)
    engine = AudioEngine()
    queue = Playlist()
    queue.append(a_track(FIXTURE))

    classic = MainWindow(
        engine, theme=classic_theme, playlist=queue, favorites=favorites
    )
    skull = SkullPlayerWindow(
        engine, queue, theme=classic_theme, favorites=favorites
    )
    try:
        engine.load(FIXTURE)

        # The Skull's heart marks the collection.
        skull._toggle_current_favorite()
        assert favorites.is_favorite(FIXTURE)

        # The conventional window asks the same collection.
        assert classic._playlist_actions.is_favorite(0), (
            "the conventional window does not see the marking"
        )

        # And the other way round.
        classic._playlist_actions.toggle_favorite(0)
        assert not favorites.is_favorite(FIXTURE)
        assert not skull.is_current_favorite()
    finally:
        classic.close()
        skull.close()


def test_the_heart_follows_the_track_that_is_playing(
    qapp, fake_qt, classic_theme, tmp_path
):
    """A new track is a new marking.

    The heart stands for the track that is playing, so when the track
    changes the heart has to show that track's marking and not the
    last one's.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    store = CollectionStore(tmp_path / COLLECTIONS_FILENAME)
    favorites = FavoritesController(store)
    favorites.add(OTHER_FIXTURE)

    engine = AudioEngine()
    skull = SkullPlayerWindow(
        engine, Playlist(), theme=classic_theme, favorites=favorites
    )
    try:
        engine.load(FIXTURE)
        assert not skull._heart.favorite(), (
            "the heart kept the last track's marking"
        )

        engine.load(OTHER_FIXTURE)
        assert skull._heart.favorite(), (
            "the heart did not show the new track's marking"
        )
    finally:
        skull.close()


def test_the_playlist_menu_offers_the_favourites(
    qapp, fake_qt, classic_theme, tmp_path
):
    """The shared playlist menu can mark a track.

    The same menu is in the conventional window and in the Skull's
    floating playlist, so one change covers both.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.main_window import MainWindow

    store = CollectionStore(tmp_path / COLLECTIONS_FILENAME)
    favorites = FavoritesController(store)
    engine = AudioEngine()
    queue = Playlist()
    queue.append(a_track(FIXTURE))

    classic = MainWindow(
        engine, theme=classic_theme, playlist=queue, favorites=favorites
    )
    skull = SkullPlayerWindow(
        engine, queue, theme=classic_theme, favorites=favorites
    )
    try:
        classic_view = classic._playlist_dock.view()
        skull_view = skull.playlist_window().view()
        for view in (classic_view, skull_view):
            view.set_favorites(favorites)

        assert classic_view.is_favorite(0) is False
        assert skull_view.is_favorite(0) is False

        # The conventional window's menu marks the track.
        classic_view.favorite_requested.emit(0)
        assert favorites.is_favorite(FIXTURE), (
            "the menu did not mark the track"
        )
        assert skull_view.is_favorite(0) is True, (
            "the Skull's playlist did not see the marking"
        )

        # And the Skull's menu unmarks it again.
        skull_view.favorite_requested.emit(0)
        assert not favorites.is_favorite(FIXTURE), (
            "the menu did not unmark the track"
        )
        assert classic_view.is_favorite(0) is False
    finally:
        classic.close()
        skull.close()


def test_a_song_marked_with_the_heart_is_still_marked_after_a_restart(
    qapp, fake_qt, classic_theme, tmp_path
):
    """The acceptance criterion.

    A song marked with the Skull's nasal heart is still marked when
    OldSkul is started again, and it is in the collection.
    """
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.collections.store import collections_path_for
    from oldskul.playlist.model import Playlist
    from oldskul.settings.manager import Settings, SettingsManager

    config = tmp_path / "config.json"
    settings_mgr = SettingsManager(config)

    def start():
        """Start the player, as it starts at launch."""
        store = CollectionStore(collections_path_for(config))
        return PresentationHost(
            AudioEngine(),
            Playlist(),
            classic_theme,
            Settings(),
            settings_mgr,
            favorites=FavoritesController(store),
        )

    host = start()
    try:
        host.show_skull(notify=False)
        host._engine.load(FIXTURE)

        # The heart is marked by clicking it.
        host.window._toggle_current_favorite()
        assert host.favorites.is_favorite(FIXTURE)
    finally:
        host.window.close()

    # The player is closed and started again.
    again = start()
    try:
        assert again.favorites.is_favorite(FIXTURE), (
            "the marking did not survive the restart"
        )
        assert again.favorites.paths() == [str(FIXTURE)]
        assert again.favorites.favorites()[0].title == "tone_1khz"
    finally:
        if again.window is not None:
            again.window.close()
