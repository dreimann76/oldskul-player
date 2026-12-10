"""Scanning a folder of music, away from the GUI thread.

Reading the metadata of a thousand files takes a second or two, and
doing it on the GUI thread stops the window dead while it happens. The
scan is therefore done by a worker, and the tracks are handed over when
it is finished.

The worker can be **cancelled**: it stops between files, and what it
has already found is still delivered. It is also **bounded**: it sends
one message, with the whole list, rather than a message per file - so
a big folder cannot drown the GUI thread in events.

The task is a :class:`QRunnable` on the global thread pool. Its
signals are connected to ordinary slots, so a window that has been
closed while the scan was running is simply not called back.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable, List, Optional

from PySide6.QtCore import QObject, QRunnable, Signal

from oldskul.audio.player import Track
from oldskul.playlist.scanner import is_audio_file, scan_folder

logger = logging.getLogger(__name__)


class ScanSignals(QObject):
    """What a running scan says."""

    #: The tracks that were found.
    finished = Signal(list)

    #: A message for the user, if the scan could not be done.
    failed = Signal(str)


class ScanTask(QRunnable):
    """Scans folders for music, on a worker thread."""

    def __init__(
        self,
        paths,
        recursive: bool = True,
    ) -> None:
        super().__init__()
        self._paths = [Path(path) for path in paths]
        self._recursive = recursive
        self._cancelled = threading.Event()
        self.signals = ScanSignals()

    # ---- Cancelling -------------------------------------------------------

    def cancel(self) -> None:
        """Ask the scan to stop.

        The scan stops between files, and what it has found so far is
        still delivered: a partly-scanned folder is better than none.
        """
        self._cancelled.set()

    def cancelled(self) -> bool:
        """Whether the scan has been asked to stop."""
        return self._cancelled.is_set()

    # ---- The work --------------------------------------------------------

    def run(self) -> None:  # pragma: no cover - exercised through the pool
        tracks: List[Track] = []
        try:
            for path in self._paths:
                if self._cancelled.is_set():
                    break
                if path.is_dir():
                    tracks.extend(
                        scan_folder(
                            path,
                            recursive=self._recursive,
                            cancelled=self._cancelled.is_set,
                        )
                    )
                elif path.is_file() and is_audio_file(path):
                    try:
                        tracks.append(Track.from_file(path))
                    except Exception as exc:
                        logger.debug("Skipping %s (%s)", path, exc)
        except Exception as exc:
            logger.warning("The folder could not be scanned: %s", exc)
            self.signals.failed.emit(str(exc))
            return
        self.signals.finished.emit(tracks)


class FolderScanner(QObject):
    """Runs one scan at a time, and keeps hold of it.

    Starting a scan while one is running cancels the one that is: the
    user has asked for something else, and the old answer is not what
    they want any more.
    """

    #: The tracks that were found.
    finished = Signal(list)

    #: A message for the user, if the scan could not be done.
    failed = Signal(str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._task: Optional[ScanTask] = None

    def scan(self, paths, recursive: bool = True) -> None:
        """Scan the given folders, in the background."""
        self.cancel()
        task = ScanTask(paths, recursive=recursive)
        task.signals.finished.connect(self._on_finished)
        task.signals.failed.connect(self._on_failed)
        self._task = task
        from PySide6.QtCore import QThreadPool

        QThreadPool.globalInstance().start(task)

    def cancel(self) -> None:
        """Stop the scan that is running, if there is one."""
        if self._task is not None:
            self._task.cancel()
            self._task = None

    def is_running(self) -> bool:
        """Whether a scan is running."""
        return self._task is not None and not self._task.cancelled()

    # ---- Internal --------------------------------------------------------

    def _on_finished(self, tracks) -> None:
        self._task = None
        self.finished.emit(list(tracks))

    def _on_failed(self, message: str) -> None:
        self._task = None
        self.failed.emit(message)
