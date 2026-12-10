# Windows media integration: a feasibility study

**Status: for architecture review. Nothing has been implemented.**

The question was how OldSkul should take part in Windows' media
controls — the hardware media keys, and the little transport panel
Windows shows when you press the volume button.

The short answer: **Windows' own System Media Transport Controls
(SMTC) are the right mechanism**, and there is a route into them from a
plain desktop Python process that I confirmed on this machine. But the
whole feature hinges on one behaviour that cannot be settled without a
spike on real Windows, and the dependency it wants is a wheel that has
to be vetted first. The plan below is arranged so that the cheap,
certain part lands first and the uncertain part is isolated.

---

## 1. What exists today

Everything is already in the right shape for this. There is no need
for a second command system.

**The playback controller** is `AudioEngine`
([src/oldskul/audio/player.py](../src/oldskul/audio/player.py)). It is
presentation-agnostic — it outlives a switch between the conventional
window and the Skull Relic — and it already publishes everything an
integration would need:

| Signal | Meaning |
|---|---|
| `track_changed(Track)` | a new track was loaded; `Track` carries `title`, `artist`, `album`, `duration` |
| `state_changed(str)` | `"playing"`, `"paused"` or `"stopped"` |
| `position_changed(float)` | the playhead, in seconds |
| `duration_changed(float)` | the length of the track |

and it already accepts the commands an integration would send:
`toggle()`, `play()`, `pause()`, `stop()`, `next_track(playlist)`,
`previous_track(playlist)`, `seek(seconds)`.

**The presentation host** (`PresentationHost`,
[src/oldskul/app.py](../src/oldskul/app.py)) already offers a
presentation-independent transport API — `toggle_playback()`,
`next_track()`, `previous_track()` — and the **tray menu already
dispatches into it** ([src/oldskul/tray.py](../src/oldskul/tray.py)):
the tray's `play_pause_requested` signal is connected to the host's
`toggle_playback`, and so on.

**That is the pattern to copy.** The media integration should be a
third peer of the tray: a source of commands that the host dispatches,
and a consumer of the engine's state. It adds no new command path and
no new state store.

**Startup and shutdown.** `main()` takes the single-instance lock,
loads the settings, builds the engine, restores the session, makes the
tray, then makes the host. Shutdown runs through
`PresentationHost.shutdown()` (session written out, timers stopped),
which `aboutToQuit` triggers. The media integration must be built
after the engine and before the host, and torn down with them.

**Presentation switching** replaces the window but keeps the host, the
engine and the tray — which is exactly why the tray cannot leave two
icons behind. A media integration owned by the host would have the same
guarantee for free.

---

## 2. What Windows offers

### 2.1 System Media Transport Controls (SMTC)

SMTC is Windows' sanctioned transport layer. An app registers a
session, publishes what is playing, and receives button presses. It is
what puts an app in the media flyout and in the lock-screen controls.

There are **three** ways in, and they are not equivalent:

| Entry point | Verdict |
|---|---|
| `SystemMediaTransportControls.GetForCurrentView()` | **UWP only.** Microsoft's own Windows App SDK maintainers state plainly that it "only works in UWP". It needs a CoreWindow, which a desktop process does not have. |
| `ISystemMediaTransportControlsInterop::GetForWindow(hwnd)` | The documented desktop path. A single-method `IInspectable` interface ([IID `DDB0472D-C911-4A1F-86D9-DC3D71A95F5A](https://learn.microsoft.com/en-us/windows/win32/api/systemmediatransportcontrolsinterop/nn-systemmediatransportcontrolsinterop-isystemmediatransportcontrolsinterop)), available to desktop apps from Windows 10. |
| `MediaPlayer.SystemMediaTransportControls` | **The practical one.** A WinRT `MediaPlayer` can be created in an ordinary desktop process, and its `SystemMediaTransportControls` property returns a working SMTC. This is what desktop apps are documented to use. |

The `MediaPlayer` would exist **only to own the session**. OldSkul's
audio stays in Qt; the `MediaPlayer` would never be given a source to
play, so it opens no audio device. It is a shell for the session, not
a second music player.

**What SMTC gives, and what it does not:**

| Requirement | SMTC |
|---|---|
| Hardware media keys | Yes — the shell routes them to the active session |
| Play/Pause, Next, Previous | Yes, via `ButtonPressed` |
| Title, artist, album | Yes, via `DisplayProperties` |
| Playback status and position | Yes, via `PlaybackStatus` and the timeline properties |
| Media flyout | Yes |
| Registration and cleanup | `IsEnabled`, then release; the session dies with the process |

### 2.2 What I confirmed on this machine

A probe using **only the operating system's own DLLs, through `ctypes`
— nothing installed, no project code touched**:

```
RoInitialize -> 0x00000000            WinRT is available to this process
Windows.Foundation.Uri                    0x00000000   activatable
Windows.Media.SystemMediaTransportControls 0x00000000   activatable
Windows.Media.Playback.MediaPlayer        0x00000000   activatable
GetForCurrentView()                       failed       (as documented)
MediaPlayer.SystemMediaTransportControls  0x00000000   ← works
```

So: **WinRT is reachable from a plain desktop Python process**, and
**the `MediaPlayer` route returns a live SMTC object**. The
`GetForCurrentView` failure matches the documentation.

Two things the probe did *not* settle, and I am not going to guess
at:

- whether a `MediaPlayer` with no source registers a session that
  actually receives the hardware keys, and appears in the flyout;
- the runtime-class name for the interop interface — the obvious
  candidate is not registered on this machine, so the
  `GetForWindow` route needs its activation name confirmed.

### 2.3 Direct global media-key handling

| Approach | Verdict |
|---|---|
| `WM_APPCOMMAND` (`APPCOMMAND_MEDIA_PLAYPAUSE` / `_NEXT_TRACK` / `_PREV_TRACK`) | **Free and safe.** No registration, no conflict, no hook. But it is delivered to the **focused window only** — so it does not work while OldSkul is hidden in the tray. Qt already translates these into `QKeyEvent`s (`Qt.Key_MediaPlay` and friends). |
| `RegisterHotKey` with `VK_MEDIA_*` | **Not recommended.** Windows documents that it fails with `ERROR_HOTKEY_ALREADY_REGISTERED` (1409) when the keys are already held — and the shell normally holds the media keys. Where it succeeds it *steals* them from every other media app. |
| A low-level keyboard hook (`WH_KEYBOARD_LL`) | **Rejected.** System-wide interception of the user's keyboard, for a feature Windows already provides a supported channel for. |

---

## 3. Recommendation

**Use SMTC, entered through `MediaPlayer.SystemMediaTransportControls`,
and ship it in two tiers.**

**Tier 1 — `WM_APPCOMMAND` (do first).** Qt already delivers the media
keys as key events when the window has focus. Wiring them to the
host's existing transport methods is a few dozen lines, has no
dependency, cannot conflict with anything, and cannot break on any
machine. It does not work while OldSkul is in the tray — that is the
gap Tier 2 fills.

**Tier 2 — SMTC (after a spike).** This is the part that makes the
player feel native: hardware keys that work whatever the window is
doing, the now-playing entry in the media flyout, and a scrubber.

**Do not** use `RegisterHotKey` for the media keys, and **do not** use
a keyboard hook.

**Why not the interop route (`GetForWindow`)?** It is the "blessed"
desktop path, but the interop lives in a native SDK header rather than
in WinRT metadata, so it is only projected by the **monolithic
`winsdk` package** — which its own README calls deprecated, and which
PyPI marks as a beta that "may not be stable for production use". The
per-namespace `winrt-*` wheels, which are the maintained path, do not
carry it. Taking a deprecated beta for the sake of one interface is a
poor trade when the `MediaPlayer` route works and is packaged properly.

---

## 4. Proposed module and signal architecture

A new optional module, **Windows-only, imported behind a guard**:

```
src/oldskul/windows_media.py
```

Its whole job is to be *narrow*, so that everything about it can be
tested without Windows.

```python
class MediaBackend(Protocol):
    """What the integration needs from a Windows media session."""
    def set_now_playing(self, title, artist, album) -> None: ...
    def set_state(self, state: str) -> None: ...      # playing/paused/stopped
    def set_position(self, seconds: float, duration: float) -> None: ...
    def set_enabled(self, enabled: bool) -> None: ...

class MediaIntegration(QObject):
    """Publishes what is playing and asks for commands."""

    play_pause_requested = Signal()
    next_requested = Signal()
    previous_requested = Signal()
    stop_requested = Signal()

    def __init__(self, backend: MediaBackend, parent=None) -> None: ...

    @staticmethod
    def create(parent=None) -> "MediaIntegration | None":
        """The real thing, or None if Windows will not give us one."""
```

The **backend** is the seam. A thin adapter implements it over WinRT;
a fake implements it in the tests. The integration never sees a WinRT
type, so every behaviour below can be checked headlessly.

Wiring, in `PresentationHost.__init__`, mirroring the tray exactly:

```python
media.play_pause_requested.connect(self.toggle_playback)
media.next_requested.connect(self.next_track)
media.previous_requested.connect(self.previous_track)

self._engine.track_changed.connect(media.publish_track)
self._engine.state_changed.connect(media.publish_state)
self._engine.position_changed.connect(media.publish_position)
```

And in `main()`, next to the tray:

```python
media = MediaIntegration.create()
host = PresentationHost(engine, playlist, theme, settings, settings_mgr,
                        tray=tray, media=media)
```

`create()` returns `None` on any failure — a missing package, a
refused activation, an unknown Windows build — and the player carries
on exactly as it does now. **Nothing in the player may depend on this
being present.**

---

## 5. Compatibility, packaging and cross-platform

**Cross-platform.** The module must not import anything Windows-only
at module level, or `import oldskul.windows_media` will fail on Linux
or macOS before `create()` ever gets a chance to return `None`. The
WinRT import goes inside the adapter, and the adapter is only
constructed on Windows.

**The dependency.** The `winrt-*` per-namespace wheels
(`winrt-Windows.Media.Playback`,
`winrt-Windows.Media.SystemMediaTransportControls`,
`winrt-Windows.Foundation`, and the `winrt-runtime` package they pull
in) are compiled extension modules. Two things must be confirmed
before committing to them:

- they publish **Python 3.12** wheels (this project is on 3.12);
- they can be **frozen** by PyInstaller. The projection loads its
  namespaces dynamically, so static analysis will miss them; the spec
  will need `collect_submodules("winrt")` in `hiddenimports` and the
  runtime's native libraries in `binaries`. The classic failure is
  `ModuleNotFoundError: No module named 'winrt.windows.foundation.collections'`
  in the frozen app but not in the checkout.

**If that vetting fails**, there is a fallback that needs **no
dependency at all**: the same thing the probe did — `ctypes` against
`combase.dll`. It is more code (an `HSTRING` helper, the display
properties struct, and a hand-built `IInspectable` callback for the
button event), and it is the part I would least like to hand-roll,
but it has no packaging story to go wrong.

**Windows versions.** SMTC is Windows 10 1803 and later. Older
builds: `create()` returns `None` and the player is unchanged.

---

## 6. Risks and limitations

1. **The session may not receive the keys.** Windows arbitrates
   between media sessions — the shell sends a media key to the session
   it considers current, not necessarily to the focused app. If another
   media app is playing, OldSkul may not get the key. That is
   Windows' policy, not a bug, but it will look like flakiness to a
   user. **This is the single largest unknown and the reason for the
   spike.**
2. **The flyout needs a thumbnail.** SMTC expects album art. OldSkul
   has the skull, not per-track artwork. The first version should
   publish the application icon and leave per-track art out.
3. **Position updates cost.** The flyout's scrubber wants a position;
   Windows does not need it at 30 Hz. Publish at about 1 Hz, and only
   while something is playing.
4. **Two media stacks in one process.** The `MediaPlayer` exists only
   to own the session. It must never be given a source. This deserves
   an explicit test, because a `MediaPlayer` that accidentally starts
   playing would fight Qt for the audio device.
5. **A wheel that is a beta.** `winsdk` is a beta; the `winrt-*`
   wheels are better but new. Either way, an optional feature should
   not be able to stop the player starting: the import and the
   activation both go behind `try`/`except`, and a failure is logged
   and ignored.
6. **Cleanup.** The session should be disabled on shutdown
   (`IsEnabled = False`) and the objects released, so that quitting
   does not leave a stale entry in the flyout.

---

## 7. Testing strategy

Everything below runs headlessly, in the offscreen Qt platform, with
no desktop, cursor, mouse or keyboard involved. The seam from §4 is
what makes it possible: the tests drive a **fake backend**.

| Test | How |
|---|---|
| Media commands while the window is visible | Trigger the fake backend's button event; assert the host's transport method was called. |
| Media commands while hidden in the tray | Hide the host, trigger the same event, assert the command still reached the engine. The host is hidden, not stopped, so this must work — and it is the case SMTC exists for. |
| Track changes and metadata updates | Emit `track_changed`; assert the backend received the title, artist and album. |
| Paused / stopped / playing | Emit `state_changed` for each; assert the backend's state. |
| Position | Emit `position_changed`; assert the position published, and that it is throttled to about 1 Hz. |
| Shutdown and restart | Tear the integration down and build a new one; assert the session is disabled and released, and that a new session starts cleanly. |
| The unavailable case | `create()` with the import broken; assert the player starts and behaves normally. |
| Settings isolation | Assert the integration writes nothing to the settings file. |

**Packaged executable.** A build-level check: the frozen app starts,
the session appears in the flyout, and the buttons work. This cannot
be automated without a desktop session, so it is a manual acceptance
test — see below.

**Manual acceptance tests I cannot perform safely** (these touch your
live desktop and are yours to run):

1. Press the hardware media keys while OldSkul is **in the tray** and
   confirm the music responds.
2. Press the volume button and confirm OldSkul appears in the media
   flyout with the right title and artist.
3. With a **second media app** playing (Spotify, VLC — whatever you
   have), confirm both appear in the flyout and that the keys go to
   the app Windows considers current.
4. Confirm that quitting OldSkul removes its entry from the flyout.
5. Repeat 1–4 with the **frozen executable**.

I will not run any of these myself: they require sending real key
presses to the live desktop.

---

## 8. A bounded implementation plan

**Step 0 — a spike, one day, throwaway.** Answer the open questions
before writing anything that will be kept:

- Does a `MediaPlayer` with no source register a session that receives
  hardware media keys?
- Does it appear in the media flyout?
- Does it coexist with another media app, and who wins the keys?
- Does the `winrt-*` wheel install on Python 3.12 and freeze with
  PyInstaller?

*Acceptance:* the answers are written down, and the route is chosen on
the evidence. If SMTC cannot be made to receive the keys, the plan
stops at Tier 1 and the flyout is dropped from scope.

**Step 1 — Tier 1, `WM_APPCOMMAND`.** A small, self-contained module
that maps Qt's media key events onto the host's transport methods.

*Acceptance:* the media keys work while the window is focused, in both
presentations; nothing is logged on a non-Windows build; the suite
stays green.

**Step 2 — the integration, behind a seam.** `windows_media.py` with
the `MediaBackend` protocol, a `MediaIntegration` QObject, and a fake
backend for the tests. No WinRT code yet.

*Acceptance:* the full behaviour table in §7 passes headlessly against
the fake.

**Step 3 — the WinRT adapter.** The thin layer that implements
`MediaBackend` over SMTC, plus the packaging work in the spec.

*Acceptance:* the frozen build registers a session, shows the now
playing entry, and the buttons drive the engine.

**Step 4 — the wiring.** `PresentationHost` gains a `media` peer, the
tray's pattern, and the throttled position publisher.

*Acceptance:* media commands work while visible *and* while hidden in
the tray; quitting cleans the session up.

**Step 5 — the documentation.** A `docs/` page in the style of the
others, and the README's feature list.

---

## Appendix: where the evidence came from

**Proved locally**, with `ctypes` against the OS's own DLLs and no
third-party package installed:

- WinRT activates from a plain desktop Python process on this machine.
- `MediaPlayer.SystemMediaTransportControls` returns a live SMTC
  object.
- `GetForCurrentView()` fails here, as documented.
- `ISystemMediaTransportControlsInterop` is an `IInspectable` with a
  single `GetForWindow` method, IID `DDB0472D-C911-4A1F-86D9-DC3D71A95F5A`,
  desktop partition, `NTDDI_WINTHRESHOLD` and later.

**From documentation:**

- [Manual control of the SMTC](https://learn.microsoft.com/en-us/windows/apps/develop/media-playback/system-media-transport-controls) — the model: `DisplayProperties`, `PlaybackStatus`, `ButtonPressed`.
- [Integrate with the SMTC](https://learn.microsoft.com/en-us/windows/apps/develop/media-playback/integrate-with-systemmediatransportcontrols) — how an app publishes itself.
- [`ISystemMediaTransportControlsInterop`](https://learn.microsoft.com/en-us/windows/win32/api/systemmediatransportcontrolsinterop/nn-systemmediatransportcontrolsinterop-isystemmediatransportcontrolsinterop) — the desktop entry point.
- [Windows App SDK #6740](https://github.com/microsoft/WindowsAppSDK/issues/6740) — the maintainers confirming `GetForCurrentView` is UWP-only.
- [Windows App SDK #127](https://github.com/microsoft/WindowsAppSDK/issues/127) — SMTC for desktop apps, the CoreWindow problem.
- [Enhancing non-packaged desktop apps with WinRT](https://blogs.windows.com/windowsdeveloper/2019/04/30/enhancing-non-packaged-desktop-apps-using-windows-runtime-components/) — using WinRT from a plain desktop process.
- [`MediaPlayer`](https://learn.microsoft.com/en-us/uwp/api/windows.media.playback.mediaplayer) and [`SystemMediaTransportControls`](https://learn.microsoft.com/en-us/uwp/api/windows.media.systemmediatransportcontrols) — the classes and their properties.
- [Using SMTC in a WPF app](https://stackoverflow.com/questions/51292478/how-to-use-systemmediatransportcontrols-in-wpf-application) — the desktop pattern: a `MediaPlayer`'s SMTC, not `GetForCurrentView`.
- [`RegisterHotKey`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey) — `ERROR_HOTKEY_ALREADY_REGISTERED` (1409) when the keys are taken.
- [Virtual-key codes](https://learn.microsoft.com/en-us/windows/win32/inputdev/virtual-key-codes) — the `VK_MEDIA_*` codes.
- [winsdk on PyPI](https://pypi.org/project/winsdk/) — 1.0.0b10, August 2023, Python 3.8–3.12, a beta; and the [README](https://github.com/pywinrt/python-winsdk) on the move to per-namespace `winrt-*` packages.
- [PyInstaller: hidden imports](https://pyinstaller.org/en/stable/when-things-go-wrong.html) and [`collect_submodules`](https://pyinstaller.org/en/stable/spec-files.html) — freezing dynamically imported namespaces.
