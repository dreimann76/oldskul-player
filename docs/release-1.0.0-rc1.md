# OldSkul Player 1.0.0-rc1 — the release record

What was checked, what was found, and what is still open.

This is the record of the release candidate, not a set of instructions.
The candidate itself is built into `release/`, which is not in the
repository: it is a build artefact, like `dist/` and `build/` are.

---

## The source

| | |
|---|---|
| The commit | `b7f7af992387e71a47dd6598efc32002e82ef294` |
| The branch | `feature/relic-light-and-pitch` |
| The message | *Let the conventional interface remember the music* |
| The working tree | clean when the build was made |

The build is made from that commit plus the release metadata changes
that are recorded below, and the commit that carries them.

---

## What was changed for the release

Only the things a release needs, and no features:

| | |
|---|---|
| `pyproject.toml` | the version is `1.0.0rc1`, and the classifier is `4 - Beta` |
| `src/oldskul/__init__.py` | `__version__` is `1.0.0-rc1` |
| `src/oldskul/ui/main_window.py` | the About box names the version instead of the phase it was written in |
| `version_info.txt` | **new** — the Windows version resource |
| `oldskul.spec` | the executable carries that resource, and the build can be a folder rather than a single file (`OLDSKUL_ONEDIR=1`) |
| `src/oldskul/audio/player.py` | **the tag reader changed** — Mutagen is out, TinyTag is in |
| `pyproject.toml`, `requirements.txt` | `mutagen>=1.47` is now `tinytag>=2.3` |

**The executable had no version metadata at all** before this: no
ProductName, no FileVersion, no CompanyName, no copyright.  Windows
showed an empty property sheet.  It now says:

```
FileVersion      : 1.0.0-rc1
ProductVersion   : 1.0.0-rc1
ProductName      : OldSkul Player
CompanyName      : Dave
FileDescription  : OldSkul Player
LegalCopyright   : Copyright (c) 2026 Dave. MIT licensed.
OriginalFilename : oldskul.exe
InternalName     : oldskul
```

---

## The checks

### The regression suite

```
1580 passed in 272.26s (0:04:32)
```

No failures, no skips, no errors.  The suite runs against the source
tree, with the Qt platform set to `offscreen`, so nothing is ever
shown on the desktop.  It was run twice: once before the tag reader
changed, and once after it — the second run is the one above, and
it includes the five new tests that read real MP3 and FLAC files.

### The packaged executable

The build is checked from the inside by a console probe built from the
same packaging specification — so it carries the same bundle, and the
probe can say what the frozen code does.  It checks:

* the bundle's contents, and that every packaged sample resolves
  inside it;
* the sounds themselves — the notes they hold, the length of the
  wrong answer, the gap the chimes fit into;
* the player — the classic presentation building, the rune sounds
  firing, the rituals going forward through their stages;
* a recording made by the frozen build, decoded and checked for the
  notes that were played;
* the appearances, the developer's panel and the direct replay;
* the analyser — that both presentations share one, and that the
  player's tap on its own music survives a window going away;
* the conventional interface's memory — that a window made after the
  music has started knows the track, the length and the playhead;
* that the ordinary interface — the menus and the relic's right-click
  menu — says nothing about the hidden things.

The probe is built as a **folder**, like the release, so that it
carries the same layout and the same `_internal` folder.

### The smoke tests

Both presentations were launched from the packaged executable and
answered:

```
OK: window 'OldSkul Player' (pid 9988) is up and responding.
OK: window 'OldSkul Player - Skull Relic - OldSkul Player' (pid 17452) is up and responding.
```

---

## The bundle audit

`scripts/check_what_is_packaged.py` says what the specification
collects, and `scripts/audit_the_bundle.py` says what the built
executable actually carries.

| | |
|---|---|
| The data files | the themes, the relic's artwork and masks, the rune art, the 23 samples, the licence file that travels with them, and the application icon — nothing else |
| The modules | `oldskul`, `PySide6`, `shiboken6`, `tinytag`, `winrt` and the standard library |
| **Not** in the bundle | pytest, numpy, opencv, IPython, any test fixture, any script, any documentation, any playlist, any audio file that is not one of the 23 samples, and **mutagen** |

The audit says so in its own words:

```
nothing in the bundle that should not be there

the copyleft dependency that IS there, for the record:
  none - there is no copyleft library in the bundle
```

**The artwork is byte for byte the artwork in the repository.**  The
bundle was opened and the picture taken out of it, and the two hashes
are the same:

```
in the repository: 072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9
in the bundle:     072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9
```

