"""The keys the player answers to.

Both presentations answer the same keys, so that the player feels
like one program whichever interface is up.  What each key *does*
lives here; the windows wire the keys to it.

Nothing in this module knows about a window: it works with the engine
and the playlist, which is what the keys actually act on.
"""

from __future__ import annotations

import logging
from typing import Callable, Mapping

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QWidget

from oldskul.playlist.loop_mode import LoopMode

logger = logging.getLogger(__name__)

#: How far the arrow keys seek, in seconds.
SEEK_STEP = 5

#: How far the arrow keys move the volume.
VOLUME_STEP = 5

#: The order the repeat mode goes round in: off, all, one, off.
LOOP_CYCLE = (LoopMode.OFF, LoopMode.ALL, LoopMode.ONE)


def seek_relative(engine, delta: int) -> None:
    """Move the playhead by so much, within the track.

    Nothing happens when there is no track: seeking in an empty
    player would only confuse the bar.
    """
    if engine.current_track() is None:
        return
    position = engine.position() + delta
    duration = engine.duration()
    if duration > 0:
        position = max(0.0, min(position, duration))
    else:
        position = max(0.0, position)
    engine.seek(position)


def change_volume(engine, delta: int) -> int:
    """Move the volume by so much, and say where it ended up.

    The level that is moved is the one the user *chose*, not the one
    that can be heard.  While the player is muted the volume is zero,
    and moving that would mean the first press of the volume key
    unmutes at nothing at all.

    Raising the volume above zero takes the mute off, which is what
    the volume slider does.
    """
    value = max(0, min(100, engine.volume_setting() + delta))
    engine.set_volume(value)
    if value > 0 and engine.is_muted():
        engine.set_muted(False)
    return value


def toggle_mute(engine) -> bool:
    """Mute the music, or unmute it.  Say whether it is muted now."""
    muted = not engine.is_muted()
    engine.set_muted(muted)
    return muted


def cycle_repeat(playlist) -> LoopMode:
    """Move the repeat mode round: off, all, one, off.

    Say which mode it ended on.
    """
    try:
        index = LOOP_CYCLE.index(playlist.loop_mode)
    except ValueError:
        index = 0
    playlist.loop_mode = LOOP_CYCLE[(index + 1) % len(LOOP_CYCLE)]
    return playlist.loop_mode


def toggle_shuffle(playlist) -> bool:
    """Turn the shuffle on, or off.  Say whether it is on now."""
    playlist.shuffle = not playlist.shuffle
    return bool(playlist.shuffle)


def install_shortcuts(
    window: QWidget, actions: Mapping[str, Callable[[], None]]
) -> None:
    """Wire a window's keys to their actions.

    The keys are application shortcuts, so they work wherever the
    focus happens to be - which matters for the Skull Relic, whose
    interface is the artwork itself and has no focusable parts.
    """
    for key, slot in actions.items():
        shortcut = QShortcut(QKeySequence(key), window)
        shortcut.setContext(Qt.ApplicationShortcut)
        shortcut.activated.connect(slot)
