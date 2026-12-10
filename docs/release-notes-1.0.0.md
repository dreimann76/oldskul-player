OldSkul Player 1.0.0 - release notes
====================================

The first release.  It is built from one verified commit, and it is
published two ways: as a Windows installer, and as a portable folder.


WHAT IS IN IT
-------------

Two interfaces, one player.

The conventional interface is a brushed-metal window with an LCD-style
title display that scrolls long names, real SVG transport buttons, a
dockable spectrum visualizer driven by a real FFT over the decoded
audio, and a playlist pane.

The Skull Relic is a frameless, translucent window drawn from the
skull artwork, so the skull *is* the interface: no title bar and no
background panel, and the window's hit area is the artwork's own
silhouette, so the empty canvas does not swallow clicks.  The
artwork's own features are the controls - the teeth are the transport,
the cheeks are shuffle and repeat, the lower-left dial is the volume,
and the jaw is the seek bar.  The eyes carry the live information: the
track's title scrolls along a curve inside the O's dark eye-patch, and
the S lights up with the music's spectrum while showing the time, the
format and the channel layout.

Both belong to one player, so the music, the queue, the volume and the
settings follow you between them.

Also in it: playlists and M3U; drag-and-drop; loop and shuffle; the
system tray; the session that comes back where it was left; skins that
are discovered rather than hard-coded; collections and favourites;
the Windows media controls; and Record Demo, which films the relic
and the music playing with it into an MP4.

No accounts, no network, no advertising, no telemetry.  The player
speaks to nothing.


INSTALLING
----------

The installer installs per user, into

    %LOCALAPPDATA%\Programs\OldSkul

without administrator rights.  It makes a Start menu shortcut called
OldSkul, offers a desktop shortcut if you want one, and registers an
ordinary uninstall entry.  Your music and your settings live in
%APPDATA%\OldSkulPlayer\ and are never touched by installing,
upgrading or uninstalling.

The portable ZIP is the same application in a folder you can put
anywhere: unzip it and run oldskul.exe.  Keep the folder together.

Both carry the same application, byte for byte.


WHAT CHANGED
------------

The release candidate was verified and then renamed.  The changes
between the candidate and this release are the version metadata, the
public documentation, and the artwork's provenance record.

Earlier in the run:

* The audio tag reader changed.  Mutagen is GPL, and it was inside
  the executable; a copyleft library in a shipped binary makes the
  whole of the player a copyleft work, and the player is MIT.
  TinyTag, which is MIT, reads the same six fields for the same
  formats, and it is what reads them now.

* The release became a folder rather than a single file, because the
  LGPL libraries it carries have to be ordinary files that the
  person using it can replace.  A single-file build unpacks them
  into a temporary folder at every launch and throws the folder away.

* The conventional interface was given its memory back.  A window
  made after the music had started used to believe there was no track
  at all: the readout was empty and the progress bar was dead.

* The relic's light was made to follow the music through a switch
  between the two presentations, so that nothing is lost when you
  move between them.


LICENCE
-------

The player's own code is MIT licensed.  The components this build
carries keep their own licences: the sounds are third-party
recordings, each credited; the LGPL libraries are ordinary files in
the _internal folder, and the notices say how to replace them.

The source of the LGPL libraries, at the exact versions this build
carries, is published with the release, together with the
instructions for building a modified one and putting it back where
the player will load it.  The licence texts themselves are in the
licences folder, in full.

The Skull Relic's artwork is the project's own work, created for the
project with the assistance of ChatGPT image generation.  Its
provenance is recorded in docs/artwork-provenance.md.

Neither the player nor the installer is signed.  Windows may show a
warning the first time it is run; choose "More info", then "Run
anyway".


OldSkul Player 1.0.0
