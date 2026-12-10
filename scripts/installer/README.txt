OldSkul Player
Version 1.0.0 - Windows x64 (64-bit)

A retro-inspired desktop music player.  Your music, your machine,
your old school.


STARTING IT
-----------

OldSkul is in your Start menu, under "OldSkul".  If you asked for a
desktop shortcut when it was installed, it is there too.

The program itself is in:

    %LOCALAPPDATA%\Programs\OldSkul\

and the file to run is oldskul.exe in that folder.

Windows may show a warning the first time you run it, because the
executable is not signed.  Choose "More info", and then "Run anyway".

Nothing is written beside oldskul.exe.  The player's settings, its
collections and its log live in

    %APPDATA%\OldSkulPlayer\

To keep a profile beside the program instead - on a USB stick, say -
set the environment variable OLDSKUL_CONFIG_DIR to a folder before
you start it.


REQUIREMENTS
------------

Windows 10 or Windows 11, 64-bit.

FFmpeg is not bundled.  It is needed only for Record Demo, and the
player looks for it in OLDSKUL_FFMPEG, beside oldskul.exe, in the
places it is usually installed - Shotcut and HandBrake both ship a
copy - or on the PATH.


THE TWO FACES
-------------

The player has two interfaces, and they are the same player: the
music, the queue, the volume and the settings belong to the player,
not to the window, so nothing is lost when you move between them.

The conventional interface is the one most people will want: a
brushed-metal window with an LCD-style title display that scrolls
long names, real SVG transport buttons, a dockable spectrum
visualizer driven by a real FFT over the decoded audio, and a
playlist pane.

The Skull Relic is the other one.  It is a frameless, translucent
window drawn from the skull artwork, so the skull *is* the interface:
there is no title bar and no background panel, and the window's hit
area is the artwork's own silhouette, so the empty canvas does not
swallow clicks.  The artwork's own features are the controls - the
teeth are the transport, the cheeks are shuffle and repeat, the
lower-left dial is the volume, and the jaw is the seek bar.  The eyes
carry the live information: the track's title scrolls along a curve
inside the O's dark eye-patch, and the S lights up with the music's
spectrum while showing the time, the format and the channel layout.

Switch with View > Skull Relic Interface, or from the skull's
right-click menu.


PLAYING
-------

Drag files onto the window to add them, or use File > Open.  Drop a
folder to add everything inside it.  An M3U playlist can be opened
and saved.

    Space                   play and pause
    Ctrl+O                  open files
    Ctrl+M                  mute
    Ctrl+L                  show and hide the playlist
    Ctrl+Left / Ctrl+Right  previous and next track
    Ctrl+S                  shuffle
    Ctrl+R                  the repeat mode
    Left / Right            seek
    Up / Down               the volume
    Ctrl+J                  the live controls: the visualiser in the
                            conventional interface, the relic's
                            lighting and animation in the Skull Relic

Closing the window puts the player away in the tray, and the music
goes on playing.  Quitting from the tray ends it.

The player comes back up where it was left: the same track, at about
the same place in it, with the same queue, modes, volume and window.
It opens paused, never playing by itself.


RECORDING
---------

Right-click the skull > Record Demo > Start Recording records the
running relic and the music playing with it into an MP4 - H.264 at
1920 x 1080 and 30 fps, with AAC stereo sound taken from the music
file and lined up with the picture.  The frames are the window's own
painting, so only the skull is recorded.  FFmpeg does the encoding
and is not bundled; see Requirements above.


SKINS
-----

Themes are discovered, not hard-coded: drop a skin folder in and it
appears in the menu.  Three ship with the player - OldSkul Classic,
OldSkul Neon and OldSkul Relic - and a skin can bring its own
artwork for every part of the interface.


WHERE THINGS ARE
----------------

    oldskul.exe                the player
    _internal\                 the libraries it runs on - Qt, the
                               FFmpeg inside it, and the Python
                               runtime.  They are ordinary files,
                               and they are there so that they can
                               be replaced: THIRD-PARTY-NOTICES.txt
                               says how, and why.
    README.txt                 this file
    RELEASE-NOTES.txt          what is in this release
    LICENSE.txt                the licence of the player's own code
    THIRD-PARTY-NOTICES.txt    the components this build carries, and
                               their licences


UNINSTALLING
------------

Uninstall OldSkul from Windows' list of installed applications, in
Settings > Apps.  The application files and the shortcuts go.

Your settings, your playlists and your favourites stay.  They live
in %APPDATA%\OldSkulPlayer\, which is yours, and which the
installer does not touch.


LICENCE
-------

The player's own code is MIT licensed - see LICENSE.txt.  The
components this build carries keep their own licences, and those are
set out in THIRD-PARTY-NOTICES.txt.


OldSkul Player 1.0.0
