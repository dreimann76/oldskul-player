"""Check the installer the way a person would install it.

The installer is the one thing in this project that touches somebody
else's machine, so it is checked the way a person would meet it:

* a **clean install** into a folder of its own, and everything that
  comes with it - the files, the shortcuts, the uninstall entry, and
  the player itself, in both of its presentations;
* an **upgrade** over that install, with a separately versioned
  installer, to show that a later version recognises the install it
  finds;
* an **uninstall**, to show that what belongs to the player is removed
  and what belongs to the user is not.

The player's own application data is only ever read.  It is hashed
before and after, and the player is launched with APPDATA pointed at a
folder of its own, so that the installed player is exercised without
the real one being written to.

Nothing here touches the desktop, the cursor, the keyboard or the
mouse.  The windows are found and driven by their window handles.

    python scripts/check_the_installer.py [path/to/OldSkul-Setup-1.0.0.exe]
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import sys
import time
import winreg
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "build" / "installer-check"

#: The installer's identity.  It is the same for every version, which
#: is what makes a later installer recognise an earlier one.
APP_ID = "{6B4A4D2C-8E5B-4F1A-9C3D-7E2F1A6B9D40}"
UNINSTALL_KEY = (
    "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\"
    + APP_ID
    + "_is1"
)

#: The player's own application data.  It is read, never written.
REAL_PROFILE = Path(
    os.environ.get("APPDATA", str(Path.home()))
) / "OldSkulPlayer"

FAILURES: list[str] = []

#: The pids this script started.  Nothing else is ever stopped.
_STARTED: set[int] = set()

user32 = ctypes.WinDLL("user32", use_last_error=True)

WM_QUERYENDSESSION = 0x0011
WM_ENDSESSION = 0x0016
SMTO_ABORTIFHUNG = 0x0002

_EnumWindowsProc = ctypes.WINFUNCTYPE(
    ctypes.c_bool, wintypes.HWND, wintypes.LPARAM
)


def say(text: str = "") -> None:
    print(text)
    sys.stdout.flush()


def check(name: str, ok: bool, detail: str = "") -> bool:
    say(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)
    return ok


def hashes(folder: Path) -> dict[str, str]:
    """The SHA-256 of every file in a folder."""
    out = {}
    if not folder.is_dir():
        return out
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            out[str(path.relative_to(folder)).replace("\\", "/")] = (
                hashlib.sha256(path.read_bytes()).hexdigest()
            )
    return out


# ---- The windows -----------------------------------------------------------


def windows() -> list[tuple[int, str]]:
    """Every window with a title, with its handle."""
    found: list[tuple[int, str]] = []

    def callback(hwnd, lparam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if buf.value:
                found.append((int(hwnd), buf.value))
        return True

    user32.EnumWindows(_EnumWindowsProc(callback), 0)
    return found


def find_window(title: str, exact: bool = True) -> tuple[int, str] | None:
    """The window with that title, if it is there."""
    for hwnd, name in windows():
        if (name == title) if exact else name.startswith(title):
            return hwnd, name
    return None


def is_responding(hwnd: int, timeout_ms: int = 3000) -> bool:
    """Whether the window answers a message."""
    result = wintypes.DWORD()
    return bool(
        user32.SendMessageTimeoutW(
            hwnd, 0x0000, 0, 0, SMTO_ABORTIFHUNG, timeout_ms,
            ctypes.byref(result),
        )
    )


def running_instances() -> list[tuple[int, str]]:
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
        title = tail.strip('" ')
        # tasklist says "N/A" when a process has no window title yet -
        # it is there, but the window has not been drawn.
        if title == "N/A":
            title = ""
        found.append((int(match.group(1)), title))
    return found


def stop(pid: int) -> None:
    """Stop one process, and the children it has."""
    subprocess.run(
        ["taskkill", "/PID", str(pid), "/T", "/F"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
    )


def stop_started() -> None:
    """Stop only the player processes this script started."""
    for pid in sorted(_STARTED):
        stop(pid)
    _STARTED.clear()


# ---- The player's own data -------------------------------------------------


def registry_value(key_path: str, name: str) -> str | None:
    """A value in the current user's registry, if it is there."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _kind = winreg.QueryValueEx(key, name)
            return str(value)
    except OSError:
        return None


def desktop_folder() -> Path:
    """Where the desktop is."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
        ) as key:
            value, _kind = winreg.QueryValueEx(key, "Desktop")
            return Path(str(value))
    except OSError:
        return Path.home() / "Desktop"


def programs_folder() -> Path:
    """The Start menu's Programs folder for this user."""
    return (
        Path(os.environ.get("APPDATA", str(Path.home())))
        / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    )


