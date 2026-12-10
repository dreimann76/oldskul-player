# OldSkul Player 1.0.0 — the public release record

What was checked, what was found, what was changed, and what is still
open before the repository is made public.

The candidate is built into `release/`, which is not in the
repository: it is a build artefact, like `dist/` and `build/` are.

---

## 1. The artwork, and where it came from

The audit's one blocker was the relic's picture.  `docs/skins.md` and
`README.md` said the relic skin was "adapted from an external asset
kit", and nothing in the repository named the kit or its licence.  A
commercial asset kit's licence normally permits using the art *in a
work you distribute* but not redistributing the source art in a
public repository — and the art is the heart of this application.

The owner has clarified that the artwork was created specifically for
OldSkul through ChatGPT-assisted image generation.

**The files agree with that.**  The three source images each carry a
signed **C2PA Content Credentials** record inside the PNG, and it
says:

| | |
|---|---|
| `softwareAgent` | **ChatGPT**, version `gpt-image` |
| `digitalSourceType` | `http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia` |
| `claim_generator_info` | **OpenAI Media Service API** |
| `c2pa.created` | 2026-11-15 |

`trainedAlgorithmicMedia` is the IPTC term for a picture made by a
generative model.  The record does not certify the picture's
originality in every legal sense, and the documentation does not claim
that it does — it records what the files say.

The three images carrying it are:

```
src/oldskul/skull/assets/skull_relic/source/
    Bronze Rune Skull with Glowing Futhark Jaw.png   the donor
    Heart Mask.png                                   the heart's own drawing
    skull_base_original.png                          the master's artwork
```

**No evidence contradicts the owner's account.**  The relic skin's SVG
assets carry no content credential and no third-party reference; the
application icon carries no credential, because it is a copy of the
artwork rather than the artwork itself.

### What was changed

| | |
|---|---|
| `docs/artwork-provenance.md` | **new** — the origin, the hashes, the modification history and the licence position |
| `docs/skins.md` | "adapted from an external asset kit" → "written for this project", with a link to the provenance record |
| `README.md` | the same, in the feature list |
| `THIRD-PARTY-NOTICES.md` | **new** — the sounds, the libraries, the LGPL obligations, and the artwork's own notice |

The wording that caused the finding was describing *how the work
arrived* — a skin proposal with its own key names and a nested assets
folder, which had to be adapted to the schema the player already had
— and it read as though a third-party kit had been bought and used.
It was not, and it now says so.

### The licence of the artwork

The MIT licence is **not** applied to the artwork.  A licence states
what the person granting it may grant, and the MIT text is written
for software.  The artwork is therefore distributed with its own
notice:

> The Skull Relic artwork and the visual assets that go with it are
> the original work of the OldSkul Player project, created for the
> project with the assistance of ChatGPT image generation. They are
> distributed with OldSkul Player under the same terms as the
> project's source code: see `LICENSE`.

**The shipped artwork was not touched.**  `skull_base.png` is
`072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9`,
the same bytes as before, and the release build checks the hash
before and after the build and fails if it has changed.

---

## 2. The third-party audio

### The sounds that ship

Every sound in the player was checked against the page it comes from
on 2026-11-25, before the release candidate: the bronze bell (CC BY
4.0, attributed), the shofar, the chimes, the dark cinematic horns,
the wind, the fire and the Fire Trap (all CC0), and the Pixabay
transition (Pixabay Content License).  The record of what was changed
in each one — and, just as importantly, what was not — travels inside
the executable in
`src/oldskul/skull/assets/skull_relic/sounds/LICENSES.md`, and is
summarised in `THIRD-PARTY-NOTICES.md`.

The Pixabay licence forbids distributing the recording standalone, so
**the original is not in the package** — only a finished mix of it,
and the packaging check fails the build if the original ever is.

### The one that could not be verified

`experiments/horns/source/856540__artiom_constantinov__medieval-viking-horn.wav`
— a Freesound original, 7.4 MB, used for an audition whose winner
was a different recording.  The project's own record calls it **CC0
1.0** and carries its md5, which matches the file exactly.

**The licence could not be confirmed from the source.**  Freesound
serves the sound's licence from the page's client side; it is not in
the served HTML, and there is no archive of that page.  The API
needs a token.

Under the rule for this release — if the rights cannot be
established, exclude it — **it is not redistributed**, and neither is
anything cut from it, because an excerpt of a recording is a copy of
it.  Twelve files were removed:

