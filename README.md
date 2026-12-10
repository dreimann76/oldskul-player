# OldSkul Player

> *Your music. Your machine. Your old school.*

A retro-inspired desktop music player for Windows, in the spirit of
Winamp 2.x and Sonique, built on Python and Qt.

![The conventional interface](docs/images/public/classic.png)

![The Skull Relic](docs/images/public/relic.png)

Two interfaces, and they are the same player: the music, the queue,
the volume and the settings belong to the player and not to the
window, so nothing is lost when you move between them.

---

## What it does

- **Two faces.** The conventional interface is a brushed-metal window
  with an LCD-style title display that scrolls long names, real SVG
  transport buttons, a dockable spectrum visualizer driven by a real
  FFT over the decoded audio, and a playlist pane. The Skull Relic is
  a frameless, translucent window drawn from the skull artwork, so
  the skull *is* the interface: there is no title bar and no
  background panel, and the window's hit area is the artwork's own
  silhouette. Switch with **View ▸ Skull Relic Interface**.
- **Plays your music.** MP3 and FLAC, read with their own tags - the
  title, the artist and the album come from the file. WAV, and
  anything else the media layer can decode, plays too.
- **Playlists.** Drag files or folders onto the window, or use
  **File ▸ Open**. Open and save M3U playlists. Filter and sort the
  list. Build collections and favourites that are kept between
  sessions.
- **A spectrum visualiser.** A real FFT over the decoded audio, in
  the conventional interface and in the relic's eye.
- **The session comes back.** The same track, at about the same place
  in it, with the same queue, modes, volume and window. It opens
  paused, never playing by itself.
- **The tray.** Closing the window puts the player away in the tray
  and the music goes on playing; quitting from the tray ends it.
- **Skins.** Themes are discovered, not hard-coded: drop a skin folder
  in and it appears in the menu. Three ship with the player - OldSkul
  Classic, OldSkul Neon and OldSkul Relic - and a skin can bring its
  own artwork for every part of the interface.
- **Record Demo.** Right-click the skull ▸ **Record Demo ▸ Start
  Recording** records the running relic and the music playing with it
  into an MP4 - H.264 at 1920 × 1080 and 30 fps, with AAC stereo
  sound taken from the music file and lined up with the picture. The
  frames are the window's own painting, so only the skull is
  recorded. FFmpeg does the encoding and is **not** bundled.
- **No accounts, no network, no advertising.** The player speaks to
  nothing. There is no telemetry and none is collected.

---

## Requirements

- **Windows 10 or Windows 11, 64-bit.**
- **FFmpeg**, only if you want to record a demo. It is looked for in
  `OLDSKUL_FFMPEG`, beside the application, in the places it is
  usually installed - Shotcut and HandBrake both ship a copy - and on
  the `PATH`.

---

## Installing

### The installer

Download **`OldSkul-Setup-1.0.0.exe`** and run it.

It installs per user, into

```
%LOCALAPPDATA%\Programs\OldSkul
```

and needs no administrator rights. It creates a **Start menu
shortcut** called *OldSkul*, offers a desktop shortcut if you want
one, and registers an ordinary entry under Windows' list of installed
applications.

