"""Themed playlist view widget.

A :class:`QListView` subclass that owns a
:class:`oldskul.playlist.model.Playlist` through a
:class:`PlaylistModel` and a :class:`PlaylistProxyModel`. Provides:

- Themable styling (current-row highlight via QSS ``::item:current``)
- ``track_activated(int)`` when the user double-clicks a row
- ``remove_requested(list)``, ``clear_requested()``,
  ``folder_requested(int)`` and ``properties_requested(int)`` for the
  things that can be done to a track
- ``set_playlist(playlist)`` to bind the underlying playlist
- ``reorder_requested(list)`` when a row is dragged into a new place

The rows the view shows are the *proxy's* rows - the list may be
filtered and sorted, and the order the music plays in is the order the
playlist holds. Every signal this widget emits therefore carries a
row in the **playlist**, not a row on the screen: the view translates
before it speaks, so nothing downstream has to know that the list can
be sorted.

**Dragging a row into a new place** is only possible when the list is
showing the collection's own order - not sorted, and not filtered.
Reordering a sorted list would mean reordering something that is not
the collection.  A file dragged in from the desktop is not a reorder at
all: it carries a different kind of information, and the view lets it
past to whoever handles files.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QMimeData, QModelIndex, Qt, Signal
from PySide6.QtGui import QDrag, QKeyEvent
from PySide6.QtWidgets import QAbstractItemView, QListView, QMenu, QSizePolicy

from oldskul.playlist.model import Playlist
from oldskul.ui.collections import KIND_FAVORITES, KIND_PLAYLIST
from oldskul.ui.theme_manager import ThemeManager

from .playlist_model import (
    CurrentTrackRole,
    PlaylistModel,
    PlaylistProxyModel,
)

#: What a reorder drag carries.  A file dragged in from the desktop
#: carries something else entirely, and the two are never confused.
REORDER_MIME = "application/x-oldskul-playlist-rows"


class PlaylistView(QListView):
    """Themed list view for the playlist."""

    #: Emitted when the user double-clicks a row. Argument is the row
    #: in the playlist.
    track_activated = Signal(int)

    #: Emitted when the user asks for tracks to be removed. Argument is
    #: the list of rows in the playlist.
    remove_requested = Signal(list)

    #: Emitted when the user asks for the playlist to be cleared.
    clear_requested = Signal()

    #: Emitted when the user asks for a track's folder to be opened.
    folder_requested = Signal(int)

    #: Emitted when the user asks for a track's properties.
    properties_requested = Signal(int)

    #: Emitted when the user asks for a track to be marked as a
    #: favourite, or unmarked. Argument is the row in the playlist.
    favorite_requested = Signal(int)

    #: Emitted when the user drags rows into a new order. Argument is
    #: the playlist's own rows, in the order they should now be in.
    reorder_requested = Signal(list)

    #: Emitted when the user asks for the selected tracks to be put
    #: into a playlist. Argument is the playlist's id.
    add_to_playlist_requested = Signal(str)

    def __init__(self, parent=None, theme=None, theme_manager=None) -> None:
        super().__init__(parent)
        self._playlist: Playlist | None = None
        self._model: PlaylistModel | None = None
        self._proxy: PlaylistProxyModel | None = None
        self._favorites = None
        # The browser, when the list is showing a collection.  It says
        # which collection is being shown, which is what the menu
        # needs to know.
        self._browser = None
        self._theme = theme
        self._theme_manager = theme_manager or ThemeManager()
        # Whether the rows may be dragged into a new order.  It is only
        # true when the list is showing the collection's own order.
        self._reorderable = False
        # The colour of the row that is playing.  The model is made
        # afresh whenever the list is bound to a playlist, so the
        # colour is kept here and handed over each time.
        self._current_colour = ""

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QListView.ExtendedSelection)
        self.setEditTriggers(QListView.NoEditTriggers)
        self.setAlternatingRowColors(False)

        # Dragging a row into a new place.  The view handles only its
        # own drags; a file dragged in from the desktop is passed on to
        # whoever handles files.
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDefaultDropAction(Qt.MoveAction)

        # Built-in current-row highlight. The model exposes CurrentTrackRole
        # so the view's selection/highlight can reflect playlist.current_index.
        self.setCurrentIndex(QModelIndex())

        self.doubleClicked.connect(self._on_double_clicked)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)

        self._apply_style()

    # ---- Theme -----------------------------------------------------------

    def set_theme(self, theme) -> None:
        """Adopt a new theme and restyle. Used for live theme switching."""
        self._theme = theme
        self._apply_style()

    def _apply_style(self) -> None:
        """Style the view from the theme's palette.

        Every colour comes from the theme - nothing here is hard-coded,
        so a skin restyles the playlist without touching this widget.
        """
        theme = self._theme
        if theme is None:
            self.setStyleSheet("")
            return

        c = theme.colors
        # The row that is playing is drawn in the accent colour.
        self._current_colour = c.accent
        if self._model is not None:
            self._model.set_current_colour(self._current_colour)
        selection_bg = c.selection_bg or c.accent
        selection_fg = c.selection_fg or c.window_bg
        style = (
            f"QListView {{ background: transparent; color: {c.text_primary}; "
            f"selection-background-color: {selection_bg}; "
            f"selection-color: {selection_fg}; "
            f"border: 1px solid {c.border}; }}"
            f"QListView::item {{ padding: 3px 6px; }}"
            f"QListView::item:selected {{ background: {selection_bg}; "
            f"color: {selection_fg}; }}"
            f"QListView::item:hover {{ background: {c.button_hover_bg}; }}"
        )

        # A skin may frame the list with a 9-sliced graphic. The corners
        # are cut from the source at `frame_slice` pixels and the edges
        # are stretched, so a square source fits any shape.
        frame_url = self._theme_manager.playlist_frame_url(theme)
        if frame_url:
            cut = theme.widgets.playlist.frame_slice
            style = (
                f"QListView {{ background: transparent; color: {c.text_primary}; "
                f"selection-background-color: {selection_bg}; "
                f"selection-color: {selection_fg}; "
                f"border: {cut}px solid transparent; "
                f"border-image: url({frame_url}) {cut} stretch; }}"
                f"QListView::item {{ padding: 3px 6px; }}"
                f"QListView::item:selected {{ background: {selection_bg}; "
                f"color: {selection_fg}; }}"
                f"QListView::item:hover {{ background: {c.button_hover_bg}; }}"
            )

        self.setStyleSheet(style)

    # ---- Playlist binding ----------------------------------------------

    def set_playlist(self, playlist: Playlist) -> None:
        """Bind the view to a Playlist. Replaces any prior model."""
        self._playlist = playlist
        self._model = PlaylistModel(
            playlist, parent=self, favorites=self._favorites
        )
        if self._current_colour:
            self._model.set_current_colour(self._current_colour)
        self._proxy = PlaylistProxyModel(self)
        self._proxy.setSourceModel(self._model)
        self.setModel(self._proxy)
        self._sync_current_row()

    def set_favorites(self, favorites) -> None:
        """Show the favourites, so that a track can be marked.

        The list asks the collection rather than keeping a copy of it,
        so a track marked anywhere in the player - the Skull Relic's
        heart, say - is marked here as well.
        """
        self._favorites = favorites
        if self._model is not None:
            self._model.set_favorites(favorites)

    def favorites(self):
        """The favourites, when the list is showing them."""
        return self._favorites

    def set_browser(self, browser) -> None:
        """Tell the list which collection it is showing.

        The browser is what says whether the list is showing the
        queue, the favourites or one of the user's own playlists, and
        the menu needs to know.
        """
        self._browser = browser

    def browser(self):
        """The browser, when the list has one."""
        return self._browser

    def refresh_favorites(self) -> None:
        """Repaint the rows whose marking may have changed."""
        if self._model is not None:
            self._model.refresh_favorites()

    def set_current_path(self, path) -> None:
        """Say which file is playing.

        The queue has a cursor of its own, but a saved collection does
        not - so the row holding the file that is playing is the one
        that is shown as current.
        """
        if self._model is not None:
            self._model.set_current_path(path)
        self._sync_current_row()

    def set_reorderable(self, reorderable: bool) -> None:
        """Whether the rows may be dragged into a new order.

        It is only true when the list is showing the collection's own
        order: a sorted or filtered list is not the collection, and
        dragging one about would reorder something that is not there.
        """
        self._reorderable = bool(reorderable)
        self.setDragEnabled(self._reorderable)

    def is_reorderable(self) -> bool:
        """Whether the rows may be dragged into a new order."""
        return self._reorderable

    def is_favorite(self, row: int) -> bool:
        """Whether the track at a row is a favourite."""
        track = self.track_at(row)
        if track is None or self._favorites is None:
            return False
        return bool(self._favorites.is_favorite(track.path))

    def playlist(self) -> Playlist | None:
        return self._playlist

    def proxy(self) -> PlaylistProxyModel | None:
        """The proxy: the list as it is shown."""
        return self._proxy

    def sync(self) -> None:
        """Bring the model up to date with the playlist."""
        if self._model is not None:
            self._model.sync()
        self._sync_current_row()

    def notify_current_changed(self) -> None:
        """Forwarded from Playlist (or PlaylistModel) when the cursor moves."""
        if self._model is not None:
            self._model.notify_current_changed()
        self._sync_current_row()

    # ---- The rows --------------------------------------------------------

    def selected_rows(self) -> list:
        """The rows of the selection, in the playlist's own numbering."""
        if self._proxy is None:
            return []
        rows = []
        for index in self.selectionModel().selectedRows():
            source = self._proxy.mapToSource(index)
            if source.isValid():
                rows.append(source.row())
        return rows

    def current_playlist_row(self) -> int:
        """The row the cursor is on, in the playlist's own numbering."""
        if self._proxy is None:
            return -1
        index = self._proxy.mapToSource(self.currentIndex())
        return index.row() if index.isValid() else -1

    def track_at(self, row: int):
        """The track at a row of the playlist, if there is one."""
        if self._playlist is None or not (0 <= row < len(self._playlist)):
            return None
        return self._playlist[row]

    # ---- Internal ------------------------------------------------------

    def _sync_current_row(self) -> None:
        """Move the view's currentIndex to the row that is current.

        For the queue that is the queue's own cursor; for a saved
        collection it is the row holding the file that is playing.
        """
        if self._playlist is None or self._model is None:
            return
        row = self._model.current_row()
        if row < 0:
            self.setCurrentIndex(QModelIndex())
            return
        source = self._model.index(row, 0)
        self.setCurrentIndex(self._proxy.mapFromSource(source))

    def _on_double_clicked(self, index: QModelIndex) -> None:
        row = self._source_row(index)
        if row is not None:
            self.track_activated.emit(row)

    def _source_row(self, index: QModelIndex):
        """The playlist row behind a row on the screen."""
        if self._proxy is None or not index.isValid():
            return None
        source = self._proxy.mapToSource(index)
        return source.row() if source.isValid() else None

    # ---- Dragging rows into a new order ---------------------------------

    def _can_reorder(self, mime) -> bool:
        """Whether this drag is one of ours, and may be reordered."""
        return bool(
            self._reorderable
            and mime is not None
            and mime.hasFormat(REORDER_MIME)
        )

    def _selected_proxy_rows(self) -> list[int]:
        """The selected rows, in the list's own numbering."""
        if self._proxy is None:
            return []
        rows = [
            index.row()
            for index in self.selectionModel().selectedRows()
            if index.isValid()
        ]
        return sorted(rows)

    def startDrag(self, supported_actions) -> None:  # noqa: N802 (Qt API)
        """Start dragging the selected rows into a new order."""
        if not self._reorderable or self._proxy is None:
            return
        rows = self._selected_proxy_rows()
        if not rows:
            return
        mime = QMimeData()
        mime.setData(
            REORDER_MIME,
            ",".join(str(row) for row in rows).encode("utf-8"),
        )
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.MoveAction)

    def dragEnterEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if self._can_reorder(event.mimeData()):
            event.acceptProposedAction()
        else:
            # Not ours.  A file dragged in from the desktop is not a
            # reorder, and it is passed on to whoever handles files.
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if self._can_reorder(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if not self._can_reorder(event.mimeData()):
            event.ignore()
            return
        rows = self._dragged_rows(event.mimeData())
        if not rows:
            event.ignore()
            return
        target = self._drop_position(event.position().toPoint())
        order = self._new_order(rows, target)
        self.reorder_requested.emit(self._to_source_rows(order))
        event.acceptProposedAction()

    def _dragged_rows(self, mime) -> list[int]:
        """The rows the drag carries."""
        try:
            text = bytes(mime.data(REORDER_MIME)).decode("utf-8")
        except Exception:  # pragma: no cover - defensive
            return []
        rows = []
        for part in text.split(","):
            part = part.strip()
            if not part:
                continue
            try:
                rows.append(int(part))
            except ValueError:
                return []
        return rows

    def _drop_position(self, pos) -> int:
        """Where the dropped rows would go, as an index into the list."""
        count = self._proxy.rowCount() if self._proxy is not None else 0
        index = self.indexAt(pos)
        if not index.isValid():
            return count
        row = index.row()
        rect = self.visualRect(index)
        if pos.y() > rect.center().y():
            return row + 1
        return row

    def _new_order(self, moving: list[int], insert_at: int) -> list[int]:
        """The rows in the order they would be in after the drop."""
        count = self._proxy.rowCount() if self._proxy is not None else 0
        current = list(range(count))
        moving = sorted(set(moving))
        remaining = [row for row in current if row not in moving]
        # Where the moved rows go, counted without them.
        before = [row for row in current[:insert_at] if row not in moving]
        at = len(before)
        remaining[at:at] = moving
        return remaining

    def _to_source_rows(self, proxy_rows) -> list[int]:
        """The rows in the list's numbering, in the playlist's numbering."""
        if self._proxy is None:
            return []
        rows = []
        for proxy_row in proxy_rows:
            index = self._proxy.index(proxy_row, 0)
            source = self._proxy.mapToSource(index)
            if not source.isValid():
                return []
            rows.append(source.row())
        return rows

    # ---- The context menu ------------------------------------------------

    def _on_context_menu(self, position) -> None:
        """The menu of things that can be done to the playlist."""
        menu = self._build_context_menu(position)
        menu.exec(self.viewport().mapToGlobal(position))

    def _build_context_menu(self, position) -> QMenu:
        """The menu of things that can be done to the playlist.

        It is built apart from being shown, so that what it offers can
        be looked at without a menu opening on the screen.
        """
        menu = QMenu(self)
        index = self.indexAt(position)
        row = self._source_row(index)
        collection = self._collection()

        # The menu is about the row under the pointer.  The keyboard
        # cursor may well be somewhere else - the user may have
        # right-clicked a row without clicking it - and the thing they
        # asked for is the thing they pointed at.
        play = menu.addAction("Play")
        play.setEnabled(row is not None)
        play.triggered.connect(
            lambda _checked=False, r=row: self._play_row(r)
        )

        remove = menu.addAction(self._remove_label(collection))
        remove.setEnabled(bool(self.selected_rows()))
        remove.triggered.connect(self._remove_selected)

        if self._favorites is not None:
            # The menu says what the click will do: a track that is
            # already a favourite is unmarked, and one that is not is
            # marked.
            marked = row is not None and self.is_favorite(row)
            favorite = menu.addAction(
                "Remove from Favorites" if marked else "Add to Favorites"
            )
            favorite.setEnabled(row is not None)
            favorite.triggered.connect(
                lambda _checked=False, r=row: self._toggle_favorite(r)
            )

        if self._browser is not None:
            saved = [
                ref
                for ref in self._browser.collections()
                if ref.kind == KIND_PLAYLIST
            ]
            if saved:
                sub = menu.addMenu("Add to playlist…")
                for ref in saved:
                    action = sub.addAction(ref.name)
                    action.triggered.connect(
                        lambda _checked=False, k=ref.key:
                        self.add_to_playlist_requested.emit(k)
                    )

        folder = menu.addAction("Open containing folder")
        folder.setEnabled(row is not None)
        folder.triggered.connect(
            lambda _checked=False, r=row: self._open_folder(r)
        )

        properties = menu.addAction("Properties…")
        properties.setEnabled(row is not None)
        properties.triggered.connect(
            lambda _checked=False, r=row: self._show_properties(r)
        )

        menu.addSeparator()
        clear = menu.addAction(self._clear_label(collection))
        clear.setEnabled(collection is None or collection.can_be_emptied)
        clear.triggered.connect(self.clear_requested.emit)

        return menu

    def _collection(self):
        """The collection being shown, when the view knows."""
        if self._browser is None:
            return None
        return self._browser.current()

    def _remove_label(self, collection) -> str:
        """What the menu calls taking the tracks out.

        It names the collection, so that there is never any doubt
        which one the command is about.
        """
        if collection is None:
            return "Remove from the playlist"
        if collection.kind == KIND_FAVORITES:
            return "Remove from Favorites"
        return "Remove from %s" % collection.name

    def _clear_label(self, collection) -> str:
        """What the menu calls emptying the collection."""
        if collection is None:
            return "Clear the playlist"
        return "Clear %s" % collection.name

    def _play_row(self, row: int = -1) -> None:
        """Play a track of the list."""
        row = self._row_or_current(row)
        if row >= 0:
            self.track_activated.emit(row)

    def _remove_selected(self) -> None:
        rows = self.selected_rows()
        if rows:
            self.remove_requested.emit(rows)

    def _toggle_favorite(self, row: int) -> None:
        """Ask for a track to be marked as a favourite, or unmarked."""
        if row >= 0:
            self.favorite_requested.emit(row)

    def _open_folder(self, row: int = -1) -> None:
        """Open the folder a track is in."""
        row = self._row_or_current(row)
        if row >= 0:
            self.folder_requested.emit(row)

    def _show_properties(self, row: int = -1) -> None:
        """Say what is known about a track."""
        row = self._row_or_current(row)
        if row >= 0:
            self.properties_requested.emit(row)

    def _row_or_current(self, row: int) -> int:
        """The row given, or the one the keyboard cursor is on.

        The context menu is about the row under the pointer, but the
        keyboard may ask for the same things, and then the cursor is
        the row that is meant.
        """
        if row is not None and row >= 0:
            return row
        return self.current_playlist_row()

    # ---- Qt event hooks ------------------------------------------------

    def event(self, event) -> bool:
        """Claim the keys the list uses, so the window's shortcuts do not.

        The window's shortcuts are application-wide, which means they
        would take Up and Down away from the list - the volume would
        change while the user was trying to move the selection. A
        widget that accepts the shortcut override keeps the key.
        """
        if event.type() == QEvent.Type.ShortcutOverride:
            key = event.key()
            if key in (
                Qt.Key_Up,
                Qt.Key_Down,
                Qt.Key_PageUp,
                Qt.Key_PageDown,
                Qt.Key_Home,
                Qt.Key_End,
            ):
                event.accept()
                return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 (Qt API)
        """Delete removes the selection, Enter plays it."""
        key = event.key()
        if key == Qt.Key_Delete:
            self._remove_selected()
            event.accept()
            return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self._play_row()
            event.accept()
            return
        super().keyPressEvent(event)

    def dataChanged(self, topLeft, bottomRight, roles=[]) -> None:  # noqa: N802 (Qt API)
        # Keep the QListView's current-row highlight in sync with the
        # model's CurrentTrackRole updates.
        super().dataChanged(topLeft, bottomRight, roles)
        if (
            roles
            and CurrentTrackRole in roles
            and self._playlist is not None
            and 0 <= self._playlist.current_index < len(self._playlist)
        ):
            self._sync_current_row()

    CurrentTrackRole: int = CurrentTrackRole  # re-export for tests if needed
