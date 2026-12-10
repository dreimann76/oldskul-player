"""Tests for the window chrome.

The title bars are Windows' own: the native dark-title-bar attribute
is asked for, and nothing is drawn.  The scrollbars are styled from
the theme's palette.

These tests are about the *asking* and the *styling*.  Whether
Windows gave the window a dark title bar is Windows' business - the
tests only check that the question was asked, and that a system which
cannot answer it is left alone.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from oldskul.ui.theme_manager import ThemeManager
from oldskul.ui.window_chrome import (
    DarkTitleBars,
    install_dark_title_bars,
    mix,
    scrollbar_style,
    set_dark_title_bar,
)


# ---- The dark title bar ----------------------------------------------------


def test_a_window_can_be_asked_for_a_dark_title_bar(qapp) -> None:
    """The question is asked, and it is answered with a yes or a no.

    On a system that has the attribute the answer is yes; on one that
    does not, it is no, and the window is left as it was.
    """
    widget = QWidget()
    assert isinstance(set_dark_title_bar(widget), bool)


def test_nothing_is_asked_of_nothing(qapp) -> None:
    assert set_dark_title_bar(None) is False


def test_the_filter_watches_for_windows_being_shown(qapp) -> None:
    """A message box makes its own window, and it is shown afterwards."""
    from PySide6.QtCore import QEvent, Qt

    watcher = DarkTitleBars()
    widget = QWidget()
    widget.setWindowFlags(Qt.WindowType.Window)
    asked = []
    watcher.set_dark_title_bar = asked.append  # type: ignore[attr-defined]

    event = QEvent(QEvent.Type.Show)
    watcher.eventFilter(widget, event)

    assert asked == [widget]


def test_the_filter_leaves_other_events_alone(qapp) -> None:
    from PySide6.QtCore import QEvent

    from PySide6.QtCore import Qt

    watcher = DarkTitleBars()
    widget = QWidget()
    widget.setWindowFlags(Qt.WindowType.Window)
    asked = []
    watcher.set_dark_title_bar = asked.append  # type: ignore[attr-defined]

    watcher.eventFilter(widget, QEvent(QEvent.Type.Close))

    assert asked == []


def test_the_filter_can_be_installed(qapp) -> None:
    watcher = install_dark_title_bars(qapp)
    if watcher is not None:
        assert isinstance(watcher, DarkTitleBars)


# ---- The scrollbars --------------------------------------------------------


def test_the_scrollbars_come_from_the_palette(qapp) -> None:
    """A charcoal track and a muted bronze thumb."""
    theme = ThemeManager().get("classic")
    style = scrollbar_style(theme)

    assert "QScrollBar:vertical" in style
    assert theme.colors.window_bg in style
    # The arrows are not drawn: they are the brightest thing on the
    # window, and a scrollbar does not need them.
    assert "QScrollBar::add-line" in style


def test_the_thumb_is_a_muted_bronze(qapp) -> None:
    """Darker than the accent, and warmer than the background."""
    theme = ThemeManager().get("classic")
    c = theme.colors
    thumb = mix(c.accent, c.panel_bg, 0.40)
    hover = mix(c.accent, c.panel_bg, 0.65)

    assert thumb != c.accent, "the thumb is the accent, not a muted one"
    assert thumb != c.panel_bg, "the thumb is the background"
    assert hover != thumb, "the thumb does not brighten on hover"

    def brightness(colour: str) -> int:
        return sum(int(colour[i:i + 2], 16) for i in (1, 3, 5))

    assert brightness(thumb) < brightness(c.accent)
    assert brightness(hover) > brightness(thumb)


def test_the_colours_are_mixed_the_right_way_round(qapp) -> None:
    assert mix("#ffb000", "#222222", 1.0) == "#ffb000"
    assert mix("#ffb000", "#222222", 0.0) == "#222222"
    assert mix("#ffffff", "#000000", 0.5) == "#808080"


def test_the_playlist_pane_styles_its_scrollbars(qapp) -> None:
    """The list's scrollbar is the player's, not the desktop's."""
    from oldskul.ui.widgets import PlaylistPane

    theme = ThemeManager().get("classic")
    pane = PlaylistPane(theme=theme)

    assert "QScrollBar" in pane.styleSheet()
    assert theme.colors.window_bg in pane.styleSheet()


# ---- The windows that ask --------------------------------------------------


def test_the_playlist_window_asks_for_a_dark_title_bar(qapp, monkeypatch) -> None:
    from oldskul.ui import playlist_window

    asked = []
    monkeypatch.setattr(
        playlist_window,
        "set_dark_title_bar",
        lambda widget: asked.append(widget) or True,
    )

    window = playlist_window.PlaylistWindow("Playlist")
    assert window in asked


def test_the_options_dialog_asks_for_a_dark_title_bar(qapp, monkeypatch) -> None:
    from oldskul.skull import options_dialog

    asked = []
    monkeypatch.setattr(
        options_dialog,
        "set_dark_title_bar",
        lambda widget: asked.append(widget) or True,
    )

    from oldskul.skull.awakened import RelicOptions

    dialog = options_dialog.RelicOptionsDialog(RelicOptions())
    assert dialog in asked


def test_always_on_top_asks_again(qapp, monkeypatch) -> None:
    """Changing the flag gives the window a new native handle.

    The dark title bar belongs to the handle, so it has to be asked
    for again - or the title bar goes back to being white.
    """
    from oldskul.ui import topmost

    asked = []
    monkeypatch.setattr(
        topmost, "set_dark_title_bar", lambda widget: asked.append(widget) or True
    )

    window = QWidget()
    topmost.set_topmost(window, True)

    assert asked == [window]


def test_the_options_dialog_is_the_players_own_colour(qapp) -> None:
    """A dark title bar needs a dark window to sit on."""
    from oldskul.skull.awakened import RelicOptions
    from oldskul.skull.options_dialog import RelicOptionsDialog

    theme = ThemeManager().get("classic")
    dialog = RelicOptionsDialog(RelicOptions(), theme=theme)

    assert theme.colors.window_bg in dialog.styleSheet()