The environmental beds are **not** in the bundle, and the packaging
check fails the build if they ever are: the Pixabay licence forbids
shipping them on their own, and only the finished mixes may go out.

---

## The licence audit

Every third-party component in the bundle, with the licence its own
package metadata states:

| | | |
|---|---|---|
| PySide6 6.12.0 and shiboken6 6.12.0 | LGPL-3.0-only *(or GPL-2.0-only or GPL-3.0-only)* | the LGPL option is the one taken |
| FFmpeg 9.0.1 (inside Qt) | LGPL-2.1-or-later | the build carries no `--enable-gpl` and no `--enable-nonfree`, and links no GPL-only component — checked in the DLL's own configuration string |
| Python | PSF-2.0 | the runtime and the standard library |
| winrt-runtime, and the six winrt-Windows packages | MIT | |
| tinytag 2.3.2 | MIT | the audio tag reader — it replaced Mutagen, which is GPL |
| The sounds | CC0, and CC BY 4.0 for the bronze bell | every licence was checked against its source on 2026-11-25 |

### The sounds

Every licence was checked against the page it comes from, on
2026-11-25:

| The recording | By | Licence |
|---|---|---|
| Bronze Bell 2 | benboncan | **CC BY 4.0** — attribution required, and given |
| Small Shofar | Sauron974 | CC0 1.0 |
| Single Chime | steffcaffrey | CC0 1.0 |
| War Horn (Dark Cinematic Sound Effect) | anderson91santos | CC0 1.0 |
| (the wind) | HYPERBLOODHELL | CC0 1.0 |
| (the fire) | soundofsong | CC0 1.0 |
| The Fire Trap | qubodup | CC0 1.0 |
| (the blizzard) | Pixabay | the Pixabay Content License |

**The one the project had flagged as open is now closed.**  The
provenance of the encounter's horn carried the note *"the licence
needs checking against the original metadata before the game is
distributed"*.  It was checked on 2026-11-25: the Freesound page
shows **Creative Commons 0**, and the original file's name is the one
recorded in the provenance.  `LICENSES.md`, `docs/third-encounter.md`
and `experiments/third-encounter/README.md` have been updated to say
so.

---

## The mutagen finding, and what was done about it

**mutagen is `GPL-2.0-or-later`**, and it was inside the executable.
It was the audio tag reader — the player's own code imported it for
MP3 and FLAC tags — and a combined work that carries a GPL library
must be distributed under the GPL, while the player's own code is
MIT.  **The two did not agree, so the candidate was fit to be
reviewed and not fit to be published.**

The question was put to the author, and the answer was: look at
**TinyTag** first, an existing MIT-licensed tag reader, before
writing anything of the project's own.

### What the player actually used

The whole of mutagen's use was six fields, in two places:

| | mutagen | TinyTag |
|---|---|---|
| MP3 duration | `info.length` (seconds) | `.duration` (seconds) |
| MP3 bitrate | `info.bitrate / 1000` (kbit/s) | `.bitrate` (already kbit/s) |
| MP3 channels | `info.channels` | `.channels` |
| MP3 title / artist / album | `tags["TIT2"]`, `["TPE1"]`, `["TALB"]` | `.title`, `.artist`, `.album` |
| FLAC duration | `info.length` | `.duration` |
| FLAC bitrate | `info.bitrate / 1000` | `.bitrate` |
| FLAC channels | `info.channels` | `.channels` |
| FLAC title / artist / album | `tags["title"]`, `["artist"]`, `["album"]` | `.title`, `.artist`, `.album` |

WAV was never read by mutagen — it is read with the standard
library's `wave` module, and it still is.

### TinyTag covers all of it

TinyTag 2.3.2 is **MIT licensed** (Copyright 2014-2026 Tom Wallroth,
Mat (mathiascode), et al.), pure Python, and it reads every container
the player plays.  It gives all six fields for MP3 and FLAC, and its
bitrate is already in kbit/s — which is why the arithmetic changed
from `info.bitrate / 1000` to `int(tag.bitrate)`.

It is also **closer** to mutagen in one respect: mutagen's MP3 reader
sniffed the file's contents, and TinyTag does too when the extension
does not tell it what the file is.

### What was changed

| | |
|---|---|
| `src/oldskul/audio/player.py` | mutagen's two imports became one import of TinyTag, and the two branches that read the tags became one |
| `src/oldskul/playlist/m3u.py` | the unused `_MutagenMP3` import is gone |
| `pyproject.toml`, `requirements.txt` | `mutagen>=1.47` is now `tinytag>=2.3` |
| the docstrings | three of them named mutagen and now name TinyTag |

Mutagen is **not installed** in the development environment any more,
so it cannot be bundled by accident, and the bundle audit says so.

