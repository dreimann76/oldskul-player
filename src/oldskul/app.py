"""Application bootstrap.

Creates the ``QApplication`` and the active window, wires settings
persistence, and runs the event loop.

Two presentations are available:

* the conventional window (``MainWindow``) with its themeable widgets
* the Skull Relic window (``SkullPlayerWindow``), a frameless,
  skull-shaped interface

They are presentations of the *same* player: one audio engine, one
playlist, one settings file. The user can switch between them at
runtime from the View menu or the skull's context menu.
"""

from __future__ import annotations

import argparse
import logging
import sys
from typing import Optional

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from oldskul.audio.player import AudioEngine
from oldskul.collections import (
    CollectionStore,
    FavoritesController,
    PlaylistService,
)
from oldskul.collections.store import collections_path_for
from oldskul.diagnostics import configure_logging, install_excepthook
from oldskul.icons import load_app_icon
from oldskul.playlist.loop_mode import parse_loop_mode
from oldskul.playlist.model import Playlist
from oldskul.settings.manager import SettingsManager
from oldskul.session import (
    SessionWriter,
    capture_session,
    restore_current_track,
)
from oldskul.settings.playlist_io import load_playlist_into, serialize_playlist
from oldskul.single_instance import (
    InstanceGuard,
    default_lock_path,
    default_socket_name,
)
from oldskul.tray import TrayController
from oldskul.ui.window_chrome import install_dark_title_bars
from oldskul.ui.collections import Collections
from oldskul.ui.main_window import MainWindow
from oldskul.ui.topmost import set_topmost
from oldskul.windows_media import MediaIntegration, create_media_integration
from oldskul.ui.theme_manager import FALLBACK_THEME, ThemeManager

logger = logging.getLogger(__name__)

#: Start in the conventional interface even if Skull Relic was the
#: last-used presentation. This is the recovery path when the skull
#: artwork or geometry turns out to be unusable.
CLASSIC_UI_FLAG = "--classic-ui"

PRESENTATION_CLASSIC = "classic"
PRESENTATION_SKULL = "skull"

#: How long to wait after a tuning control moves before the settings
#: file is rewritten. Long enough that dragging a slider writes the
#: file once rather than on every frame, short enough that the change
#: is on disk almost at once.
RELIC_SAVE_DELAY_MS = 400


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(
        prog="oldskul",
        description="OldSkul Player - a retro music player.",
    )
    parser.add_argument(
        CLASSIC_UI_FLAG,
        action="store_true",
        dest="classic_ui",
        help=(
            "Start in the conventional interface, even if Skull Relic "
            "was the last-used presentation."
        ),
    )
    parser.add_argument(
        "--presentation",
        choices=(PRESENTATION_CLASSIC, PRESENTATION_SKULL),
        default=None,
        help="Force a presentation for this run.",
    )
    return parser.parse_known_args(argv)[0]


