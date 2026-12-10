"""OldSkul Player.

A retro-inspired, skinnable desktop music player.

This package initializer does TWO important things before any submodule is
imported, in this order:

1. Force the Qt Multimedia backend to FFmpeg. Qt's default Windows Media
   Foundation backend has a known bug on Windows 11 that prevents
   ``QMediaPlayer`` from playing MP3 reliably. Setting the env var before
   any PySide6 import is the documented workaround.
2. Expose the package version.
"""

from __future__ import annotations

import os

# MUST be set before any PySide6 import. Idempotent: if the user has already
# chosen a backend (e.g. for testing), do not override.
os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")

#: The version, as it is written for a person to read.  The package's
#: own metadata spells the same thing the way pip does, as
#: ``1.0.0``.
__version__ = "1.0.0"
__all__ = ["__version__"]
