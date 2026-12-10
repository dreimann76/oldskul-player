"""Allow ``python -m oldskul`` to launch the application.

The ``QT_MEDIA_BACKEND=ffmpeg`` env var is already forced by
``oldskul/__init__.py`` before this module is loaded.
"""

from __future__ import annotations

import sys

from oldskul.app import main

if __name__ == "__main__":
    sys.exit(main())
