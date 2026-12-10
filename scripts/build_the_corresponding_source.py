"""Assemble the corresponding source of the libraries OldSkul Player ships.

    .\\.venv\\Scripts\\python.exe scripts\\build_the_corresponding_source.py

The player is MIT licensed.  The libraries it runs on are not: PySide6,
shiboken6, the Qt libraries, FFmpeg and the software OpenGL driver are
covered by the GNU LGPL, and the LGPL lets somebody replace those
libraries with a modified build of their own.

For that right to be real, two things have to be true, and they are
what this package is:

* **the source** of the covered libraries has to be there, at the
  version that is in the bundle - not the latest, and not a link to
  whatever the upstream site says today;
* **the Installation Information** has to be there - the methods and
  procedures for obtaining that source, and for building it and
  putting it back where the player will load it.

This script puts the two together:

    release/OldSkul-v1.0.0-corresponding-source/
        README.txt              the Installation Information
        MANIFEST.txt            what each source archive is, and where it came from
        licences/               the licence texts
        source/                 the source archives themselves

Run `scripts/fetch_the_corresponding_source.py` first: it downloads
the archives into `build/corresponding-source/`, and this script
packages them.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FETCHED = ROOT / "build" / "corresponding-source"
LICENCES = ROOT / "licences"
RELEASE = ROOT / "release"
VERSION = "1.0.0"

#: The list of archives comes from the script that fetches them, so
#: that the two cannot disagree about what the package holds.  This
#: script is run from the scripts folder, so it is on the path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_the_corresponding_source import SOURCES  # noqa: E402

TARGET = RELEASE / f"OldSkul-v{VERSION}-corresponding-source"
ARCHIVE = RELEASE / f"OldSkul-v{VERSION}-corresponding-source.zip"

#: The FFmpeg build's own configuration line, taken from the DLLs
#: themselves - the string FFmpeg writes into every library it builds.
#: It is the build information the LGPL asks a distributor to pass on.
FFMPEG_CONFIGURE = (
    "--prefix=/c/FFmpeg-n9.0.1/build/msvc/installed --disable-programs "
    "--disable-doc --disable-debug --enable-network --disable-lzma "
    "--enable-pic --disable-vulkan --disable-v4l2-m2m "
    "--disable-decoder=truemotion1 --disable-avdevice --disable-avfilter "
    "--enable-zlib --extra-cflags='-IC:/zlib-1.3.1/build/amd64' "
    "--extra-ldflags='-LIBPATH:C:/zlib-1.3.1/build/amd64' "
    "--toolchain=msvc --enable-shared --disable-static"
)

README = """THE CORRESPONDING SOURCE OF THE LIBRARIES OLDSKUL PLAYER SHIPS
=================================================================

OldSkul Player {version} is MIT licensed.  The libraries it runs on
are not, and this folder is what the GNU Lesser General Public
License asks for.


WHAT IS IN THIS FOLDER
----------------------

    README.txt      this file - the Installation Information
    MANIFEST.txt    what each source archive is, where it came from,
                    and its SHA-256
    licences/       the licence texts
    source/         the source archives themselves

The source in `source/` is the source of the **exact versions** that
are in the bundle, not of the latest ones.  It was fetched from each
project's own site; the manifest says which site.


THE LIBRARIES, AND WHAT EACH ONE IS
-----------------------------------

    PySide6 6.12.0      LGPL-3.0-only (or GPL-2.0-only or GPL-3.0-only);
                        the LGPL option is the one taken
    shiboken6 6.12.0    LGPL-3.0-only (or GPL-2.0-only or GPL-3.0-only);
                        the LGPL option is the one taken
    Qt 6.12.0           LGPL-3.0
    FFmpeg 9.0.1        LGPL-2.1-or-later
    Mesa 11.2.2         LGPL-2.1-or-later (the software OpenGL driver)

The version of each was read out of the bundle itself: the Qt
libraries carry it in their version resource, and FFmpeg writes its
own version and its configuration into every library it builds.

Every covered library that is in the bundle is in this list.  The Qt
PDF module is not in the bundle - it is not used, and it is not
shipped - so the LGPL asks nothing about it.


HOW TO BUILD A MODIFIED LIBRARY, AND PUT IT BACK
--------------------------------------------------

The libraries are **separate files** in the folder the player is
installed in.  There is nothing to unpack and nothing to relink: a
modified library is a file with the same name, in the same place.

    1.  Take the source of the library you want to change from
        `source/`, and unpack it.

    2.  Build it.

        Qt 6.12.0
            The source is the whole of the Qt 6.12.0 release.  Build
            it the way Qt's own documentation says - with CMake, and
            with the modules the player uses enabled:

                cmake -S . -B build \\
                      -DCMAKE_INSTALL_PREFIX=<where you want it> \\
                      -DCMAKE_BUILD_TYPE=Release \\
                      -DFEATURE_qtmultimedia=ON \\
                      -DFEATURE_qtquick3d=OFF
                cmake --build build --parallel
                cmake --install build

            The libraries you want are the ones named `Qt6*.dll`.  Keep
            the file names, and keep the versions the same as the ones
            listed above - a modified library has to be
            *interface-compatible* with the one the player was made
            with.

        PySide6 and shiboken6 6.12.0
            These are Python bindings, and they are built with the
            `coin` build system that is in the archive.  See
            `coin_build_instructions.py` in the archive.

        FFmpeg 9.0.1
            The libraries in the bundle were built with this exact
            configuration, which is the string FFmpeg wrote into them:

                {ffmpeg_configure}

            Build it with the same options, and with `--enable-shared
            --disable-static`, so that the libraries stay separate
            files that can be replaced.

        Mesa 11.2.2
            Only needed if you want to change the software OpenGL
            driver.  The bundle's copy is `opengl32sw.dll`.

    3.  Put your build where the player will find it.

        The player loads its libraries from the `_internal` folder
        beside the executable:

            <the folder the player is installed in>\\
                _internal\\
                    PySide6\\       the Qt libraries, the FFmpeg
                                   libraries and the multimedia plugin
                    shiboken6\\     the shiboken6 runtime

        Replace the file with the same name.  Keep the name exactly:
        the loader asks for it by name.

    4.  Start the player.  It will load yours.

