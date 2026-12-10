"""Check a release candidate the way a person would install it.

Two profiles are used, and neither of them is the player's own:

* a **fresh** one, with nothing in it, to check that a new install
  holds nothing and advertises nothing;
* a **copy** of the player's own profile, to check that an existing
  install is still understood.

The player's own application data is only ever read.  It is copied
into the scratch folder, the copy is worked on, and the original is
hashed before and after to prove it was not touched.

    python scripts/check_the_release.py release/OldSkul-v1.0.0-win64
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    ROOT / "release" / "OldSkul-v1.0.0-win64"
)
SCRATCH = ROOT / "build" / "release-check"

#: Where the probe was built.  It is a **folder** build, like the
#: release, so the probe has its own _internal folder - and the two
#: cannot share one.
PROBE_ROOT = ROOT / "build" / "release-probe-dist"
PROBE_FOLDER = PROBE_ROOT / "oldskul-probe"
PROBE = (
    PROBE_FOLDER / "oldskul-probe.exe"
    if PROBE_FOLDER.is_dir()
    else PROBE_ROOT / "oldskul-probe.exe"
)

#: The player's own application data.  It is read, never written.
REAL_PROFILE = Path(
    os.environ.get("APPDATA", str(Path.home()))
) / "OldSkulPlayer"

FAILURES: list[str] = []

#: The pids this script started.  Nothing else is ever stopped.
_STARTED: set[int] = set()


def say(text: str = "") -> None:
    print(text)
    sys.stdout.flush()


def check(name: str, ok: bool, detail: str = "") -> None:
    say(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def hashes(folder: Path) -> dict[str, str]:
    """The SHA-256 of every file in a folder."""
    out = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            out[str(path.relative_to(folder))] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return out


def run_probe(profile: Path, label: str) -> str:
    """Run the frozen probe against a profile, and return what it said."""
    env = dict(os.environ)
    env["OLDSKUL_CONFIG_DIR"] = str(profile)
    # Its own identity, so that it does not fight any other player.
    env["OLDSKUL_INSTANCE_SCOPE"] = "release-check"
    result = subprocess.run(
        [str(PROBE)], env=env, cwd=str(PROBE.parent),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900,
    )
    text = result.stdout.decode("utf-8", "replace")
    say()
    say(f"--- the probe, with the {label} profile ---")
    for line in text.splitlines():
        if line.startswith("  ") or line.startswith("every check") or (
            line.endswith("failed:")
        ):
            say(line)
    return text


def _running_instances() -> list[tuple[int, str]]:
    """The player's processes that are running, with their window titles."""
    import re

    try:
        result = subprocess.run(
            ["tasklist", "/V", "/FI", "IMAGENAME eq oldskul.exe", "/NH",
             "/FO", "CSV"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for line in result.stdout.decode("utf-8", "replace").splitlines():
        head, _, tail = line.rpartition('","')
        match = re.search(r'"(\d+)"', head + '"')
        if not match:
            continue
        found.append((int(match.group(1)), tail.strip('" ')))
    return found


def _wait_for(path: Path, seconds: float = 30.0) -> bool:
    """Whether a file appears within a time."""
    import time

    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.5)
    return path.exists()


def _launch(exe: Path, profile: Path) -> Optional[str]:
    """Start the player with a profile, and wait for its window.

    Only the processes this starts are stopped; a player the user had
    of their own is never touched.
    """
    import time

    before = {pid for pid, _title in _running_instances()}
    env = dict(os.environ)
    env["OLDSKUL_CONFIG_DIR"] = str(profile)
    env["OLDSKUL_INSTANCE_SCOPE"] = "release-check"
    process = subprocess.Popen(
        [str(exe)], env=env, cwd=str(exe.parent),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        time.sleep(1.0)
        # The window is what matters: the process is there before the
        # player has drawn anything.  But *every* process the launch
        # brought up is recorded, and not only the one with the
        # window: a one-file build is a parent that unpacks the bundle
        # and a child that owns the window, and both have to be
        # stopped again afterwards.
        found = None
        for pid, title in _running_instances():
            if pid not in before:
                _STARTED.add(pid)
                if found is None and title:
                    found = f"the window came up (pid {pid}, '{title}')"
        if found is not None:
            return found
        if process.poll() is not None:
            return None
    _stop_started()
    return None


def _stop_started() -> None:
    """Stop only the player processes this script started.

    A one-file build is two processes: the one that was started
    unpacks the bundle and hands over to a child that owns the
    window.  Both are named here, and only those: every process that
    was already running when the check began is left alone.
    """
    for pid in sorted(_STARTED):
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
        )
    _STARTED.clear()


def main() -> int:
    say(f"the release folder: {RELEASE}")
    exe = RELEASE / "oldskul.exe"
    check("the executable is there", exe.is_file(), str(exe))
    check("the probe is built", PROBE.is_file(), str(PROBE))
    if not exe.is_file() or not PROBE.is_file():
        return 1

    # The players that were already running when the check began.  A
    # player the user has of their own is not this check's business:
    # it is never stopped, and the checks below are about the player
    # this check starts.  They are named here so that a stray player
    # cannot be mistaken later for one this check left behind.
    baseline = {pid for pid, _title in _running_instances()}
    if baseline:
        say(f"  a player is already running ({sorted(baseline)}); "
            "it is left alone")

    # The scratch: a fresh profile, a copy of the player's own, and a
    # copy of the release to run from.
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    (SCRATCH / "fresh").mkdir(parents=True)
    existing = SCRATCH / "existing"
    existing.mkdir()
    # The release is a folder, so the executable and the libraries
    # beside it are copied.  The two are named explicitly: a pattern
    # would reach into the libraries, and one of them is a .zip file
    # that the player cannot start without.
    run = SCRATCH / "run"
    run.mkdir()
    shutil.copy2(RELEASE / "oldskul.exe", run / "oldskul.exe")
    shutil.copytree(RELEASE / "_internal", run / "_internal")

    say()
    say("the player's own application data:")
    before = hashes(REAL_PROFILE) if REAL_PROFILE.is_dir() else {}
    for name, digest in before.items():
        say(f"  {name}  {digest[:16]}...")

    # A copy of it, which is what the upgrade test works on.
    if REAL_PROFILE.is_dir():
        for path in sorted(REAL_PROFILE.iterdir()):
            if path.is_file():
                shutil.copy2(path, existing / path.name)
    say(f"  copied into {existing}")

    # ---- A fresh install ------------------------------------------------
    say()
    say("1. a fresh install")
    fresh_text = run_probe(SCRATCH / "fresh", "fresh")
    check("the probe passes on a fresh profile",
          "every check passed" in fresh_text)
    check("and it says the profile is fresh",
          "the profile is fresh: True" in fresh_text)
    check("nothing is unlocked in a fresh profile",
          "the rituals it has found: []" in fresh_text)
    check("and only the plain look is there",
          "the looks that have been found: ['standard']" in fresh_text)
    check("the ordinary interface advertises nothing",
          "the menus say nothing about the hidden things" in fresh_text)
    check("and the relic's menu says nothing either",
          "the relic's menu says nothing about them either" in fresh_text)
    check("the developer's panel opens with the key",
          "the developer's panel opens with no environment set" in fresh_text)

    # ---- An existing install --------------------------------------------
    say()
    say("2. an existing install")
    existing_text = run_probe(existing, "existing")
    check("the probe passes on an existing profile",
          "every check passed" in existing_text)
    check("the profile is not fresh",
          "the profile is fresh: False" in existing_text)

    # The rituals the player has found are still found.
    found = []
    for line in existing_text.splitlines():
        if "the rituals it has found:" in line:
            found = line.split(":", 1)[1].strip()
    say(f"  the rituals the profile holds: {found}")

    # ---- The player's own data is untouched ------------------------------
    say()
    say("3. the player's own application data")
    after = hashes(REAL_PROFILE) if REAL_PROFILE.is_dir() else {}
    changed = [
        name for name in before
        if after.get(name) != before[name]
    ]
    added = [name for name in after if name not in before]
    check("not one file of it was changed", not changed, str(changed))
    check("and nothing was added to it", not added, str(added))

    # ---- The player itself -----------------------------------------------
    #
    # The packaged executable is launched with the isolated profile,
    # and it has to come up, write its settings, and let go of its
    # lock when it goes.
    say()
    say("4. the packaged player")
    launched = _launch(run / "oldskul.exe", SCRATCH / "fresh")
    check("the player starts and answers", launched is not None,
          launched or "")
    if launched is not None:
        say(f"  {launched}")
        # The player's own folder is where it writes: the log is made
        # when it starts, and the settings are written when it ends.
        log = SCRATCH / "fresh" / "oldskul.log"
        check("and it writes its log beside its settings",
              _wait_for(log, 30), str(log))
        # It is stopped here, and only the processes this script
        # started are stopped.
        _stop_started()
        leftover = [
            pid for pid, _title in _running_instances() if pid not in baseline
        ]
        check("and it leaves no instance behind", not leftover,
              str(leftover))
        again = _launch(run / "oldskul.exe", SCRATCH / "fresh")
        check("and it can be started again", again is not None, again or "")
        if again is not None:
            say(f"  {again}")
        _stop_started()

    # ---- The verdict -----------------------------------------------------
    say()
    if FAILURES:
        say(f"{len(FAILURES)} checks failed:")
        for name in FAILURES:
            say(f"  - {name}")
        return 1
    say("every check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
