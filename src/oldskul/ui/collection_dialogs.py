"""The commands of the collection menu, and the questions they ask.

The commands themselves live in :mod:`oldskul.ui.collection_actions`,
where they can be tested without a screen.  This module is the part
that needs one: the questions, the confirmations and the file
dialogs.

Both presentations use it, so that the conventional window and the
Skull Relic ask the same questions in the same words.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QWidget,
)

from .collection_actions import CollectionActions
from .collections import (
    COMMAND_CLEAR,
    COMMAND_DELETE_PLAYLIST,
    COMMAND_EXPORT_M3U,
    COMMAND_IMPORT_M3U,
    COMMAND_NEW_PLAYLIST,
    COMMAND_PLAY_COLLECTION,
    COMMAND_REMOVE_DUPLICATES,
    COMMAND_RENAME_PLAYLIST,
)

logger = logging.getLogger(__name__)


class CollectionCommands:
    """The commands, and the questions they ask."""

    def __init__(
        self,
        actions: CollectionActions,
        parent: Optional[QWidget] = None,
        last_directory: str = "",
    ) -> None:
        self._actions = actions
        self._parent = parent
        self._last_directory = last_directory

    @property
    def actions(self) -> CollectionActions:
        """The commands themselves."""
        return self._actions

    def last_directory(self) -> str:
        """The folder the last file was chosen from."""
        return self._last_directory

    def remember_directory(self, path) -> None:
        """Note the folder a file was chosen from."""
        self._last_directory = str(Path(path).parent)

    # ---- Running a command ------------------------------------------------

    def run(self, command: str, argument=None) -> str:
        """Do a command, and say what happened.

        The message is for the status bar; an empty one means that
        nothing was done, or that there is nothing to say.
        """
        handler = {
            COMMAND_NEW_PLAYLIST: self._new_playlist,
            COMMAND_RENAME_PLAYLIST: self._rename_playlist,
            COMMAND_DELETE_PLAYLIST: self._delete_playlist,
            COMMAND_CLEAR: self._clear,
            COMMAND_PLAY_COLLECTION: self._play_collection,
            COMMAND_IMPORT_M3U: self._import_m3u,
            COMMAND_EXPORT_M3U: self._export_m3u,
            COMMAND_REMOVE_DUPLICATES: self._remove_duplicates,
        }.get(command)
        if handler is None:
            logger.warning("Unknown collection command: %s", command)
            return ""
        try:
            return handler(argument) or ""
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("The command %r failed: %s", command, exc)
            QMessageBox.warning(
                self._parent, "OldSkul Player", f"Could not do that: {exc}"
            )
            return ""

    # ---- The commands -----------------------------------------------------

    def _new_playlist(self, argument=None) -> str:
        name = self._ask_for_name("New playlist", "Name:", "")
        if not name:
            return ""
        playlist = self._actions.create_playlist(name)
        # The new playlist is shown straight away, so that the music
        # can be put into it without another step.
        self._actions.browser.select(playlist.id)
        return f"Created the playlist {playlist.name!r}"

    def _rename_playlist(self, argument=None) -> str:
        browser = self._actions.browser
        ref = browser.current()
        if not ref.can_be_renamed:
            return ""
        name = self._ask_for_name(
            "Rename playlist", "Name:", ref.name
        )
        if not name or name == ref.name:
            return ""
        self._actions.rename_playlist(ref.key, name)
        return f"Renamed the playlist to {name!r}"

    def _delete_playlist(self, argument=None) -> str:
        browser = self._actions.browser
        ref = browser.current()
        if not ref.can_be_deleted:
            return ""
        if not self._ask_to_confirm(
            "Delete playlist",
            f"Delete the playlist {ref.name!r}?\n\n"
            "The tracks in it are not deleted, and the favorites are "
            "not touched.",
        ):
            return ""
        self._actions.delete_playlist(ref.key)
        return f"Deleted the playlist {ref.name!r}"

    def _clear(self, argument=None) -> str:
        browser = self._actions.browser
        ref = browser.current()
        if not ref.can_be_emptied:
            return ""
        count = len(browser.tracks())
        if not count:
            return ""
        if not self._ask_to_confirm(
            "Clear the collection",
            f"Take all {count} track(s) out of {ref.name!r}?",
        ):
            return ""
        removed = self._actions.clear()
        return f"Removed {removed} track(s) from {ref.name!r}"

    def _play_collection(self, argument=None) -> str:
        browser = self._actions.browser
        ref = browser.current()
        count = self._actions.play_current()
        return f"Playing {count} track(s) from {ref.name!r}"

    def _import_m3u(self, argument=None) -> str:
        path, _ = QFileDialog.getOpenFileName(
            self._parent,
            "Import M3U as a playlist",
            self._last_directory,
            "M3U playlists (*.m3u *.m3u8);;All files (*)",
        )
        if not path:
            return ""
        self.remember_directory(path)
        name = self._ask_for_name(
            "Import M3U as a playlist", "Name:", Path(path).stem
        )
        if not name:
            return ""
        playlist = self._actions.import_m3u_as_playlist(path, name)
        count = len(self._actions.collections.playlists.members(playlist.id))
        return f"Imported {count} track(s) into the playlist {playlist.name!r}"

    def _export_m3u(self, argument=None) -> str:
        browser = self._actions.browser
        ref = browser.current()
        path, _ = QFileDialog.getSaveFileName(
            self._parent,
            "Export the collection as M3U",
            str(Path(self._last_directory) / f"{ref.name}.m3u"),
            "M3U playlists (*.m3u);;All files (*)",
        )
        if not path:
            return ""
        self.remember_directory(path)
        self._actions.export_current(path)
        return f"Exported {ref.name!r} to {Path(path).name}"

    def _remove_duplicates(self, argument=None) -> str:
        """Take the repeated copies out of the queue."""
        removed = self._actions.remove_duplicates()
        if not removed:
            return "There were no duplicate tracks"
        return f"Removed {removed} duplicate track(s) from Now Playing"

    # ---- The questions ----------------------------------------------------

    def _ask_for_name(
        self, title: str, label: str, initial: str = ""
    ) -> Optional[str]:
        """Ask for a name.  An empty answer means no."""
        text, ok = QInputDialog.getText(
            self._parent, title, label, QLineEdit.Normal, initial
        )
        if not ok:
            return None
        text = (text or "").strip()
        return text or None

    def _ask_to_confirm(self, title: str, text: str) -> bool:
        """Ask whether something should really happen."""
        answer = QMessageBox.question(
            self._parent,
            title,
            text,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes
