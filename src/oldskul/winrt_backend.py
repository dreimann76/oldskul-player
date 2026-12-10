"""The Windows media session, driven through the Windows Runtime.

This is the only module in OldSkul that talks to the Windows Runtime.
It is imported from inside
:func:`oldskul.windows_media.create_media_integration`, so nothing
loads it unless a media session is actually wanted - which is what
keeps the player working on a machine without these packages, and on
platforms that have no Windows Runtime at all.

The session is owned by a ``MediaPlayer`` that is never given a
source.  It exists so that Windows has something to talk to; Qt
Multimedia remains the only thing that plays music.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Callable, Optional

from winrt.windows.media import (
    MediaPlaybackStatus,
    MediaPlaybackType,
    SystemMediaTransportControlsButton,
    SystemMediaTransportControlsTimelineProperties,
)
from winrt.windows.media.playback import MediaPlayer

logger = logging.getLogger(__name__)

#: The buttons Windows can press, and the command each one means.
#:
#: The values are the projection's, and are not the ones the older
#: documentation gives: NEXT is 6 and PREVIOUS is 7 here.
_BUTTON_COMMANDS = {
    SystemMediaTransportControlsButton.PLAY: "play",
    SystemMediaTransportControlsButton.PAUSE: "pause",
    SystemMediaTransportControlsButton.STOP: "stop",
    SystemMediaTransportControlsButton.NEXT: "next",
    SystemMediaTransportControlsButton.PREVIOUS: "previous",
}

#: The playback states the player reports, and the ones Windows uses.
_STATES = {
    "playing": MediaPlaybackStatus.PLAYING,
    "paused": MediaPlaybackStatus.PAUSED,
    "stopped": MediaPlaybackStatus.STOPPED,
}


class WinRtMediaBackend:
    """A Windows media session, and nothing more."""

    def __init__(self) -> None:
        self._player = MediaPlayer()
        # The automatic command manager would make the session drive
        # the MediaPlayer's own playback.  We want the session and
        # nothing else, so it is turned off before anything else
        # happens.
        self._player.command_manager.is_enabled = False

        self._smtc = self._player.system_media_transport_controls
        self._smtc.is_enabled = True
        for name in ("is_play_enabled", "is_pause_enabled", "is_next_enabled",
                     "is_previous_enabled", "is_stop_enabled"):
            setattr(self._smtc, name, True)

        self._command_token = self._smtc.add_button_pressed(self._on_button)
        self._seek_token = self._smtc.add_playback_position_change_requested(
            self._on_seek
        )
        logger.info("A Windows media session was opened")

    # ---- What is playing -------------------------------------------------

    def set_now_playing(self, title: str, artist: str, album: str) -> None:
        updater = self._smtc.display_updater
        updater.type = MediaPlaybackType.MUSIC
        updater.music_properties.title = title
        updater.music_properties.artist = artist
        updater.music_properties.album_title = album
        updater.update()

    def set_state(self, state: str) -> None:
        status = _STATES.get(state, MediaPlaybackStatus.STOPPED)
        self._smtc.playback_status = status

    def set_position(self, seconds: float, duration: float) -> None:
        timeline = SystemMediaTransportControlsTimelineProperties()
        timeline.start_time = timedelta(0)
        timeline.end_time = timedelta(seconds=max(0.0, duration))
        timeline.position = timedelta(seconds=max(0.0, seconds))
        # The seek window: how far the flyout's scrubber may be
        # dragged in one go.
        timeline.min_seek_time = timedelta(seconds=5)
        timeline.max_seek_time = timedelta(seconds=5)
        self._smtc.update_timeline_properties(timeline)

    def set_enabled(self, enabled: bool) -> None:
        self._smtc.is_enabled = bool(enabled)

    # ---- What Windows asks for -------------------------------------------

    def set_command_handler(
        self, handler: Callable[[str], None]
    ) -> None:
        self._command_handler = handler

    def set_seek_handler(self, handler: Callable[[float], None]) -> None:
        self._seek_handler = handler

    def _on_button(self, sender, args) -> None:
        """Windows pressed a button."""
        command = _BUTTON_COMMANDS.get(args.button)
        if command is None:
            return
        handler = getattr(self, "_command_handler", None)
        if handler is not None:
            handler(command)

    def _on_seek(self, sender, args) -> None:
        """Windows asked for the playhead to be moved."""
        handler = getattr(self, "_seek_handler", None)
        if handler is None:
            return
        handler(args.requested_playback_position.total_seconds())

    # ---- The end ---------------------------------------------------------

    def close(self) -> None:
        """Let the session go."""
        try:
            self._smtc.remove_button_pressed(self._command_token)
            self._smtc.remove_playback_position_change_requested(
                self._seek_token
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Could not remove the media handlers: %s", exc)
        try:
            self._player.close()
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Could not close the media player: %s", exc)
        logger.info("The Windows media session was released")
