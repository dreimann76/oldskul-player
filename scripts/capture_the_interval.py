"""Capture the moment between the rounds, and the encounter's own look.

    .\\.venv\\Scripts\\python.exe scripts\\capture_the_interval.py [folder]

Two things are photographed:

* **the moment between the rounds** — the relic acknowledging the
  answer, in a bright emerald pulse and with the round's runes lit
  together, and the head dipped a little;
* **the encounter's own look**, before and after it was made darker,
  so that the difference can be judged rather than argued about.

Nothing is heard: the soundtrack and the relic's voice are muted at
the output.  Nothing is shown on the desktop either: the window is
built and never shown, and it is driven with the offscreen platform.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("OLDSKUL_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

FOLDER = Path(
    sys.argv[1] if len(sys.argv) > 1
    else Path(os.environ.get("TEMP", ".")) / "oldskul-interval"
)

#: The five notes of the secret, as jaw positions.
SECRET = (3, 4, 5, 2, 1)

#: The darkening the encounter wore before it was made darker.
BEFORE = 0.30

#: The darkening it wears now.
AFTER = 0.375


def say(*parts) -> None:
    print(*parts, flush=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull import window as window_module
    from oldskul.skull.encounter import State, _rune_id
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    FOLDER.mkdir(parents=True, exist_ok=True)

    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=ThemeManager().get("classic"),
        framing="close-up",
    )
    window._relic._value = 1.0
    window._relic._target = 1.0

    encounter = window._encounter

    # ---- The first contact ------------------------------------------------
    for position in SECRET:
        encounter.press(_rune_id(position))
        _pump(app, window, 0.2)
    _pump(app, window, 1.0)
    say("the encounter has begun:", encounter.state().value)

    # ---- The look, before and after ---------------------------------------
    # It is taken while the encounter is under way, because that is
    # when the encounter's darkening is in force.
    for darkening in (BEFORE, 0.375, 0.55, 0.68, 0.80, 0.88):
        window_module.ENCOUNTER_DARKENING = darkening
        name = f"look-{darkening:.3f}".replace(".", "-")
        _capture(window, FOLDER / f"{name}.png")
        say(f"   the look at the darkening {darkening}: {name}.png")
    window_module.ENCOUNTER_DARKENING = AFTER

    # ---- The conversation, and the moment ---------------------------------
    _until(encounter, State.AWAITING)
    say("the round:", encounter.expected())
    for position in encounter.expected():
        encounter.press(_rune_id(position))
        _pump(app, window, 0.1)

    say("the state after the round:", encounter.state().value)
    # The pulse is at its brightest about half way through the moment.
    for index in range(4):
        _pump(app, window, 0.35)
        _capture(window, FOLDER / f"moment-{index}.png")
    say("the eyes are:", encounter.eyes())
    say("the head is down:", round(encounter.pitch(), 2), "degrees")

    window.close()
    return 0


def _capture(window, path: Path) -> None:
    """Take the picture the window paints, and write it out."""
    picture = window._render_picture()
    if picture.save(str(path), "PNG"):
        say("   the picture is", path)


def _pump(app, window, seconds: float) -> None:
    """Turn the window's clock for so long."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)


def _until(encounter, state, limit: float = 60.0) -> bool:
    """Turn the window's clock until the encounter is in a state."""
    end = time.monotonic() + limit
    while time.monotonic() < end:
        encounter.update(0.05)
        if encounter.state() is state:
            return True
    return False


if __name__ == "__main__":
    sys.exit(main())
