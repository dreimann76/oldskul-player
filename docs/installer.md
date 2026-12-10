# The OldSkul Player installer

OldSkul Player is published two ways, and both carry the same
application:

* **the installer** — `OldSkul-Setup-1.0.0.exe`, which puts the
  player where Windows expects it and gives it a Start menu shortcut
  and an entry in the list of installed applications;
* **the portable folder** — `OldSkul-v1.0.0-win64.zip`, which is
  the same files in a folder you can put anywhere.

The installer does not build the application. It packages the release
folder that has already been built and verified, and it changes
nothing in it.

---

## Building it

The installer is built with **Inno Setup 6**.

### What you need

| | |
|---|---|
| Inno Setup | 6.x — the compiler is `ISCC.exe` |
| The release folder | `release/OldSkul-v1.0.0-win64/`, already built and verified |

Inno Setup is not part of the project and is not installed by it. Get
it from [jrsoftware.org/isdl.php](https://jrsoftware.org/isdl.php),
or with:

```
winget install --id JRSoftware.InnoSetup --exact
```

### The command

The release folder is built first, and the installer packages it:

```
.\scripts\build_the_release.ps1
.\scripts\build_the_installer.ps1
```

`build_the_release.ps1` makes the PyInstaller **folder** build — the
shape the LGPL requires — stages it with its documents, and writes the
checksums and the portable archive.  It checks that the relic artwork
is byte for byte what it was before the build, and fails if it is
not.

`build_the_installer.ps1` then compiles the installer definition.

The script:

1. checks that the release folder is there, that it holds the files
   the installer needs, and that it still matches its own
   `SHA256SUMS.txt`;
2. checks that the executable's own version resource agrees with the
   version the installer is going to claim — an installer that says
   `1.0.0` and installs `0.9.0` is worse than no installer;
3. finds the compiler;
4. compiles `scripts/installer/oldskul.iss`;
5. checks that the installer was produced;
6. writes the SHA-256 of every installer in the output folder to
   `release/installer/SHA256SUMS.txt`;
7. prints a summary.

The output lands in `release/installer/`, which — like `build/` and
`dist/` — is not in the repository. The installer itself is not either:
it is a build artefact.

```
.\scripts\build_the_installer.ps1 -Version 1.0.0
```

builds `OldSkul-Setup-1.0.0.exe`. The version in the file name comes
from the version, so the final release is one command away.

### The pieces

| | |
|---|---|
| `scripts/installer/oldskul.iss` | the installer definition |
| `scripts/installer/README.txt` | the guide installed with the player |
| `scripts/installer/after-the-install.txt` | the page shown after installing |
| `scripts/build_the_installer.ps1` | the build script |
| `scripts/check_the_installer.py` | the verification |

---

## What the installer does

### Where it puts things

By default, per user, with **no administrator rights needed**:

```
%LOCALAPPDATA%\Programs\OldSkul\
```

The first page offers an all-users installation as well, which puts it
in `Program Files` and gives the Start menu shortcut to every account
on the machine. The default is the per-user one.

The player's own settings are **not** touched by installing. They live
in `%APPDATA%\OldSkulPlayer\`, and the installer neither reads nor
writes nor moves that folder — not when it installs, and not when it
upgrades.

### What it creates

| | |
|---|---|
| `oldskul.exe` and `_internal\` | the application, as it is in the portable folder |
| `LICENSE.txt` | the licence of the player's own code |
| `THIRD-PARTY-NOTICES.txt` | the components this build carries, their licences, and how to replace the LGPL ones |
| `RELEASE-NOTES.txt` | what is in this release |
| `README.txt` | the guide to the installed layout |
| A Start menu shortcut | "OldSkul", pointing at `oldskul.exe` |
| A desktop shortcut | offered, and not taken unless it is asked for |
| An uninstall entry | "OldSkul Player", in Windows' list of installed applications |

The portable release's own `README.txt` is **not** installed: it says
"There is no installer", which is true of the portable folder and
false of an installed one. The installer's own guide takes its place.
The portable release's `SHA256SUMS.txt` is not installed either — it
is a manifest of the portable folder, and the installed folder is a
different folder.

### The LGPL

The release is a folder and not a single file **because of the LGPL**.
PySide6, shiboken6 and the FFmpeg inside Qt are covered by it, and it
gives the person using the program the right to replace those
libraries with a modified build of their own. A single-file build
cannot offer that: it unpacks its libraries into a temporary folder at
every launch and throws the folder away at the end of it.

So the installer copies them as ordinary files:

```
%LOCALAPPDATA%\Programs\OldSkul\_internal\PySide6\
    Qt6Core.dll, Qt6Widgets.dll, avcodec-63.dll, avformat-63.dll,
    avutil-61.dll, swresample-7.dll, swscale-10.dll, and the rest
%LOCALAPPDATA%\Programs\OldSkul\_internal\shiboken6\
    shiboken6.abi3.dll
```

`THIRD-PARTY-NOTICES.txt` is installed beside them and says how to
replace them and where to get the sources. After the install, the
installer checks that those files are where they should be, and says
so if they are not.

Two things about this are worth being plain about:

* **The notices give the places the sources are published, rather than
  shipping the sources.** That is what the notices do, and it is
  enough for the right to be real — the replacement right does not
  depend on it. It is not the whole of what §6 of the LGPL asks for
  in a distribution to the public, and for a wider release the
  corresponding source tarballs, or a written offer, should be added.
* **The installer is unsigned,** and so is the executable it installs.
  Windows may show a SmartScreen warning. Nothing in the installer
  tries to get round that, and it should not: signing may be
  considered for a broader public distribution, and it is a decision
  about a certificate, not about the installer.

### The player that is running

If OldSkul is running when the installer starts, the installer says
so and asks the user to close it. It does not terminate the process,
and it does not ask Windows to terminate it on its behalf either —
`CloseApplications` is off, and the check is made directly.

A silent installation cannot ask, so it stops and says why. Nothing
is changed in that case.

### Uninstalling

Uninstalling removes the application files, the shortcuts and the
uninstall entry. **It does not remove `%APPDATA%\OldSkulPlayer\`.**
The player's settings, playlists and favourites stay where they are,
because they are the user's and not the installer's.

### Upgrading

The installer has a fixed identity — an `AppId` that is the same in
every version — so a later installer finds the installation that is
already there and upgrades it in place:

* the files are replaced cleanly;
* the user settings are untouched;
* there is one uninstall entry, not two;
* the shortcuts keep working;
* no obsolete files are left behind.

Nothing about the player's settings or its saved state is downgraded,
and nothing is migrated.

There is no automatic update checking and no background download.
The installer is the only thing that puts a new version on a machine.

---

## Checking it

```
python scripts/check_the_installer.py
```

The check is the installer met the way a person meets it:

| | |
|---|---|
| a clean install | into a folder of its own, and everything that comes with it |
| what was installed | every file of the application, byte for byte the one that was verified |
| the LGPL libraries | ordinary files, in the places the notices say |
| the shortcuts | the Start menu one and the desktop one, and where they point |
| the uninstall entry | its name, its version, its publisher and its place |
| the installed player | both presentations, launched from the installed folder |
| a clean shutdown | the player asked to end, the way Windows asks an application to end |
| a running player | the installer refuses, and does not stop it |
| the upgrade | a separately versioned installer over the first one |
| the uninstall | the files, the shortcuts and the entry go; the user's data stays |
| the default place | the per-user path a first-time install takes |
| the portable archive | it still extracts and runs |

The player's own application data is only ever read: it is hashed
before and after, and the player is launched with `APPDATA` pointed
at a folder of the check's own, so the real profile is never written
to.

Nothing in the check touches the desktop, the cursor, the keyboard or
the mouse.

---

## The two ways, side by side

| | The installer | The portable folder |
|---|---|---|
| Where it goes | `%LOCALAPPDATA%\Programs\OldSkul\` | anywhere you like |
| A Start menu shortcut | yes | no |
| An entry in "Installed apps" | yes | no |
| Uninstalling | through Windows | deleting the folder |
| The application | the same files | the same files |
| The LGPL libraries | ordinary files | ordinary files |
| The settings | `%APPDATA%\OldSkulPlayer\` | `%APPDATA%\OldSkulPlayer\` |

Both carry the same application, byte for byte. The portable folder is
what a person takes when they want no installer and no registry; the
installer is what a person takes when they want the player to be
*installed*, and to be findable in the way Windows makes things
findable.