class PresentationHost(QObject):
    """Owns the visible window and swaps between presentations.

    Both presentations share one audio engine, one playlist and one
    settings object, so switching never interrupts playback and never
    duplicates playback state.

    It is a QObject so that the timers it owns - the one that writes
    the relic's tuning out, and the one that keeps the session up to
    date - belong to it and are cleaned up with it.
    """

    def __init__(
        self,
        engine: AudioEngine,
        playlist: Playlist,
        theme,
        settings,
        settings_mgr: SettingsManager | None = None,
        tray: Optional[TrayController] = None,
        media: Optional["MediaIntegration"] = None,
        favorites: Optional[FavoritesController] = None,
        playlists: Optional[PlaylistService] = None,
    ) -> None:
        super().__init__()
        self._engine = engine
        self._playlist = playlist
        self._theme = theme
        self._settings = settings
        self._settings_mgr = settings_mgr
        # The developer's settings, in a file of their own.
        self._developer_settings = None
        # The saved collections.  They belong to the host rather than
        # to a window: the two presentations share one set of
        # favourites, so a track marked with the Skull's heart is
        # marked in the conventional window too.
        self._favorites = favorites
        self._playlists = playlists
        # The browser: which collection is being shown, and what is in
        # it.  It belongs to the host too, so that both presentations
        # are looking at the same collection.
        self._collections = None
        if favorites is not None and playlists is not None:
            self._collections = Collections(
                playlists, favorites, playlist, engine
            )
        self.window = None
        # The timer that writes the relic's tuning out. It is made
        # when the first control moves.
        self._relic_save_timer: Optional[QTimer] = None
        # The writer that keeps the session up to date. It runs on
        # this thread, so there is only ever one writer and the
        # settings file is never half-replaced.
        self._writer = SessionWriter(
            write=self._write_settings,
            checkpoint=self._checkpoint_position,
            parent=self,
        )
        self._writer.start()
        # Where the music was the last time it was written down.
        self._checkpointed_position = -1.0
        # A new track is worth remembering, whichever presentation
        # asked for it.
        self._engine.track_changed.connect(self.touch)
        # The tray icon. It belongs to the host rather than to a
        # window, so that switching between the presentations cannot
        # leave two of them on the screen.
        self._tray = tray
        self._tray_visible = False
        # Whether the floating playlist was showing when the player
        # was put away, so that it comes back with it.
        self._playlist_was_visible = False
        # Set while the player is being shut down, so that closing a
        # window is not mistaken for the user asking for the tray.
        self._quitting = False
        # Set while the presentations are being swapped, so that
        # closing the window that is going away is not mistaken for
        # the user closing the player.
        self._swapping = False
        # Whether the session has been written out for the last time.
        self._shut_down = False
        if self._tray is not None:
            self._tray.toggle_window_requested.connect(self.toggle_window)
            self._tray.show_window_requested.connect(self.show_window)
            self._tray.play_pause_requested.connect(self.toggle_playback)
            self._tray.next_requested.connect(self.next_track)
            self._tray.previous_requested.connect(self.previous_track)
            self._tray.quit_requested.connect(self.quit)
            self._tray.set_playing(self._engine.playback_state() == "playing")
        self._engine.state_changed.connect(self._on_engine_state)

        # The Windows media session.  Like the tray, it belongs to the
        # host rather than to a window: switching between the
        # presentations must not leave two sessions behind, and the
        # session has to keep working while the player is in the tray.
        self._media = media
        if media is not None:
            media.play_requested.connect(self.play)
            media.pause_requested.connect(self.pause)
            media.play_pause_requested.connect(self.toggle_playback)
            media.next_requested.connect(self.next_track)
            media.previous_requested.connect(self.previous_track)
            media.stop_requested.connect(self.stop)
            media.seek_requested.connect(self.seek_to)
            self._engine.track_changed.connect(media.publish_track)
            self._engine.duration_changed.connect(media.publish_duration)
            self._engine.state_changed.connect(media.publish_state)
            self._engine.position_changed.connect(media.publish_position)
            # The track that was already loaded has to be published now.
            # Its signal was fired before the session existed, and a
            # session that knows nothing about what is playing shows
            # nothing at all in the media flyout.
            current = self._engine.current_track()
            if current is not None:
                media.publish_track(current)
                media.publish_duration(self._engine.duration())
            media.publish_state(self._engine.playback_state())

    # ---- The tray --------------------------------------------------------

    @property
    def tray(self) -> Optional[TrayController]:
        """The tray icon, if the desktop has one."""
        return self._tray

    @property
    def favorites(self) -> Optional[FavoritesController]:
        """The favourites, shared by both presentations."""
        return self._favorites

    @property
    def playlists(self) -> Optional[PlaylistService]:
        """The named playlists."""
        return self._playlists

    @property
    def media(self) -> Optional[MediaIntegration]:
        """The Windows media session, if there is one."""
        return self._media

    def tray_available(self) -> bool:
        """Whether the player can be put away in the tray."""
        return self._tray is not None and self._tray.available

    def _on_engine_state(self, state: str) -> None:
        """The music started or stopped; the tray menu says so."""
        if self._tray is not None:
            self._tray.set_playing(state == "playing")

    def toggle_window(self) -> None:
        """Put the player away, or bring it back."""
        if self._tray_visible:
            self.hide_to_tray()
        else:
            self.show_window()

    def show_window(self) -> None:
        """Bring the player back onto the screen."""
        window = self.window
        if window is None:
            return
        self._tray_visible = True
        window.show()
        window.raise_()
        window.activateWindow()
        self._restore_floating_playlist(window)
        if self._tray is not None:
            self._tray.set_window_visible(True)

    def hide_to_tray(self) -> None:
        """Put the player away, leaving the music playing.

        The window is only hidden: the music goes on, the session goes
        on being written down, and the tray icon is the way back.
        """
        window = self.window
        if window is None:
            return
        self._tray_visible = False
        prepare = getattr(window, "prepare_to_hide", None)
        if prepare is not None:
            prepare()
        self._hide_floating_playlist(window)
        window.hide()
        if self._tray is not None:
            self._tray.set_window_visible(False)
        logger.info("The player was put away in the tray")

    def toggle_playback(self) -> None:
        """Start or stop the music."""
        self._engine.toggle()

    def play(self) -> None:
        """Start the music."""
        self._engine.play()

    def pause(self) -> None:
        """Stop the music, without stopping the track."""
        self._engine.pause()

    def stop(self) -> None:
        """Stop the music and let go of the track."""
        self._engine.stop()

    def seek_to(self, seconds: float) -> None:
        """Move the playhead."""
        self._engine.seek(float(seconds))

    def next_track(self) -> None:
        """Move on to the next track."""
        self._engine.next_track(self._playlist)

    def previous_track(self) -> None:
        """Go back to the track before this one."""
        self._engine.previous_track(self._playlist)

    def quit(self) -> None:
        """Shut the player down, deliberately.

        The music stops, the windows go, the session is written out
        and the program ends.  The session is written out *before* the
        music stops, because stopping the music loses the place in it.
        """
        if self._quitting:
            return
        self._quitting = True
        logger.info("The player is shutting down")
        # The session is written out first, while the music is still
        # where it was.
        self.shutdown()
        # Then the music stops.
        self._engine.stop()
        # And the windows go: the skull tidies up its recording as it
        # closes.
        window = self.window
        self.window = None
        if window is not None:
            self._close_floating_playlist(window)
            window.close()
            window.deleteLater()
        # The tray icon goes with it.
        if self._tray is not None:
            self._tray.hide()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    # ---- Closing a window ------------------------------------------------

    def _on_window_close(self, window) -> bool:
        """What to do when the user closes a window.

        Returns ``True`` when the close is ignored, because the player
        is being put away in the tray rather than shut down.
        """
        if self._swapping or self._quitting:
            return False
        if self.tray_available():
            self.hide_to_tray()
            return True
        # There is no tray to go to, so this is the end of the player.
        # The floating playlist goes with it: a playlist with no
        # player behind it is not a thing anybody asked for.
        self._close_floating_playlist(window)
        return False

    def _floating_playlist(self, window):
        """The floating playlist of a window, if it has one."""
        getter = getattr(window, "floating_playlist", None)
        return getter() if getter is not None else None

    def _hide_floating_playlist(self, window) -> None:
        """Take the floating playlist off the screen, and remember."""
        playlist = self._floating_playlist(window)
        if playlist is None:
            return
        self._playlist_was_visible = playlist.isVisible()
        playlist.hide()

    def _restore_floating_playlist(self, window) -> None:
        """Bring the floating playlist back, if it was showing."""
        playlist = self._floating_playlist(window)
        if playlist is None:
            return
        if self._playlist_was_visible:
            playlist.show()
        self._playlist_was_visible = False

    def _close_floating_playlist(self, window) -> None:
        """Shut the floating playlist for good."""
        playlist = self._floating_playlist(window)
        if playlist is None:
            return
        playlist.close()
        self._playlist_was_visible = False

    # ---- Presentations ----------------------------------------------------

    def show_classic(self) -> None:
        """Bring up the conventional window."""
        # Whatever the window that is going away knew is worth keeping.
        self.persist()

        window = MainWindow(
            self._engine,
            theme=self._theme,
            playlist=self._playlist,
            favorites=self._favorites,
            collections=self._collections,
        )
        window.theme_changed.connect(self._on_theme_changed)
        window.skull_requested.connect(self.show_skull)

        window.restore_state(
            volume=self._settings.volume,
            muted=self._settings.muted,
            geometry_b64=self._settings.window_geometry_b64,
        )
        window.apply_playback_modes(
            self._settings.loop_mode, self._settings.shuffle
        )
        # Was the playlist showing last time?
        window.set_playlist_visible(self._settings.playlist_visible)
        # Which folder the user last chose a file from.
        window.set_last_directory(self._settings.last_directory)

        self._settings.presentation = PRESENTATION_CLASSIC
        # Connected last, so that the restoring above is not mistaken
        # for the user having changed something.
        window.session_changed.connect(self.touch)
        self._swap(window)

    def show_skull(self, notify: bool = True) -> None:
        """Bring up the Skull Relic window.

        If the artwork or the layout is unusable the conventional
        interface is used instead, so the player is never left without
        a usable window.

        ``notify`` controls whether the user is shown a message box
        explaining the fallback; tests turn it off.
        """
        from oldskul.skull import SkullPlayerWindow
        from oldskul.skull.awakened import RelicOptions

        # Whatever the window that is going away knew is worth keeping.
        self.persist()

        window = SkullPlayerWindow(
            self._engine,
            self._playlist,
            theme=self._theme,
            options=RelicOptions.from_dict(self._settings.skull_relic_options),
            on_options_changed=self._save_relic_options,
            ffmpeg_path=self._settings.ffmpeg_path,
            on_ffmpeg_changed=self._save_ffmpeg_path,
            framing=self._settings.framing,
            on_framing_changed=self._save_framing,
            favorites=self._favorites,
            collections=self._collections,
            unlocked_runes=self._unlocked_runes(),
            alien_unlocked=self._settings.alien_unlocked,
            developer_settings=self._developer_settings_manager(),
            rune_sounds_enabled=self._settings.rune_sounds_enabled,
            rune_sounds_level=self._settings.rune_sounds_level,
            on_puzzle_changed=self._save_puzzle_state,
        )
        if not window.is_ready():
            reason = window.load_error()
            logger.error(
                "Skull Relic unavailable (%s); staying in the conventional "
                "interface",
                reason,
            )
            if notify:
                QMessageBox.warning(
                    None,
                    "OldSkul Player",
                    "The Skull Relic interface could not be loaded:\n\n"
                    f"{reason}\n\n"
                    "The conventional interface will be used instead.",
                )
            window.deleteLater()
            self.show_classic()
            return

        window.classic_requested.connect(self.show_classic)
        window.restore_state(self._skull_state())
        window.set_debug_overlay(self._settings.skull_debug_overlay)

        self._settings.presentation = PRESENTATION_SKULL
        # Connected last, so that the restoring above is not mistaken
        # for the user having changed something.
        window.session_changed.connect(self.touch)
        self._swap(window)

    def _swap(self, window) -> None:
        """Show the new window and close the old one."""
        old = self.window
        self.window = window
        # Closing this window means "put the player away", not "shut
        # it down" - as long as there is a tray to put it away in.
        window.set_close_handler(self._on_window_close)
        # The window comes up already where it belongs.  Setting the
        # flag before the window is shown means it never has to be
        # hidden and shown again to change, and the preference is the
        # player's, not the window's: it survives the swap.
        window.always_on_top_requested.connect(self._on_always_on_top)
        setter = getattr(window, "set_always_on_top", None)
        if setter is not None:
            setter(bool(self._settings.always_on_top))
        window.show()
        window.raise_()
        window.activateWindow()
        # The window that is coming up is the one the user is looking
        # at, so the tray menu says so.
        self._tray_visible = True
        if self._tray is not None:
            self._tray.set_window_visible(True)
        if old is not None and old is not window:
            # The window that is going away is not being closed by the
            # user: it is being replaced.  Without this the player
            # would treat the swap as the user closing it, and hide
            # itself in the tray.
            self._swapping = True
            try:
                old.close()
            finally:
                self._swapping = False
            # Closing a window only hides it: the object lives on, its
            # timers keep ticking and it stays connected to the engine.
            # Deleting it stops the analyser's 33 ms analysis and the
            # skull's own timers for good.
            old.deleteLater()

    # ---- Always on top ---------------------------------------------------

    def _on_always_on_top(self, on: bool) -> None:
        """The user asked for the player to stay above ordinary windows.

        The preference belongs to the player rather than to a window,
        so it is remembered here and applied to whichever presentation
        is up - and to the floating playlist, which goes with it.
        """
        on = bool(on)
        self._settings.always_on_top = on
        self._apply_topmost()
        if self._settings_mgr is not None:
            self._settings_mgr.save(self._settings)
        self.touch()
        logger.info(
            "The player will %sstay above ordinary windows",
            "" if on else "not ",
        )

    def _apply_topmost(self) -> None:
        """Put the player - and its floating playlist - where it belongs."""
        window = self.window
        if window is None:
            return
        on = bool(self._settings.always_on_top)
        setter = getattr(window, "set_always_on_top", None)
        if setter is not None:
            setter(on)
        # The floating playlist goes with the player: a playlist that
        # sits behind the other windows is a playlist that gets lost.
        playlist = self._floating_playlist(window)
        if playlist is not None:
            set_topmost(playlist, on)

    # ---- Persistence ------------------------------------------------------
    def touch(self, *args) -> None:
        """Something worth remembering has changed.

        The write is debounced: dragging the volume slider would
        otherwise write the file on every frame, and the file is
        replaced whole.
        """
        if self._shut_down:
            # The session has been written out for the last time.
            # Writing it again would say the music had stopped, which
            # is not what happened.
            return
        self._writer.notify()

    def _on_theme_changed(self, name: str) -> None:
        """The user has picked a different theme."""
        self._settings.theme = name
        self.touch()

    def _write_settings(self) -> None:
        """Write the session out."""
        self.persist()

    def _checkpoint_position(self) -> None:
        """Write down where in the music we are.

        Now and then, while the music plays, so that a player that is
        killed rather than closed comes back to roughly where it was.

        Nothing is written unless the music has actually moved: a
        player that is playing but stuck - a stalled file, a buffering
        one - would otherwise rewrite the same file for ever.

        The place in the music is not part of the configuration, so
        the known-good copy is left as it is.
        """
        if self._engine.playback_state() != "playing":
            return
        try:
            position = float(self._engine.position())
        except Exception:  # pragma: no cover - the engine always has one
            return
        if abs(position - self._checkpointed_position) < (
            SessionWriter.CHECKPOINT_EPSILON
        ):
            return
        self._checkpointed_position = position
        capture_session(self._engine, self._playlist, self._settings)
        if self._settings_mgr is not None:
            self._settings_mgr.save(self._settings, known_good=False)

    def shutdown(self) -> None:
        """Write everything out, and stop writing it out."""
        if self._shut_down:
            return
        self._shut_down = True
        self._writer.flush()
        # The Windows media session goes with everything else, so that
        # quitting does not leave a stale entry in the media flyout.
        if self._media is not None:
            self._media.close()
        # The relic's tuning has a timer of its own, waiting to write
        # the tuning out.  There is nothing left to write it out for.
        if self._relic_save_timer is not None:
            self._relic_save_timer.stop()

    def _save_relic_options(self, options) -> None:
        """The relic's live tuning has changed.

        The value is written into the settings straight away, so that
        it is not lost if the player is killed rather than closed, but
        the file itself is only rewritten once the user stops moving
        the slider - dragging one would otherwise write the file on
        every frame.
        """
        self._settings.skull_relic_options = options.to_dict()
        if self._relic_save_timer is None:
            self._relic_save_timer = QTimer(self)
            self._relic_save_timer.setSingleShot(True)
            self._relic_save_timer.setInterval(RELIC_SAVE_DELAY_MS)
            self._relic_save_timer.timeout.connect(self._write_relic_options)
        self._relic_save_timer.start()

    def _write_relic_options(self) -> None:
        """Write the relic's tuning out to the settings file."""
        if self._settings_mgr is not None:
            self._settings_mgr.save(self._settings)

    def _save_ffmpeg_path(self, path: str) -> None:
        """The user has chosen an FFmpeg for recording.

        It is written into the settings straight away, so that the
        choice is only needed once - the point of choosing it.
        """
        self._settings.ffmpeg_path = str(path or "")
        if self._settings_mgr is not None:
            self._settings_mgr.save(self._settings)

    def _save_framing(self, framing: str) -> None:
        """The user has chosen how the demos are framed.

        It is written into the settings straight away, so that the
        choice is only needed once - the point of choosing it.
        """
        self._settings.framing = str(framing or "")
        if self._settings_mgr is not None:
            self._settings_mgr.save(self._settings)

    # ---- The hidden rituals -----------------------------------------------

    def _developer_settings_manager(self):
        """The developer's settings, in a file of their own.

        They are kept beside the player's own and not in them: a
        developer's bench is not part of anybody's progress.
        """
        if self._developer_settings is None:
            from oldskul.settings.developer import DeveloperSettingsManager

            manager = DeveloperSettingsManager(
                self._settings_mgr.path if self._settings_mgr is not None else None
            )
            manager.load()
            self._developer_settings = manager
        return self._developer_settings

    def _unlocked_runes(self) -> list[str]:
        """The rituals that have been found.

        The skull remembers them, so that they are still there after a
        restart - and so that the interface can offer them again, but
        only once they have been found.
        """
        found = []
        if self._settings.coldskul_unlocked:
            found.append("coldskul")
        if self._settings.burnskul_unlocked:
            found.append("burnskul")
        return found

    def _save_puzzle_state(self, state: dict) -> None:
        """Something about the rituals has changed: remember it."""
        self._settings.coldskul_unlocked = bool(
            state.get("coldskul_unlocked", False)
        )
        self._settings.burnskul_unlocked = bool(
            state.get("burnskul_unlocked", False)
        )
        self._settings.alien_unlocked = bool(
            state.get("alien_unlocked", False)
        )
        self._settings.rune_sounds_enabled = bool(
            state.get("rune_sounds_enabled", True)
        )
        self._settings.rune_sounds_level = str(
            state.get("rune_sounds_level", "medium")
        )
        self._settings.relic_mode = str(
            state.get("relic_mode", "standard")
        )
        if self._settings_mgr is not None:
            self._settings_mgr.save(self._settings)

    def _skull_state(self) -> dict:
        settings = self._settings
        return {
            "skull_scale": settings.skull_scale,
            "skull_x": settings.skull_x,
            "skull_y": settings.skull_y,
            "skull_playlist_visible": settings.skull_playlist_visible,
            "skull_playlist_x": settings.skull_playlist_x,
            "skull_playlist_y": settings.skull_playlist_y,
            "skull_playlist_w": settings.skull_playlist_w,
            "skull_playlist_h": settings.skull_playlist_h,
            "relic_mode": settings.relic_mode,
        }

    def persist(self) -> None:
        """Write the current state to disk."""
        window = self.window
        if window is None:
            return
        try:
            if isinstance(window, MainWindow):
                (
                    volume,
                    muted,
                    geometry,
                    paths,
                    loop_mode,
                    shuffle,
                ) = window.save_state()
                self._settings.volume = volume
                self._settings.muted = muted
                self._settings.window_geometry_b64 = geometry
                self._settings.playlist_paths = paths
                self._settings.loop_mode = loop_mode
                self._settings.shuffle = shuffle
                self._settings.playlist_visible = window.playlist_visible()
                self._settings.last_directory = window.last_directory()
            else:
                state = window.save_state()
                # The relic's tuning is saved as it is changed, but it
                # is saved here too, so that a change made a moment
                # before quitting is not lost.
                self._settings.skull_relic_options = (
                    window.relic_options().to_dict()
                )
                self._settings.ffmpeg_path = state.get(
                    "ffmpeg_path", self._settings.ffmpeg_path
                )
                self._settings.skull_scale = state.get("skull_scale", 1.0)
                self._settings.skull_x = state.get("skull_x", -1)
                self._settings.skull_y = state.get("skull_y", -1)
                self._settings.skull_playlist_visible = state.get(
                    "skull_playlist_visible", False
                )
                self._settings.skull_playlist_x = state.get(
                    "skull_playlist_x", -1
                )
                self._settings.skull_playlist_y = state.get(
                    "skull_playlist_y", -1
                )
                self._settings.skull_playlist_w = state.get(
                    "skull_playlist_w", 0
                )
                self._settings.skull_playlist_h = state.get(
                    "skull_playlist_h", 0
                )
                # The rituals are remembered by the skull window, and
                # are written out with everything else.
                puzzle_state = getattr(window, "puzzle_state", None)
                if callable(puzzle_state):
                    self._save_puzzle_state(puzzle_state())
                # The queue belongs to the player, not to a
                # presentation, so it is saved whichever window is up.
                self._settings.playlist_paths = serialize_playlist(
                    self._playlist
                )
                self._settings.loop_mode = self._playlist.loop_mode.value
                self._settings.shuffle = self._playlist.shuffle
                # And so does the volume - the skull's dial sets it too.
                # It is the level the user chose, not the level the
                # output is at: a muted player would otherwise save
                # silence and come up silent next time.
                self._settings.volume = self._engine.volume_setting()
                self._settings.muted = self._engine.is_muted()
                self._settings.skull_debug_overlay = state.get(
                    "skull_debug_overlay", False
                )
            # The track that was playing, and how far into it the music
            # had got.
            capture_session(self._engine, self._playlist, self._settings)
            if self._settings_mgr is not None:
                self._settings_mgr.save(self._settings)
        except Exception:  # pragma: no cover - never block shutdown
            logger.exception("Failed to save settings")


