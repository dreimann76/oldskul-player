# The LGPL, and what this release owes

The player's own code is MIT licensed.  The libraries it runs on are
not, and this is what the GNU Lesser General Public License asks of a
distribution that carries them.

This is the working out: which libraries are in the bundle, what their
licences require, how the release meets those requirements, and how
each thing here was established.  Where something is a judgement call,
it says so.

---

## 1. What is in the bundle

Every version below was read out of the bundle itself, not out of a
package index.

| | The version | How it was established |
|---|---|---|
| PySide6 | 6.12.0 | the bundle audit, from the installed package metadata |
| shiboken6 | 6.12.0 | the bundle audit |
| Qt | 6.12.0 | `Qt6Core.dll`'s own version resource: `FileVersion 6.12.0.0`, `ProductName Qt6`, `CompanyName The Qt Company Ltd.` |
| FFmpeg | 9.0.1 | `avcodec-63.dll`'s version resource (`ProductVersion 9.0.1`) and the string `FFmpeg version 9.0.1` inside it |
| Mesa | 11.2.2 | the string `Mesa 11.2.2` inside `opengl32sw.dll` |
| Python | 3.12.10 | the bundled `python312.dll` |
| OpenSSL | 3.0.16 | the bundled `libcrypto-3.dll` |
| TinyTag | 2.3.2 | the bundle audit |
| winrt-runtime | 4.1.0 | the bundle audit |

The Qt libraries in the bundle are `Qt6Core`, `Qt6Gui`,
`Qt6Multimedia`, `Qt6MultimediaWidgets`, `Qt6Network`, `Qt6OpenGL`,
`Qt6Qml`, `Qt6QmlMeta`, `Qt6QmlModels`, `Qt6QmlWorkerScript`,
`Qt6Quick`, `Qt6Svg`, `Qt6VirtualKeyboard` and `Qt6Widgets`.

### Their licences

| | Licence | Where that is established |
|---|---|---|
| PySide6, shiboken6 | **LGPL-3.0-only** (offered as LGPL-3.0-only *or* GPL-2.0-only *or* GPL-3.0-only; the LGPL option is taken) | the installed package's `License-Expression` |
| Qt 6.12.0 | **LGPL-3.0** | the Qt project |
| FFmpeg 9.0.1 | **LGPL-2.1-or-later** | `libavcodec license: LGPL version 2.1 or later`, inside `avcodec-63.dll` itself |
| Mesa 11.2.2 | **LGPL-2.1-or-later** | the Mesa project |

**The FFmpeg build is not a GPL build.**  Its own configuration line
is written into every library FFmpeg builds, and the one in the
bundle reads:

```
--prefix=/c/FFmpeg-n9.0.1/build/msvc/installed --disable-programs
--disable-doc --disable-debug --enable-network --disable-lzma
--enable-pic --disable-vulkan --disable-v4l2-m2m
--disable-decoder=truemotion1 --disable-avdevice --disable-avfilter
--enable-zlib --extra-cflags='-IC:/zlib-1.3.1/build/amd64'
--extra-ldflags='-LIBPATH:C:/zlib-1.3.1/build/amd64'
--toolchain=msvc --enable-shared --disable-static
```

There is no `--enable-gpl` and no `--enable-nonfree`.  **`--enable-shared
--disable-static` matters**: the libraries are shared objects, so they
are separate files that can be replaced, which is the whole point of
the LGPL's second half.

The others are not covered by the LGPL: zlib and OpenSSL are
permissive, Python is PSF-2.0, and TinyTag and the winrt bindings are
MIT.

---

## 2. What the licences require

### LGPL-3.0 §4 — Combined Works

The player's executable is a Combined Work: it links the Qt libraries
through PySide6.  §4 says it may be conveyed under terms of the
project's choosing, provided that:

