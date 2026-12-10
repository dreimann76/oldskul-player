"""Capture the developer's panel, for looking at.

The picture is written to ``docs/images/developer/the-developer-panel.png``
- the panel as it is now, with the debug overlay in it.

The window is built but never shown, so nothing appears on the
desktop, and the platform is left alone: the offscreen one has an
empty font database on this machine and every glyph would come out as
a tofu box.

    python scripts/capture_the_developer_panel.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# The offscreen platform has no fonts on this machine, so the panel
# would be captured as a page of boxes.  Take it away, unless the
# caller asked for it on purpose.
if os.environ.get("OLDSKUL_HEADLESS_CAPTURE") != "1":
    os.environ.pop("QT_QPA_PLATFORM", None)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from oldskul.audio.player import AudioEngine  # noqa: E402
from oldskul.playlist.model import Playlist  # noqa: E402
from oldskul.skull.window import SkullPlayerWindow  # noqa: E402

OUT = ROOT / "docs" / "images" / "developer" / "the-developer-panel.png"


def main() -> int:
    from oldskul.ui.theme_manager import ThemeManager

    app = QApplication.instance() or QApplication([])

    window = SkullPlayerWindow(
        AudioEngine(), Playlist(), theme=ThemeManager().get("classic")
    )
    window._show_the_developer_panel()
    app.processEvents()

    panel = window._developer_panel
    panel.resize(620, 820)
    app.processEvents()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.grab().save(str(OUT))
    print(f"wrote {OUT}")

    panel.close()
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