| | |
|---|---|
| the original recording | `source/856540__artiom_constantinov__medieval-viking-horn.wav` |
| the candidates cut from it | `cold-init-a/b/c`, `cold-stage-a/b`, `cold-final-a/b` |
| the previews that contain them | `preview/cold-init.wav`, `preview/cold-stage.wav`, `preview/cold-final.wav`, `preview/all-the-candidates.wav` |

The two recordings whose licences **were** confirmed against their
source pages stay, with their candidates and previews, and the
`experiments/horns/README.md` now says plainly what is not there and
why.

**No production audio was removed or replaced.**  The horn that ships
is anderson91santos's Freesound #714562, confirmed CC0.

---

## 3. The tree, and the history

### The tree

| | |
|---|---|
| Credentials, tokens, keys | **none** — the whole tracked tree was scanned |
| Personal paths | **none left** — six scripts carried `D:/Music/…` and one named a commercial track; they now take their recordings from `OLDSKUL_DEMO_MUSIC` |
| Copyrighted music in the recordings | **none** — the audio of all five MP4s was decoded: the appearance recordings carry a 220 Hz marker tone, the spectrum captures are broadband synthetic signals, and no picture shows a track title |
| Development experiments in the distribution | **none** — the release folder is 350 files: the executable, the `_internal` folder, four documents, the licence texts and the checksums |

The scope of that audit, and its limits, are worth stating plainly:
the five MP4s in the tree were decoded and measured, but the **PNG
screenshots were not OCR'd**.  They were inspected visually, and none
showed a title or a file name, but that is an inspection rather than
a scan.

### The history

The history is what would become public, and it is not the same as
the tree:

| | |
|---|---|
| Commits | 196 |
| History size | **295.7 MiB** of loose objects |
| Credentials or secrets in any patch | **none** — every patch in every commit was scanned |
| The author's identity | in every commit's author line — the name and the address.  That is what an open-source repository is *for*, and it is not a finding. |
| Personal music paths | in **6 commits**: `cb3c3c9`, `bb7a87a`, `64c0787`, `bd60e5a`, `1351e6a`, `7dbdd63` — the *paths* only; no music was ever committed |
| The unverified horn | in **1 commit**: `f50ec68` |

Every patch in every commit was also scanned for absolute paths.  What
is in the history is: the author's identity (the author line of every
commit, and the GitHub account name in the installer's links), the
music paths above, and a handful of tool paths — `C:/ffmpeg`,
`C:/settings`, `C:/tmp` — which say nothing about anybody.

