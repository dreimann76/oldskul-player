THIRD-PARTY NOTICES
===================

OldSkul Player 1.0.0 carries the components listed below.  Each one
keeps its own licence, and those licences are set out here.

The player's own code is MIT licensed; see `LICENSE`.  The Skull
Relic's artwork is the project's own work and is distributed with the
project under the same terms; see
[docs/artwork-provenance.md](docs/artwork-provenance.md) and the note
at the end of this file.

Nothing in this list is covered by the project's MIT licence.


THE SOUNDS
-----------

Every sound in the player is a recording made by somebody else.  They
are credited here, and the full notes - what was changed in each
recording and, just as importantly, what was not - travel inside the
executable itself, in the file `LICENSES.md`, at

    oldskul/skull/assets/skull_relic/sounds/LICENSES.md

The bronze bell
    "Bronze Bell 2" by benboncan
    https://freesound.org/people/benboncan/sounds/62587/
    Licence: Creative Commons Attribution 4.0 (CC BY 4.0)
    Attribution is required by this licence, and is given here.
    Changed: pitch-shifted to each of the seven notes, and given a
    release.  Otherwise untouched.

The horn
    "Small Shofar" by Sauron974
    https://freesound.org/people/sauron974/sounds/223368/
    Licence: CC0 1.0 - a public domain dedication.  No attribution is
    required; it is given as a matter of record.
    Changed: pitch-shifted to each of the seven notes, and given a
    release.  Otherwise untouched.

The chimes
    "Single Chime" by steffcaffrey
    https://freesound.org/people/steffcaffrey/sounds/449946/
    Licence: CC0 1.0.
    Changed: shortened, given a smooth release, and the two lower
    versions made from the same strike by shifting it down.
    Otherwise untouched.

The dark war horns
    "War Horn (Dark Cinematic Sound Effect)" by anderson91santos
    https://freesound.org/people/anderson91santos/sounds/714562/
    Licence: CC0 1.0 - checked against the original metadata on
    2026-11-25, before Release 1.
    Used for: the horns in the two soundtracks and in the voices.

The wind
    by HYPERBLOODHELL
    https://freesound.org/people/hyperbloodhell/sounds/693460/
    Licence: CC0 1.0.
    Used for: the bed of one of the two soundtracks.

The fire
    by soundofsong
    https://freesound.org/people/soundofsong/sounds/650574/
    Licence: CC0 1.0.
    Used for: part of the bed of the other soundtrack.

The Fire Trap
    by qubodup
    https://freesound.org/people/qubodup/sounds/739487/
    Licence: CC0 1.0.
    Used for: part of the bed of the other soundtrack.

The transition
    from Pixabay
    https://pixabay.com/sound-effects/film-special-effects-blizzard-transition-463210/
    Licence: the Pixabay Content License.
    The licence allows the content to be modified and adapted into new
    works, and forbids selling or distributing it on a standalone
    basis.  What ships here is a finished soundtrack - a horn and a
    bed placed, levelled and mixed into something new - and the
    original recording is not shipped at all.

One of the three sound effects is original synthesis, made by the
project from nothing; there is no third-party sample in it.

The artwork, the icons and the sounds the project made itself are the
project's own.


THE LIBRARIES
--------------

Qt for Python
    PySide6 6.12.0, PySide6-Essentials 6.12.0, PySide6-Addons 6.12.0 and
    shiboken6 6.12.0
    https://pypi.org/project/PySide6/
    Licence: GNU Lesser General Public License v3.0 only.  (PySide6 is
    offered under LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only; this
    build is distributed under the LGPL terms.)
    The Qt libraries themselves are under the LGPL v3.
    The Qt WebEngine and Qt PDF modules are **not** part of this
    distribution: the player does not use them and they are not
    shipped.

FFmpeg
    9.0.1, as shipped inside Qt for Python
    https://ffmpeg.org/
    Licence: GNU Lesser General Public License v2.1 or later.
    The build carried here was configured without --enable-gpl and
    without --enable-nonfree, and links no GPL-only component.

The audio tag reader
    tinytag 2.3.2
    https://pypi.org/project/tinytag/
    Licence: MIT.
    Copyright (c) 2014-2026 Tom Wallroth, Mat (mathiascode), et al.

The Windows media bindings
    winrt-runtime 4.1.0, winrt-Windows.Foundation 10.0.28000.2957,
    winrt-Windows.Foundation.Collections 10.0.28000.2957,
    winrt-Windows.Media 10.0.28000.2957,
    winrt-Windows.Media.Control 10.0.28000.2957,
    winrt-Windows.Media.Playback 10.0.28000.2957 and
    winrt-Windows.Storage.Streams 10.0.28000.2957
    https://pypi.org/project/winrt-runtime/
    Licence: MIT.

Python
    the Python runtime, and the standard library it carries
    https://www.python.org/
    Licence: the Python Software Foundation License.

OpenSSL
    3.0.16, as shipped inside Python
    https://www.openssl.org/
    Licence: the Apache License 2.0.  It is there for Python's own
    TLS support, and the player does not use it: the player speaks to
    no network at all.


REPLACING THE LGPL LIBRARIES
-----------------------------

The LGPL lets you replace the libraries this program runs on with a
modified build of your own.  That right is meant to be real and not
a sentence in a notice, so the libraries are ordinary files in the
_internal folder, beside the executable, and nothing is packed into
the executable itself.

The files you may replace are the ones under:

    _internal/PySide6/       the Qt libraries, the FFmpeg libraries and
                             the multimedia plugin
    _internal/shiboken6/     the shiboken6 runtime

To use a modified build of your own, put your own files in those
places, keeping the file names the loader asks for, and start
oldskul.exe as usual.  The loader will use yours in place of the ones
that shipped.

The source of the player itself is published here:

    https://github.com/dreimann76/oldskul-player

and the source of the covered libraries is published here:

    PySide6 and shiboken6:  https://pypi.org/project/PySide6/
    Qt:                     https://download.qt.io/official_releases/
    FFmpeg:                 https://ffmpeg.org/download.html
    Mesa:                   https://www.mesa3d.org/

**The corresponding source is published with this release**, so that
the source of every covered library that is in this distribution can
be had without going anywhere else: the archives of the exact
versions in the bundle, together with the Installation Information -
how to build each one and how to put a modified build back where the
player will load it.  The full licence texts travel with the program,
in the licences folder beside it.

The Qt WebEngine and Qt PDF modules are not part of this
distribution, so the LGPL asks nothing about them.


WHAT IS STILL OPEN
------------------

Neither the player nor its installer is signed.  Windows may show a
warning the first time it is run.

The artwork carries its own notice, and the sounds are either in the
public domain or attributed; both are set out above.