Nothing has to be rebuilt on this side: the player does not link
against the libraries, it loads them by name at run time.  That is
what makes the right the LGPL gives you a real one rather than a
sentence in a notice.


THE LICENCE TEXTS
-----------------

    licences/lgpl-3.0.txt   the LGPL, version 3 - for PySide6,
                            shiboken6 and Qt
    licences/gpl-3.0.txt    the GPL, version 3 - the LGPL is a
                            supplement to it
    licences/lgpl-2.1.txt   the LGPL, version 2.1 - for FFmpeg and Mesa
    licences/gpl-2.0.txt    the GPL, version 2.0
    licences/Apache-2.0.txt the Apache licence - for OpenSSL
    licences/BSD-3-Clause.txt
                            the BSD licence - for the parts of the Qt
                            sources that are under it
    licences/MIT.txt        for TinyTag and the winrt bindings
    licences/PSF-2.0.txt    for Python
    licences/CC0-1.0.txt    for the sounds that are in the public domain
    licences/CC-BY-4.0.txt  for the bronze bell, which has to be
                            attributed


WHAT IS NOT IN HERE, AND WHY
----------------------------

**The libraries that are not under the LGPL.**  Python, OpenSSL, zlib,
TinyTag and the winrt bindings are under permissive licences, and
none of them asks for its source to be distributed with it.  They are
all named in `THIRD-PARTY-NOTICES.txt`, which is installed beside the
program.

**Any changes to the sources.**  The archives in `source/` are the
sources as their projects published them, and the libraries in the
bundle were built from exactly those versions without a patch.  So
there are no changes to pass on: the FFmpeg configuration line that
is printed above is the whole of the build information.

**The whole of Qt.**  The archive is the whole of the Qt 6.12.0
release, not only the modules the player uses.  It was taken that way
because a partial archive would not build, and building it is the
point of the Installation Information.
"""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    if not FETCHED.is_dir():
        print("The source has not been fetched.")
        print("Run scripts\\fetch_the_corresponding_source.py first.")
        return 1

    if TARGET.exists():
        shutil.rmtree(TARGET)
    (TARGET / "source").mkdir(parents=True)
    (TARGET / "licences").mkdir(parents=True)

    # The source archives.
    print("the source archives")
    total = 0
    for name, url, what in SOURCES:
        archive = FETCHED / name
        if not archive.is_file():
            print(f"  {name} is not there.")
            print("Run scripts\\fetch_the_corresponding_source.py first.")
            return 1
        shutil.copy2(archive, TARGET / "source" / name)
        total += archive.stat().st_size
        print(f"  {archive.name:44} {archive.stat().st_size:>13,}")

    # The licence texts.
    print()
    print("the licence texts")
    for text in sorted(LICENCES.iterdir()):
        if text.is_file():
            shutil.copy2(text, TARGET / "licences" / text.name)
            print(f"  {text.name}")

    # The Installation Information.
    readme = TARGET / "README.txt"
    readme.write_text(
        README.format(version=VERSION, ffmpeg_configure=FFMPEG_CONFIGURE),
        encoding="utf-8", newline="\r\n",
    )

    # The manifest, with the hashes of what is actually in the folder.
    print()
    print("the manifest")
    lines = [
        "THE CORRESPONDING SOURCE OF THE LIBRARIES OLDSKUL PLAYER SHIPS",
        "=" * 62,
        "",
        f"OldSkul Player {VERSION}",
        "",
        "Every file below is the source of the exact version of the library",
        "that is in the bundle, fetched from the project's own site.  The",
        "SHA-256 is of the file as it was fetched.",
        "",
    ]
    for archive in sorted((TARGET / "source").iterdir()):
        digest = sha256(archive)
        lines += [
            f"source/{archive.name}",
            f"    sha256 : {digest}",
            "",
        ]
    for text in sorted((TARGET / "licences").iterdir()):
        digest = sha256(text)
        lines += [f"licences/{text.name}", f"    sha256 : {digest}", ""]
    (TARGET / "MANIFEST.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )

    # The archive.
    if ARCHIVE.exists():
        ARCHIVE.unlink()
    with zipfile.ZipFile(ARCHIVE, "w", zipfile.ZIP_DEFLATED) as zipped:
        for path in sorted(TARGET.rglob("*")):
            if path.is_file():
                zipped.write(path, str(Path(TARGET.name) / path.relative_to(TARGET)))

    files = [p for p in TARGET.rglob("*") if p.is_file()]
    print()
    print(f"  the folder : {TARGET}")
    print(f"  {len(files)} files, {sum(p.stat().st_size for p in files):,} bytes")
    print(f"  the archive: {ARCHIVE}")
    print(f"  {ARCHIVE.stat().st_size:,} bytes")
    print(f"  sha256     : {sha256(ARCHIVE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