Your music and your settings are **not** touched by installing.
They live in `%APPDATA%\OldSkulPlayer\`, and the installer neither
reads nor writes nor moves that folder - not when it installs, not
when it upgrades, and not when you uninstall.

> The installer is not signed, so Windows may show a warning the
> first time you run it. Choose **More info**, then **Run anyway**.
> Nothing in the installer tries to get round that.

### The portable ZIP

Download **`OldSkul-v1.0.0-win64.zip`**, unzip it anywhere you like,
and run `oldskul.exe`. There is no installer and nothing is
registered.

Keep the folder together: the player is `oldskul.exe`, and the
`_internal` folder beside it holds the libraries it runs on.

The two distributions carry **the same application, byte for byte**.
The folder-based build is not a preference - it is what the LGPL
requires, so that the libraries can be replaced. See
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

---

## Using it

Drag files onto the window to add them, or use **File ▸ Open**. Drop
a folder to add everything inside it.

| | |
|---|---|
| `Space` | play and pause |
| `Ctrl+O` | open files |
| `Ctrl+M` | mute |
| `Ctrl+L` | show and hide the playlist |
| `Ctrl+Left` / `Ctrl+Right` | previous and next track |
| `Ctrl+S` | shuffle |
| `Ctrl+R` | the repeat mode |
| `Left` / `Right` | seek |
| `Up` / `Down` | the volume |
| `Ctrl+J` | the live controls: the visualiser in the conventional interface, the relic's lighting and animation in the Skull Relic |

The player's own settings, collections and log live in

```
%APPDATA%\OldSkulPlayer\
```

To keep a profile beside the program instead - on a USB stick, say -
set the environment variable `OLDSKUL_CONFIG_DIR` to a folder before
you start it.

---

## Building from source

You will need **Python 3.11, 3.12 or 3.13** and **Git**.

```powershell
git clone https://github.com/dreimann76/oldskul-player
cd oldskul-player
.\scripts\setup.ps1        # create .venv, install the dependencies
.\scripts\run.ps1          # start the player from the source tree
```

`setup.ps1` is idempotent: re-running it only makes sure the
dependencies are there.

### The tests

```powershell
.\.venv\Scripts\Activate.ps1
pytest -v
```

The suite runs headlessly - `QT_QPA_PLATFORM=offscreen` - so nothing
is ever shown on the desktop.

### A standalone executable

```powershell
.\scripts\build.ps1
```

This produces `dist\oldskul.exe`, a single file with no Python
install required on the target machine. Theme assets, the application
icon and the Qt plugins are bundled in.

The **release** build is a folder rather than a single file, because
the LGPL libraries it carries have to be ordinary files that the
person using it can replace:

```powershell
$env:OLDSKUL_ONEDIR = "1"
.\scripts\build.ps1
```

### The installer

The installer is made with **Inno Setup 6**
([jrsoftware.org](https://jrsoftware.org/isdl.php)), which is not part
of the project:

```powershell
winget install --id JRSoftware.InnoSetup --exact
.\scripts\build_the_installer.ps1
```

It packages the release folder that has already been built and
verified; it does not rebuild the application. See
[docs/installer.md](docs/installer.md) for the whole of it.

### Checking a build

```powershell
.\scripts\smoke.ps1
```

Launches the built executable, waits for its window to appear, and
exits non-zero if it never does. The unit suite runs against the
source tree and stays green even when the build itself is completely
broken, so this is the check that catches packaging problems.

---

## Project layout

```
src/oldskul/
  app.py                    the application, the window host and the session
  audio/                    the engine, the analyser, the FFT and the tag reader
  playlist/                 the queue, the model, the scanner and M3U
  settings/                 the settings, and the schema they migrate through
  collections/              playlists and favourites
  ui/                       the conventional interface, the themes and the widgets
  skull/                    the Skull Relic: the window, the artwork and the light
  tray.py                   the tray icon
  single_instance.py        one player at a time
docs/                       the design and engineering record
experiments/                the sound-design and artwork work behind the player
scripts/                    the build, the capture and the release tooling
tests/                      the test suite
```

The documentation is the honest record of how the player came to be
what it is: [docs/](docs/) has one document per subject, from
[the playlist](docs/playlist.md) and [the session](docs/session.md)
to [the relic](docs/skull-relic.md), [the skins](docs/skins.md) and
[the artwork's provenance](docs/artwork-provenance.md).

---

## Contributing

Issues and pull requests are welcome. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) first - it says how to run the
tests, what the house style is, and what to do about the artwork and
the sounds, which are the two things that cannot simply be changed.

---

## Licence

The player's own code is **MIT licensed** - see [LICENSE](LICENSE).

The components this build carries keep their own licences, and those
are set out in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). The
sounds are third-party recordings, each credited there and in the
licence file that travels inside the player. The LGPL libraries
(Qt for Python, shiboken6 and the FFmpeg inside Qt) are ordinary
files in the installed folder, and the notices say how to replace
them.

The Skull Relic's artwork is the project's own work - see
[docs/artwork-provenance.md](docs/artwork-provenance.md) - and is
distributed with the project under the same terms as its source code.