The music paths are the user's library layout — `D:/Music/Enya - The
Very Best of Enya [mp3-vbr-2009]` and the like.  They identify the
person and their taste, and they would sit on a public repository's
history.

**`.gitignore` and a deletion commit do not remove any of this.**
The recommendation was therefore one of two things, and the choice is
the owner's:

1. **Publish a clean repository.**  Take the release commit, make it
   the root of a new history, and push that.  The public repository
   would hold the whole project as it is now and nothing that was
   ever private.  The cost is the commit-by-commit record, which is
   real work the project did.
2. **Rewrite the history** of the existing repository — with
   `git filter-repo`, replacing the paths and dropping the one blob —
   and force-push.  The cost is the same rewriting risk, and the
   branches would all have to be handled.

**The first one is what has been done, and it is not done to the
private repository.**  `scripts/make_the_public_repository.py` builds
`build/public-repository/`: the audited tree of the release commit as
a **single initial commit** on a branch called `main`, with the
owner's identity and the date of the commit it was made from.

The proof that it is the same tree is a comparison of the two
**committed** trees — `git ls-tree` on each side, comparing the hash
of every file — and not a comparison of the files on disk, because
`git archive` writes the working-tree form of a text file, which on
Windows has carriage returns in it, while the committed form does
not.  What is published is the committed form, so that is what is
compared.

**The private repository is not touched.**  Its 196 commits, its
branches and its history are exactly as they were; the public
repository is a separate folder with a separate `.git` of its own.
The second option — rewriting the private history — has **not** been
done, and will not be without the owner's word.

Nothing has been pushed, and no repository has been made public.

---

## 4. The size of the repository

| | Before | After |
|---|---|---|
| Tracked content | 295.7 MB in 845 files | **192.9 MB in 694 files** |
| `docs/` | 131.4 MB | 73.5 MB |
| `experiments/` | 134.5 MB | 89.1 MB |
| `src/` | 28.6 MB | 28.6 MB |
| `tests/` | 1.0 MB | 1.0 MB |

**102 MB was removed, by two rules:**

* **Duplicates.**  The four archives under
  `experiments/third-encounter/packages/` were 26 MB of copies of
  WAVs that are tracked individually beside them.  They were removed,
  and the two documents that pointed at them now point at the folder.
* **Generated captures that nothing shows.**  135 images under
  `docs/images/` — 58 MB — that no document refers to.  The rule was
  mechanical: *a picture no document shows is not documentation.*
  Every document that discusses a piece of work still shows it.

What was **kept**: the production artwork and every derivative of it;
the scripts that generate the artwork and the sounds; the source
material that may lawfully be redistributed; every document; the
whole test suite; and the build and packaging resources.

---

## 5. The public presentation

### The README

`README.md` is now the project's front door: what it is, the two
screenshots, the features, the requirements, the two ways to install
it, the keys, and how to build it from source.  The developer sections
that were worth keeping — the layout, the configuration, the
documentation index — are still there.

**The hidden things are not advertised.**  Nothing in the README, in
`THIRD-PARTY-NOTICES.md`, in `CONTRIBUTING.md` or in the release
notes names a ritual, an appearance, a puzzle, a sequence or a reward.
The mechanics are in the source and in the design documents, where
they belong in an open-source repository; the *ordinary* interface
says nothing about them, which the frozen probe checks.

### The screenshots

`scripts/capture_the_two_faces.py` makes both, headlessly, from a
**generated tone** — three notes, made by the script — and not from
anybody's music.  With FFmpeg present the tone is written as an MP3
with tags, so the readout shows a title rather than a file name.

| | |
|---|---|
| `docs/images/public/classic.png` | the conventional interface: the LCD showing a tagged title, the transport, the volume, the playlist, and the **spectrum visualiser lit** |
| `docs/images/public/relic.png` | the Skull Relic: the title along the eye's curve, the time and the format in the other, the teeth and the jaw |

The visualiser is lit because the analyser is attached **before** the
music starts: the tap takes the decoded audio, and a tap attached
afterwards would hear nothing.

### The other documents

| | |
|---|---|
| `THIRD-PARTY-NOTICES.md` | **new** — the sounds, the libraries, the LGPL replacement instructions, and what is still open |
| `CONTRIBUTING.md` | **new** — how to set up, how to run the tests, the house style, and the two things that cannot simply be changed |
| `docs/artwork-provenance.md` | **new** |
| `docs/lgpl-compliance.md` | **new** — the working-out of the LGPL obligations: the clause texts, the evidence for every version, the source-provision method, and what is still the owner's judgement |
| `docs/release-notes-1.0.0.md` | **new** — the public release notes, which travel with the application as `RELEASE-NOTES.txt` |

---

## 6. The LGPL, and the notices

**The gap the release candidate left is closed.**  The candidate's
notices gave the places the sources are published rather than carrying
the sources themselves.  That is enough for the replacement right to
be real — it does not depend on it — but it is not the whole of what
section 4 of the LGPL and section 6 of the GPL ask of a distribution
to the public.

### The corresponding source is now shipped

`release/OldSkul-v1.0.0-corresponding-source.zip` carries the source
of **the exact versions** that are in the bundle, fetched from each
project's own site, together with the **Installation Information** —
what each source is, how to build it, how to put a modified build
back where the player will load it — and the licence texts.

| | The version | Where the source is |
|---|---|---|
| PySide6 and shiboken6 | 6.12.0 | `download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.0-src/` |
| Qt | 6.12.0 | the whole of the Qt 6.12.0 source release |
| FFmpeg | 9.0.1 | `ffmpeg.org/releases/` |
| Mesa | 11.2.2 | the Mesa project |

Each archive is the source **as its project published it** — not the
latest, and not a link that could change under us — and `MANIFEST.txt`
records the URL each came from and its SHA-256.

Every covered library that is in the bundle is in that list, and
`scripts/check_the_corresponding_source.py` proves it by starting from
the bundle and working backwards.

### The libraries really are replaceable

The right the LGPL gives away — replacing the covered libraries with
a modified build of your own — has to be *real*, and it is: the
libraries are ordinary files under `_internal/PySide6/` and
`_internal/shiboken6/`, beside the executable, and the notices
installed beside them say which files they are and how to replace
them.  **A single-file build could not have done this**: it unpacks
its libraries into a temporary folder at every launch and throws the
folder away, so there is nowhere durable to put a replacement.  That
is why the release is a folder and why the installer installs a
folder.

### The one that needed finding out — and was taken out

`Qt6Pdf.dll` and `plugins/imageformats/qpdf.dll` came in with
PySide6, and the Qt PDF module is **not** in the Qt source release.
It is delivered as an add-on, carries a version of its own — **6.140.0**,
against the 6.12.0 of every other Qt library — and its source is in
the Qt WebEngine source archive, under `src/pdf`.  That archive is
582 MB, and it was the largest thing in the corresponding-source
package.

**The player does not use it, and there is no way it could be used by
accident:**

* nothing in the application mentions a PDF — no PDF in the tree, none
  in any file dialog's filter, and no `QImageReader` anywhere;
* the Python bindings are **not bundled** (`QtPdf.pyd` is not in the
  bundle), so the module cannot be reached from Python at all;
* every DLL in the bundle was scanned with a PE import-table reader,
  and the **only** file that imports `Qt6Pdf.dll` is `qpdf.dll`
  itself — no indirect path exists;
* and `qpdf.dll` is an *image-format* plugin, which Qt loads only
  when an image of that format is asked for.  The artwork is PNG
  (inside `Qt6Gui.dll`) and SVG (`QSvgRenderer`, in `Qt6Svg.dll`).

**So it was taken out**, by `oldskul.spec`, which filters both files
out of the collected binaries.  Three things follow: the bundle no
longer holds a covered library whose source does not come with the Qt
release; the corresponding-source package no longer needs the 582 MB
archive and is **less than half** the size it was; and a library that
is not distributed is a library the LGPL asks nothing more about.

`docs/lgpl-compliance.md` is the whole working-out: the clause texts,
the evidence for each version, the build information, the investigation
above, and the three things that remain the owner's judgement rather
than a matter of fact.

### The notices

`THIRD-PARTY-NOTICES.txt` names every component, its licence and
where it came from, and it is installed beside the program.  The
About box now says that the program uses Qt for Python, Qt and
FFmpeg, that they are covered by the LGPL, and where the notices and
the licence texts are.  **The licence texts travel with the program**
— the `licences` folder of the installed copy and of the portable
folder holds all ten of them, in full.

The bundle audit still says what it said: *there is no copyleft
library in the bundle*.  Mutagen is out; TinyTag, which is MIT, reads
the tags.

---

## 7. The artefacts

| | |
|---|---|
| `release/OldSkul-v1.0.0-win64/` | the folder — 350 files, 156,577,312 bytes |
| `release/OldSkul-v1.0.0-win64.zip` | the portable archive — 71,125,396 bytes |
| its SHA-256 | `3cfdc1a19b865d6fa98cc9fb2e3990db687d076325d7646a5fbd6894bb788dd7` |
| `oldskul.exe` | sha256 `65edcd9e917ff376753b21b337a13fd5f9be57a70e216691c7db1d56ab98494f` |
| `release/installer/OldSkul-Setup-1.0.0.exe` | the installer — 58,386,616 bytes |
| its SHA-256 | `65b41dfe4ee23617660b69453afd1c62b573a5b69c1ea205908483eed7774000` |
| `release/OldSkul-v1.0.0-corresponding-source.zip` | the corresponding source of the LGPL libraries — 488,234,092 bytes |
| its SHA-256 | `8863c38d68d12ca6c4647c0c3877d6edb8f1ab52dc0e91a350d76bddd21affc3` |
| `release/installer/OldSkul-Setup-1.0.1.exe` | **the upgrade test's installer only** — the same application with a different version on the front, so that the upgrade path could be exercised without rebuilding the player.  It is not a release. |

The release candidate's own folder, ZIP and installers are **kept**
beside them, and `dist/` was not touched.

The folder is 350 files: 342 from the release candidate, plus the ten
licence texts that now travel with the program, less the two Qt PDF
files that are not shipped.

**The corresponding-source package is half the size it was.**  It was
1,070,531,230 bytes with the Qt WebEngine archive in it, and it is
488,234,092 bytes without: that one archive was 582 MB, and it was
only there because the Qt PDF module was in the bundle.  What is left
is the Qt release (443 MB), the PySide6 source (23 MB), FFmpeg
(12 MB) and Mesa (11 MB) — the archives as their projects publish
them, so that they can be built.

Both distributions carry **the same application**: the installer
packages the release folder, the archive is made from the same folder,
and the checks compare every file of it with the folder's, byte for
byte.

**The two distributions have two guides.**  The portable folder's
`README.txt` says "unzip this and run it"; the installed copy's says
where the player went and how to remove it.  They are different
documents for two different situations, and the check insists that
they are: a portable copy that claimed the player was in
`%LOCALAPPDATA%` would be wrong.  That check caught the release build
copying the installed guide into the portable folder, and it was
fixed.

**A note on the hashes.**  The application build is not byte for byte
reproducible: PyInstaller writes a timestamp into the executable, so a
rebuild of the same source gives the same program and a different
executable.  The hashes above are of the artefacts that were
verified, and they are the ones that should be published.

---

## 8. The verification

### The regression suite

```
1580 passed
```

No failures, no skips, no errors — the same count as the release
candidate, from a tree that had moved on.

**The first run failed ten tests, and they were my own fault.**  I had
set `OLDSKUL_SILENT` for the run, to keep the machine quiet — and
that variable forces the engine's volume to zero, so every test that
asks what the volume is failed.  The suite does not need it: the music
in the tests is already mocked.  It is the *scripts* that want it.
The run was repeated without it and is the one above.

### The frozen probe

Rebuilt from the 1.0.0 source, as a folder, and it passes: the
bundle's contents, the sounds, the player, a recording made by the
frozen build, the appearances, the analyser, the conventional
interface's memory, and the ordinary interface saying nothing about
the hidden things.

It gained one check in this increment — that the frozen build reads
the tags of a **real** MP3 and a **real** FLAC through the production
code:

```
9. the tags of real files
  PASS  the reader reads an MP3's title - Song Title
  PASS  and its artist - Song Artist
  PASS  and its album - Song Album
  PASS  and its channels - 2
  PASS  and its bitrate - 128
  PASS  the reader reads a FLAC's title - Flac Title
  PASS  the reader is TinyTag
  PASS  and Mutagen is nowhere in the bundle