### The tests

`tests/test_audio_tags.py` is new, and it reads **real files**: it
builds a small MP3 — an ID3v2.3 tag and eight real MPEG-1 Layer III
frames — and a small FLAC — a STREAMINFO block and a Vorbis comment
— and reads them through the production code, so that the reader is
proved against the formats and not against a stand-in.

It checks the title, the artist, the album, the length, the bitrate
and the channel count of both, and that a file with no tags keeps its
name as its title, and that a reader which fails does not take the
track down with it.

Two of the three old tests that stood in for mutagen were rewritten
for TinyTag, and the third (in `tests/test_skull_eyetext.py`) with
them.

---

## The LGPL distribution review

**The question.**  PySide6, shiboken6 and the FFmpeg inside Qt are
LGPL.  The LGPL lets the person using the program replace those
libraries with a modified build of their own.  A notice saying so is
not enough: the right has to be **real**.

**What the single-file build could not do.**  A one-file build
unpacks its libraries into a temporary folder at every launch and
throws the folder away at the end of it.  A replaced library would
not survive the next run, so there was no durable place to put one,
and the "Installation Information" the LGPL asks for — the
information needed to install and use a modified version of the
covered library — could not be given for a single file.  **The
single-file build did not meet the requirement.**

**What was done.**  The release is now a **folder**:

```
OldSkul-v1.0.0-rc1-win64/
    oldskul.exe
    _internal/
        PySide6/     Qt6Core.dll, Qt6Widgets.dll, Qt6Multimedia.dll,
                     avcodec-63.dll, avformat-63.dll, avutil-61.dll,
                     swresample-7.dll, swscale-10.dll, and the rest
        shiboken6/   shiboken6.abi3.dll
    README.txt
    RELEASE-NOTES.txt
    LICENSE.txt
    THIRD-PARTY-NOTICES.txt
    SHA256SUMS.txt
```

The covered libraries are ordinary files beside the executable, so
they can be replaced.  `THIRD-PARTY-NOTICES.txt` says which files they
are, how to replace them, and where to get the sources — which is the
Installation Information the LGPL asks for.

**The development build is unchanged.**  `dist/oldskul.exe` is still a
single file, and `dist/` was not touched.  The folder build is made
by setting `OLDSKUL_ONEDIR=1`, in the same specification file, so
there is still only one place where the bundle's contents are
written down.

---

## The install and upgrade tests

Both were run in an isolated environment.  The player's own
application data was only ever read: it was hashed before and after,
and copied into the scratch folder to be worked on.

| | |
|---|---|
| A fresh profile | holds nothing: no ritual unlocked, only the plain look, and the ordinary interface advertises nothing it should not |
| An existing profile | still understood: the profile the player has is read as it stands, and nothing of it is changed |
| The player's own data | not one file of it changed, and nothing was added to it |
| The packaged player | it starts, its window comes up, and it writes its log beside its settings — in the isolated profile, and nowhere else |

`scripts/check_the_release.py` runs all of it, and says so.

**What the player's own profile actually holds.**  It was read, never
written: schema version 10, the Skull Relic as the presentation, the
classic theme, the window's geometry, the volume, the queue, the
current track and where it had got to.  **No ritual is unlocked in
it**, and the relic wears the plain look — so the upgrade test could
not check that an unlocked ritual survives, because there is not one
to survive.  It checks the settings that are there: they are read as
they stand, the profile is not rewritten behind the player's back,
and the player's own files are byte for byte what they were.

### Two failures that were the check's fault, not the player's

The first run of the corrected check failed twice, and both times it
was the check that was wrong:

* **"the note is a control once something has been found"** failed on
  the existing profile.  The check assumed that a profile which is not
  fresh has something found in it — but the player's profile has no
  ritual unlocked, so the note is inert, which is exactly right.  The
  check now asks the right question: the note is a control **if and
  only if** something has been found.
* **"it writes its log beside its settings"** failed.  The check
  stopped the player about a second after it started, before it had
  finished starting up, and then complained that it had written
  nothing.  The check now waits for the file, and waits for the
  **window** rather than for the process — a process is there before
  the player has drawn anything.
* **The copied player showed a startup error.**  The check copied the
  release folder with a pattern that excluded `*.zip` — and
  PyInstaller's `base_library.zip` is one of the files the player
  cannot start without.  The copy now names the executable and the
  `_internal` folder explicitly.

None of them was a defect in the player.

---

## The artefact