def shortcut_target(path: Path) -> str:
    """What a shortcut points at."""
    script = (
        "$s = New-Object -ComObject WScript.Shell; "
        "$l = $s.CreateShortcut('" + str(path).replace("'", "''") + "'); "
        "$l.TargetPath"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.decode("utf-8", "replace").strip()


# ---- The installer ---------------------------------------------------------


def run_installer(
    installer: Path,
    install_dir: Path | None = None,
    extra: list[str] | None = None,
    log: Path | None = None,
) -> tuple[int, str]:
    """Run the installer, and say what it said.

    The installer is silent: there is nobody here to answer its
    questions, and a question that goes unanswered would leave it
    waiting.  The one question it would ask - is the player running? -
    it answers itself, by stopping rather than by asking.
    """
    arguments = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                 "/CURRENTUSER"]
    if install_dir is not None:
        arguments.append(f"/DIR={install_dir}")
    if extra:
        arguments.extend(extra)
    if log is not None:
        arguments.append(f"/LOG={log}")

    result = subprocess.run(
        [str(installer)] + arguments,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800,
    )
    return result.returncode, result.stdout.decode("utf-8", "replace")


def run_uninstaller(install_dir: Path) -> tuple[int, str]:
    """Uninstall, the way Windows would."""
    uninstaller = install_dir / "unins000.exe"
    if not uninstaller.is_file():
        return 1, "there is no uninstaller"
    result = subprocess.run(
        [str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900,
    )
    return result.returncode, result.stdout.decode("utf-8", "replace")


# ---- The installed player --------------------------------------------------


def launch(exe: Path, appdata: Path, timeout: float = 120.0) -> dict | None:
    """Start the player and wait for **its** window.

    APPDATA is pointed at a folder of this script's own, so that the
    player writes its settings and its log there rather than into the
    real profile.  The instance scope is set as well, so that the
    player does not fight another one for the lock.

    The window that is waited for is the player's own.  A running
    player also owns a window of its own - the one the Windows media
    session lives in - and that one is not the player.
    """
    env = dict(os.environ)
    env["APPDATA"] = str(appdata)
    env["OLDSKUL_INSTANCE_SCOPE"] = "installer-check"

    before = {pid for pid, _title in running_instances()}
    process = subprocess.Popen(
        [str(exe)], env=env, cwd=str(exe.parent),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(1.0)
        for pid, title in running_instances():
            if pid not in before:
                _STARTED.add(pid)
                if title.startswith("OldSkul Player"):
                    return {"pid": pid, "title": title, "process": process}
        if process.poll() is not None:
            return None
    return None


def wait_for(path: Path, seconds: float = 30.0) -> bool:
    """Whether a file appears within a time."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.5)
    return path.exists()


def close_cleanly(hwnd: int, pid: int, seconds: float = 40.0) -> bool:
    """Ask the player to shut down, and see whether it does.

    Windows' own session-ending messages are what a person gets when
    they log off, and Qt answers them by quitting.  The player then
    does what it does when it quits: it writes its session out and
    gives its lock back.  No mouse and no keyboard are involved.
    """
    user32.PostMessageW(hwnd, WM_QUERYENDSESSION, 1, 0)
    time.sleep(1.0)
    user32.PostMessageW(hwnd, WM_ENDSESSION, 1, 0)

    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        time.sleep(0.5)
        try:
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60,
            )
            if f'"{pid}"' not in result.stdout.decode("utf-8", "replace"):
                _STARTED.discard(pid)
                return True
        except (OSError, subprocess.SubprocessError):
            break
    return False


# ---- The checks ------------------------------------------------------------


def main() -> int:
    arguments = sys.argv[1:]
    installer = Path(arguments[0]) if arguments else (
        ROOT / "release" / "installer" / "OldSkul-Setup-1.0.0.exe"
    )
    upgrade_installer = None
    if "--upgrade-installer" in arguments:
        index = arguments.index("--upgrade-installer")
        upgrade_installer = Path(arguments[index + 1])
    release_folder = ROOT / "release" / "OldSkul-v1.0.0-win64"
    portable_zip = ROOT / "release" / "OldSkul-v1.0.0-win64.zip"

    say(f"the installer: {installer}")
    if not installer.is_file():
        say("  it is not there")
        return 1

    # ---- Before anything ------------------------------------------------
    say()
    say("0. before anything")
    already = registry_value(UNINSTALL_KEY, "InstallLocation")
    check("OldSkul is not already installed", already is None, str(already))
    instances = running_instances()
    check("and no player is running", not instances, str(instances))
    if instances:
        # The installer refuses to replace the files of a player that
        # is running, and that refusal is the right behaviour - so
        # running the check now would report the installer working
        # correctly as though it had failed.  The machine is simply
        # not ready for the test.
        say()
        say("A player is running, so the installer cannot be tested.")
        say("It refuses to replace the files of a running player, which")
        say("is what it is for.  Close the player and run this again.")
        return 1

    before = hashes(REAL_PROFILE)
    say(f"  the player's own application data: {len(before)} files")

    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    SCRATCH.mkdir(parents=True)
    install_dir = SCRATCH / "OldSkul"
    install_dir.mkdir()
    fake_appdata = SCRATCH / "appdata"
    fake_appdata.mkdir()

    # ---- 1. A clean install ----------------------------------------------
    say()
    say("1. a clean install")
    code, output = run_installer(
        installer, install_dir,
        extra=["/MERGETASKS=desktopicon"],
        log=SCRATCH / "install.log",
    )
    check("the installer finishes", code == 0, f"exit code {code}")
    if code != 0:
        say(output)
        if (SCRATCH / "install.log").is_file():
            say((SCRATCH / "install.log").read_text(encoding="utf-8",
                                                    errors="replace")[-3000:])
        return 1

    exe = install_dir / "oldskul.exe"
    check("the executable is there", exe.is_file(), str(exe))
    check("and the libraries are in a folder of their own",
          (install_dir / "_internal").is_dir())

    # ---- 2. What was installed -------------------------------------------
    say()
    say("2. what was installed")
    installed = hashes(install_dir)
    portable = hashes(release_folder)

    # The application is the same application: every file of the
    # portable release that belongs to the player is here, byte for
    # byte.  The two documents that differ are the ones the installer
    # replaces with its own - the guide to the installed layout, and
    # the checksum file, which is a manifest of the portable folder.
    application_files = [
        name for name in portable
        if name != "README.txt" and name != "SHA256SUMS.txt"
    ]
    same = [name for name in application_files
            if installed.get(name) == portable[name]]
    check("every file of the application is byte for byte the one that was verified",
          len(same) == len(application_files),
          f"{len(same)} of {len(application_files)}")
    missing = [name for name in application_files if name not in installed]
    check("and none of them is missing", not missing, str(missing[:5]))
    changed = [name for name in application_files
               if name in installed and installed[name] != portable[name]]
    check("and none of them was changed", not changed, str(changed[:5]))

    for document in ("LICENSE.txt", "THIRD-PARTY-NOTICES.txt",
                     "RELEASE-NOTES.txt"):
        check(f"{document} is installed, unchanged",
              installed.get(document) == portable.get(document))
    check("and a guide to the installed layout is there too",
          installed.get("README.txt") is not None)
    check("and it is the guide to an installation, not to a folder",
          installed.get("README.txt") != portable.get("README.txt"))
    check("the portable release's own checksum file is not installed",
          "SHA256SUMS.txt" not in installed,
          "it is a manifest of the portable folder")

    # The LGPL libraries: ordinary files, in the places the notices
    # say they are.
    say()
    say("   the LGPL libraries, as ordinary files:")
    for relative in ("_internal/PySide6/Qt6Core.dll",
                     "_internal/PySide6/Qt6Widgets.dll",
                     "_internal/PySide6/avcodec-63.dll",
                     "_internal/PySide6/avformat-63.dll",
                     "_internal/PySide6/avutil-61.dll",
                     "_internal/PySide6/swresample-7.dll",
                     "_internal/PySide6/swscale-10.dll",
                     "_internal/shiboken6/shiboken6.abi3.dll"):
        path = install_dir / relative
        ok = path.is_file() and path.stat().st_size > 0
        check(f"  {relative}", ok)
    check("and nothing was packed into the executable",
          exe.stat().st_size < 20 * 1024 * 1024,
          f"{exe.stat().st_size:,} bytes")

    # ---- 3. The shortcuts and the uninstall entry ------------------------
    say()
    say("3. the shortcuts and the uninstall entry")
    start_menu = programs_folder() / "OldSkul.lnk"
    desktop = desktop_folder() / "OldSkul.lnk"
    check("there is a Start menu shortcut", start_menu.is_file(), str(start_menu))
    if start_menu.is_file():
        check("and it points at the installed player",
              shortcut_target(start_menu).lower() == str(exe).lower(),
              shortcut_target(start_menu))
    check("there is a desktop shortcut", desktop.is_file(), str(desktop))
    if desktop.is_file():
        check("and it points at the installed player",
              shortcut_target(desktop).lower() == str(exe).lower(),
              shortcut_target(desktop))

    location = registry_value(UNINSTALL_KEY, "InstallLocation")
    check("there is an uninstall entry", location is not None)
    check("and it says where the player is",
          location is not None and Path(location).resolve() == install_dir.resolve(),
          str(location))
    check("it is called the right thing",
          registry_value(UNINSTALL_KEY, "DisplayName") == "OldSkul Player",
          str(registry_value(UNINSTALL_KEY, "DisplayName")))
    check("and it carries the version",
          registry_value(UNINSTALL_KEY, "DisplayVersion") == "1.0.0",
          str(registry_value(UNINSTALL_KEY, "DisplayVersion")))
    check("and no publisher is claimed that is not there",
          registry_value(UNINSTALL_KEY, "Publisher") == "Dave",
          str(registry_value(UNINSTALL_KEY, "Publisher")))

    # ---- 4. The installed player -----------------------------------------
    say()
    say("4. the installed player")
    for presentation, title in (("classic", "OldSkul Player"),
                                 ("skull", "OldSkul Player - Skull Relic")):
        environment = dict(os.environ)
        environment["APPDATA"] = str(fake_appdata)
        environment["OLDSKUL_INSTANCE_SCOPE"] = "installer-check"
        before_pids = {pid for pid, _t in running_instances()}
        process = subprocess.Popen(
            [str(exe), "--presentation", presentation],
            env=environment, cwd=str(exe.parent),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        found = None
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and found is None:
            time.sleep(1.0)
            for pid, name in running_instances():
                if pid not in before_pids:
                    _STARTED.add(pid)
                    if name.startswith(title):
                        found = (pid, name)
            if process.poll() is not None:
                break
        ok = found is not None
        check(f"the {presentation} presentation comes up", ok,
              found[1] if found else "")
        if found:
            pid, name = found
            hwnd = find_window(name, exact=False)
            if hwnd:
                check(f"and it is answering", is_responding(hwnd[0]))
                # A clean shutdown: the player is asked to end, the
                # way Windows asks an application to end, and it does.
                exited = close_cleanly(hwnd[0], pid)
                check(f"and the {presentation} player shuts down cleanly",
                      exited)
                lock = fake_appdata / "OldSkulPlayer" / "instance.lock"
                check("and it gives its lock back", not lock.exists(),
                      str(lock))
            else:
                stop(pid)
        else:
            stop_started()

    check("the player wrote its settings where it says it does",
          (fake_appdata / "OldSkulPlayer" / "config.json").is_file(),
          str(fake_appdata / "OldSkulPlayer"))
    check("and its log",
          (fake_appdata / "OldSkulPlayer" / "oldskul.log").is_file())

    # ---- 5. The installer will not stop the player's process -------------
    say()
    say("5. the installer and a running player")
    environment = dict(os.environ)
    environment["APPDATA"] = str(fake_appdata)
    environment["OLDSKUL_INSTANCE_SCOPE"] = "installer-check"
    before_pids = {pid for pid, _t in running_instances()}
    process = subprocess.Popen(
        [str(exe)], env=environment, cwd=str(exe.parent),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    running_pid = None
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline and running_pid is None:
        time.sleep(1.0)
        for pid, name in running_instances():
            if pid not in before_pids and name:
                running_pid = pid
                _STARTED.add(pid)
                break
    if running_pid:
        code, output = run_installer(
            installer, install_dir, log=SCRATCH / "install-running.log")
        check("the installer refuses to install over a running player",
              code != 0, f"exit code {code}")
        still = [pid for pid, _t in running_instances()]
        check("and it does not stop the player", running_pid in still,
              str(still))
        text = ""
        if (SCRATCH / "install-running.log").is_file():
            text = (SCRATCH / "install-running.log").read_text(
                encoding="utf-8", errors="replace")
        check("and it says why", "OldSkul is running" in text)
        stop(running_pid)
        _STARTED.discard(running_pid)
    else:
        check("the player could be started", False)
    stop_started()

    # ---- 6. The upgrade --------------------------------------------------
    say()
    say("6. the upgrade")
    if upgrade_installer is not None and upgrade_installer.is_file():
        code, output = run_installer(
            upgrade_installer, install_dir, log=SCRATCH / "upgrade.log")
        check("the newer installer finishes", code == 0, f"exit code {code}")
        check("the installation is recognised, not made a second time",
              registry_value(UNINSTALL_KEY, "InstallLocation") is not None
              and Path(str(registry_value(UNINSTALL_KEY, "InstallLocation"))
                       ).resolve() == install_dir.resolve())
        check("and there is still only one uninstall entry",
              len(list(_uninstall_entries())) == 1)
        check("the files are still there",
              (install_dir / "oldskul.exe").is_file()
              and (install_dir / "_internal").is_dir())
        check("and the shortcut survived",
              (programs_folder() / "OldSkul.lnk").is_file())
        check("and the version in the entry is the newer one",
              registry_value(UNINSTALL_KEY, "DisplayVersion") == "1.0.1",
              str(registry_value(UNINSTALL_KEY, "DisplayVersion")))
    else:
        say("  no upgrade installer was given, so this was not checked.")

    # ---- 7. The uninstall -------------------------------------------------
    say()
    say("7. the uninstall")
    code, output = run_uninstaller(install_dir)
    check("the uninstaller finishes", code == 0, f"exit code {code}")
    check("the application files are gone", not exe.exists())
    check("and the folder of libraries with them",
          not (install_dir / "_internal").exists())
    check("the Start menu shortcut is gone",
          not (programs_folder() / "OldSkul.lnk").is_file())
    check("the desktop shortcut is gone", not desktop.is_file())
    check("the uninstall entry is gone",
          registry_value(UNINSTALL_KEY, "InstallLocation") is None)
    check("and no other uninstall entry was left behind",
          not list(_uninstall_entries()))

    # ---- 8. The default place --------------------------------------------
    say()
    say("8. the default place")
    default_dir = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        / "Programs" / "OldSkul"
    )
    if default_dir.exists():
        say(f"  {default_dir} is already there, so this was not checked.")
    else:
        code, output = run_installer(
            installer, log=SCRATCH / "install-default.log")
        check("the installer finishes", code == 0, f"exit code {code}")
        location = registry_value(UNINSTALL_KEY, "InstallLocation")
        check("and it put the player where a per-user install belongs",
              location is not None
              and Path(location).resolve() == default_dir.resolve(),
              str(location))
        check("with the libraries beside it",
              (default_dir / "_internal" / "PySide6" / "Qt6Core.dll").is_file())
        code, output = run_uninstaller(default_dir)
        check("and it uninstalls again", code == 0, f"exit code {code}")
        check("leaving nothing behind",
              registry_value(UNINSTALL_KEY, "InstallLocation") is None)

    # ---- 9. The portable archive -----------------------------------------
    say()
    say("9. the portable archive")
    if portable_zip.is_file():
        import zipfile

        target = SCRATCH / "portable"
        with zipfile.ZipFile(portable_zip) as zipped:
            zipped.extractall(target)
        portable_exe = next(target.rglob("oldskul.exe"))
        check("it extracts", portable_exe.is_file(), str(portable_exe))
        found = launch(portable_exe, fake_appdata)
        check("and the extracted player runs", found is not None,
              found["title"] if found else "")
        if found:
            hwnd = find_window(found["title"], exact=False)
            if hwnd:
                close_cleanly(hwnd[0], found["pid"])
            stop_started()
    else:
        say("  the archive is not there, so this was not checked.")

    # ---- 10. The player's own data ---------------------------------------
    say()
    say("10. the player's own application data")
    after = hashes(REAL_PROFILE)
    changed = [name for name in before if after.get(name) != before[name]]
    added = [name for name in after if name not in before]
    check("not one file of it was changed", not changed, str(changed))
    check("and nothing was added to it", not added, str(added))

    # ---- The verdict ------------------------------------------------------
    say()
    stop_started()
    if FAILURES:
        say(f"{len(FAILURES)} checks failed:")
        for name in FAILURES:
            say(f"  - {name}")
        return 1
    say("every check passed")
    return 0


def _uninstall_entries() -> list[str]:
    """Every uninstall entry that belongs to OldSkul.

    The entry is found by what it says, not by what its key is called:
    the key is the application's identity in braces, and the identity
    is there to be the same from one version to the next.
    """
    found = []
    base = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as key:
            index = 0
            while True:
                try:
                    name = winreg.EnumKey(key, index)
                except OSError:
                    break
                index += 1
                if name == APP_ID + "_is1":
                    found.append(name)
                    continue
                try:
                    with winreg.OpenKey(key, name) as entry:
                        value, _kind = winreg.QueryValueEx(entry, "DisplayName")
                except OSError:
                    continue
                if str(value).startswith("OldSkul Player"):
                    found.append(name)
    except OSError:
        pass
    return found


if __name__ == "__main__":
    raise SystemExit(main())
