"""Playlist dock widget.

A :class:`QDockWidget` that hosts a :class:`PlaylistPane` - the filter
box, the sort box and the list. Hosts are typically
:class:`MainWindow`; this widget only owns the dock chrome (title,
close behaviour, default size) and proxies the pane's signals out to
the host.

:class:`PlaylistWindow` is the standalone counterpart: a plain floating
window that hosts the same pane, used by the Skull Relic presentation
where the playlist lives outside the player.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDockWidget, QSizePolicy, QVBoxLayout, QWidget

from oldskul.playlist.model import Playlist

from .widgets import PlaylistPane, PlaylistView
from .window_chrome import set_dark_title_bar


class PlaylistDock(QDockWidget):
    """Dockable playlist window.

    Parameters
    ----------
    title
        Dock title (shown in the title bar).
    parent
        Qt parent (typically the MainWindow).
    """

    #: Proxy for the inner view's track_activated signal.
    track_activated = Signal(int)

    #: Proxy for the inner view's remove_requested signal.
    remove_requested = Signal(list)

    #: Proxy for the inner view's clear_requested signal.
    clear_requested = Signal()

    #: Proxy for the inner view's folder_requested signal.
    folder_requested = Signal(int)

    #: Proxy for the inner view's properties_requested signal.
    properties_requested = Signal(int)

    #: Proxy for the inner view's favorite_requested signal.
    favorite_requested = Signal(int)

    #: Proxy for the inner view's reorder_requested signal.
    reorder_requested = Signal(list)

    #: Proxy for the inner view's add_to_playlist_requested signal.
    add_to_playlist_requested = Signal(str)

    #: Proxy for the inner view's import_requested signal.
    import_requested = Signal(str)

    #: Emitted when the user chooses a different collection to show.
    collection_selected = Signal(str)

    #: Emitted when the user asks for a collection command.
    command_requested = Signal(str, object)

    #: Emitted when the user hides or closes the dock, so MainWindow
    #: can sync the View > Playlist menu checkstate.
    visibility_changed = Signal(bool)

    def __init__(
        self,
        title: str = "Playlist",
        parent: QWidget | None = None,
        theme=None,
    ) -> None:
        super().__init__(title, parent)
        self.setObjectName("playlistDock")
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.setFeatures(
            QDockWidget.DockWidgetMovable
            | QDockWidget.DockWidgetClosable
            | QDockWidget.DockWidgetFloatable
        )
        self.setMinimumWidth(240)

        self._pane = PlaylistPane(self, theme=theme)
        self.setWidget(self._pane)
        self._pane.track_activated.connect(self.track_activated)
        self._pane.remove_requested.connect(self.remove_requested)
        self._pane.clear_requested.connect(self.clear_requested)
        self._pane.folder_requested.connect(self.folder_requested)
        self._pane.properties_requested.connect(self.properties_requested)
        self._pane.favorite_requested.connect(self.favorite_requested)
        self._pane.reorder_requested.connect(self.reorder_requested)
        self._pane.add_to_playlist_requested.connect(
            self.add_to_playlist_requested
        )
        self._pane.import_requested.connect(self.import_requested)
        self._pane.collection_selected.connect(self.collection_selected)
        self._pane.command_requested.connect(self.command_requested)

        self.visibilityChanged.connect(self._on_visibility_changed)

    # ---- Public API ----------------------------------------------------

    def view(self) -> PlaylistView:
        return self._pane.view()

    def pane(self) -> PlaylistPane:
        """The pane: the filter, the sort and the list."""
        return self._pane

    def set_theme(self, theme) -> None:
        """Adopt a new theme. Used for live theme switching."""
        self._pane.set_theme(theme)

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """Ask for the dark title bar again, every time it is shown.

        The window may have been given a new native handle since it
        was last on the screen - a change of window flags makes one -
        and the attribute belongs to the handle.
        """
        super().showEvent(event)
        set_dark_title_bar(self)

    def set_playlist(self, playlist: Playlist) -> None:
        """Bind the underlying view to a Playlist."""
        self._pane.set_playlist(playlist)

    def set_favorites(self, favorites) -> None:
        """Show the favourites, so that a track can be marked."""
        self._pane.set_favorites(favorites)

    def set_collections(self, collections) -> None:
        """Show the collections, and the one that is being looked at."""
        self._pane.set_collections(collections)

    def refresh(self) -> None:
        """The collection may have changed; show it again."""
        self._pane.refresh()

    def playlist(self) -> Playlist | None:
        return self._pane.playlist()

    # ---- Internal ------------------------------------------------------

    def _on_visibility_changed(self, visible: bool) -> None:
        self.visibility_changed.emit(visible)


class PlaylistWindow(QWidget):
    """A standalone, floating playlist window.

    Used by the Skull Relic presentation, where the playlist has to
    live outside the player. It hosts the very same
    :class:`PlaylistPane` and binds the very same
    :class:`~oldskul.playlist.model.Playlist`, so the list is not
    rebuilt and its state survives being hidden and shown again.

    Parameters
    ----------
    title
        Window title.
    parent
        Optional Qt parent widget.
    theme
        Resolved theme, applied to the inner view.
    """

    #: Proxy for the inner view's track_activated signal.
    track_activated = Signal(int)

    #: Proxy for the inner view's remove_requested signal.
    remove_requested = Signal(list)

    #: Proxy for the inner view's clear_requested signal.
    clear_requested = Signal()

    #: Proxy for the inner view's folder_requested signal.
    folder_requested = Signal(int)

    #: Proxy for the inner view's properties_requested signal.
    properties_requested = Signal(int)

    #: Proxy for the inner view's favorite_requested signal.
    favorite_requested = Signal(int)

    #: Proxy for the inner view's reorder_requested signal.
    reorder_requested = Signal(list)

    #: Proxy for the inner view's add_to_playlist_requested signal.
    add_to_playlist_requested = Signal(str)

    #: Proxy for the inner view's import_requested signal.
    import_requested = Signal(str)

    #: Emitted when the user chooses a different collection to show.
    collection_selected = Signal(str)

    #: Emitted when the user asks for a collection command.
    command_requested = Signal(str, object)

    def __init__(
        self,
        title: str = "Playlist",
        parent: QWidget | None = None,
        theme=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setObjectName("playlistWindow")
        self.resize(320, 380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._pane = PlaylistPane(self, theme=theme)
        layout.addWidget(self._pane)
        # The title bar is Windows' own, in its dark colours.
        set_dark_title_bar(self)
        self._pane.track_activated.connect(self.track_activated)
        self._pane.remove_requested.connect(self.remove_requested)
        self._pane.clear_requested.connect(self.clear_requested)
        self._pane.folder_requested.connect(self.folder_requested)
        self._pane.properties_requested.connect(self.properties_requested)
        self._pane.favorite_requested.connect(self.favorite_requested)
        self._pane.reorder_requested.connect(self.reorder_requested)
        self._pane.add_to_playlist_requested.connect(
            self.add_to_playlist_requested
        )
        self._pane.import_requested.connect(self.import_requested)
        self._pane.collection_selected.connect(self.collection_selected)
        self._pane.command_requested.connect(self.command_requested)

    # ---- Public API ----------------------------------------------------

    def view(self) -> PlaylistView:
        return self._pane.view()

    def pane(self) -> PlaylistPane:
        """The pane: the filter, the sort and the list."""
        return self._pane

    def set_theme(self, theme) -> None:
        """Adopt a new theme. Used for live theme switching."""
        self._pane.set_theme(theme)

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """Ask for the dark title bar again, every time it is shown.

        The window may have been given a new native handle since it
        was last on the screen - a change of window flags makes one -
        and the attribute belongs to the handle.
        """
        super().showEvent(event)
        set_dark_title_bar(self)

    def set_playlist(self, playlist: Playlist) -> None:
        """Bind the underlying view to a Playlist."""
        self._pane.set_playlist(playlist)

    def set_favorites(self, favorites) -> None:
        """Show the favourites, so that a track can be marked."""
        self._pane.set_favorites(favorites)

    def set_collections(self, collections) -> None:
        """Show the collections, and the one that is being looked at."""
        self._pane.set_collections(collections)

    def refresh(self) -> None:
        """The collection may have changed; show it again."""
        self._pane.refresh()

    def playlist(self) -> Playlist | None:
        return self._pane.playlist()
