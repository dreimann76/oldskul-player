# Windows media controls

OldSkul can take part in the Windows media controls: the transport
panel Windows shows when you press the volume button, and the
hardware media keys on the keyboard.

The session is a **System Media Transport Controls** session — the
mechanism Windows has used for this since Windows 10. It is optional
in every sense: without it the player behaves exactly as it always
has.

---

## What it does

When the player is running with the media session available:

* **OldSkul appears in the media flyout** — the panel that appears
  when the volume is changed — with the title, the artist and the
  album of what is playing, and a position that follows along.
* **Windows can drive the player**: play, pause, stop, next track,
  previous track, and seeking the playhead.
* **The session follows the music**: the state published is the
  player's own, so the flyout says "playing" when the music is
  playing.

What it does **not** do:

* **There is no artwork.** Windows wants album art, and OldSkul has
  the skull rather than per-track pictures. The projection offers no
  way to set a thumbnail directly, and the one route it does offer
  (`CopyFromFileAsync`) needs an extra package and an asynchronous
  call — and it was measured **dropping the session altogether**, so
  it is not used.
* **The media keys are the shell's to give.** Windows keeps one
  "current" media session and sends the hardware media keys to it.
  A command *addressed* to OldSkul's session arrives — that is
  proved — but whether the keys reach it depends on which session
  Windows considers current. See
  [the spike's residual risk](windows-media-spike.md).

## How it works

```
Windows  ──►  MediaPlayer (a WinRT one, with no source)
                      │
                      └─► SystemMediaTransportControls
                                │
              the session ──────┘
```

The session is owned by a WinRT `MediaPlayer` that is **never given
a source**. It exists so that Windows has something to talk to; Qt
Multimedia remains the only thing that plays music. The `MediaPlayer`
opens no audio device, and its automatic command manager is turned off
before anything else happens, so the session never drives a player of
its own.

Everything Windows-specific lives behind a small protocol:

```python
class MediaBackend(Protocol):
    def set_now_playing(self, title, artist, album) -> None: ...
    def set_state(self, state: str) -> None: ...
    def set_position(self, seconds: float, duration: float) -> None: ...
    def set_enabled(self, enabled: bool) -> None: ...
    def set_command_handler(self, handler) -> None: ...
    def set_seek_handler(self, handler) -> None: ...
    def close(self) -> None: ...
```

`oldskul/winrt_backend.py` implements it against the Windows Runtime.
`oldskul/windows_media.py` decides what is worth saying and when. The
backend module is imported only when a session is actually wanted, so
nothing Windows-specific is loaded on another platform, and a missing
package is not an error.

## The pieces

| File | What it is |
|---|---|
| `src/oldskul/windows_media.py` | the protocol, the integration, and the factory |
| `src/oldskul/winrt_backend.py` | the Windows Runtime implementation |
| `tests/test_windows_media.py` | the integration, against a fake backend |
| `tests/test_windows_media_host.py` | the integration as the player uses it |

### The integration

`MediaIntegration` is a `QObject` with one signal per command:

```python
media.play_requested.connect(host.play)
media.pause_requested.connect(host.pause)
media.play_pause_requested.connect(host.toggle_playback)
media.next_requested.connect(host.next_track)
media.previous_requested.connect(host.previous_track)
media.stop_requested.connect(host.stop)
media.seek_requested.connect(host.seek_to)
```

and the host publishes the engine's own signals into it — the same
way the tray is wired, so there is one transport API and not two.

### Commands arrive on the GUI thread

Windows calls back on a thread of its own choosing. The backend
hands the command to Qt as a signal, connected with a queued
connection, so it is acted on in the GUI thread — where the engine
and the windows live — rather than where it happened to arrive.

### A media key can arrive twice

A media key can reach the player twice: once as a Windows media
command, and once as a key event for the window that has the focus.
Doing it twice would skip two tracks for one press.

So the same command arriving from **two different sources** within
350 ms is done once. Two presses of the same button are two commands,
whatever the source — a user pressing Next twice means two tracks.

### The position is published about once a second

Windows does not need the playhead at the rate it moves, and a
session that tells Windows where it is thirty times a second is a
session that keeps the shell awake. The position is published at
about 1 Hz, and straight away when a new track starts.

## Installing it

The packages are an **optional Windows-only extra**:

```
pip install "oldskul[windows-media]"
```

which is:

| Package | Why |
|---|---|
| `winrt-Windows.Media.Playback` | the `MediaPlayer` and its command manager |
| `winrt-Windows.Media` | `SystemMediaTransportControls` and its enums |
| `winrt-Windows.Foundation` | the event plumbing |
| `winrt-Windows.Media.Control` | reading the sessions back — how a session is checked |
| `winrt-runtime` | the projection runtime (pulled in automatically) |

Only `winrt-runtime` is compiled, and it publishes a `cp312` wheel.

Without the packages the player starts, runs and behaves exactly as
it always has; it simply does not join the media controls. The
integration is refused, not the player.

## Packaging

**The PyInstaller spec needs no changes.** PyWinRT ships its own
PyInstaller hook, which PyInstaller finds by itself. It collects the
projection's data files, adds every installed projection namespace as
a hidden import — a projected type is resolved by importing the
module that owns it, at run time, and nothing in the source says so
— and collects the runtime's own binary.

`scripts/build.ps1` installs the extra and prints the versions that
went in, so that a build's contents can be written down rather than
guessed at.

The frozen build grows by roughly 9 MB.

## Two things that are easy to get wrong

**The enum values are not the ones the older documentation gives.**
In this projection `NEXT` is 6 and `PREVIOUS` is 7, and the session's
playback status has `PLAYING` at 4 and `PAUSED` at 5. The two views
disagree with each other. Production code uses the enum members and
never the integers.

**`Windows.Storage` is not needed.** The only route to artwork is
`CopyFromFileAsync`, which needs it — and drops the session. It is
not used, and the packages are not installed.

## The tests

Everything is headless. The tests drive a **fake backend**, so they
check what the integration does rather than what Windows does:

* each command reaches the listener;
* a command from another thread is handled on the GUI thread, and so
  is a seek;
* the same command from two sources is done once, two presses of the
  same button are two commands;
* the track, the state and the position are published, and the
  position is not published every frame;
* closing takes the session down, and closing twice is harmless;
* without the packages — or on another platform — there is no
  integration, and that is not an error;
* the session reaches the engine, works while the player is in the
  tray, survives a change of presentation, and is released on
  shutdown.

The frozen build is checked separately, by a probe that registers a
session, publishes what is playing, has a command addressed to it
over the session manager, and then lets it go.