```

### The release check

`scripts/check_the_release.py` — **every check passed**:

| | |
|---|---|
| A fresh profile | holds nothing, advertises nothing, and the probe passes on it |
| An existing profile | is still understood, and the probe passes on it |
| The player's own application data | **not one file changed, and nothing added** |
| The packaged player | starts, answers, writes its log beside its settings, leaves no instance behind, and starts again |

**The first run of this failed, and it was a fault in the check.**  A
player was already running on the machine — the one-file development
build in `dist/`, which I had started by hand and left — and the
check's "leaves no instance behind" counted *every* player on the
machine rather than the one it had started.  The check now takes the
set of players that were running when it began and judges only what
it started itself; it says so on the screen when there is another
player, and it still never stops a player that is not its own.

The installer check had the same shape of problem, and it was
changed the same way: it now says plainly that the machine is not
ready for the test, instead of running the installer and reporting
the installer's **correct** refusal to install over a running player
as though it had failed.

### The bundle audit

| | |
|---|---|
| The data files | the themes, the relic's artwork and masks, the rune art, the 23 samples, the licence file that travels with them, and the application icon — nothing else |
| The modules | `oldskul`, `PySide6`, `shiboken6`, `tinytag`, `winrt` and the standard library |
| **Not** in the bundle | pytest, numpy, opencv, IPython, any test fixture, any script, any documentation, any playlist, any audio file that is not one of the 23 samples, and **mutagen** |
| The verdict | *nothing in the bundle that should not be there* — and *none - there is no copyleft library in the bundle* |

The artwork is byte for byte the artwork in the repository:
`072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9`
in both.

### The two distributions

The archive and the release folder are **the same 350 files, byte for
byte** — every one hashed, none differing, none only on one side.
And the manifest verifies with the ordinary tool:

```
LICENSE.txt: OK
oldskul.exe: OK
README.txt: OK
RELEASE-NOTES.txt: OK
THIRD-PARTY-NOTICES.txt: OK
```

That last one was a defect, and it was found by running the tool: the
manifest was written with Windows line endings, so `sha256sum -c`
read the carriage return as part of the file name and could not open
any of them.  `make_the_release.py` now writes it with Unix endings.

### The installer

`scripts/check_the_installer.py` — **every check passed**, against the
installer that is the artefact:

| | |
|---|---|
| A clean install | finishes; the executable and its `_internal` folder are there |
| What was installed | **348 of 348** application files byte for byte; none missing, none changed |
| The licence documents | `LICENSE.txt`, `THIRD-PARTY-NOTICES.txt` and `RELEASE-NOTES.txt` installed, unchanged |
| The two guides | the installed `README.txt` is the **installed** guide, and is not the portable folder's |
| The LGPL libraries | eight of them present as ordinary files, and the executable is not stuffed |
| The shortcuts | the Start menu one and the desktop one, both pointing at the installed executable |
| The uninstall entry | "OldSkul Player", version 1.0.0, publisher Dave, and the right place |
| The installed player | both presentations come up and answer |
| A clean shutdown | both are asked to end, the way Windows asks an application to end, and both go: they write their session out and give their lock back |
| A running player | the installer refuses — and **does not stop the player** |
| The upgrade | a separately versioned installer recognises the installation, replaces the files, leaves one uninstall entry, and the shortcut still works |
| The uninstall | the files, the shortcuts and the entry go; the user's settings stay |
| The default place | a first-time install lands in `%LOCALAPPDATA%\Programs\OldSkul` |
| The portable archive | it still extracts and runs |
| The player's own data | not one file changed, and nothing added |

### The corresponding source

`scripts/check_the_corresponding_source.py` asks the question the other
way round: starting from the bundle that is actually shipped, does the
package have the source of **everything** in it that the LGPL covers?

It enumerates the bundle, reads each covered library's own version out
of the library itself, and asks for the source of that library at that
version:

```
1. the covered libraries in the bundle: 21
   ffmpeg   9.0.1      _internal\PySide6\avcodec-63.dll
   mesa     11.2.2     _internal\PySide6\opengl32sw.dll
   qt       6.12.0     _internal\PySide6\Qt6Core.dll
   ... and the other thirteen Qt libraries
   pyside   released with PySide6
                             _internal\shiboken6\shibiboken6.abi3.dll

