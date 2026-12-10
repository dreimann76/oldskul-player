# Windows media integration: the spike

**Status: the spike is done. Nothing has been integrated.**

This is the result of the bounded experiment approved after
[the feasibility study](windows-media-integration.md). Its question was
narrow: **can a source-less WinRT `MediaPlayer` give OldSkul a Windows
media session, while Qt remains the only thing that plays audio?**

The answer is yes. Everything below was measured on this machine.

Nothing in OldSkul was touched — no audio engine, tray, player UI,
artwork or production packaging. The experiment ran as standalone
programs in `C:\tmp\smtc-spike\`.

---

## The verdict

| Question | Answer |
|---|---|
| Does a source-less `MediaPlayer` give a working SMTC? | **Yes** |
| Does the session register with Windows, with no media source? | **Yes** — in about 15 ms, and about 50–220 ms from a frozen build |
| Does Windows see our title, artist and timeline? | **Yes**, all three |
| Does the session receive commands? | **Yes** — delivered over the session manager, no key involved |
| Does it coexist with another media app? | **Yes** — two sessions sat side by side |
| Does the MediaPlayer stay out of the way? | **Yes** — no source, no audio device, state Closed |
| Is the session released when the process ends? | **Yes** — the list goes back to what it was |
| Do the PyWinRT packages freeze with PyInstaller? | **Yes**, with **no changes to the spec** |
| Do the hardware media keys reach our session? | **Not established** — see the residual risk |

---

## Phase 1 — the API

The whole integration is this, and every line of it is synchronous:

```python
player = MediaPlayer()
player.command_manager.is_enabled = False      # the automatic command manager off

smtc = player.system_media_transport_controls
smtc.is_enabled = True
smtc.is_play_enabled = smtc.is_pause_enabled = True
smtc.is_next_enabled = smtc.is_previous_enabled = True

updater = smtc.display_updater
updater.type = MediaPlaybackType.MUSIC
updater.music_properties.title = title
updater.music_properties.artist = artist
updater.music_properties.album_title = album
updater.update()

smtc.playback_status = MediaPlaybackStatus.PLAYING

timeline = SystemMediaTransportControlsTimelineProperties()
timeline.start_time = timedelta(0)
timeline.end_time = timedelta(seconds=duration)
timeline.position = timedelta(seconds=position)
timeline.min_seek_time = timeline.max_seek_time = timedelta(seconds=5)
smtc.update_timeline_properties(timeline)

