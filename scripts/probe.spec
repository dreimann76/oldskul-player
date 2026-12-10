# -*- mode: python ; coding: utf-8 -*-
r"""PyInstaller spec for a *probe* of the frozen OldSkul Player.

**This is derived from ``oldskul.spec``**, the real specification, so
that there is only ever one place where the bundle's contents are
written down.  The probe reads the real spec and changes three things:

* the entry script is the probe's and not the player's;
* the executable has the probe's name;
* the console is left on, so that the probe can report what it found.

Anything the real build collects - a new asset, a new theme, a new
plugin - is therefore collected here too, without anybody having to
remember to copy it.

Build it into a scratch folder and copy the executable across, so
that the folder it lands in is not emptied::

    $env:OLDSKUL_PROBE = "scripts/probe_frozen.py"
    $env:OLDSKUL_PROBE_NAME = "oldskul-probe"
    .\.venv\Scripts\pyinstaller.exe --noconfirm --clean --distpath build/probe-dist scripts/probe.spec
    Copy-Item build/probe-dist/oldskul-probe.exe dist/

The probe has to land **beside** ``oldskul.exe`` so that
``sys.executable.parent`` is ``dist/`` and the "beside the
application" FFmpeg candidate is the same one the real executable
would use.

Delete the probe executable again afterwards: ``dist/`` is the output
folder, not a place to keep things.
"""

import os

# Where this spec lives, and where the real one does.
HERE = globals().get("SPECPATH") or os.getcwd()
PROJECT_ROOT = os.path.abspath(os.path.join(HERE, os.pardir))
REAL_SPEC = os.path.join(PROJECT_ROOT, "oldskul.spec")

#: The script the probe runs, and the name of the executable it makes.
SCRIPT = os.environ.get("OLDSKUL_PROBE") or "scripts/probe_frozen.py"
NAME = os.environ.get("OLDSKUL_PROBE_NAME") or "oldskul-probe"

with open(REAL_SPEC, "r", encoding="utf-8") as handle:
    source = handle.read()

#: The three things that are different about a probe.
ENTRY = '[os.path.join(PROJECT_ROOT, "src", "oldskul", "__main__.py")]'
if ENTRY not in source:
    raise SystemExit(
        "the real specification has moved: %s is not in it" % ENTRY
    )
source = source.replace(
    ENTRY, "[%r]" % os.path.join(PROJECT_ROOT, SCRIPT)
)
if 'name="oldskul"' not in source:
    raise SystemExit("the real specification has moved: its name is not in it")
source = source.replace('name="oldskul"', 'name="%s"' % NAME)
if "console=False" not in source:
    raise SystemExit(
        "the real specification has moved: its console flag is not in it"
    )
source = source.replace("console=False", "console=True")

# The real specification finds the project root from where it lives,
# and this one lives in ``scripts/``.
globals()["SPECPATH"] = PROJECT_ROOT
exec(compile(source, REAL_SPEC, "exec"), globals())
