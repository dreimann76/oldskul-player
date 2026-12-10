# Contributing to OldSkul Player

Thank you for looking at it.  This is what would help.

---

## Getting set up

```powershell
git clone https://github.com/dreimann76/oldskul-player
cd oldskul-player
.\scripts\setup.ps1
.\scripts\run.ps1
```

Python 3.11, 3.12 or 3.13.  Nothing else is needed to run the player
from the source tree.

## Running the tests

```powershell
.\.venv\Scripts\Activate.ps1
pytest -v
```

The suite runs headlessly - `QT_QPA_PLATFORM=offscreen` - so nothing
is shown on the desktop.  It takes a few minutes and a good deal of
memory; it is worth running it in the background rather than beside a
build.

**Please run the tests before you open a pull request**, and say in the
pull request that you have.  A change that comes with a failing suite
is much harder to read than one that does not.

## The house style

- **Follow what is already there.**  The code uses type hints, small
  classes with a docstring that says what the thing *is* rather than
  what the code does, and comments that explain *why* - especially
  why a thing is done the way it is.  A new file should look as if
  it had been written by whoever wrote the ones around it.
- **Do not refactor while you are fixing something.**  A change that
  fixes a thing and rearranges three other things is three changes.
- **Keep the offscreen rule.**  Nothing in the test suite, and
  nothing in a capture script, may touch the desktop, the cursor, the
  keyboard or the mouse.  The windows are built and driven by their
  window handles.
- **Keep the music out of it.**  The repository does not carry
  anybody's music library, and the capture scripts take their
  recordings from the `OLDSKUL_DEMO_MUSIC` environment variable.  See
  `scripts/demo_music.py`.

## The two things that cannot simply be changed

**The artwork.**  The Skull Relic's picture is the project's own
work, created for the project with the assistance of ChatGPT image
generation, and it is documented in
[docs/artwork-provenance.md](docs/artwork-provenance.md) - including
the hashes, so that a change to the artwork is visible.

The artwork that ships is **frozen**: `skull_base.png` is committed,
it is authoritative, and the build packages it as it stands.  If a
change to the picture is wanted, it is a change to the *sources* under
`src/oldskul/skull/assets/skull_relic/source/` and to the scripts in
`scripts/` that derive from them, and the derived file is then
rebuilt and the hashes in the provenance document updated.  Please do
not edit the derived PNG by hand.

**The sounds.**  Every sound in the player is a third-party recording
with its own licence, and the record of what was changed in each one
lives in
`src/oldskul/skull/assets/skull_relic/sounds/LICENSES.md`.  A new
sound needs:

- a licence that permits redistribution - CC0, or CC BY with the
  attribution the licence requires;
- the attribution written into that file, with the page it came from;
- a note of **exactly** what was changed, and of what was not.

One licence forbids shipping the original on its own: the Pixabay
content licence forbids distributing the recording standalone.  Only
a finished mix of it may go out, and the original must not be in the
package.

## Reporting a problem

An issue is much easier to act on with:

- what you did, and what you expected instead;
- your Windows version;
- the log, which is in `%APPDATA%\OldSkulPlayer\oldskul.log`;
- whether it happens every time.

If it is a crash, the log has the traceback.

## Pull requests

- One change per pull request.
- Say what it does and why.
- Say that you have run the tests.
- Screenshots are welcome, and please use the project's own
  demonstration audio - `scripts/capture_the_two_faces.py` makes the
  pictures in the README.

## Asking for a change

Open an issue first and say what you are trying to do.  It is much
easier to agree on the shape of a thing before it is written.

---

The player's own code is MIT licensed - see [LICENSE](LICENSE).  By
contributing you agree that your contribution is distributed under
those terms.