> **a)** Give prominent notice with each copy of the Combined Work
> that the Library is used in it and that the Library and its use are
> covered by this License.
>
> **b)** Accompany the Combined Work with a copy of the GNU GPL and
> this license document.
>
> **c)** For a Combined Work that displays copyright notices during
> execution, include the copyright notice for the Library among these
> notices, as well as a reference directing the user to the copies of
> the GNU GPL and this license document.
>
> **d)** Do one of the following:
>   > **0)** Convey the Minimal Corresponding Source under the terms
>   > of this License, and the Corresponding Application Code in a form
>   > suitable for, and under terms that permit, the user to recombine
>   > or relink the Application with a modified version of the Linked
>   > Version to produce a modified Combined Work...
>   >
>   > **1)** Use a suitable shared library mechanism for linking with
>   > the Library.  A suitable mechanism is one that (a) uses at run
>   > time a copy of the Library already present on the user's computer
>   > system, and (b) will operate properly with a modified version of
>   > the Library that is interface-compatible with the Linked Version.
>
> **e)** Provide Installation Information, but only if you would
> otherwise be required to provide such information under section 6 of
> the GNU GPL, and only to the extent that such information is
> necessary to install and execute a modified version of the Combined
> Work produced by recombining or relinking the Application with a
> modified version of the Linked Version.

### GPL-3.0 §6 — the Installation Information

> "Installation Information" for a User Product means any methods,
> procedures, authorization keys, or other information required to
> install and execute modified versions of a covered work in that User
> Product from a modified version of its Corresponding Source.  The
> information must suffice to ensure that the continued functioning of
> the modified object code is in no case prevented or interfered with
> solely because modification has been made.

and:

> Corresponding Source conveyed, and Installation Information provided,
> in accord with this section must be in a format that is publicly
> documented (and with an implementation available to the public in
> source code form), and must require no special password or key for
> unpacking, reading or copying.

### LGPL-2.1 §6 — for FFmpeg and Mesa

> You must give prominent notice with each copy of the work that the
> Library is used in it and that the Library and its use are covered
> by this License.  You must supply a copy of this License.  If the
> work during execution displays copyright notices, you must include
> the copyright notice for the Library among them, as well as a
> reference directing the user to the copy of this License.  Also, you
> must do one of these things:
>
> **a)** Accompany the work with the complete corresponding
> machine-readable source code for the Library including whatever
> changes were used in the work ... and, if the work is an executable
> linked with the Library, with the complete machine-readable "work
> that uses the Library", as object code and/or source code, so that the
> user can modify the Library and then relink to produce a modified
> executable containing the modified Library.
>
> **b)** Use a suitable shared library mechanism for linking with the
> Library.  A suitable mechanism is one that (1) uses at run time a
> copy of the library already present on the user's computer system,
> rather than copying library functions into the executable, and (2)
> will operate properly with a modified version of the library, if the
> user installs one, as long as the modified version is
> interface-compatible with the version that the work was made with.

The texts are in `licences/`, and they travel with the release.

---

## 3. How the release meets them

### §4(a) and LGPL-2.1 §6's notice

`THIRD-PARTY-NOTICES.txt` names every component, its licence and
where it came from, and it is installed beside the program.  The
About box now says that the program uses Qt for Python, Qt and
FFmpeg, that they are covered by the LGPL, and where the notices and
the licence texts are.

### §4(b) and LGPL-2.1 §6's "supply a copy of this License"

**The licence texts travel with the program.**  `licences/` in the
installed folder holds the LGPL 3.0 and 2.1, the GPL 3.0 and 2.0, the
Apache 2.0, the BSD 3-clause, the MIT, the PSF 2.0, the CC0 and the
CC BY 4.0 — every licence named in the notices, in its full text.

### §4(d)0 — the corresponding source

**This release does not rely on §4(d)0 alone.**  It provides the
source anyway:

