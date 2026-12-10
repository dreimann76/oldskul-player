"""Keeping a window above ordinary ones.

Qt's way of saying "stay above other windows" is the
``WindowStaysOnTopHint`` flag.  Setting it on a window that is already
on the screen makes Qt hide the window and show it again, which is
visible: the window flickers, and on some desktops it lands somewhere
else entirely.

So the flag is set carefully: where the window was is remembered and
put back, and the window that had the keyboard keeps it.  Toggling
"Always on Top" should change one thing and one thing only - whether
the player floats.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget

from .window_chrome import set_dark_title_bar

logger = logging.getLogger(__name__)


def is_topmost(window: QWidget) -> bool:
    """Whether the window stays above ordinary ones."""
    return bool(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)


def set_topmost(window: QWidget, on: bool) -> None:
    """Put the window above ordinary ones, or take it back down.

    The window is left where it was, the size it was, and whichever
    window had the keyboard still has it.  A player that jumps about
    when a setting is changed is a player the user has to tidy up
    afterwards.
    """
    if is_topmost(window) == bool(on):
        return

    was_visible = window.isVisible()
    geometry = window.geometry()
    active = QApplication.activeWindow()

    window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, bool(on))

    if was_visible:
        # Changing the flag makes Qt hide the window and show it
        # again.  Putting it back exactly where it was keeps it from
        # moving; showing it without raising it keeps it from taking
        # the focus off whatever had it.
        if not window.isVisible():
            window.setVisible(True)
        window.setGeometry(geometry)

    if (
        active is not None
        and active is not window
        and active.isVisible()
        and QApplication.activeWindow() is not active
    ):
        active.activateWindow()

    # Changing the flag gives the window a new native handle, and the
    # dark title bar belongs to the handle.  So it is asked for again.
    set_dark_title_bar(window)

    logger.info(
        "The window %s above ordinary windows",
        "now stays" if on else "no longer stays",
    )
