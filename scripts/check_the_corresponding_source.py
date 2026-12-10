"""Check that the corresponding source covers every covered binary.

    .\\.venv\\Scripts\\python.exe scripts\\check_the_corresponding_source.py

The LGPL asks a distribution to carry the source of the libraries it
carries.  This asks the question the other way round: starting from
the bundle that is actually shipped, does the corresponding-source
package have the source of **everything** in it that the LGPL covers?

The way it does that is to enumerate the bundle, take the libraries
the LGPL covers, read each one's own version out of it, and then ask
whether the package holds the source of that library at that version.

A library with no source is the finding this is for, and it is the
reason the Qt PDF module was taken out of the bundle: it was the one
covered library whose source does not come with the Qt release.

The versions are read out of the libraries themselves, with ``pefile``
- which is a dependency of PyInstaller, and so is already in the
environment that can build the project.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
VERSION = "1.0.0"

BUNDLE = RELEASE / f"OldSkul-v{VERSION}-win64"
PACKAGE = RELEASE / f"OldSkul-v{VERSION}-corresponding-source"

#: The libraries the LGPL covers, and the source archive that has to
#: carry each of them.  The archive's name carries the version, so
#: that the check can ask for the right one and not any other.
COVERED = {
    "qt": "qt-everywhere-src-{version}.tar.xz",
    "pyside": "pyside-setup-everywhere-src-{version}.zip",
    "ffmpeg": "ffmpeg-{version}.tar.xz",
    "mesa": "mesa-mesa-{version}.tar.gz",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_version(dll: Path) -> str:
    """A DLL's own version, out of its version resource.

    The **product** version is the one wanted: Qt reports `6.12.0.0`
    for it and FFmpeg reports `9.0.1`, while their *file* versions
    carry the ABI numbers (`63.1.101` for `avcodec`).  The first three
    parts are kept, so that the version reads the way the upstream
    project writes it.
    """
    try:
        import pefile
    except ImportError:  # pragma: no cover - the venv has pefile
        return ""
    try:
        pe = pefile.PE(str(dll), fast_load=True)
        pe.parse_data_directories(
            directories=[
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]
            ]
        )
        version = ""
        for entry in getattr(pe, "FileInfo", []) or []:
            for item in entry:
                for table in getattr(item, "StringTable", []) or []:
                    raw = table.entries.get(b"ProductVersion", b"")
                    if raw:
                        version = raw.decode("latin-1")
        pe.close()
    except Exception:
        return ""
    parts = version.strip().split(".")
    return ".".join(parts[:3]) if len(parts) >= 3 else version.strip()


def mesa_version(dll: Path) -> str:
    """The Mesa version, out of the driver's own string."""
    data = dll.read_bytes()
    match = re.search(rb"Mesa (\d+\.\d+\.\d+)", data)
    return match.group(1).decode("latin-1") if match else ""


def covered_libraries(bundle: Path) -> list[tuple[str, str, str]]:
    """Every covered library in the bundle, with its version.

    Returns a list of (the source it needs, the version, the file).
    """
    found: list[tuple[str, str, str]] = []
    for dll in sorted(bundle.rglob("*.dll")):
        name = dll.name.lower()
        if name.startswith("qt6"):
            version = file_version(dll)
            # The Qt libraries all carry the same version.
            found.append(("qt", version, str(dll.relative_to(bundle))))
        elif name.startswith(("avcodec", "avformat", "avutil", "swresample",
                              "swscale")):
            version = file_version(dll)
            found.append(("ffmpeg", version, str(dll.relative_to(bundle))))
        elif name == "opengl32sw.dll":
            found.append(("mesa", mesa_version(dll),
                          str(dll.relative_to(bundle))))
        elif name.startswith("shiboken6"):
            # The shiboken6 runtime carries no version resource, so
            # there is nothing to read out of it.  It is released with
            # PySide6 and the two share an archive, so the archive's
            # version is the one that matters.
            found.append(("pyside", "released with PySide6",
                          str(dll.relative_to(bundle))))
    return found


def main() -> int:
    if not BUNDLE.is_dir() or not PACKAGE.is_dir():
        print("The bundle or the package is not there.")
        return 1

    print(f"the bundle   : {BUNDLE}")
    print(f"the package  : {PACKAGE}")
    print()

    libraries = covered_libraries(BUNDLE)
    print(f"1. the covered libraries in the bundle: {len(libraries)}")
    versions: dict[str, set[str]] = {}
    for source, version, path in libraries:
        print(f"   {source:8} {version or '(none)':10} {path}")
        versions.setdefault(source, set()).add(version)

    print()
    print("2. the source each one needs")
    problems = []
    needed = {}
    for source, version in sorted(versions.items()):
        if source == "pyside":
            # The bindings' version is PySide6's own, which is the
            # version the archive is named for.
            wanted = "6.12.0"
        else:
            wanted = sorted(v for v in version if v and v[0].isdigit())
            wanted = wanted[0] if wanted else ""
        archive = PACKAGE / "source" / COVERED[source].format(version=wanted)
        needed[source] = archive
        if archive.is_file():
            print(f"   {source:8} {wanted:10} {archive.name}")
        else:
            print(f"   {source:8} {wanted:10} MISSING - {archive.name}")
            problems.append(
                f"the source of {source} {wanted} is not in the package"
            )

    print()
    print("3. the archives against the package's own manifest")
    manifest = PACKAGE / "MANIFEST.txt"
    text = manifest.read_text(encoding="utf-8") if manifest.is_file() else ""
    for source, archive in sorted(needed.items()):
        if not archive.is_file():
            continue
        digest = sha256(archive)
        if digest in text:
            print(f"   {archive.name} - the manifest agrees")
        else:
            print(f"   {archive.name} - NOT IN THE MANIFEST")
            problems.append(f"{archive.name} is not in the package's manifest")

    print()
    print("4. the archives that are in the package")
    for archive in sorted((PACKAGE / "source").iterdir()):
        mark = "used" if archive in needed.values() else "not needed"
        print(f"   {archive.name:48} {archive.stat().st_size:>13,}  {mark}")
        if mark == "not needed":
            problems.append(
                f"{archive.name} is in the package but nothing needs it"
            )

    print()
    if problems:
        print(f"{len(problems)} problems:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("every covered library in the bundle has its source in the package.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