```
release/OldSkul-v1.0.0-corresponding-source/
    README.txt      the Installation Information
    MANIFEST.txt    what each archive is, where it came from, its SHA-256
    licences/       the licence texts
    source/
        pyside-setup-everywhere-src-6.12.0.zip   PySide6 and shiboken6
        qt-everywhere-src-6.12.0.tar.xz          the whole of Qt 6.12.0
        ffmpeg-9.0.1.tar.xz                      FFmpeg 9.0.1
        mesa-mesa-11.2.2.tar.gz                  Mesa 11.2.2
```

Each archive is the source of the **exact version** in the bundle,
fetched from the project's own site — not the latest, and not a link
that could change under us.  `scripts/fetch_the_corresponding_source.py`
does the fetching and records the URLs and the hashes.

The **Corresponding Application Code** — the player's own source, from
which the work can be recomposed with a modified library — is the
public repository, which is the whole of the application's source.

**And it is checked, not asserted.**  `scripts/check_the_corresponding_source.py`
starts from the bundle that is actually shipped, reads each covered
library's own version out of the library itself, and asks whether the
package holds the source of that library at that version.  It
enumerates 21 covered libraries — fourteen Qt, five FFmpeg, the Mesa
driver and the shiboken6 runtime — and finds a source for every one,
with nothing stale in the package.  **A library with no source is the
finding it is for**, and it is what the Qt PDF module would have
been.

### §4(d)1 and LGPL-2.1 §6(b) — the shared library mechanism

This is the part the release's *shape* was chosen for.

The libraries are **separate files**, loaded by name at run time:

```
<the installed folder>\
    oldskul.exe
    _internal\
        PySide6\
            Qt6Core.dll, Qt6Widgets.dll, avcodec-63.dll, and the rest
        shiboken6\
            shiboken6.abi3.dll
```

Nothing is packed into the executable, and the executable does not
link against the libraries: it loads them by path.  So a modified
library is a file with the same name in the same place, and the
player will load it.  That is what makes the right the LGPL gives
away a real one rather than a sentence in a notice.

The installer checks this on the user's own machine: after the files
are in place it looks for `Qt6Core.dll`, `avcodec-63.dll` and
`shiboken6.abi3.dll` where a person who wanted to replace them would
look for them, and says so plainly if they are not there.

**A single-file build could not have done this.**  It unpacks its
libraries into a temporary folder at every launch and throws the
folder away at the end of it, so there is nowhere durable to put a
replacement.  That is why the release is a folder, and why the
installer installs a folder.

### §4(e) — the Installation Information

`release/OldSkul-v1.0.0-corresponding-source/README.txt` is the
Installation Information, and it says:

- **which source** is which library's, and where it came from;
- **how to build** each one — for Qt, the CMake invocation with the
  modules the player uses enabled; for PySide6 and shiboken6, the
  `coin` build system that is in the archive; for FFmpeg, **the exact
  configuration line the bundled libraries were built with**, taken
  from the libraries themselves;
