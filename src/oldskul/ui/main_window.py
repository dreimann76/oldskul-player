"""Main application window.

Phase 3 surface area adds:
- Playlist: open / drop appends to a queue instead of replacing the
  current track; prev/next walk the queue.
- Drag-and-drop: drop MP3/WAV/FLAC files (or folders) onto the main
  window or the playlist dock to add to the queue.
- File menu: Add Folder..., Open M3U Playlist..., Save M3U Playlist...
- View > Toggle Playlist (Ctrl+L) shows/hides the playlist dock.

Phase 2 visual layer:
- LCD-style title display with bezel + scanlines + scrolling titles
- Custom transport buttons (Prev / Play-Pause / Stop / Next / Speaker-Mute)
- Brushed-metal background tile
- Theme-driven stylesheet via ``Theme.qss()``

Phase 1 surface area retained:
- File > Open MP3… (Ctrl+O)
- File > Quit (Ctrl+Q)
- Help > About
- Seek slider, volume slider, status bar
"""

from __future__ import annotations

import base64
import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QByteArray, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QSlider,
    QStatusBar,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from oldskul.audio.analyzer import AudioAnalyzer
from oldskul.audio.player import AudioEngine, Track
from oldskul.collections.favorites import FavoritesController
from oldskul.playlist.loop_mode import LoopMode, parse_loop_mode
from oldskul.playlist.m3u import export_m3u, import_m3u
from oldskul.playlist.model import Playlist
from oldskul.playlist.scanner import is_audio_file
from oldskul.settings.playlist_io import (
    deserialize_playlist,
    load_playlist_into,
    serialize_playlist,
)
from oldskul.ui.collection_actions import CollectionActions
from oldskul.ui.collection_dialogs import CollectionCommands
from oldskul.ui.collections import (
    COMMAND_CLEAR,
    COMMAND_PLAY_COLLECTION,
    Collections,
)
from oldskul.collections.playlists import PlaylistService
from oldskul.ui.playlist_actions import PlaylistActions
from oldskul.ui.playlist_import import PlaylistImporter
from oldskul.ui.shortcuts import (
    SEEK_STEP as _SEEK_STEP,
    VOLUME_STEP as _VOLUME_STEP,
    cycle_repeat,
    seek_relative,
    toggle_mute,
    toggle_shuffle,
)
from oldskul.ui.playlist_window import PlaylistDock
from oldskul.ui.theme_manager import ThemeManager
from oldskul.ui.themes import Theme, ThemeError
from oldskul.ui.topmost import set_topmost
from oldskul.ui.window_chrome import set_dark_title_bar
from oldskul.ui.widgets import (
    LcdDisplay,
    SeekSlider,
    SpectrumVisualizer,
    TransportButton,
)

logger = logging.getLogger(__name__)

_SEEK_STEP = 5
_VOLUME_STEP = 5



def _fmt_time(seconds: float) -> str:
    """Format seconds as ``M:SS``. Negative or infinite -> ``0:00``."""
    if seconds < 0 or seconds != seconds:  # NaN-safe
        seconds = 0.0
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"


def _title_for_theme(name: str) -> str:
    """Render a theme name as a menu title ('classic' -> 'Classic')."""
    return name[:1].upper() + name[1:] if name else name


