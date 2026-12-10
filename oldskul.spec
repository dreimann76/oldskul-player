# -*- mode: python ; coding: utf-8 -*-
r"""PyInstaller spec for OldSkul Player.

Run via::

    .\.venv\Scripts\pyinstaller.exe --noconfirm --clean oldskul.spec

Output: ``dist/oldskul.exe`` (single-file Windows executable).

Bundled assets
--------------
- ``src/oldskul/themes/`` is collected recursively so that all
  shipped themes (and their SVG / JSON resources) end up at
  ``oldskul/themes/<name>/...`` inside the bundle. At runtime,
  ``importlib.resources.files("oldskul.themes.<name>")`` resolves to
  that bundled directory.
- ``src/oldskul/oldskul.ico`` is embedded in the executable as its icon
  resource, and ``oldskul.png`` is bundled as a data file so the running
  application can show the same artwork in its window and taskbar.
- PySide6 plugins (QtSvg for SVG icons, QtMultimedia for the
  FFmpeg backend, the windows platform plugin) are auto-collected
  by PyInstaller via the standard ``hook-pyside6``.

Caveats
-------
- The default build is a **single file**: the entire venv is bundled
  into one .exe (~70 MB), which is convenient to run and to carry
  about.
- Setting ``OLDSKUL_ONEDIR=1`` builds a **folder** instead, which is
  what the release candidate is.  The libraries the player runs on
  are then ordinary files beside the executable, and the LGPL lets
  the person using it replace them - see the comment above the
  EXE call, and ``docs/release-1.0.0-rc1.md``.
- AV heuristics: large unsigned executables sometimes trigger
  Windows SmartScreen. For distribution, sign the binary.
- The data files for themes are pulled from ``src/oldskul/themes``
  at build time. To add a new theme, just add the subdirectory
  and rebuild.
"""

import glob
import os
import sys

block_cipher = None

# Where to find the source tree. PyInstaller execs this spec with its own
# namespace, which provides SPECPATH (the directory holding the spec file)
# but not __file__ or __spec__. SPECPATH is the reliable way to locate the
# project root from inside a spec.
PROJECT_ROOT = os.path.abspath(globals().get("SPECPATH") or os.getcwd())


def collect_theme_data():
    """Return (source, dest) pairs for every theme's files.

    Files are listed individually rather than copying whole directories,
    so that ``__pycache__`` and ``.pyc`` files stay out of the bundle.
    """
    themes_root = os.path.join(PROJECT_ROOT, "src", "oldskul", "themes")
    pairs = []
    if not os.path.isdir(themes_root):
        return pairs
    for name in sorted(os.listdir(themes_root)):
        sub = os.path.join(themes_root, name)
        if not os.path.isdir(sub) or name.startswith("__"):
            continue
        dest = os.path.join("oldskul", "themes", name)
        for root, dirs, files in os.walk(sub):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            rel = os.path.relpath(root, sub)
            target = dest if rel == "." else os.path.join(dest, rel)
            for entry in sorted(files):
                if entry.endswith(".pyc"):
                    continue
                path = os.path.join(root, entry)
                pairs.append((path, target))
    return pairs


def collect_app_assets():
    """Return (source, dest) pairs for the application icon.

    The .ico is embedded in the executable by PyInstaller itself (see the
    ``icon=`` argument below); the .png is bundled as a data file so the
    running application can show it in the window and taskbar.
    """
    package_dir = os.path.join(PROJECT_ROOT, "src", "oldskul")
    pairs = []
    for name in ("oldskul.png",):
        path = os.path.join(package_dir, name)
        if os.path.isfile(path):
            pairs.append((path, "oldskul"))
    return pairs


def collect_skull_data():
    """Return (source, dest) pairs for the Skull Relic artwork.

    The runtime artwork and its layout have to travel with the app; the
    design reference does not, so it is left out of the bundle.
    """
    skull_root = os.path.join(
        PROJECT_ROOT, "src", "oldskul", "skull", "assets", "skull_relic"
    )
    pairs = []
    if not os.path.isdir(skull_root):
        return pairs
    for name in (
        "skull_base.png",
        "skull_layout.json",
        "seek_handle.svg",
        "heart_bronze.png",
    ):
        path = os.path.join(skull_root, name)
        if os.path.isfile(path):
            pairs.append(
                (path, os.path.join("oldskul", "skull", "assets", "skull_relic"))
            )
    for folder in ("masks", "derived", "runes", "sounds"):
        sub = os.path.join(skull_root, folder)
        if not os.path.isdir(sub):
            continue
        base = os.path.join("oldskul", "skull", "assets", "skull_relic", folder)
        # The rune samples are in folders of their own - one for each
        # instrument - so the tree is walked rather than listed.
        for root, dirs, files in os.walk(sub):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            rel = os.path.relpath(root, sub)
            dest = base if rel == "." else os.path.join(base, rel)
            for entry in sorted(files):
                if entry.endswith(".pyc"):
                    continue
                pairs.append((os.path.join(root, entry), dest))
    return pairs