- **how to put it back**: replace the file with the same name in
  `_internal\PySide6\` or `_internal\shiboken6\`, and start the
  player.

Nothing has to be relinked on this side, and that is the point of
§4(d)1: the Installation Information is short because the mechanism
is a filename.

### The build information

§4(a) asks for prominent notice, and LGPL-2.1 §6(a) asks for the
source "including whatever changes were used in the work".  There are
**no changes**: the bundled libraries are the upstream builds, and the
FFmpeg configuration line — the record of how they were built — is
published in the notices and in the Installation Information.

---

## 4. The Qt PDF module, and why it is not shipped

This one needed some finding out, and it is worth setting down
because it was the only library in the bundle that is not in the Qt
source release — and because it was the only one that could be taken
out.

**What it was.**  `_internal\PySide6\Qt6Pdf.dll` and
`_internal\PySide6\plugins\imageformats\qpdf.dll`.  The Qt PDF
module, and the image-format plugin that uses it.

**Its version is not the version of the rest of Qt.**  Every other Qt
library in the bundle reported `6.12.0.0`; these two reported
**`6.140.0.0`**.  That is not a typo: the Qt PDF module is delivered
as an add-on and carries a version of its own, and `6.140` is the Qt
6.14.0 add-on release line — Qt's own download server holds the
WebEngine add-on under `qtwebengine/6.140/6.140.0/`.

**Where its source is.**  Not in the Qt 6.12.0 source release: checked
directly, `qt-everywhere-src-6.12.0.tar.xz` contains every module of
that release and none of them is the PDF module.  The module is
delivered with the **Qt WebEngine add-on**, under `src/pdf` in the
`qt/qtwebengine` repository, and the version-matched source archive
is published by The Qt Company at

    https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/
        qtwebengine-everywhere-src-6.140.0.tar.xz

which is 582 MB — by far the largest thing in the corresponding-source
package.

**What the investigation found.**  The player does not use it, and
there is no way it could be used by accident:

* **Nothing in the application mentions a PDF.**  There is no PDF in
  the tree, no PDF in any file dialog's filter (the filters are
  `*.mp3 *.wav *.flac`, `*.m3u *.m3u8` and `*.exe`), and no
  `QImageReader`, `QImageWriter` or `supportedImageFormats` call
  anywhere.
* **The Python bindings are not bundled.**  There is no `QtPdf.pyd`
  in the bundle, so the module cannot be reached from Python at all,
  whatever the source said.
* **There is no indirect import.**  Every DLL in the bundle was
  scanned with a PE import-table reader, and the **only** file that
  imports `Qt6Pdf.dll` is `qpdf.dll` itself.  Not `Qt6Gui.dll`, not
  `Qt6Core.dll`, not the multimedia plugin, not the executable.
* **The plugin would never be loaded.**  `qpdf.dll` is an
  *image-format* plugin, and Qt loads one of those only when an image
  of that format is asked for.  The player's artwork is PNG — handled
  inside `Qt6Gui.dll` — and SVG, which `QSvgRenderer` in
  `Qt6Svg.dll` renders directly.

**What was done.**  Both files are excluded from the build, by
`oldskul.spec`, which filters them out of the collected binaries.  The
consequences:

* the bundle no longer contains a covered library whose source does
  not come with the Qt release;
* the corresponding-source package no longer needs the 582 MB
  WebEngine archive, and is **less than half** the size it was;
* and a library that is not distributed is a library the LGPL asks
  nothing more about.

**What the player loses.**  Nothing it can reach.  It never rendered a
PDF, and it cannot now: the file dialog has no PDF filter, and the
artwork is PNG and SVG.

---

## 5. The other licences

The components that are not under the LGPL keep their own terms, and
those are set out in `THIRD-PARTY-NOTICES.md`:

| | Licence |
|---|---|
| TinyTag 2.3.2 | MIT |
| winrt-runtime and the six winrt-Windows packages | MIT |
| Python 3.12.10 | PSF-2.0 |
| OpenSSL 3.0.16 | Apache-2.0 |
| zlib 1.3.1 | the zlib licence |
| The sounds | CC0, and CC BY 4.0 for the bronze bell, which is attributed |

None of these requires its source to be distributed, so none of them
is in the corresponding-source package.

---

## 6. What is still uncertain

Three things are not settled by this document, and they are set down
here rather than smoothed over.

**The packager is not the distributor.**  These obligations fall on
the person who conveys the covered work.  The owner of this project
is the distributor for the artefacts it publishes; whoever publishes
them on a platform, and whoever hands a copy to somebody else, becomes
a distributor too, and the same obligations go with the copy.  The
material in the release is meant to make that easy to do.

**The notices are the owner's statement.**  `THIRD-PARTY-NOTICES.txt`
and the About box say which libraries are in the bundle and under what
licence.  Those statements were checked against the bundle and against
the upstream projects, as this document sets out — but they are the
owner's to stand behind, and only the owner can say for certain that
no other arrangement was made with any of the authors.

**The artwork and the sounds are a separate question.**  The artwork
is covered by `docs/artwork-provenance.md` and the sounds by the
notices, and neither is an LGPL matter.  The artwork's licence is not
the MIT licence of the code: it carries its own notice.