def resolve_theme(settings, theme_manager=None):
    """The theme to start with.

    A settings file can name a theme that is not installed any more -
    the skin may have been deleted, or the file may have been edited by
    hand. The player falls back to the classic theme rather than
    refusing to start, and says so in the log. The fallback is
    remembered, so the broken name is not tried again next time.
    """
    manager = theme_manager or ThemeManager()
    try:
        theme = manager.get(settings.theme)
        logger.info("Loaded theme: %s", theme.name)
        return theme
    except Exception as exc:
        logger.warning(
            "Could not load the theme %r (%s); falling back to %r",
            settings.theme,
            exc,
            FALLBACK_THEME,
        )
    theme = manager.get(FALLBACK_THEME)
    settings.theme = FALLBACK_THEME
    return theme


def restore_session(engine: AudioEngine, playlist: Playlist, settings) -> int:
    """Put the last session back, before any window is built.

    The volume, the queue and the playback modes belong to the player,
    not to a presentation, so they are restored here - once - rather
    than by whichever window happens to start. Otherwise starting in
    Skull Relic would come up with an empty playlist and the wrong
    volume.

    Restoring them again on every switch between presentations would
    be just as wrong: it would throw away whatever the user had queued
    in the meantime.

    Returns the number of tracks restored.
    """
    engine.set_volume(settings.volume)
    engine.set_muted(settings.muted)
    playlist.loop_mode = parse_loop_mode(settings.loop_mode)
    playlist.shuffle = bool(settings.shuffle)
    if settings.playlist_paths:
        restored = load_playlist_into(playlist, settings.playlist_paths)
    else:
        restored = 0

    # The track that was playing, and how far into it the music had
    # got. It is loaded but not started: the player opens paused, and
    # the music begins again when the user says so.
    if settings.current_track_path or settings.current_track_index >= 0:
        if restore_current_track(engine, playlist, settings) is not None:
            return restored

    # There is no track to go back to, so something is loaded anyway,
    # so that pressing play plays something.
    #
    # With shuffle on, the track is picked at random: the queue has no
    # order to start from, so any of them will do.
    if playlist.tracks:
        track = (
            playlist.pick_random()
            if playlist.shuffle
            else playlist.current_track()
        )
        if track is not None:
            engine.load(track.path)

    return restored


