"""The player's icon in the system tray.

The tray is what makes the player unobtrusive: the window can be put
away, the music keeps playing, and the icon is still there to bring
the window back.

Two things about the tray need care.

The first is that a desktop may not have one at all - a stripped-down
Windows install, a service session, a remote desktop.  Whether there
is a tray is therefore asked about rather than assumed, and when there
is not one the player says so and carries on without it.  The check is
injectable so that both answers can be tried without a desktop.

The second is that the icon cannot be *shown* without a desktop.
The offscreen Qt platform has no system tray at all - asking it
whether there is one says no - although a ``QSystemTrayIcon`` can be
built and driven there perfectly well.  So the *menu* is kept apart
from the *icon*: the menu - the actions, their labels, what they
raise - is the part with any behaviour in it, and it can be built and
driven anywhere.  The icon is the part that puts it on the screen.
"""

from __future__ import annotations

import logging
from typing import Callable, Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

logger = logging.getLogger(__name__)


def system_tray_available() -> bool:
    """Whether this desktop has a system tray at all."""
    return QSystemTrayIcon.isSystemTrayAvailable()


class TrayController(QObject):
    """The tray icon, and the menu that hangs off it.

    The menu is always built, whether or not there is an icon to show
    it in, so that what the menu does can be driven and checked
    without a desktop.

    Parameters
    ----------
    icon
        The artwork for the tray icon - the player's own.
    available
        Whether there is a system tray.  Defaults to asking the
        desktop.
    icon_factory
        Builds the tray icon.  Defaults to :class:`QSystemTrayIcon`.
    """

    #: The window should come to the front, or go away again.
    toggle_window_requested = Signal()

    #: The window should come to the front, whatever it is doing now.
    show_window_requested = Signal()

    #: The music should start, or stop.
    play_pause_requested = Signal()

    #: The next track.
    next_requested = Signal()

    #: The track before this one.
    previous_requested = Signal()

    #: The player should shut down.
    quit_requested = Signal()

    def __init__(
        self,
        icon: Optional[QIcon] = None,
        parent: Optional[QObject] = None,
        *,
        available: Optional[Callable[[], bool]] = None,
        icon_factory: Optional[Callable[[QIcon], QSystemTrayIcon]] = None,
    ) -> None:
        super().__init__(parent)
        self._icon = icon if icon is not None else QIcon()
        self._available = available if available is not None else system_tray_available
        self._icon_factory = (
            icon_factory if icon_factory is not None else QSystemTrayIcon
        )

        self._menu = QMenu()
        self._show_hide = self._menu.addAction("Show OldSkul")
        self._show_hide.triggered.connect(self.toggle_window_requested)
        self._play_pause = self._menu.addAction("Play")
        self._play_pause.triggered.connect(self.play_pause_requested)
        self._next = self._menu.addAction("Next")
        self._next.triggered.connect(self.next_requested)
        self._previous = self._menu.addAction("Previous")
        self._previous.triggered.connect(self.previous_requested)
        self._menu.addSeparator()
        self._quit = self._menu.addAction("Quit OldSkul")
        self._quit.triggered.connect(self.quit_requested)

        self._tray: Optional[QSystemTrayIcon] = None
        if self._available():
            self._build_tray()
        else:
            logger.info("There is no system tray on this desktop")

    # ---- The icon --------------------------------------------------------

    def _build_tray(self) -> None:
        """Put the icon in the tray."""
        try:
            tray = self._icon_factory(self._icon)
        except Exception:  # pragma: no cover - defensive
            logger.warning("Could not create the tray icon", exc_info=True)
            return
        self._tray = tray
        tray.setToolTip("OldSkul Player")
        tray.setContextMenu(self._menu)
        # Clicking the icon brings the window back: it is the way out
        # of the tray, and it has to be a way out.
        try:
            tray.activated.connect(self._on_activated)
        except Exception:  # pragma: no cover - defensive
            logger.warning("The tray icon gave no activation signal")
        tray.show()

    def _on_activated(self, reason) -> None:
        """The tray icon was clicked."""
        self.show_window_requested.emit()

    @property
    def available(self) -> bool:
        """Whether there is a tray icon on the screen."""
        return self._tray is not None

    def hide(self) -> None:
        """Take the icon off the screen.

        The player is shutting down, so the icon has no more to say.
        """
        if self._tray is not None:
            self._tray.hide()

    @property
    def menu(self) -> QMenu:
        """The menu the icon shows."""
        return self._menu

    # ---- What the menu says ---------------------------------------------

    def set_window_visible(self, visible: bool) -> None:
        """Say whether the window is on the screen.

        The one action does both, so its label has to say which of the
        two it is about to do.
        """
        self._show_hide.setText("Hide OldSkul" if visible else "Show OldSkul")

    def set_playing(self, playing: bool) -> None:
        """Say whether the music is playing."""
        self._play_pause.setText("Pause" if playing else "Play")

    def actions(self) -> list:
        """The menu's actions, in order.

        The separator is left out: it is not an action anybody can do.
        """
        return [
            action
            for action in self._menu.actions()
            if not action.isSeparator()
        ]
