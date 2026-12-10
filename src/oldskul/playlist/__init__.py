"""Playlist subsystem.

Phase 3 additions:
- :mod:`oldskul.playlist.model` - the :class:`Playlist` data class
  (an ordered list of :class:`oldskul.audio.player.Track` with a
  current-track cursor and wrap-around navigation).
- :mod:`oldskul.playlist.m3u` - M3U / M3U8 import and export.
- :mod:`oldskul.playlist.scanner` - filesystem scan for audio files
  (single folder or recursive).

Nothing here touches Qt; everything is pure data or filesystem I/O.
"""
