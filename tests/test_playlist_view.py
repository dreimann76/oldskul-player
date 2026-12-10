"""Tests for PlaylistModel + PlaylistView."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from oldskul.audio.player import Track
from oldskul.playlist.model import Playlist
from oldskul.ui.widgets import CurrentTrackRole, PlaylistModel, PlaylistView


def _track(title: str) -> Track:
    return Track(
        path=Path(f"/fake/{title}.mp3"),
        title=title,
        artist="" if title == "x" else f"artist of {title}",
        album="",
        duration=180.0,
        bitrate=192,
    )


def _playlist(*titles: str) -> Playlist:
    pl = Playlist()
    pl.extend(_track(t) for t in titles)
    return pl


def test_model_rowcount_matches_playlist(qapp) -> None:
    """rowCount is the playlist length."""
    pl = _playlist("a", "b", "c")
    m = PlaylistModel(pl)
    assert m.rowCount() == 3


def test_model_display_role_returns_title(qapp) -> None:
    """data(.., DisplayRole) yields the track title."""
    pl = _playlist("a", "b")
    m = PlaylistModel(pl)
    idx = m.index(1, 0)
    assert m.data(idx, Qt.DisplayRole) == "b"


def test_model_display_role_falls_back_to_filename(qapp) -> None:
    """Empty title falls back to the file stem."""
    pl = Playlist()
    pl.append(_track("x"))
    m = PlaylistModel(pl)
    assert m.data(m.index(0, 0), Qt.DisplayRole) == "x"


def test_model_current_role_for_current_row_only(qapp) -> None:
    """CurrentTrackRole is True only at playlist.current_index."""
    pl = _playlist("a", "b", "c")
    pl.set_current(1)
    m = PlaylistModel(pl)
    assert m.data(m.index(0, 0), CurrentTrackRole) is False
    assert m.data(m.index(1, 0), CurrentTrackRole) is True
    assert m.data(m.index(2, 0), CurrentTrackRole) is False


def test_model_tooltip_contains_artist(qapp) -> None:
    """data(.., ToolTipRole) returns 'artist - title'."""
    pl = _playlist("alpha")
    m = PlaylistModel(pl)
    tip = m.data(m.index(0, 0), Qt.ToolTipRole)
    assert "artist of alpha" in tip
    assert "alpha" in tip


def test_view_construction_with_playlist(qapp) -> None:
    """PlaylistView binds the model and exposes the playlist."""
    pl = _playlist("a", "b")
    view = PlaylistView()
    view.set_playlist(pl)

    assert view.playlist() is pl
    assert view.model() is not None
    assert view.model().rowCount() == 2


def test_view_double_click_emits_track_activated(qapp) -> None:
    """Double-clicking a row emits track_activated(row)."""
    pl = _playlist("a", "b", "c")
    view = PlaylistView()
    view.set_playlist(pl)

    received: list = []
    view.track_activated.connect(lambda row: received.append(row))

    view.doubleClicked.emit(view.model().index(2, 0))
    assert received == [2]


def test_view_notify_current_changed_moves_highlight(qapp) -> None:
    """notify_current_changed syncs the view's current row to the cursor."""
    pl = _playlist("a", "b", "c")
    pl.set_current(0)
    view = PlaylistView()
    view.set_playlist(pl)

    pl.set_current(2)
    view.notify_current_changed()

    assert view.currentIndex().row() == 2