a = Analysis(
    [os.path.join(PROJECT_ROOT, "src", "oldskul", "__main__.py")],
    pathex=[os.path.join(PROJECT_ROOT, "src")],
    binaries=[],
    datas=collect_theme_data() + collect_app_assets() + collect_skull_data(),
    hiddenimports=[
        # PySide6 modules that PyInstaller's static analysis sometimes
        # misses; safe to be explicit.
        "PySide6.QtSvg",
        "PySide6.QtMultimedia",
        # The local socket that one copy of the player uses to ask
        # another one to come to the front.
        "PySide6.QtNetwork",
        # Theme packages are looked up dynamically at runtime via
        # importlib.resources.files("oldskul.themes"), which static
        # analysis cannot see. Without these the frozen app fails at
        # startup with ThemeError.
        "oldskul.themes",
        "oldskul.themes.classic",
        # The Skull Relic presentation is imported lazily (so that a
        # missing artwork cannot stop the conventional player from
        # starting), which static analysis cannot follow.
        "oldskul.skull",
        "oldskul.skull.window",
        "oldskul.skull.eyetext",
        # The saved collections - the favourites and the named
        # playlists.  The package is small and has no data files of
        # its own, but it is named here so that the bundle is not
        # left to the static analysis to find it.
        "oldskul.collections",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

#: **The Qt PDF module is not shipped.**
#:
#: ``Qt6Pdf.dll`` and the image-format plugin that uses it
#: (``plugins/imageformats/qpdf.dll``) come in with PySide6, and the
#: player has no use for either of them:
#:
#: * nothing in the application mentions a PDF - there is no PDF in the
#:   tree, no PDF in a file dialog's filter, and no ``QImageReader``;
#: * the Python bindings for the module are not collected either, so
#:   the module cannot be reached from Python at all;
#: * the whole of the bundle was checked with a PE import scan, and the
#:   only file that imports ``Qt6Pdf.dll`` is ``qpdf.dll`` itself - no
#:   indirect path to it exists;
#: * and ``qpdf.dll`` is an *image format* plugin, which Qt loads only
#:   when an image of that format is asked for.  The player's artwork
#:   is PNG (handled inside ``Qt6Gui.dll``) and SVG (rendered by
#:   ``QSvgRenderer`` in ``Qt6Svg.dll``), so it is never asked for.
#:
#: Leaving them out is worth doing for a reason beyond the size: they
#: are the one covered library whose source does not come with the
#: Qt release, and a library that is not distributed is a library the
#: LGPL asks nothing more about.
EXCLUDED_BINARIES = {"qt6pdf.dll", "qpdf.dll"}

a.binaries = [
    entry for entry in a.binaries
    if os.path.basename(entry[1]).lower() not in EXCLUDED_BINARIES
]
a.datas = [
    entry for entry in a.datas
    if os.path.basename(entry[1]).lower() not in EXCLUDED_BINARIES
]

#: A **folder** build, rather than a single file.
#:
#: The player carries Qt, and with it FFmpeg, under the LGPL.  The
#: LGPL lets the person using the program replace those libraries with
#: a modified build of their own, and that right has to be real: it
#: is not enough to say so in a notice.
#:
#: A single-file build cannot offer it.  The libraries are unpacked
#: into a temporary folder at every launch and thrown away at the end
#: of it, so a replacement would not survive the next run.  A folder
#: build leaves them where they are - ordinary files beside the
#: executable - so they can be replaced, which is what the LGPL asks
#: for.
#:
#: The development build stays a single file, because that is what is
#: convenient to run.  The release build sets ``OLDSKUL_ONEDIR=1``.
ONEDIR = bool(os.environ.get("OLDSKUL_ONEDIR"))

if ONEDIR:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="oldskul",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,       # GUI app, no console window
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=os.path.join(PROJECT_ROOT, "src", "oldskul", "oldskul.ico"),
        version=os.path.join(PROJECT_ROOT, "version_info.txt"),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name="oldskul",
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        [],
        name="oldskul",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,           # GUI app, no console window
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=os.path.join(PROJECT_ROOT, "src", "oldskul", "oldskul.ico"),
        # The version resource, so that Windows shows a name, a version
        # and a copyright instead of an empty property sheet.
        version=os.path.join(PROJECT_ROOT, "version_info.txt"),
)