2. the source each one needs
   ffmpeg   9.0.1      ffmpeg-9.0.1.tar.xz
   mesa     11.2.2     mesa-mesa-11.2.2.tar.gz
   pyside   6.12.0     pyside-setup-everywhere-src-6.12.0.zip
   qt       6.12.0     qt-everywhere-src-6.12.0.tar.xz

3. the archives against the package's own manifest
   all four agree

4. the archives that are in the package
   all four are used - there is nothing stale in the package

every covered library in the bundle has its source in the package.
```

**A library with no source is the finding this is for**, and it is
what the Qt PDF module would have been.  It is not in the bundle now.

---

## 9. The source

| | |
|---|---|
| The branch | `feature/relic-light-and-pitch` |
| The commit | the one that carries this record — the tree is built from it, and it is the commit the v1.0.0 tag would point at |
| The working tree | clean once that commit is made |
| `main` | **141 commits behind it**, and an ancestor of it: `main` carries none of the Release 1 work, and the v1.0.0 tag would not sit on it |

### The public repository, and where it comes from

The public repository is **not** this repository.  It is a new one,
made by `scripts/make_the_public_repository.py`, and it holds the
audited tree of the release commit as its **single initial commit**
on a branch called `main`.

| | |
|---|---|
| The private commit `766ce68` | "Prepare the public release 1.0.0" — the audited tree that was built, tested and verified.  It is the ancestor of the release commit. |
| The release commit | `766ce68` plus the compliance work: the licence texts, the compliance document, the corresponding-source scripts, the release manifest script, and the two fixes to the checks.  **No application code changed in it.** |
| The public initial commit | the tree of the release commit, as a new root.  Its own message says which private commit it was made from. |
| The private history | **untouched** — 196 commits, the same branches, the same objects |

The two trees are compared as **committed** trees, file by file, by
their blob hashes; the script prints the comparison and fails if they
are not identical.

**The public commit's own hash is in the release manifest**
(`release/OldSkul-v1.0.0-release-manifest.md`), and not in this
document: a hash of a commit that contains this document cannot be
written inside the document without changing the hash.  The manifest
is generated from the built repository, so its hash is the real one.

Nothing has been pushed, no tag has been created, and the
repository's visibility has not been changed.

---

## 10. What was not done

- Nothing was published, uploaded or tagged.
- The repository's visibility was not changed.
- The history was not rewritten, and nothing was force-pushed.  The
  private repository's history is exactly as it was.
- **The application code was not changed.**  Not one line of
  `src/oldskul/` was touched by the packaging work; the only change to
  the program itself in this whole increment is the About box, which
  names the LGPL libraries.
- The player's own application data was not modified or deleted.
- **No player of the user's was terminated.**  The checks stop the
  players they start and nothing else; the player that was running
  during one of them was left alone, and it shut itself down.
- No feature work, no refactoring, no visual changes, no puzzle
  adjustments.
