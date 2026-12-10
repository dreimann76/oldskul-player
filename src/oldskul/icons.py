"""The application icon.

The icon lives beside the package modules (``oldskul.png`` for the running
application, ``oldskul.ico`` for the PyInstaller executable) and is
resolved through ``importlib.resources`` so it works from a source
checkout, an installed wheel and a frozen bundle alike.
"""

from __future__ import annotations

import logging
import os
from importlib.resources import files
from pathlib import Path

from PySide6.QtGui import QIcon

logger = logging.getLogger(__name__)

ICON_FILENAME = "oldskul.png"


def app_icon_path() -> Path:
    """Absolute path to the bundled application icon."""
    resource = files("oldskul").joinpath(ICON_FILENAME)
    return Path(os.fspath(resource))


def load_app_icon() -> QIcon:
    """Load the application icon.

    Returns an empty ``QIcon`` (rather than raising) if the resource is
    missing, so a packaging mistake cannot stop the app from starting.
    """
    try:
        icon = QIcon(str(app_icon_path()))
    except Exception:  # pragma: no cover - defensive
        logger.warning("Could not load the application icon", exc_info=True)
        return QIcon()

    if icon.isNull():
        logger.warning("Application icon is missing or unreadable: %s", ICON_FILENAME)
    return icon
