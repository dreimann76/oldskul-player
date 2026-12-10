"""The playlist, with the tools for finding and ordering it.

A filter box, a sort box and the list itself. The filter and the sort
change only the *view* of the playlist: the music plays in the order
the playlist holds, whatever the list is showing.

Above them is the **collection selector**: the queue, the favourites,
and the user's own playlists.  Choosing one changes what the list
shows and nothing else - the queue is not touched and the music does
not stop.  Beside it is a button that opens the commands for the
collection being shown, and one that grows the collection being shown:
files and folders go into it, and a new playlist can be made from it.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from oldskul.playlist.model import Playlist
from oldskul.ui.collections import (
    COMMAND_CLEAR,
    COMMAND_DELETE_PLAYLIST,
    COMMAND_EXPORT_M3U,
    COMMAND_IMPORT_M3U,
    COMMAND_NEW_PLAYLIST,
    COMMAND_PLAY_COLLECTION,
    COMMAND_REMOVE_DUPLICATES,
    COMMAND_RENAME_PLAYLIST,
    KIND_FAVORITES,
    Collections,
)
from oldskul.ui.icons import add_icon, menu_icon, play_icon
from oldskul.ui.theme_manager import ThemeManager
from oldskul.ui.window_chrome import scrollbar_style

from .playlist_model import PlaylistProxyModel
from .playlist_view import PlaylistView


class PlaylistPane(QWidget):
    """A filter box, a sort box and the playlist.

    The pane is what both presentations show: the conventional window's
    playlist dock and the Skull Relic's floating playlist window.
    """

    #: Proxies of the view's signals.
    track_activated = Signal(int)
    remove_requested = Signal(list)
    clear_requested = Signal()
    folder_requested = Signal(int)
    properties_requested = Signal(int)
    favorite_requested = Signal(int)
    reorder_requested = Signal(list)
    add_to_playlist_requested = Signal(str)

    #: Emitted when the user asks for files or a folder to be brought
    #: into the collection being shown.  The argument is what was
    #: asked for: "files" or "folder".
    import_requested = Signal(str)

    #: Emitted when the user chooses a different collection to show.
    #: Argument is the collection's key.
    collection_selected = Signal(str)

    #: Emitted when the user asks for a command to be carried out.
    #: Arguments are the command's name and its argument, if it has one.
    command_requested = Signal(str, object)

    def __init__(self, parent=None, theme=None, theme_manager=None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._theme_manager = theme_manager or ThemeManager()
        self._collections: Collections | None = None
        self._descending = False
        # The collection the list is bound to, so that a change of
        # collection can be told from a change of contents.
        self._bound_key: str = ""

        # Which collection is being shown.
        self._selector = QComboBox(self)
        self._selector.setToolTip("The collection being shown")
        self._selector.currentIndexChanged.connect(self._on_collection_changed)

        # The quick way to start the collection being shown.  Choosing a
        # collection and pressing this is two clicks, and the music
        # starts - which is what the user is after when they are
        # looking at the favorites and want to hear them.
        self._play = QToolButton(self)
        self._play.setIcon(play_icon())
        self._play.setToolTip("Play this collection")
        self._play.clicked.connect(self._on_play_clicked)

        # The commands for the collection being shown.
        self._commands = QToolButton(self)
        self._commands.setIcon(menu_icon())
        self._commands.setToolTip("Playlist commands")
        self._commands.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._commands.setMenu(QMenu(self))

        # The button that grows the collection being shown.  It sits
        # beside the selector, so that the collection that is on screen
        # is the one that is being added to.
        self._add = QToolButton(self)
        self._add.setIcon(add_icon())
        self._add.setToolTip("Add to this collection")
        self._add.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._add.setMenu(QMenu(self))

        self._filter = QLineEdit(self)
        self._filter.setPlaceholderText("Search title, artist or file")
        self._filter.setClearButtonEnabled(True)

        self._sort = QComboBox(self)
        for key in PlaylistProxyModel.SORTS:
            self._sort.addItem(PlaylistProxyModel.SORT_LABELS[key], key)

        self._direction = QToolButton(self)
        self._direction.setText("▲")
        self._direction.setToolTip("Reverse the order")
        self._direction.setAutoRaise(True)

        selector_row = QHBoxLayout()
        selector_row.setContentsMargins(0, 0, 0, 0)
        selector_row.setSpacing(4)
        selector_row.addWidget(self._selector, 1)
        selector_row.addWidget(self._add)
        selector_row.addWidget(self._play)
        selector_row.addWidget(self._commands)

        tools = QHBoxLayout()
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(4)
        tools.addWidget(self._filter, 1)
        tools.addWidget(self._sort)
        tools.addWidget(self._direction)

        self._view = PlaylistView(
            self, theme=theme, theme_manager=self._theme_manager
        )

        # What the player has to say about the playlist.  It is only
        # shown when there is something to say.
        self._status = QLabel("", self)
        self._status.setObjectName("playlistStatus")
        self._status.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(selector_row)
        layout.addLayout(tools)
        layout.addWidget(self._view, 1)
        layout.addWidget(self._status)

        self._filter.textChanged.connect(self._on_filter_changed)
        self._sort.currentIndexChanged.connect(self._on_sort_changed)
        self._direction.clicked.connect(self._on_direction_clicked)

        self._view.track_activated.connect(self.track_activated)
        self._view.remove_requested.connect(self.remove_requested)
        self._view.clear_requested.connect(self.clear_requested)
        self._view.folder_requested.connect(self.folder_requested)
        self._view.properties_requested.connect(self.properties_requested)
        self._view.favorite_requested.connect(self.favorite_requested)
        self._view.reorder_requested.connect(self.reorder_requested)
        self._view.add_to_playlist_requested.connect(
            self.add_to_playlist_requested
        )

        # The pane draws its own background from the theme's
        # stylesheet.  A plain widget needs to be told to do that, or
        # the stylesheet's background is ignored and the pane is
        # whatever the desktop's palette says - which is not the
        # colour the list's text is drawn in.
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._apply_style()
        self._update_add_menu()

    # ---- Public API ------------------------------------------------------

    def view(self) -> PlaylistView:
        """The list itself."""
        return self._view

    def filter_text(self) -> str:
        """What has been typed into the filter box."""
        return self._filter.text()

    def set_filter_text(self, text: str) -> None:
        """Type into the filter box, as if the user had."""
        self._filter.setText(text)

    def sort_key(self) -> str:
        """How the list is sorted."""
        proxy = self._view.proxy()
        return proxy.sort_key() if proxy is not None else "playlist"

    def set_sort_key(self, key: str) -> None:
        """How the list is sorted."""
        index = self._sort.findData(key)
        if index >= 0:
            self._sort.setCurrentIndex(index)

    def set_theme(self, theme) -> None:
        """Adopt a new theme and restyle."""
        self._theme = theme
        self._view.set_theme(theme)
        self._apply_style()

    def set_playlist(self, playlist: Playlist) -> None:
        """Bind the list to a playlist."""
        self._view.set_playlist(playlist)

    def playlist(self) -> Playlist | None:
        """The list the playlist is bound to."""
        return self._view.playlist()

    def set_favorites(self, favorites) -> None:
        """Show the favourites, so that a track can be marked."""
        self._view.set_favorites(favorites)

    # ---- The collections --------------------------------------------------

    def set_collections(self, collections: Collections) -> None:
        """Show the collections, and the one that is being looked at."""
        self._collections = collections
        self._view.set_browser(collections.browser)
        self._view.set_favorites(collections.favorites)
        self.show_collection()

    def collections(self) -> Collections | None:
        """The collections, when the pane has them."""
        return self._collections

    def browser(self):
        """The browser, when the pane has one."""
        if self._collections is None:
            return None
        return self._collections.browser

    def selected_collection(self) -> str:
        """The key of the collection being shown."""
        browser = self.browser()
        if browser is None:
            return ""
        return browser.current().key

    def selector(self) -> QComboBox:
        """The box that chooses which collection is shown."""
        return self._selector

    def command_menu(self) -> QMenu:
        """The menu of commands for the collection being shown."""
        return self._commands.menu()

    def command_button(self) -> QToolButton:
        """The button that opens the commands for the collection."""
        return self._commands

    def play_button(self) -> QToolButton:
        """The button that starts the collection being shown."""
        return self._play

    def add_button(self) -> QToolButton:
        """The button that grows the collection being shown."""
        return self._add

    def add_menu(self) -> QMenu:
        """The menu of the button that grows the collection."""
        return self._add.menu()

    def set_status(self, text: str) -> None:
        """Say something in the pane's status line.

        An empty text says nothing, and the line goes away.
        """
        text = str(text or "")
        self._status.setText(text)
        self._status.setVisible(bool(text))
        self._status.setToolTip(text)

    def status_text(self) -> str:
        """What the pane's status line is saying."""
        return self._status.text()

    def collection_names(self) -> list[str]:
        """The collections the selector offers, in order."""
        return [
            self._selector.itemText(index)
            for index in range(self._selector.count())
        ]

    def show_collection(self) -> None:
        """Show the collection that is being looked at.

        The list is bound to it, and the selector says which one it is.
        """
        browser = self.browser()
        if browser is None:
            return
        ref = browser.current()

        self._fill_selector(browser, ref)
        self._view.set_playlist(browser.display_playlist())
        self._bound_key = ref.key

        # The filter and the sort are the user's, and they survive a
        # change of collection: the list is showing something else,
        # but the user is still looking for the same thing in it.
        proxy = self._view.proxy()
        if proxy is not None:
            proxy.set_filter_text(self._filter.text())
            proxy.set_sort_key(self._sort.currentData() or "playlist")
            proxy.set_descending(self._descending)

        self._show_current()
        self._update_reorderable()
        self._update_commands()
        self._update_play_button()
        self._update_play_tooltip()
        self._update_add_menu()

    def refresh(self) -> None:
        """The collection may have changed; show it again.

        The list is not rebuilt: it is brought up to date, so that the
        selection and the scroll are where the user left them.
        """
        browser = self.browser()
        if browser is None:
            return
        browser.refresh()
        ref = browser.current()

        # A different collection is now being looked at, so the list
        # has to be bound to it - not merely brought up to date, or it
        # would go on showing the old collection's tracks.
        if self._bound_key != ref.key:
            self.show_collection()
            return

        self._fill_selector(browser, ref)
        self._view.sync()
        self._show_current()
        self._update_reorderable()
        self._update_commands()
        self._update_play_button()
        self._update_play_tooltip()
        self._update_add_menu()

    def _fill_selector(self, browser, ref) -> None:
        """Put the collections in the selector, and say which is shown."""
        self._selector.blockSignals(True)
        self._selector.clear()
        for item in browser.collections():
            self._selector.addItem(item.name, item.key)
        index = self._selector.findData(ref.key)
        if index >= 0:
            self._selector.setCurrentIndex(index)
        self._selector.blockSignals(False)

    def _show_current(self) -> None:
        """Show which row is the one that is playing.

        A saved collection has no cursor of its own, so the row that is
        current is the one holding the file that is playing.
        """
        browser = self.browser()
        if browser is None:
            return
        if browser.is_now_playing():
            self._view.set_current_path(None)
        else:
            self._view.set_current_path(browser.current_path())

    def _update_commands(self) -> None:
        """Build the menu of commands for the collection being shown."""
        menu = self._commands.menu()
        if menu is None:  # pragma: no cover - defensive
            return
        menu.clear()
        browser = self.browser()
        if browser is None:
            return
        ref = browser.current()

        self._add_command(
            menu, "New playlist…", COMMAND_NEW_PLAYLIST, always=True
        )
        self._add_command(
            menu,
            "Rename playlist…",
            COMMAND_RENAME_PLAYLIST,
            enabled=ref.can_be_renamed,
        )
        self._add_command(
            menu,
            "Delete playlist…",
            COMMAND_DELETE_PLAYLIST,
            enabled=ref.can_be_deleted,
        )
        menu.addSeparator()
        self._add_command(
            menu,
            "Clear %s" % ref.name,
            COMMAND_CLEAR,
            enabled=ref.can_be_emptied,
        )
        self._add_command(
            menu,
            "Remove duplicate tracks",
            COMMAND_REMOVE_DUPLICATES,
            enabled=browser.duplicate_count() > 0,
        )
        self._add_command(
            menu,
            "Play %s" % ref.name,
            COMMAND_PLAY_COLLECTION,
            enabled=not browser.is_now_playing(),
        )
        menu.addSeparator()
        self._add_command(menu, "Import M3U as playlist…", COMMAND_IMPORT_M3U)
        self._add_command(
            menu,
            "Export %s as M3U…" % ref.name,
            COMMAND_EXPORT_M3U,
            enabled=bool(browser.tracks()),
        )

    def _update_play_button(self) -> None:
        """The quick way to start the collection.

        It is for a collection that is not the queue: the queue is
        already what is playing.
        """
        browser = self.browser()
        self._play.setEnabled(
            browser is not None and not browser.is_now_playing()
        )

    def _update_add_menu(self) -> None:
        """Build the menu of the button that grows the collection.

        Files and folders go into the collection being shown, so they
        are not offered while the favorites are being shown: those are
        marks put on tracks, and there is no list to add to.
        """
        menu = self._add.menu()
        if menu is None:  # pragma: no cover - defensive
            return
        menu.clear()

        browser = self.browser()
        can_add = browser is None or browser.current().kind != KIND_FAVORITES
        if can_add:
            self._add.setToolTip("Add to this collection")
        else:
            self._add.setToolTip(
                "The favorites are marks on tracks, not a list - "
                "open a playlist to add to it"
            )
        self._add.setEnabled(can_add)

        files = menu.addAction("Add files…")
        files.setEnabled(can_add)
        files.triggered.connect(lambda: self.import_requested.emit("files"))

        folder = menu.addAction("Add folder…")
        folder.setEnabled(can_add)
        folder.triggered.connect(lambda: self.import_requested.emit("folder"))

        menu.addSeparator()

        made = menu.addAction("New playlist…")
        made.triggered.connect(
            lambda: self.command_requested.emit(COMMAND_NEW_PLAYLIST, None)
        )

    def _on_play_clicked(self) -> None:
        """Start the collection being looked at.

        What the button does is worked out here, at the moment it is
        pressed, rather than from a state remembered earlier - so that
        it cannot be out of step with what is being looked at.
        """
        browser = self.browser()
        if browser is None or browser.is_now_playing():
            return
        self.command_requested.emit(COMMAND_PLAY_COLLECTION, None)

    def _update_play_tooltip(self) -> None:
        """Say which collection the play button will play."""
        browser = self.browser()
        if browser is None:
            return
        self._play.setToolTip("Play %s" % browser.current().name)

    def _add_command(
        self, menu: QMenu, label: str, command: str, *, enabled=True,
        always=False,
    ) -> None:
        """Add a command to the menu."""
        action = menu.addAction(label)
        action.setEnabled(bool(enabled) or always)
        action.triggered.connect(
            lambda _checked=False, c=command: self.command_requested.emit(c, None)
        )

    # ---- The list's own order ---------------------------------------------

    def _update_reorderable(self) -> None:
        """Whether the rows may be dragged into a new order.

        Only the collection's own order can be rearranged: a sorted or
        filtered list is not the collection.
        """
        browser = self.browser()
        if browser is None:
            self._view.set_reorderable(False)
            return
        native = (
            (self._sort.currentData() or "playlist") == "playlist"
            and not self._filter.text().strip()
        )
        self._view.set_reorderable(
            native and browser.current().can_be_reordered
        )

    def is_reorderable(self) -> bool:
        """Whether the rows may be dragged into a new order."""
        return self._view.is_reorderable()

    # ---- Internal --------------------------------------------------------

    def _on_collection_changed(self, index: int) -> None:
        """The user chose a different collection to show."""
        key = self._selector.itemData(index)
        if not key:
            return
        self.collection_selected.emit(str(key))

    def _on_filter_changed(self, text: str) -> None:
        proxy = self._view.proxy()
        if proxy is not None:
            proxy.set_filter_text(text)
        self._update_reorderable()

    def _on_sort_changed(self, index: int) -> None:
        proxy = self._view.proxy()
        if proxy is not None:
            proxy.set_sort_key(self._sort.currentData() or "playlist")
        self._update_reorderable()

    def _on_direction_clicked(self) -> None:
        proxy = self._view.proxy()
        if proxy is None:
            return
        self._descending = not proxy.descending()
        proxy.set_descending(self._descending)
        self._direction.setText("▼" if self._descending else "▲")

    def _apply_style(self) -> None:
        """Style the tools from the theme's palette."""
        theme = self._theme
        if theme is None:
            self.setStyleSheet("")
            return
        c = theme.colors
        self.setStyleSheet(
            # The pane's own background.  The Skull Relic's floating
            # playlist window is a window of its own and does not get
            # the application's stylesheet, so it would otherwise be
            # whatever the desktop's palette says - and the list's text
            # is drawn in the theme's light colour.
            f"PlaylistPane {{ background: {c.panel_bg}; "
            f"color: {c.text_primary}; }}"
            f"QLineEdit {{ background: {c.panel_bg}; color: {c.text_primary}; "
            f"border: 1px solid {c.border}; padding: 2px 4px; }}"
            f"QComboBox {{ background: {c.button_bg}; color: {c.text_primary}; "
            f"border: 1px solid {c.border}; padding: 2px 4px; }}"
            f"QComboBox QAbstractItemView {{ background: {c.menu_bg}; "
            f"color: {c.text_primary}; selection-background-color: {c.accent}; }}"
            f"QToolButton {{ background: transparent; color: {c.text_secondary}; "
            f"border: 1px solid {c.border}; }}"
            f"QToolButton:hover {{ background: {c.button_hover_bg}; }}"
            f"QToolButton:disabled {{ color: {c.button_disabled_fg}; "
            f"background: {c.button_disabled_bg}; }}"
            # The buttons that open a menu say so by their icon; the
            # little arrow the style would add is noise.
            f"QToolButton::menu-indicator {{ image: none; width: 0px; }}"
            f"QMenu {{ background: {c.menu_bg}; color: {c.text_primary}; "
            f"border: 1px solid {c.border}; }}"
            f"QMenu::item:selected {{ background: {c.accent}; "
            f"color: {c.window_bg}; }}"
            f"QMenu::item:disabled {{ color: {c.button_disabled_fg}; }}"
            f"QMenu::separator {{ height: 1px; background: {c.border}; "
            f"margin: 4px 6px; }}"
            f"QLabel#playlistStatus {{ color: {c.text_secondary}; }}"
            # The scrollbars are styled like the rest of the window:
            # a charcoal track and a muted bronze thumb.
            + scrollbar_style(theme)
        )