def main(argv: list[str] | None = None) -> int:
    """Entry point. Returns the ``QApplication.exec()`` exit code."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    options = parse_args(raw_argv)

    # Qt must not see our own flags.
    qt_argv = [
        arg
        for arg in raw_argv
        if arg not in (CLASSIC_UI_FLAG, "--presentation")
    ]

    app = QApplication.instance() or QApplication([sys.argv[0], *qt_argv])
    # Every window the player shows - the player's own, and the ones
    # that pop up - is asked for a dark title bar.  On a system that
    # does not have one, this does nothing at all.
    install_dark_title_bars(app)
    app.setApplicationName("OldSkul Player")
    app.setApplicationDisplayName("OldSkul Player")
    # No organizationName on purpose: we want %APPDATA%\OldSkulPlayer\ not %APPDATA%\OldSkul\OldSkulPlayer\

    # The window / taskbar icon. The executable carries the same artwork
    # as an embedded icon resource.
    app.setWindowIcon(load_app_icon())

    settings_mgr = SettingsManager()

    # The log is a file beside the settings: the player is a windowed
    # program, so a console is not somewhere a fault can be read.
    configure_logging(settings_mgr.log_path)
    install_excepthook()

    # Only one player at a time.  This has to happen before the
    # settings are read or written, because a second player would
    # otherwise overwrite the settings of the one that is running.
    guard = InstanceGuard(
        default_socket_name(), default_lock_path(settings_mgr.path)
    )
    if not guard.acquire():
        # Another player is already running.  It has been asked to come
        # to the front, and this one has nothing to do.
        logger.info("Another OldSkul is already running")
        guard.release()
        return 0

    settings = settings_mgr.load()
    logger.info("Settings loaded from %s", settings_mgr.path)

    theme = resolve_theme(settings)
    if settings.theme != theme.name:
        # The theme that was configured could not be used. Remember the
        # one that can, so the next start does not try it again.
        settings_mgr.save(settings)

    engine = AudioEngine()
    playlist = Playlist()
    # The engine needs the playlist to move on when a track ends.
    engine.set_playlist(playlist)

    # The saved collections: the favourites and the named playlists.
    # They are kept in a file of their own, beside the settings rather
    # than inside them, so that the settings - which are written often
    # - and the user's own collections cannot lose each other.
    collections_store = CollectionStore(
        collections_path_for(settings_mgr.path)
    )
    favorites = FavoritesController(collections_store)
    playlists = PlaylistService(collections_store)
    logger.info("Collections read from %s", collections_store.path)

    restored = restore_session(engine, playlist, settings)
    if restored:
        logger.info("Restored %d track(s) from the last session", restored)

    # The tray icon.  It is made before the window, so that the player
    # knows straight away whether closing the window will put it away
    # in the tray or shut it down.  A desktop without a tray is not an
    # error: the player simply behaves the way it always has.
    tray = TrayController(load_app_icon())
    if not tray.available:
        logger.info("There is no system tray; the player will not hide")

    # The Windows media session, if Windows will give us one.  It is
    # optional in every sense: a machine without the packages, or a
    # Windows that will not give us a session, simply carries on
    # without it.
    media = create_media_integration()

    host = PresentationHost(
        engine,
        playlist,
        theme,
        settings,
        settings_mgr,
        tray=tray,
        media=media,
        favorites=favorites,
        playlists=playlists,
    )

    # Another copy of the player asking this one to come forward.
    guard.activated.connect(host.show_window)

    # ---- Pick the starting presentation --------------------------------
    requested = options.presentation or settings.presentation
    if options.classic_ui:
        requested = PRESENTATION_CLASSIC

    if requested == PRESENTATION_SKULL:
        try:
            host.show_skull()
        except Exception as exc:
            logger.error(
                "Skull Relic could not start (%s); falling back to the "
                "conventional interface",
                exc,
            )
            host.show_classic()
    else:
        host.show_classic()

    app.aboutToQuit.connect(host.shutdown)
    app.aboutToQuit.connect(guard.release)

    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
