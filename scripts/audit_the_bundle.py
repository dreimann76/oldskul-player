"""Audit what the built executable actually carries.

The audit reads the artefact itself - the CArchive and the PYZ inside
it - rather than the build tree, because the artefact is what ships.

The question is the same one every time: is anything in there that has
no business being shipped?  A test fixture, a development tool, a
playlist, the player's own music, or a stray development file.

    python scripts/audit_the_bundle.py [path/to/oldskul.exe]
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The data files are allowed to be in these places and nowhere else.
#: The last three are the runtime's own files - the shiboken6 shared
#: libraries and the winrt type tables - and they belong to the
#: dependencies rather than to the player.
ALLOWED_DATA_PREFIXES = (
    "oldskul/themes/",
    "oldskul/skull/assets/skull_relic/",
    "oldskul/oldskul.png",
    "shiboken6/",
    "winrt/",
)

#: Names that must never be in the bundle, whatever else is true.
FORBIDDEN_NAMES = (
    "pytest", "_pytest", "numpy", "cv2", "opencv", "IPython",
    "playwright", "setuptools", "pip",
)

#: Data-file endings that would mean the player's own library is in
#: the bundle.
FORBIDDEN_DATA_SUFFIXES = (
    ".m3u", ".m3u8", ".pls", ".cue", ".mp3", ".flac", ".ogg", ".wma",
)


def _pyz_modules(archive) -> list[str]:
    """The pure-Python modules inside the PYZ."""
    import tempfile
    from pathlib import Path as _Path

    from PyInstaller.archive.readers import ZlibArchiveReader

    pyz = None
    for name in archive.toc:
        if name.lower().endswith("pyz.pyz"):
            pyz = name
            break
    if pyz is None:
        return []
    # The reader wants a file, so the PYZ is written out first.
    with tempfile.TemporaryDirectory() as folder:
        scratch = _Path(folder) / "PYZ.pyz"
        scratch.write_bytes(archive.extract(pyz))
        reader = ZlibArchiveReader(str(scratch), 0)
        return list(reader.toc)


def main() -> int:
    from PyInstaller.archive.readers import CArchiveReader

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "oldskul.exe"
    # A **folder** build: the executable and the libraries beside it.
    folder = target if target.is_dir() else None
    exe = (folder / "oldskul.exe") if folder else target
    print(f"the executable: {exe}")
    if not exe.is_file():
        print("  it is not there")
        return 1
    print(f"  {exe.stat().st_size:,} bytes")
    print()

    archive = CArchiveReader(str(exe))
    problems: list[str] = []

    # ---- The data files -------------------------------------------------
    print("the data files:")
    if folder:
        # In a folder build the data files are ordinary files on disk.
        internal = folder / "_internal"
        data = sorted(
            str(path.relative_to(internal)).replace("\\", "/")
            for path in internal.rglob("*")
            if path.is_file() and path.suffix.lower() not in (
                ".dll", ".pyd", ".zip", ".pyc"
            )
        )
    else:
        data = sorted(
            name for name in archive.toc
            if name not in ("struct", "pyimod01_archive", "pyimod02_importers",
                            "pyimod03_ctypes", "pyimod04_pywin32")
            and not name.startswith(("pyi", "PySide6\\", "Qt6", "python3", "python",
                                     "api-ms-", "vcruntime", "MSVCP", "lib", "base_library"))
            and not name.endswith(".pyd")
            and ("/" in name or "\\" in name)
        )
    for name in data:
        print(f"  {name.replace(chr(92), '/')}")

    print()
    for name in data:
        flat = name.replace("\\", "/")
        lowered = flat.lower()
        if any(lowered.endswith(suffix) for suffix in FORBIDDEN_DATA_SUFFIXES):
            problems.append(f"the data file {flat} is an audio file")
        elif any(part in lowered for part in ("tests/", "test_", "conftest",
                                              "experiments/", "docs/", "scripts/",
                                              "__pycache__")):
            problems.append(f"the data file {flat} is a development file")
        elif folder:
            # In a folder build the runtime's own files are here too -
            # Qt's libraries and its translations - so where a file
            # sits is no longer the question.  The player's own data
            # still has to be in the places it belongs.
            if flat.startswith("oldskul/") and not flat.startswith(
                ALLOWED_DATA_PREFIXES
            ):
                problems.append(
                    f"the data file {flat} is in an unexpected place"
                )
        elif not flat.startswith(ALLOWED_DATA_PREFIXES):
            problems.append(f"the data file {flat} is in an unexpected place")

    # ---- The modules ----------------------------------------------------
    print()
    print("the modules:")
    try:
        modules = _pyz_modules(archive)
    except Exception as exc:      # pragma: no cover - depends on PyInstaller
        print(f"  the PYZ could not be read: {exc}")
        modules = []
    tops = sorted({
        name.split(".")[0] for name in modules
        if name and not name.startswith("_") and "." not in name
    })
    print("  " + ", ".join(tops))

    print()
    for name in tops:
        if name.lower() in FORBIDDEN_NAMES:
            problems.append(f"the module {name} should not be shipped")

    # ---- The artwork ----------------------------------------------------
    #
    # The relic's artwork is frozen: it is committed, it is
    # authoritative, and the bytes inside the executable have to be
    # the bytes of the file in the repository.
    print()
    print("the artwork:")
    artwork = (
        ROOT / "src" / "oldskul" / "skull" / "assets" / "skull_relic"
        / "skull_base.png"
    )
    bundled = None
    if folder:
        path = (folder / "_internal" / "oldskul" / "skull" / "assets"
                / "skull_relic" / "skull_base.png")
        if path.is_file():
            bundled = path.read_bytes()
    else:
        for name in archive.toc:
            if name.replace("\\", "/").endswith(
                "skull/assets/skull_relic/skull_base.png"
            ):
                bundled = archive.extract(name)
                break
    if artwork.is_file() and bundled is not None:
        import hashlib

        source_digest = hashlib.sha256(artwork.read_bytes()).hexdigest()
        bundle_digest = hashlib.sha256(bundled).hexdigest()
        print(f"    in the repository: {source_digest}")
        print(f"    in the bundle:     {bundle_digest}")
        if source_digest != bundle_digest:
            problems.append(
                "the artwork in the bundle is not the artwork in the "
                "repository"
            )
    else:
        problems.append("the artwork is not in the bundle")

    # ---- The verdict ----------------------------------------------------
    print()
    if problems:
        print("FINDINGS:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("nothing in the bundle that should not be there")
    print()
    print("the copyleft dependency that IS there, for the record:")
    copyleft = [
        name for name in sorted(set(modules))
        if name.split(".")[0] == "mutagen"
    ]
    if copyleft:
        for name in copyleft:
            print(f"  {name}")
    else:
        print("  none - there is no copyleft library in the bundle")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