token = smtc.add_button_pressed(on_button)
```

**Two things matter here.**

*The automatic command manager is turned off first.* Left on, it makes
the SMTC drive the `MediaPlayer`'s own playback — which is exactly what
we do not want, since Qt is the player. With it off, the SMTC is a
session and nothing more.

*No `asyncio` is needed.* The only asynchronous API in the whole
system is the **session manager**, which the player itself never
needs — that is a tool for *reading* sessions, used here for testing.
Everything the integration does is a plain synchronous call, and the
button handler is an ordinary callback.

**The MediaPlayer stays idle.** Measured, every run:

```
MediaPlayer has no source        source is None
MediaPlayer has no audio device  device is None
MediaPlayer state                0 (Closed)
```

So it cannot compete with Qt for the sound card.

### Two enum traps

The projection's enum values are **not** the values one remembers from
the classic WinRT documentation, and the two views disagree with each
other. The spike was nearly misread because of this.

| | as projected |
|---|---|
| `SystemMediaTransportControlsButton` | `PLAY=0 PAUSE=1 STOP=2 RECORD=3 FAST_FORWARD=4 REWIND=5` **`NEXT=6` `PREVIOUS=7`** `CHANNEL_UP=8 CHANNEL_DOWN=9` |
| `GlobalSystemMediaTransportControlsSessionPlaybackStatus` | `CLOSED=0 OPENED=1 CHANGING=2 STOPPED=3` **`PLAYING=4` `PAUSED=5`** |

**Production code must use the enum members and never the integers.**
The spike's own log confirms it: a Next command arrived as `6` and a
Previous as `7`, exactly right, and would have been read as "rewind"
and "shuffle" by anyone who trusted the remembered numbering.

### Minimum dependencies

| Package | Why |
|---|---|
| `winrt-Windows.Media.Playback` | `MediaPlayer`, and the command manager |
| `winrt-Windows.Media` | `SystemMediaTransportControls` and its enums |
| `winrt-Windows.Foundation` | `TypedEventHandler`, the event plumbing |
| `winrt-runtime` | the projection runtime (pulled in automatically) |

`winrt-Windows.Media.Control` is **not** needed by the player — only by
the tests, to read the sessions back.

Installed versions:

```
winrt-Windows.Foundation            4!10.0.28000.2957
winrt-Windows.Foundation.Collections 4!10.0.28000.2957
winrt-Windows.Media                 4!10.0.28000.2957
winrt-Windows.Media.Playback        4!10.0.28000.2957
winrt-Windows.Storage.Streams       4!10.0.28000.2957
winrt-runtime                       4.1.0        ← has a cp312 wheel
typing_extensions                   4.16.0
```

**Python 3.12 is supported**: `winrt-runtime` — the only compiled part
— publishes a `cp312` wheel.

---

## Phase 2 — the behaviour

### It registers

After `smtc.is_enabled = True`, the session is visible to Windows:

```
Windows reports 2 session(s); 1 other(s) coexisting with ours
Windows sees our playback status as 4          (PLAYING)
Windows sees our timeline: {'start': 0.0, 'end': 213.0, 'position': 61.0}
```

**Registration is asynchronous**, and this bit the spike: a first run
queried the session manager once, immediately, and found nothing. The
shell's view of the session list lags a moment. Polling for it, the
latency is **about 15 ms** from source and **47–220 ms** from the
frozen build (the frozen build has to unpack its bundle first).

A production integration must therefore treat the session as *not yet
there* for a short while after launch, and must not assume a media key
pressed in that window will arrive.

### It receives commands

Sent the way any other application would send them — over the session
manager, to our own session, with no key pressed anywhere:

```
try_toggle_play_pause_async -> True, handler saw ['1']   (PAUSE)
try_skip_next_async          -> True, handler saw ['6']   (NEXT)
try_skip_previous_async      -> True, handler saw ['7']   (PREVIOUS)
```

All three were accepted and all three reached the handler.

### It coexists with another media app

This machine already had a media session — a paused video. Our session
registered **alongside** it, and both were listed at the same time.
Nothing was displaced.

### It is released cleanly

After the probe exited, the session list was exactly as it had been
before:

```
before:  1 session  (the video)
during:  2 sessions (the video + ours)
after:   1 session  (the video)
```

and after the *frozen* probe, the count went to zero — the other
application had closed in the meantime, and ours had gone with it.
The probe never touches sessions other than its own.

---

## Phase 3 — packaging

**The spec does not need to change.** PyWinRT ships its own PyInstaller
hook, and PyInstaller finds it by itself:

```
Processing standard module hook 'hook-winrt.py' from
  ...\site-packages\winrt\__pyinstaller
```

The spike's spec declared `hiddenimports=[]` and `datas=[]` — nothing
of its own — and the frozen build worked. What the hook collected:

* the six `_table.pywinrt` data files, without which the projection
  cannot be loaded;
* all six projection namespaces as hidden imports, because a projected
  type is resolved by importing the module that owns it, at run time,
  and no import statement mentions it;
* `_winrt.cp312-win_amd64.pyd`, the runtime itself.

The hook's own comment explains the reasoning: "every projection
package that is installed is collected rather than only the ones the
graph reached".

The frozen probe: **9.2 MB**, registered its session in 47 ms,
received a command, and cleaned up. The production build would grow by
roughly that much — **about 57.8 MB to about 67 MB**.

---

## The residual risk

The one thing the spike could not settle, and the reason this is still
a proposal rather than an implementation.

**Windows arbitrates between media sessions.** The shell keeps a
"current" session and sends the hardware media keys to it — not
necessarily to the focused application. In the spike, the current
session was the *other* application, not ours, and ours stayed
current-less for as long as the other one was playing.

So:

* a command **addressed** to our session arrives — proved;
* the hardware media keys reach our session **only when Windows
  considers it the current session** — not proved.

Whether OldSkul becomes the current session when the user interacts
with it — presses play in it, or brings its window forward — is a
question about the shell's policy, and the only honest way to answer
it is to press the keys.

### The manual procedure

This is yours to run; it needs real key presses and a look at the
flyout, which I will not do on your live desktop.

**With the real player**, which is the procedure that matters:

1. Start `dist\oldskul.exe` and play something.
2. **Press the volume key** (or click the sound icon) to open the
   media flyout. *Does OldSkul appear, with the right title and
   artist?*
3. **Press the hardware media key on your keyboard.** *Does the music
   respond?* If it does not, the shell is routing the key to the
   other media session instead — that is the answer to the residual
   risk, and it decides how the feature has to be described to users.
4. **Stop the other media application** (the video session on this
   machine) and press the media key again. *Does it now reach
   OldSkul?*
5. **Quit OldSkul** and check that the flyout entry disappears.

**With the spike probe**, which holds a session open with a fixed
name, so that the flyout can be looked at without anything else
going on:

```
cd C:\tmp\smtc-spike\dist
$env:OLDSKUL_PROBE_HOLD = 120
.\smtc_probe.exe
```

Then press the volume key and look for **"OldSkul Frozen Probe"** in
the flyout, and press the media key to see whether it reaches the
probe.

Steps 1, 2 and 5 should already work. Step 3 is the unknown.

---

## The production proposal

Focused, and only on what the spike supports.

### 1. The dependency

An optional extra, so that the player still installs on a machine
without it:

```toml
[project.optional-dependencies]
windows-media = [
    "winrt-Windows.Media.Playback>=4",
    "winrt-Windows.Media>=4",
    "winrt-Windows.Foundation>=4",
]
```

The integration is refused — not the player — when they are absent.

### 2. The module

`src/oldskul/windows_media.py`, with the narrow seam the study
proposed, so that everything is testable without Windows:

```python
class MediaBackend(Protocol):
    def set_now_playing(self, title, artist, album) -> None: ...
    def set_state(self, state: str) -> None: ...
    def set_position(self, seconds: float, duration: float) -> None: ...
    def set_enabled(self, enabled: bool) -> None: ...