| | |
|---|---|
| The folder | `release/OldSkul-v1.0.0-rc1-win64/` |
| The archive | `release/OldSkul-v1.0.0-rc1-win64.zip` — 73,574,081 bytes |
| The archive's SHA-256 | `51ad1258f68bf8865469de0e3f58cbc47f7e13f5639406a558e30b2c64475e07` |
| The executable | `oldskul.exe`, beside the `_internal` folder it runs on |

The checksums of what is in the folder are in
`release/OldSkul-v1.0.0-rc1-win64/SHA256SUMS.txt`:

```
44e9a21c836e072d0767c48b6e4a84d124c57eecc9a907bb27b8dfa4c7619a1c  LICENSE.txt
ead12abebc9d8111641181f1ab3db7e6fe0ced2fbf0c7ec66c8bb1a197aac54a  oldskul.exe
f13a6bb7bb3fdb1af9e455ef5f9a8146f70566a8ccb8b3007bb1fa70c191ba93  README.txt
ddedf2d0edefb044c081bfaac4aaa9dd91be13a449417f4e2ca17989db7226b0  RELEASE-NOTES.txt
fc579c0f2c5c414c3111fb1b0f75c39f6802704181fa73a4980bbfb30670afd5  THIRD-PARTY-NOTICES.txt
```

The development executable in `dist/` was **not** touched: the release
was built into `build/release-dist/` and moved across by hand.  The
development build is still a single file; only the release is a
folder, and the difference is one environment variable in the same
specification.

---

## The installer

The release is published two ways now: the portable folder, and an
installer that puts the player where Windows expects it.  Both carry
the same application — byte for byte — and `docs/installer.md` has the
whole of the installer.

### What it is

Inno Setup 6.7.3, compiled from `scripts/installer/oldskul.iss` by
`scripts/build_the_installer.ps1`.  It packages the release folder
that was already built and verified; it does not rebuild the
application, and it does not change one file of it.

| | |
|---|---|
| By default, per user | `%LOCALAPPDATA%\Programs\OldSkul` |
| Administrator rights | not needed |
| An all-users installation | offered on the first page, into Program Files |
| A Start menu shortcut | "OldSkul" |
| A desktop shortcut | offered, and not taken unless asked for |
| An uninstall entry | "OldSkul Player", with the version and the publisher |
| Launching after the install | a box the user can tick, unticked by default |

### The LGPL, in the installed layout

The covered libraries are copied as ordinary files, and the directory
structure the loader needs is preserved:

```
%LOCALAPPDATA%\Programs\OldSkul\_internal\PySide6\
    Qt6Core.dll, Qt6Widgets.dll, avcodec-63.dll, avformat-63.dll,
    avutil-61.dll, swresample-7.dll, swscale-10.dll, and the rest
%LOCALAPPDATA%\Programs\OldSkul\_internal\shiboken6\
    shiboken6.abi3.dll
```

Nothing is packed into the executable — it is 3,650,619 bytes, which
is the same executable the portable release carries.
`THIRD-PARTY-NOTICES.txt` is installed beside them and says how to
replace them and where to get the sources.  The installer checks
afterwards that those files are where they should be, and says so if
they are not.

**Two things are flagged rather than claimed.**  The notices give the
places the sources are published, rather than shipping the sources;
that is enough for the replacement right to be real, but it is not the
whole of what §6 of the LGPL asks of a distribution to the public, and
a wider release should add the corresponding source tarballs or a
written offer.  And the installer is **unsigned** — it says "Dave" as
its publisher, which is true, and it does not pretend to be a signed
publisher.  Nothing in it tries to get round SmartScreen.

### The player that is running

If OldSkul is running when the installer starts, the installer says
so and asks the user to close it.  It does not terminate the process,
and it does not ask Windows to terminate it on its behalf either:
`CloseApplications` is off and the check is made directly.  A silent
installation cannot ask, so it stops and says why, and changes
nothing.

### What the verification found

`scripts/check_the_installer.py` runs the whole of it, in an isolated
folder, with the player's own application data read and hashed but
never written.  **Every check passed**, against the installer that is
the artefact:

| | |
|---|---|
| A clean install | finishes; the executable and its `_internal` folder are there |
| What was installed | **340 of 340** application files are byte for byte the ones that were verified; none missing, none changed |
| The licence documents | `LICENSE.txt`, `THIRD-PARTY-NOTICES.txt` and `RELEASE-NOTES.txt` installed, unchanged |
| The two files left out | the portable release's own `README.txt` — which says there is no installer — and its `SHA256SUMS.txt`, which is a manifest of the portable folder |
| The LGPL libraries | eight of them present as ordinary files, and the executable is not stuffed |
| The shortcuts | the Start menu one and the desktop one, both pointing at the installed executable |
| The uninstall entry | "OldSkul Player", version 1.0.0-rc1, publisher Dave, and the right place |
| The installed player | both presentations come up and answer |
| A clean shutdown | both are asked to end, the way Windows asks an application to end, and both go: they write their session out and give their lock back |
| A running player | the installer refuses — exit code 7 — says why, and **does not stop the player** |
| The upgrade | a separately versioned installer recognises the installation, replaces the files, leaves one uninstall entry, and the shortcut still works |
| The uninstall | the files, the shortcuts and the entry go; the user's settings stay |
| The default place | a first-time install lands in `%LOCALAPPDATA%\Programs\OldSkul` |
| The portable archive | it still extracts and runs |
| The player's own data | not one file changed, and nothing added |

**The clean shutdown deserves a word.**  The player hides to the tray
when its window is closed, and its own Quit lives in the tray's menu —
so shutting it down from outside needs a way in that does not involve
the mouse.  Windows' own session-ending messages are that way: Qt
answers them by quitting, and the player then does what it does when
it quits.  The evidence that it really did is that it gave its lock
back, which a killed process would not.

Three failures along the way were all **the check's fault**, not the
installer's: a registry path that was missing a backslash, a window
match that picked up the Windows media session's window instead of
the player's, and an earlier one where the launcher read a window
title before the window was drawn.  All three are recorded here
rather than quietly fixed.

A fourth was **the specification's** fault, and the compiler caught
it: the parameter that keeps two files out of a wildcard source is
`Excludes`, not `Exclude`, and its patterns are separated by commas
rather than semicolons.  The help file says so, and the definition
now says what it means.

### The artefacts

| | |
|---|---|
| `release/installer/OldSkul-Setup-1.0.0-rc1.exe` | 60,269,948 bytes |
| its SHA-256 | `2b9e05af8bbd116706c21b9130fccf12b9268e9640c65895902ad0e395365557` |
| `release/installer/OldSkul-Setup-1.0.0-rc2.exe` | the upgrade test's installer — 60,269,962 bytes, sha256 `1fc4e38f0d294c8b2f260f11a50be9486dd959b94f59806470f8413609d63c18` |

The rc2 installer is a test artefact: the same application, packaged
with a different version on the front of it, so that the upgrade path
could be exercised without rebuilding the player.  It is not a
release, and it is not published.

The installers are in `release/`, which is not in the repository, like
`build/` and `dist/`.  **The development executable in `dist/` was not
touched.**

### The frozen probe, once more

The probe was rebuilt with one more check — that the frozen build can
read the tags of a **real** MP3 and a **real** FLAC through the
production code — and it passes:

```
9. the tags of real files
  PASS  the reader reads an MP3's title - Song Title
  PASS  and its artist - Song Artist
  PASS  and its album - Song Album
  PASS  and its channels - 2
  PASS  and its bitrate - 128
  PASS  and its length - 0.2089795918367347
  PASS  the reader reads a FLAC's title - Flac Title
  PASS  and its artist - Flac Artist
  PASS  and its album - Flac Album
  PASS  and its channels - 2
  PASS  and its length - 1.0
  PASS  the reader is TinyTag
  PASS  and Mutagen is nowhere in the bundle
```

---

## What is still open

**Nothing that blocks the release.**  The one finding that did — the
GPL tag reader — is settled: mutagen is out, TinyTag is in, and the
bundle says so.  The LGPL question is answered too: the release is a
folder, the covered libraries are ordinary files, and the notices
carry the Installation Information.

Two things are worth knowing, and neither is a blocker:

* **The executable is not signed.**  Windows may show a SmartScreen
  warning the first time it is run.  The installer is unsigned too,
  and says "Dave" as its publisher, which is true; it does not
  pretend to be a signed publisher, and nothing in it tries to get
  round the warning.  Signing may be considered for a broader public
  distribution.
* **The release is a folder, not a single file.**  It has to be, for
  the LGPL's sake — and it is a little larger than the single-file
  build was on disk, though the archive is about the same size.

Two more, from the installer, and neither blocks it either:

* **The LGPL notices give the places the sources are published,
  rather than shipping the sources.**  That is enough for the
  replacement right to be real; it is not the whole of what §6 of the
  LGPL asks of a distribution to the public.  For a wider release,
  the corresponding source tarballs or a written offer should be
  added.
* **The installer's default is a per-user installation**, and the
  all-users choice puts it in Program Files.  Both were checked, and
  both leave the user's own settings alone.

---

## What was not done

* Nothing was published, uploaded or tagged.
* The player's own application data was not modified or deleted.
* No running instance of the player was terminated.
* No feature work, no refactoring, no visual changes.
