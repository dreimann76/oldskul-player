"""Tests for PlaylistDock."""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.audio.player import Track
from oldskul.playlist.model import Playlist
from oldskul.ui.playlist_window import PlaylistDock
from oldskul.ui.widgets import PlaylistPane
from oldskul.ui.widgets import PlaylistView


def _track(title: str) -> Track:
    return Track(
        path=Path(f"/fake/{title}.mp3"),
        title=title,
        artist="",
        album="",
        duration=180.0,
        bitrate=192,
    )


def test_dock_constructs_with_inner_view(qapp) -> None:
    """A fresh dock has a PlaylistView inside its pane.

    The dock's widget is the pane - the filter box, the sort box and
    the list - and the list itself is inside it.
    """
    dock = PlaylistDock()
    assert isinstance(dock.view(), PlaylistView)
    assert isinstance(dock.widget(), PlaylistPane)
    assert dock.pane().view() is dock.view()


def test_dock_binds_playlist_through_view(qapp) -> None:
    """set_playlist propagates to the inner view's model."""
    dock = PlaylistDock()
    pl = Playlist()
    pl.append(_track("a"))
    dock.set_playlist(pl)

    assert dock.playlist() is pl
    assert dock.view().playlist() is pl
    assert dock.view().model().rowCount() == 1


def test_dock_track_activated_is_proxied(qapp) -> None:
    """Inner-view double-click events flow through the dock signal."""
    dock = PlaylistDock()
    pl = Playlist()
    pl.extend(_track(t) for t in ("a", "b"))
    dock.set_playlist(pl)

    received: list = []
    dock.track_activated.connect(lambda row: received.append(row))

    view = dock.view()
    view.doubleClicked.emit(view.model().index(1, 0))
    assert received == [1]


def test_dock_visibility_signal(qapp) -> None:
    """Hiding/showing the dock emits visibility_changed(True/False)."""
    from PySide6.QtCore import Qt

    dock = PlaylistDock()
    received: list = []
    dock.visibility_changed.connect(lambda v: received.append(v))

    dock.show()
    qapp.processEvents()
    dock.hide()
    qapp.processEvents()

    # We don't pin exact sequence since Qt may add intermediate events,
    # but we should see at least one True and one False across the span.
    assert True in received
    assert False in received


def test_dock_default_allowed_areas(qapp) -> None:
    """Default allowed dock areas are Left + Right only."""
    from PySide6.QtCore import Qt

    dock = PlaylistDock()
    allowed = dock.allowedAreas()
    assert bool(allowed & Qt.LeftDockWidgetArea)
    assert bool(allowed & Qt.RightDockWidgetArea)
    assert not bool(allowed & Qt.TopDockWidgetArea)
    assert not bool(allowed & Qt.BottomDockWidgetArea)