class MediaIntegration(QObject):
    play_pause_requested = Signal()
    next_requested = Signal()
    previous_requested = Signal()
    stop_requested = Signal()
```

and, in the same module, the WinRT adapter — imported **inside**
`create()`, never at module level, so that the module imports cleanly
on Linux and macOS:

```python
def create(parent=None) -> "MediaIntegration | None":
    try:
        from ._winrt_media import WinRtMediaBackend
    except Exception:
        return None
    ...
```

**The adapter must be created on the GUI thread**, so that the button
handler fires on the GUI thread and can be connected straight to Qt
signals with no cross-thread hop.

### 3. The wiring

The tray's pattern, exactly as the study set out — a third peer of the
tray, owned by the host:

```python
media.play_pause_requested.connect(self.toggle_playback)
media.next_requested.connect(self.next_track)
media.previous_requested.connect(self.previous_track)

self._engine.track_changed.connect(media.publish_track)
self._engine.state_changed.connect(media.publish_state)
self._engine.position_changed.connect(media.publish_position)
```

`create()` returns `None` on any failure and the player carries on
unchanged.

### 4. Packaging

**No change to `oldskul.spec`.** The PyWinRT hook does the work. The
build grows by roughly 9 MB.

One thing to watch: the hook collects *every* installed projection
package, so the frozen build would carry any winrt namespace that
happens to be installed in the build environment. That is worth a line
in the build script, so that the build is reproducible.

### 5. The tests

Driven by a **fake backend**, so that they are all headless:

| Test | Assertion |
|---|---|
| Play/Pause, Next, Previous | the fake's button event reaches the host's transport method |
| The same while hidden in the tray | the command still reaches the engine |
| A track change | the backend received the title, artist and album |
| Playing / paused / stopped | the backend's state follows |
| Position | published, and throttled to about 1 Hz |
| Shutdown | the session is disabled and released |
| The integration unavailable | the player starts and behaves normally |
| The MediaPlayer stays idle | no source, no audio device, never told to play |

### 6. Acceptance criteria

* The media keys work while the window is focused, in both
  presentations.
* The media session appears in the media flyout with the right title
  and artist, and disappears when OldSkul quits.
* The command manager is off and the `MediaPlayer` has no source, so
  Qt remains the only thing that plays audio.
* The player starts and runs normally on a machine without the
  packages, and on a machine where the session cannot be registered.
* The frozen build behaves the same as the source build.

### 7. What I would still want to know

The manual procedure above, and in particular step 3. If the hardware
media keys turn out to reach only the shell's "current" session, then
the feature is worth building for the **flyout** and for the keys
*while OldSkul is the active session*, but it cannot promise that a
media key always reaches OldSkul — and the documentation must say so
plainly rather than imply otherwise.

---

## Appendix: the artefacts

Everything is in `C:\tmp\smtc-spike\`:

| File | What it is |
|---|---|
| `venv\` | the isolated environment with the PyWinRT packages |
| `probe_smtc.py` | the Phase 1 and 2 experiment |
| `list_sessions.py` | lists the sessions Windows knows about |
| `frozen_probe.py` | the same experiment, as an executable |
| `smtc_probe.spec` | the probe's PyInstaller spec — deliberately separate from `oldskul.spec` |
| `dist\smtc_probe.exe` | the frozen probe (9.2 MB) |
| `report.json` | the last run's findings |

The environment can be deleted when it is no longer wanted; nothing in
OldSkul depends on it.
