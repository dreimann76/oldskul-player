"""Fetch the corresponding source of the libraries OldSkul Player ships.

    .\\.venv\\Scripts\\python.exe scripts\\fetch_the_corresponding_source.py

The player is MIT licensed, but the libraries it runs on are not: Qt
for Python, shiboken6, the Qt libraries themselves, FFmpeg and the
software OpenGL driver are covered by the GNU LGPL.  The LGPL lets
somebody replace those libraries with a modified build of their own,
and it requires the distribution to make that real: the source of the
covered libraries has to be available, and there has to be enough
information for somebody to build a modified one and put it back.

This script fetches the **version-matched** source of each of them -
the source of the exact versions that are in the bundle, not the
latest - into a staging folder, and writes a manifest of what it got.

The result is what `docs/lgpl-compliance.md` calls the corresponding
source, and it travels with the release beside the notices and the
Installation Information.

Nothing here is fetched from a mirror chosen by this script: every
URL is the project's own, and the manifest records the one it used.
"""

from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGING = ROOT / "build" / "corresponding-source"

#: Where each covered library's source lives, at the version that is
#: in the bundle.  The name is the file it is saved under.
SOURCES = (
    (
        "pyside-setup-everywhere-src-6.12.0.zip",
        "https://download.qt.io/official_releases/QtForPython/pyside6/"
        "PySide6-6.12.0-src/pyside-setup-everywhere-src-6.12.0.zip",
        "PySide6 6.12.0 and shiboken6 6.12.0 - the bindings",
    ),
    (
        "qt-everywhere-src-6.12.0.tar.xz",
        "https://download.qt.io/official_releases/qt/6.12/6.12.0/"
        "single/qt-everywhere-src-6.12.0.tar.xz",
        "Qt 6.12.0 - the whole of the release the libraries come from: "
        "QtCore, QtGui, QtWidgets, QtNetwork, QtOpenGL, QtMultimedia, "
        "QtSvg, QtQml, QtQuick and QtVirtualKeyboard",
    ),
    (
        "ffmpeg-9.0.1.tar.xz",
        "https://ffmpeg.org/releases/ffmpeg-9.0.1.tar.xz",
        "FFmpeg 9.0.1 - the libraries inside Qt",
    ),
    (
        "mesa-mesa-11.2.2.tar.gz",
        "https://gitlab.freedesktop.org/mesa/mesa/-/archive/mesa-11.2.2/"
        "mesa-mesa-11.2.2.tar.gz",
        "Mesa 11.2.2 - the software OpenGL driver (opengl32sw.dll)",
    ),
)

#: The Qt PDF module was in this list once.  It is not any more: the
#: module is not shipped, so the LGPL asks nothing about it.  It was
#: the one covered library whose source did not come with the Qt
#: release - it lives in the Qt WebEngine add-on - and dropping it from
#: the bundle dropped a 582 MB archive from this package.


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    STAGING.mkdir(parents=True, exist_ok=True)
    print("the corresponding source is staged in", STAGING.resolve())
    print()

    lines = []
    missing = []
    for name, url, what in SOURCES:
        target = STAGING / name
        if not target.is_file():
            print(f"  fetching {name} ...")
            # The archive is streamed to the disk a piece at a time.
            # Some of these are large - the Qt WebEngine source, which
            # holds the Qt PDF module, is over half a gigabyte - and
            # holding one of them in memory would be a waste of the
            # machine.
            try:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "OldSkul Player release build"}
                )
                with urllib.request.urlopen(request, timeout=900) as response:
                    expected = int(response.headers.get("Content-Length") or 0)
                    written = 0
                    with target.open("wb") as handle:
                        while True:
                            piece = response.read(1024 * 1024)
                            if not piece:
                                break
                            handle.write(piece)
                            written += len(piece)
                            if expected:
                                percent = 100 * written // expected
                                print(f"    {written:>13,} of {expected:>13,}"
                                      f"  {percent:3d}%", end="\r", flush=True)
                print()
            except Exception as exc:
                print(f"    FAILED: {exc}")
                # A half-written file is not a source.  It goes, so
                # that the next run fetches it again.
                if target.is_file():
                    target.unlink()
                missing.append((name, url, what))
                continue
        digest = sha256(target)
        size = target.stat().st_size
        print(f"  {name:48} {size:>12,} bytes  {digest[:16]}...")
        lines.append((digest, name, url, what))

    print()
    manifest = STAGING / "MANIFEST.txt"
    body = [
        "THE CORRESPONDING SOURCE OF THE LIBRARIES OLDSKUL PLAYER SHIPS",
        "=" * 62,
        "",
        "Each file below is the source of the exact version of the library",
        "that is in the bundle, fetched from the project's own site.  The",
        "SHA-256 is of the file as it was fetched.",
        "",
    ]
    for digest, name, url, what in lines:
        body += [
            f"{name}",
            f"    what      : {what}",
            f"    from      : {url}",
            f"    sha256    : {digest}",
            "",
        ]
    if missing:
        body += [
            "NOT FETCHED",
            "-------------",
            "",
        ]
        for name, url, what in missing:
            body += [f"{name}", f"    what      : {what}", f"    from      : {url}", ""]
    manifest.write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")
    print("the manifest is written to", manifest)

    if missing:
        print()
        print(f"{len(missing)} of {len(SOURCES)} could not be fetched:")
        for name, url, what in missing:
            print(f"  {name}")
        return 1
    print(f"all {len(SOURCES)} source packages are there.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