class MainWindow(QMainWindow):
    """Phase 3 main window: themed UI, with playlist + drag-and-drop.

    Parameters
    ----------
    engine
        The :class:`AudioEngine` whose signals drive the UI.
    theme
        Resolved :class:`oldskul.ui.themes.Theme`. Required.
    parent
        Optional Qt parent widget.

    Signals
    -------
    theme_changed(str)
        Emitted when the user picks a different theme from the View >
        Theme menu. The host (e.g. ``app.py``) should respond by
        updating ``settings.theme`` so the choice survives restarts.
    """

    theme_changed = Signal(str)

    #: Emitted when the user asks for the Skull Relic presentation.
    #: The host swaps this window for a ``SkullPlayerWindow``.
    skull_requested = Signal()

    #: Emitted when the user asks for the player to stay above ordinary
    #: windows, or to stop doing so.
    always_on_top_requested = Signal(bool)

    #: Emitted when something the session remembers has changed: the
    #: volume, the modes, the queue, what is playing, whether the
    #: playlist is showing. The host writes the settings out after a
    #: moment.
    session_changed = Signal()

    def __init__(
        self,
        engine: AudioEngine,
        theme: Theme,
        parent: Optional[QWidget] = None,
        playlist: Optional[Playlist] = None,
        favorites: Optional[FavoritesController] = None,
        collections: Optional[Collections] = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._theme = theme
        self._theme_manager = ThemeManager()
        self._user_seeking = False
        # The favourites.  The same collection the Skull Relic's heart
        # marks: one set of favourites for the player, not one per
        # presentation.
        self._favorites = favorites
        # The collections: the queue, the favourites and the user's own
        # playlists.  The host owns them, so that both presentations
        # are looking at the same ones.
        self._collections = collections

        # ---- Playlist (Phase 3) ----
        # The playlist can be injected so that the Skull Relic
        # presentation and this window share one playlist rather than
        # each keeping its own copy of the playback state.
        self._playlist = playlist if playlist is not None else Playlist()
        if self._collections is None and favorites is not None:
            # A window on its own still needs somewhere to keep the
            # favourites, and somewhere to keep the playlists.
            self._collections = Collections(
                PlaylistService(favorites.store),
                favorites,
                self._playlist,
                engine,
            )
        # The folder the user last chose a file from.
        self._last_directory = ""
        # Whether the playlist dock is showing.
        self._playlist_visible = True
        # Asked before the window closes, so that closing it can mean
        # "put the player away in the tray" rather than "shut down".
        self._close_handler = None
        # Whether the player stays above ordinary windows.
        self._always_on_top = False

        self.setWindowTitle("OldSkul Player")
        # The title bar is Windows' own, in its dark colours.
        set_dark_title_bar(self)
        self.resize(620, 260)
        self.setMinimumSize(440, 230)

        # ---- Display row ----
        self._lcd_display = LcdDisplay(theme)
        self._time_label = QLabel("0:00 / 0:00")
        self._time_label.setObjectName("timeLabel")
        self._meta_label = QLabel("")
        self._meta_label.setObjectName("metaLabel")

        # ---- Transport row ----
        self._seek_slider = SeekSlider(Qt.Horizontal)
        self._seek_slider.setRange(0, 0)
        self._seek_slider.setEnabled(False)

        self._prev_btn = TransportButton(
            theme, self._icon_path("icon_prev")
        )
        self._play_btn = TransportButton(
            theme,
            self._icon_path("icon_play"),
            alt_icon_path=self._icon_path("icon_pause"),
        )
        self._stop_btn = TransportButton(
            theme, self._icon_path("icon_stop")
        )
        self._next_btn = TransportButton(
            theme, self._icon_path("icon_next")
        )

        # ---- Volume row ----
        self._mute_btn = TransportButton(
            theme,
            self._icon_path("icon_speaker"),
            alt_icon_path=self._icon_path("icon_muted"),
        )
        self._volume_slider = QSlider(Qt.Horizontal)
        self._volume_slider.setRange(0, 100)
        self._volume_slider.setValue(self._engine.DEFAULT_VOLUME)
        self._volume_label = QLabel(f"{self._engine.DEFAULT_VOLUME}%")

        self._build_layout()
        self._build_playlist_dock()  # Phase 3 - must precede _build_menu
        self._build_spectrum_dock()  # Phase 5
        self._build_menu()
        self._wire_buttons()
        self._wire_engine()
        self._wire_shortcuts()
        self._apply_theme()
        # Drag-and-drop acceptance (Phase 3).
        self.setAcceptDrops(True)
        self._update_button_states()

    # ---- Helpers --------------------------------------------------------

    def _icon_path(self, key: str) -> Path:
        """Resolve an icon asset from the active theme to a Path."""
        return self._theme_manager.asset_path(self._theme, key)

    def _sync_playlist_view(self) -> None:
        """Refresh the playlist dock's view after any playlist mutation.

        The model is updated in place, and only the rows that changed
        are told about. Rebuilding it from scratch every time was simple
        and cost a full repaint of the list - which is what made adding
        a folder of a thousand files so slow.
        """
        self._playlist_dock.view().sync()

    # ---- Layout ---------------------------------------------------------

    def _build_layout(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        # Display row: LCD bezel (scrolling title) | time | meta.
        display = QHBoxLayout()
        display.addWidget(self._lcd_display, 1)
        display.addWidget(self._time_label)
        display.addSpacing(8)
        display.addWidget(self._meta_label)
        root.addLayout(display)

        # Seek.
        root.addWidget(self._seek_slider)

        # Transport.
        transport = QHBoxLayout()
        transport.addWidget(self._prev_btn)
        transport.addWidget(self._play_btn)
        transport.addWidget(self._stop_btn)
        transport.addWidget(self._next_btn)
        transport.addStretch(1)
        root.addLayout(transport)

        # Volume.
        vol_row = QHBoxLayout()
        vol_row.addWidget(self._mute_btn)
        vol_row.addWidget(self._volume_slider, 1)
        self._volume_label.setFixedWidth(40)
        self._volume_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        vol_row.addWidget(self._volume_label)
        root.addLayout(vol_row)

        self.setStatusBar(QStatusBar())

    def _build_menu(self) -> None:
        bar = self.menuBar()

        file_menu = bar.addMenu("&File")
        open_action = QAction("&Open MP3…", self)
        open_action.setShortcut(QKeySequence.Open)  # Ctrl+O on every platform
        open_action.triggered.connect(self._on_open)
        file_menu.addAction(open_action)

        file_menu.addSeparator()
        add_folder_action = QAction("Add &Folder…", self)
        add_folder_action.triggered.connect(self._on_add_folder)
        file_menu.addAction(add_folder_action)

        open_m3u_action = QAction("Open M3U &Playlist…", self)
        open_m3u_action.triggered.connect(self._on_open_m3u)
        file_menu.addAction(open_m3u_action)

        save_m3u_action = QAction("&Save M3U Playlist…", self)
        save_m3u_action.triggered.connect(self._on_save_m3u)
        file_menu.addAction(save_m3u_action)

        file_menu.addSeparator()
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut(QKeySequence.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # Phase 4: Playback menu (Loop + Shuffle).
        self._build_playback_menu(bar)

        view_menu = bar.addMenu("&View")
        playlist_action = QAction("Toggle &Playlist", self)
        playlist_action.setShortcut("Ctrl+L")
        playlist_action.setCheckable(True)
        playlist_action.setChecked(self._playlist_dock.isVisible())
        playlist_action.toggled.connect(self._on_toggle_playlist)
        self._playlist_action = playlist_action
        self._playlist_dock.visibilityChanged.connect(playlist_action.setChecked)
        self._playlist_dock.visibilityChanged.connect(
            self._on_playlist_visibility_changed
        )
        view_menu.addAction(playlist_action)

        # Phase 5: Visualizer toggle.
        visualizer_action = QAction("Toggle &Visualizer", self)
        visualizer_action.setShortcut("Ctrl+J")
        visualizer_action.setCheckable(True)
        visualizer_action.setChecked(self._spectrum_dock.isVisible())
        visualizer_action.toggled.connect(self._spectrum_dock.setVisible)
        self._spectrum_dock.visibilityChanged.connect(visualizer_action.setChecked)
        view_menu.addAction(visualizer_action)

        # Phase 8: switch to the Skull Relic presentation.
        skull_action = QAction("&Skull Relic Interface", self)
        skull_action.triggered.connect(self._on_skull_requested)
        view_menu.addAction(skull_action)

        # Whether the player stays above ordinary windows.
        topmost_action = QAction("Always on &Top", self)
        topmost_action.setCheckable(True)
        topmost_action.setChecked(self._always_on_top)
        topmost_action.toggled.connect(self._on_always_on_top_toggled)
        self._always_on_top_action = topmost_action
        view_menu.addAction(topmost_action)

        # Phase 4: Theme submenu (View > Theme > Classic). Populated from
        # ThemeManager().available(); active theme marked with a check.
        theme_menu = view_menu.addMenu("&Theme")
        self._theme_actions: list[QAction] = []
        for theme_name in self._theme_manager.available():
            action = QAction(_title_for_theme(theme_name), self)
            action.setCheckable(True)
            action.setChecked(self._theme.name == theme_name)
            # Use n=name to capture the loop variable per iteration.
            action.triggered.connect(
                lambda checked=False, n=theme_name: self._on_theme_changed(n)
            )
            theme_menu.addAction(action)
            self._theme_actions.append(action)

        help_menu = bar.addMenu("&Help")
        about_action = QAction("&About OldSkul Player", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _build_playlist_dock(self) -> None:
        """Create the PlaylistDock and add it to the right area."""
        self._playlist_actions = PlaylistActions(
            self._playlist, self._engine, self, favorites=self._favorites
        )
        # The commands for the collections.  They are shared with the
        # Skull Relic: the same favourites, the same playlists and the
        # same rules.
        self._collection_actions = None
        self._collection_commands = None
        if self._collections is not None:
            self._collection_actions = CollectionActions(
                self._collections, self._playlist_actions
            )
            self._collection_commands = CollectionCommands(
                self._collection_actions, self, self._last_directory
            )
        # Bringing files and folders into the collection being shown.
        # The scan is done away from the GUI thread: reading the
        # metadata of a thousand files takes a second or two, and the
        # window must not stop dead while it happens.
        self._importer = PlaylistImporter(
            self._playlist,
            self._engine,
            self,
            actions=self._collection_actions,
            last_directory=self._last_directory,
        )
        self._importer.message.connect(self._on_import_message)
        self._importer.added.connect(self._on_import_added)
        self._importer.failed.connect(self._on_scan_failed)
        self._playlist_dock = PlaylistDock("Playlist", self, theme=self._theme)
        self._playlist_dock.set_playlist(self._playlist)
        self._playlist_dock.setAcceptDrops(True)
        self.addDockWidget(Qt.RightDockWidgetArea, self._playlist_dock)

        # When the user double-clicks a row, jump the playlist cursor
        # there and load it via the engine.
        self._playlist_dock.track_activated.connect(self._on_playlist_track_activated)
        self._playlist_dock.remove_requested.connect(self._on_remove_tracks)
        self._playlist_dock.clear_requested.connect(self._on_clear_playlist)
        self._playlist_dock.folder_requested.connect(self._on_open_folder)
        self._playlist_dock.properties_requested.connect(
            self._on_show_properties
        )
        self._playlist_dock.favorite_requested.connect(
            self._on_toggle_favorite
        )
        self._playlist_dock.reorder_requested.connect(self._on_reorder)
        self._playlist_dock.import_requested.connect(self._on_import_requested)
        self._playlist_dock.add_to_playlist_requested.connect(
            self._on_add_to_playlist
        )
        self._playlist_dock.collection_selected.connect(
            self._on_collection_selected
        )
        self._playlist_dock.command_requested.connect(
            self._on_collection_command
        )
        if self._favorites is not None:
            self._playlist_dock.set_favorites(self._favorites)
        if self._collections is not None:
            self._playlist_dock.set_collections(self._collections)

    def _build_spectrum_dock(self) -> None:
        """Create the audio spectrum dock (Phase 5)."""
        self._spectrum_visualizer = SpectrumVisualizer(self._theme, self)

        # The analyser belongs to the player and is shared with the
        # other presentation: it taps the player's decoded audio and
        # runs a real FFT over it.  Falls back to a synthesized pattern
        # if the running Qt build cannot deliver audio buffers.
        #
        # It used to be made here, and the other presentation made one
        # of its own.  A QMediaPlayer has one audio buffer output and
        # no more, so the second analyser took the tap away from the
        # first, and destroying either of them took the player's tap
        # away altogether.
        self._analyzer = self._engine.analyzer()
        self._analyzer.spectrum_changed.connect(self._spectrum_visualizer.set_bins)

        self._spectrum_dock = QDockWidget("Visualizer", self)
        self._spectrum_dock.setObjectName("spectrumDock")
        self._spectrum_dock.setAllowedAreas(
            Qt.LeftDockWidgetArea
            | Qt.RightDockWidgetArea
            | Qt.BottomDockWidgetArea
            | Qt.TopDockWidgetArea
        )
        self._spectrum_dock.setFeatures(
            QDockWidget.DockWidgetMovable
            | QDockWidget.DockWidgetClosable
            | QDockWidget.DockWidgetFloatable
        )
        self._spectrum_dock.setWidget(self._spectrum_visualizer)
        self.addDockWidget(Qt.BottomDockWidgetArea, self._spectrum_dock)

        # The analyser is **not** switched off while the visualiser is
        # out of sight: it belongs to the player, and the other
        # presentation needs it even while this window is not the one
        # on screen.  A hidden widget is not painted, so the visualiser
        # costs nothing while it cannot be seen - and when this
        # presentation is swapped out, the window is destroyed and its
        # connection with it.

    def _apply_theme(self) -> None:
        """Apply the active theme to every part of the UI.

        The theme QSS at the QMainWindow level includes a
        ``QMainWindow, QWidget { background-color: ... }`` rule that
        fills the central widget with a flat color. To make the
        brushed-metal tile visible, we override the central widget's
        background via QSS ``background-image: url(...)``, which
        outranks ``background-color`` in the cascade.

        The custom-painted widgets do not read the application stylesheet,
        so they are told about the new theme explicitly. That is what
        makes live theme switching work without a restart.
        """
        self.setStyleSheet(self._theme_manager.qss(self._theme))

        # Custom-painted widgets: they own their appearance and cannot
        # pick it up from the application stylesheet.
        self._lcd_display.set_theme(self._theme)
        self._spectrum_visualizer.set_theme(self._theme)
        self._playlist_dock.set_theme(self._theme)
        self._retheme_transport_buttons()

        # Brushed-metal / skin background tile.
        bg_path = self._theme_manager.asset_path(self._theme, "background_tile")
        central = self.centralWidget()
        if not bg_path.exists() or central is None:
            return

        url_path = bg_path.as_posix()
        central.setStyleSheet(
            f"QWidget {{ background-color: transparent; }}"
            f"background-image: url({url_path});"
            f"background-repeat: repeat-xy;"
            f"background-position: top left;"
        )

    def _retheme_transport_buttons(self) -> None:
        """Re-resolve the transport artwork for the current theme.

        A skin may ship per-state artwork (``icon_play_hover`` and
        friends) as well as different button geometry, so the artwork has
        to be looked up again whenever the theme changes.
        """
        specs = (
            (self._prev_btn, "icon_prev", None),
            (self._play_btn, "icon_play", "icon_pause"),
            (self._stop_btn, "icon_stop", None),
            (self._next_btn, "icon_next", None),
            (self._mute_btn, "icon_speaker", "icon_muted"),
        )
        for button, icon_key, alt_key in specs:
            button.apply_theme(
                self._theme,
                self._icon_path(icon_key),
                self._icon_path(alt_key) if alt_key else None,
                self._theme_manager.state_icon_paths(self._theme, icon_key),
                (
                    self._theme_manager.state_icon_paths(self._theme, alt_key)
                    if alt_key
                    else {}
                ),
            )

    # ---- Wiring ---------------------------------------------------------

    def _wire_buttons(self) -> None:
        self._play_btn.clicked.connect(self._engine.toggle)
        self._stop_btn.clicked.connect(self._engine.stop)
        # Phase 3: prev/next walk the playlist.
        self._prev_btn.clicked.connect(self._on_prev_clicked)
        self._next_btn.clicked.connect(self._on_next_clicked)
        self._mute_btn.clicked.connect(self._toggle_mute)
        self._volume_slider.valueChanged.connect(self._on_volume_changed)
        self._seek_slider.sliderPressed.connect(self._on_seek_pressed)
        self._seek_slider.sliderReleased.connect(self._on_seek_released)
        self._seek_slider.valueChanged.connect(self._on_seek_changed)
        self._seek_slider.track_pressed.connect(self._on_seek_track_pressed)

    def _wire_engine(self) -> None:
        self._engine.position_changed.connect(self._on_position)
        self._engine.duration_changed.connect(self._on_duration)
        self._engine.state_changed.connect(self._on_state)
        self._engine.track_changed.connect(self._on_track)
        self._engine.error_occurred.connect(self._on_error)
        # Phase 3: announce when the playlist runs out.
        self._engine.playlist_exhausted.connect(self._on_playlist_exhausted)
        self._sync_engine_state()

    def _sync_engine_state(self) -> None:
        """Adopt the engine's playback state.

        This window is made in two situations, and both of them find
        the engine already holding the music:

        * the player **starts**, and the session is restored - the
          track, where it had got to, the queue - *before* the window
          is made, so that the player comes back up where it was left;
        * the player is **swapped** between the two presentations, and
          the window that is made is a new one.

        The engine's signals have already fired by then, so this
        window has to ask for the state rather than wait to be told
        it.  Without this it believes there is no track at all: the
        readout is empty and the progress bar is dead.
        """
        self._on_track(self._engine.current_track())
        self._on_duration(self._engine.duration())
        self._on_position(self._engine.position())
        self._on_state(self._engine.playback_state())

    def _wire_shortcuts(self) -> None:
        # ApplicationShortcut: works regardless of focused widget, EXCEPT when
        # the user is typing in a text input - we filter those out below.
        #
        # The keys are the ones the Skull Relic answers to as well, so
        # that the player feels like the same program whichever
        # interface is up.  ``Ctrl+J`` is the one that differs: the
        # conventional interface has a visualiser to show and hide,
        # where the Skull has the relic's own controls.
        from PySide6.QtGui import QShortcut

        def _sc(keyseq, slot) -> None:
            sc = QShortcut(QKeySequence(keyseq), self)
            sc.setContext(Qt.ApplicationShortcut)
            sc.activated.connect(slot)

        _sc(Qt.Key_Space, self._safe_toggle)
        _sc("Ctrl+M", self._toggle_mute)
        _sc(Qt.Key_Left, lambda: self._seek_relative(-_SEEK_STEP))
        _sc(Qt.Key_Right, lambda: self._seek_relative(_SEEK_STEP))
        _sc(Qt.Key_Down, lambda: self._change_volume(-_VOLUME_STEP))
        _sc(Qt.Key_Up, lambda: self._change_volume(_VOLUME_STEP))
        _sc("Ctrl+Left", self._on_prev_shortcut)
        _sc("Ctrl+Right", self._on_next_shortcut)
        _sc("Ctrl+S", self._on_shuffle_shortcut)
        _sc("Ctrl+R", self._on_repeat_shortcut)
        _sc("Ctrl+D", self._on_toggle_favorite_shortcut)
        _sc("Ctrl+Return", self._on_play_collection_shortcut)

    # ---- Slots: file / playlist actions --------------------------------

    def _on_open(self) -> None:
        """Open one or more files. Each one *appends* to the playlist."""
        self._import_files()

    def _on_add_folder(self) -> None:
        """Add a folder of music, and everything under it."""
        self._import_folder()

    def _on_import_requested(self, what: str) -> None:
        """The playlist's own button asked for files or a folder."""
        if what == "files":
            self._import_files()
        elif what == "folder":
            self._import_folder()

    def _import_files(self) -> None:
        """Ask for files and bring them in."""
        self._importer.choose_files()
        self._last_directory = self._importer.last_directory

    def _import_folder(self) -> None:
        """Ask for a folder and bring in what is under it."""
        self._importer.choose_folder()
        self._last_directory = self._importer.last_directory

    def _on_import_message(self, message: str) -> None:
        """Say something about the import, in the status bar."""
        self.statusBar().showMessage(message, 4000)

    def _on_import_added(self, count: int) -> None:
        """Tracks have been added; show them."""
        self._sync_playlist_view()
        self._update_button_states()
        self._refresh_collections()
        self.session_changed.emit()

    def _on_scan_failed(self, message: str) -> None:
        """The scan could not be done."""
        QMessageBox.warning(self, "Add folder", f"Could not scan: {message}")

    def _on_open_m3u(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open M3U playlist",
            self._last_directory,
            "M3U playlists (*.m3u *.m3u8);;All files (*)",
        )
        if not path:
            return
        self._remember_directory(path)
        try:
            tracks = import_m3u(Path(path))
        except FileNotFoundError as exc:
            QMessageBox.warning(self, "Open M3U", f"File not found: {exc}")
            return
        if not tracks:
            QMessageBox.information(self, "Open M3U", "Playlist is empty or unreadable.")
            return
        # Replace the current playlist with the M3U contents.
        self._playlist.clear()
        self._playlist.extend(tracks)
        self._sync_playlist_view()
        self._update_button_states()
        self.session_changed.emit()
        self.statusBar().showMessage(
            f"Loaded {len(tracks)} track(s) from {Path(path).name}", 4000
        )

    def _on_save_m3u(self) -> None:
        if not self._playlist.tracks:
            QMessageBox.information(self, "Save M3U", "Playlist is empty; nothing to save.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save M3U playlist",
            self._last_directory,
            "M3U playlists (*.m3u);;All files (*)",
        )
        if not path:
            return
        out = Path(path)
        self._remember_directory(out)
        try:
            export_m3u(out, self._playlist.tracks, relative=True)
        except OSError as exc:
            QMessageBox.warning(self, "Save M3U", f"Could not save: {exc}")
            return
        self.statusBar().showMessage(f"Saved playlist to {out}", 4000)

    def _on_toggle_playlist(self, visible: bool) -> None:
        self._playlist_dock.setVisible(visible)
        self._set_playlist_visible(visible)

    def _on_playlist_visibility_changed(self, visible: bool) -> None:
        """The dock was shown or hidden - by the menu, or by its own
        close button.
        """
        self._set_playlist_visible(visible)

    def _set_playlist_visible(self, visible: bool) -> None:
        """Note whether the playlist is showing.

        Only a change is worth telling the host about: showing the
        window makes the dock visible too, and that is not the user
        asking for anything.
        """
        visible = bool(visible)
        if visible == self._playlist_visible:
            return
        self._playlist_visible = visible
        self.session_changed.emit()

    def _on_skull_requested(self) -> None:
        """Ask the host to swap to the Skull Relic presentation."""
        self.skull_requested.emit()

    # ---- Playback menu (Phase 4) ---------------------------------------

    def _build_playback_menu(self, bar) -> None:
        """Add a Playback menu: Loop (radio group) and Shuffle (checkbox)."""
        playback_menu = bar.addMenu("&Playback")
        loop_menu = playback_menu.addMenu("&Loop")

        self._loop_actions: dict[LoopMode, QAction] = {}
        for mode in LoopMode:
            label = {
                LoopMode.OFF: "&Off",
                LoopMode.ALL: "&All",
                LoopMode.ONE: "&One",
            }[mode]
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(self._playlist.loop_mode == mode)
            # Capture mode in the default arg to dodge the closure trap.
            action.triggered.connect(
                lambda checked=False, m=mode: self._on_loop_mode_changed(m)
            )
            loop_menu.addAction(action)
            self._loop_actions[mode] = action

        shuffle_action = QAction("&Shuffle", self)
        shuffle_action.setCheckable(True)
        shuffle_action.setChecked(self._playlist.shuffle)
        shuffle_action.triggered.connect(self._on_shuffle_toggled)
        playback_menu.addAction(shuffle_action)
        self._shuffle_action = shuffle_action

    def _on_loop_mode_changed(self, mode: LoopMode) -> None:
        """Set the loop mode and update the action group's checked state."""
        self._playlist.loop_mode = mode
        for m, action in self._loop_actions.items():
            action.setChecked(m == mode)
        self.session_changed.emit()

    def _on_shuffle_toggled(self, checked: bool) -> None:
        """Toggle the playlist's shuffle flag."""
        self._playlist.shuffle = bool(checked)
        self._shuffle_action.setChecked(self._playlist.shuffle)
        self.session_changed.emit()

    def _on_shuffle_shortcut(self) -> None:
        """Ctrl+S turns the shuffle on, or off."""
        toggle_shuffle(self._playlist)
        self._shuffle_action.setChecked(self._playlist.shuffle)
        self.session_changed.emit()

    def _on_next_shortcut(self) -> None:
        """Ctrl+Right moves on to the next track."""
        self._on_next_clicked()

    def _on_prev_shortcut(self) -> None:
        """Ctrl+Left goes back to the track before this one."""
        self._on_prev_clicked()

    def _on_repeat_shortcut(self) -> None:
        """Ctrl+R cycles the repeat mode: off, all, one, off."""
        mode = cycle_repeat(self._playlist)
        for m, action in self._loop_actions.items():
            action.setChecked(m == mode)
        self.session_changed.emit()

    def _on_theme_changed(self, theme_name: str) -> None:
        """Switch to a different theme at runtime.

        Resolves the theme via the manager, swaps the in-memory
        theme, re-applies the QSS + brushed-metal background, and
        updates the submenu check marks. Emits :attr:`theme_changed`
        so the host (e.g. ``app.py``) can persist the choice.
        """
        try:
            new_theme = self._theme_manager.get(theme_name)
        except ThemeError as exc:
            logger.warning("Could not switch to theme %r: %s", theme_name, exc)
            return

        self._theme = new_theme
        # Re-apply the QSS and background brush.
        self._apply_theme()
        # Update submenu check marks.
        for action in self._theme_actions:
            action.setChecked(action.text().lower() == _title_for_theme(theme_name).lower())
        # Notify the host so settings.theme can be updated.
        self.theme_changed.emit(theme_name)

    def _on_about(self) -> None:
        from oldskul import __version__

        QMessageBox.about(
            self,
            "About OldSkul Player",
            "<h3>OldSkul Player</h3>"
            "<p><i>Your music. Your machine. Your old school.</i></p>"
            f"<p>Version {__version__} &mdash; Windows x64.</p>"
            "<p>MIT licensed. No ads, no accounts, no network.</p>"
            "<p>This program uses Qt for Python, Qt and FFmpeg, which are "
            "covered by the GNU Lesser General Public License.  Their "
            "notices and the licence texts are in the <b>licences</b> "
            "folder beside the program.</p>",
        )

    def _toggle_mute(self) -> None:
        muted = toggle_mute(self._engine)
        self._mute_btn.setMuted(muted)
        self.session_changed.emit()

    def _safe_toggle(self) -> None:
        fw = self.focusWidget()
        if isinstance(fw, (QLineEdit, QTextEdit, QPlainTextEdit)):
            return  # Don't hijack typing.
        if self._engine.current_track() is None:
            return
        self._engine.toggle()

    def _seek_relative(self, delta: int) -> None:
        seek_relative(self._engine, delta)

    def _change_volume(self, delta: int) -> None:
        self._volume_slider.setValue(self._volume_slider.value() + delta)

    def _on_volume_changed(self, value: int) -> None:
        self._engine.set_volume(value)
        self._volume_label.setText(f"{value}%")
        if self._engine.is_muted() and value > 0:
            self._engine.set_muted(False)
            self._mute_btn.setMuted(False)
        self.session_changed.emit()

    # ---- Slots: playlist navigation -----------------------------------

    def _on_prev_clicked(self) -> None:
        if not self._playlist.tracks:
            return
        # Sync the playlist cursor to whatever is currently loaded
        # (cheap; under the hood it's a linear scan).
        self._sync_playlist_cursor_to_engine()
        resolved = self._engine.previous_track(self._playlist)
        if resolved is not None:
            self._sync_playlist_view()
        self._update_button_states()

    def _on_next_clicked(self) -> None:
        if not self._playlist.tracks:
            return
        self._sync_playlist_cursor_to_engine()
        resolved = self._engine.next_track(self._playlist)
        if resolved is not None:
            self._sync_playlist_view()
        self._update_button_states()

    def _on_playlist_track_activated(self, row: int) -> None:
        """User double-clicked a row in the playlist view.

        In the queue this is what it has always done.  In a saved
        collection the track is played and the queue is left alone -
        replacing the queue is *Play this collection*, and it is not
        something a double-click does by surprise.
        """
        if self._collection_actions is not None:
            self._collection_actions.play_track(row)
            self._sync_playlist_view()
            self._update_button_states()
            return
        try:
            track = self._playlist.set_current(row)
        except IndexError:
            return
        self._engine.load(track.path)
        self._engine.play()
        self._sync_playlist_view()
        self._update_button_states()

    def _on_playlist_exhausted(self) -> None:
        """Engine reached the end of the playlist."""
        self.statusBar().showMessage("End of playlist", 3000)

    # ---- Slots: the playlist's tools -------------------------------------

    def _on_remove_tracks(self, rows: list) -> None:
        """Take tracks out of the collection being shown.

        The rows are the collection's own numbering, whatever order the
        list is being shown in.  In the queue the music stops if the
        track that was playing is one of them; in a saved collection
        nothing else is touched.
        """
        if self._collection_actions is not None:
            removed = self._collection_actions.remove_tracks(rows)
        else:
            removed = self._playlist_actions.remove(rows)
        if not removed:
            return
        self._sync_playlist_view()
        self._refresh_collections()
        self._update_button_states()
        self.session_changed.emit()
        self.statusBar().showMessage(
            f"Removed {removed} track(s) from the playlist", 4000
        )

    def _on_clear_playlist(self) -> None:
        """Empty the collection being shown, after asking."""
        if self._collection_commands is not None:
            message = self._collection_commands.run(COMMAND_CLEAR)
            if message:
                self.statusBar().showMessage(message, 4000)
            self._refresh_collections()
            self._update_button_states()
            self.session_changed.emit()
            return
        if not self._playlist_actions.confirm_clear():
            return
        count = self._playlist_actions.clear()
        self._sync_playlist_view()
        self._update_button_states()
        self.session_changed.emit()
        self.statusBar().showMessage(
            f"Removed {count} track(s) from the playlist", 4000
        )

    def _on_open_folder(self, row: int) -> None:
        """Open the folder a track is in."""
        opened = False
        if self._collection_actions is not None:
            opened = self._collection_actions.open_folder(row)
        else:
            opened = self._playlist_actions.open_folder(row)
        if not opened:
            self.statusBar().showMessage("That folder is not there", 4000)

    def _on_show_properties(self, row: int) -> None:
        """Show what is known about a track."""
        if self._collection_actions is not None:
            text = self._collection_actions.properties_text(row)
        else:
            text = self._playlist_actions.properties_text(row)
        if not text:
            return
        QMessageBox.information(self, "Track properties", text)

    # ---- The collections -------------------------------------------------

    def _on_collection_selected(self, key: str) -> None:
        """The user chose a different collection to show.

        Nothing else happens: the queue is not touched, the music does
        not stop, and the place in the music does not move.
        """
        if self._collections is None:
            return
        self._collections.browser.select(key)
        self._playlist_dock.pane().show_collection()
        self._sync_playlist_view()

    def _on_collection_command(self, name: str, argument) -> None:
        """A command from the collection menu."""
        if self._collection_commands is None:
            return
        message = self._collection_commands.run(name, argument)
        if message:
            self.statusBar().showMessage(message, 4000)
        self._refresh_collections()
        self._sync_playlist_view()
        self._update_button_states()
        self.session_changed.emit()

    def _on_play_collection_shortcut(self) -> None:
        """Start the collection being looked at.

        The same thing the play button does, for the times when the
        hands are on the keyboard.
        """
        self._on_collection_command(COMMAND_PLAY_COLLECTION, None)

    def _on_reorder(self, rows: list) -> None:
        """The user dragged the rows into a new order."""
        if self._collection_actions is None:
            return
        if not self._collection_actions.reorder(rows):
            return
        self._refresh_collections()
        self._sync_playlist_view()
        self.session_changed.emit()

    def _on_add_to_playlist(self, playlist_id: str) -> None:
        """Put the selected tracks into a playlist."""
        if self._collection_actions is None:
            return
        rows = self._playlist_dock.view().selected_rows()
        added = self._collection_actions.add_selected_to_playlist(
            playlist_id, rows
        )
        name = self._collection_actions.playlist_name_for(playlist_id)
        self.statusBar().showMessage(
            f"Added {added} track(s) to {name!r}", 4000
        )

    def _refresh_collections(self) -> None:
        """The collections may have changed; show them again."""
        self._playlist_dock.pane().refresh()
        self._playlist_dock.view().refresh_favorites()

    # ---- The favourites --------------------------------------------------

    def _on_toggle_favorite(self, row: int) -> None:
        """Mark a track as a favourite, or unmark it."""
        if self._collection_actions is None:
            return
        marked = self._collection_actions.toggle_favorite(row)
        self._refresh_favorite_state()
        self._refresh_collections()
        self.statusBar().showMessage(
            "Added to the favorites" if marked else "Removed from the favorites",
            4000,
        )

    def _on_toggle_favorite_shortcut(self) -> None:
        """Mark the selected track, or the one that is playing.

        The key acts on the row the user has selected.  When nothing is
        selected it acts on the track that is playing, which is what
        the Skull Relic's heart does.
        """
        row = self._playlist_dock.view().current_playlist_row()
        if row < 0:
            playing = self._engine.current_track()
            if playing is None:
                return
            for index, track in enumerate(self._playlist):
                if track.path == playing.path:
                    row = index
                    break
            else:
                return
        self._on_toggle_favorite(row)

    def _refresh_favorite_state(self) -> None:
        """Repaint the playlist, so that the marking is shown."""
        self._playlist_dock.view().refresh_favorites()

    def _sync_playlist_cursor_to_engine(self) -> None:
        """Reconcile the playlist cursor with what the engine has loaded.

        The cursor could be off if files were loaded via Open MP3... or
        a drop. A linear scan is fine for the playlists we expect.
        """
        current = self._engine.current_track()
        if current is None:
            return
        for i, track in enumerate(self._playlist):
            if track.path == current.path:
                self._playlist.current_index = i
                return

    def _add_file_to_playlist(self, path: Path, sync: bool = True) -> None:
        """Append one file to the playlist; load it if nothing is playing.

        ``sync`` may be turned off when a number of files are being
        added together: the list is then updated once, at the end.
        """
        track = Track.from_file(path)
        self._playlist.append(track)
        self.session_changed.emit()
        if self._engine.current_track() is None:
            self._engine.load(track.path)
        if sync:
            self._sync_playlist_view()
            self._update_button_states()

    # ---- Slots: seek slider ---------------------------------------------

    def _on_seek_pressed(self) -> None:
        self._user_seeking = True

    def _on_seek_released(self) -> None:
        self._engine.seek(float(self._seek_slider.value()))
        self._user_seeking = False

    def _on_seek_track_pressed(self, fraction: float) -> None:
        """The track was clicked: go to that place in the track.

        The position is given as a fraction of the track, so that a
        track whose length is not known yet is left alone: there is
        nowhere to go to.
        """
        duration = self._engine.duration()
        if duration <= 0.0:
            return
        self._engine.seek(fraction * duration)

    def _on_seek_changed(self, value: int) -> None:
        # Update the time label even while the user drags.
        self._time_label.setText(
            f"{_fmt_time(value)} / {_fmt_time(self._engine.duration())}"
        )

    # ---- Slots: engine signals ------------------------------------------

    def _on_position(self, seconds: float) -> None:
        if not self._user_seeking:
            self._seek_slider.setValue(int(seconds))
        self._time_label.setText(
            f"{_fmt_time(seconds)} / {_fmt_time(self._engine.duration())}"
        )

    def _on_duration(self, seconds: float) -> None:
        # Guard against duration=0 before metadata arrives.
        self._seek_slider.setRange(0, max(1, int(seconds)))
        self._time_label.setText(
            f"{_fmt_time(self._engine.position())} / {_fmt_time(seconds)}"
        )

    def _on_state(self, state: str) -> None:
        self._play_btn.setPlaying(state == "playing")
        self._update_button_states()

    def _on_track(self, track: Optional[Track]) -> None:
        if track is None:
            self._lcd_display.setText("No track loaded")
            self._meta_label.setText("")
            self._seek_slider.setEnabled(False)
        else:
            line = track.title
            if track.artist:
                line = f"{track.artist} — {track.title}"
            self._lcd_display.setText(line)
            meta_parts = []
            if track.bitrate:
                meta_parts.append(f"{track.bitrate} kbps")
            self._meta_label.setText(" · ".join(meta_parts))
            self._seek_slider.setEnabled(True)
        # Phase 5: track change resets the visualizer so the bars don't
        # appear to 'carry over' from the previous song.
        if hasattr(self, "_analyzer"):
            self._analyzer.reset()
        self._update_button_states()

    def _on_error(self, msg: str) -> None:
        self.statusBar().showMessage(msg, 5000)
        logger.warning("UI error: %s", msg)

    def _update_button_states(self) -> None:
        has_track = self._engine.current_track() is not None
        has_playlist = len(self._playlist) > 0
        self._play_btn.setEnabled(has_track)
        self._stop_btn.setEnabled(has_track)
        # Phase 3: prev/next light up when the playlist has anything.
        self._prev_btn.setEnabled(has_playlist)
        self._next_btn.setEnabled(has_playlist)

    # ---- Drag-and-drop (Phase 3) ----------------------------------------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 (Qt API)
        if self._drop_targets(event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # noqa: N802 (Qt API)
        if self._drop_targets(event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 (Qt API)
        self._handle_dropped_urls(event.mimeData().urls())
        event.acceptProposedAction()

    def _drop_targets(self, urls) -> list[Path]:
        """Return paths from the URL list that look audio-like or directory."""
        out: list[Path] = []
        for url in urls:
            p = Path(url.toLocalFile())
            if p.is_dir():
                out.append(p)
            elif p.is_file() and is_audio_file(p):
                out.append(p)
        return out

    def _handle_dropped_urls(self, urls) -> None:
        """Add every drop target to the playlist.

        Folders are scanned recursively, away from the GUI thread, and
        the tracks are added when the scan is finished - in the order
        they were dropped.
        """
        targets = []
        for url in urls:
            p = Path(url.toLocalFile())
            if p.is_dir():
                targets.append(p)
            elif p.is_file() and is_audio_file(p):
                targets.append(p)
        if not targets:
            return
        self._importer.import_paths(targets)

    # ---- State persistence (called by app.py) ---------------------------

    def restore_state(self, volume: int, muted: bool, geometry_b64: str) -> None:
        # Block the volumeChanged signal so we don't fight set_muted/setVolume.
        self._volume_slider.blockSignals(True)
        try:
            self._volume_slider.setValue(max(0, min(100, int(volume))))
        finally:
            self._volume_slider.blockSignals(False)
        self._engine.set_volume(self._volume_slider.value())
        self._engine.set_muted(muted)
        self._mute_btn.setMuted(muted)
        self._volume_label.setText(f"{self._volume_slider.value()}%")

        if geometry_b64:
            try:
                raw = base64.b64decode(geometry_b64)
                self.restoreGeometry(QByteArray(raw))
            except Exception as exc:
                logger.debug("Could not restore window geometry: %s", exc)

    def save_state(self) -> tuple:
        """Snapshot the restorable UI state plus Phase 4 playback state.

        Returns
        -------
        (volume, muted, geometry_b64, playlist_paths, loop_mode, shuffle)
        """
        geom = bytes(self.saveGeometry().toBase64()).decode("ascii")
        return (
            self._volume_slider.value(),
            self._engine.is_muted(),
            geom,
            serialize_playlist(self._playlist),
            self._playlist.loop_mode.value,
            self._playlist.shuffle,
        )

    def restore_playlist(self, paths: list[str]) -> int:
        """Replace the playlist with ``paths`` (Phase 4 persistence helper)."""
        n = load_playlist_into(self._playlist, paths)
        self._sync_playlist_view()
        self._update_button_states()
        return n

    # ---- Closing ---------------------------------------------------------

    def set_close_handler(self, handler) -> None:
        """Ask the window to consult ``handler`` when the user closes it.

        The handler is called with this window and returns ``True`` to
        say that the close has been dealt with and the window should
        stay open - which is what the player does when it is being put
        away in the tray rather than shut down.
        """
        self._close_handler = handler

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        """Deal with the user closing the window."""
        handler = self._close_handler
        if handler is not None and handler(self):
            event.ignore()
            return
        super().closeEvent(event)

    # ---- Always on top ---------------------------------------------------

    def set_always_on_top(self, on: bool) -> None:
        """Keep the player above ordinary windows, or take it back down.

        The menu entry is kept in step, so that it says what is
        actually true.
        """
        on = bool(on)
        self._always_on_top = on
        action = getattr(self, "_always_on_top_action", None)
        if action is not None and action.isChecked() != on:
            # Setting the check state does not fire ``toggled`` when
            # the value does not change, so this cannot loop.
            action.setChecked(on)
        set_topmost(self, on)

    def always_on_top(self) -> bool:
        """Whether the player stays above ordinary windows."""
        return self._always_on_top

    def _on_always_on_top_toggled(self, on: bool) -> None:
        """The user ticked or unticked the menu entry."""
        self._always_on_top = bool(on)
        set_topmost(self, self._always_on_top)
        self.always_on_top_requested.emit(self._always_on_top)

    def apply_playback_modes(self, loop_mode: str, shuffle: bool) -> None:
        """Set playlist.loop_mode / shuffle from strings (Phase 4 persistence)."""
        self._playlist.loop_mode = parse_loop_mode(loop_mode)
        self._playlist.shuffle = bool(shuffle)
        # Sync menu UI to the new state (in case playback menu is already built).
        if hasattr(self, "_loop_actions"):
            for m, action in self._loop_actions.items():
                action.setChecked(m == self._playlist.loop_mode)
        if hasattr(self, "_shuffle_action"):
            self._shuffle_action.setChecked(self._playlist.shuffle)

    # ---- Public accessors for tests ------------------------------------

    def playlist(self) -> Playlist:
        return self._playlist

    def playlist_dock(self) -> PlaylistDock:
        return self._playlist_dock

    def playlist_visible(self) -> bool:
        """Whether the playlist dock is showing."""
        return self._playlist_visible

    def set_playlist_visible(self, visible: bool) -> None:
        """Show or hide the playlist dock."""
        self._playlist_dock.setVisible(bool(visible))
        self._playlist_visible = bool(visible)
        if hasattr(self, "_playlist_action"):
            self._playlist_action.setChecked(self._playlist_visible)

    def last_directory(self) -> str:
        """The folder the user last chose a file from."""
        return self._last_directory

    def set_last_directory(self, path: str) -> None:
        """Remember the folder the user chose a file from."""
        self._last_directory = str(path or "")

    def _remember_directory(self, path) -> None:
        """Note the folder a chosen file is in."""
        try:
            self._last_directory = str(Path(path).parent)
        except (TypeError, ValueError):  # pragma: no cover - defensive
            return
        # The importer keeps the same folder, so that the two agree on
        # where the dialogs open.
        if getattr(self, "_importer", None) is not None:
            self._importer.set_last_directory(self._last_directory)

    def analyzer(self) -> AudioAnalyzer:
        return self._analyzer

    def spectrum_visualizer(self) -> SpectrumVisualizer:
        return self._spectrum_visualizer

    def spectrum_dock(self) -> QDockWidget:
        return self._spectrum_dock
