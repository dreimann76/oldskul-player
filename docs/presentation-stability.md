# Presentation stability — Release 1

Four defects that came out of ordinary listening.  Two of them turned
out to have the same cause and one of them turned out to have a
different cause than it looked, which is why this document is mostly
about the causes.

---

## 1. The analyser belongs to the player

**The symptom.**  The conventional interface's visualiser showed
nothing.  The relic's music lighting worked until the player went back
to the conventional interface for a moment, and then never worked
again — not even after awakening the relic by hand.  Restarting the
player was the only way out.

**The cause.**  Each presentation made an `AudioAnalyzer` of its own
and attached it to the player's `QMediaPlayer`:

| | |
|---|---|
| `src/oldskul/ui/main_window.py` | `self._analyzer = AudioAnalyzer(self)` |
| `src/oldskul/skull/window.py` | `self._analyzer = AudioAnalyzer(self)` |

A `QMediaPlayer` has **one** audio buffer output and no more, and
the second analyser takes the tap on the decoded stream away from the
first.  Worse, the output that was there *before* takes the player's
tap away altogether when it is destroyed:

```
player.setAudioBufferOutput(first)
player.setAudioBufferOutput(second)   # the player's tap is now the second
del first                             # and now it is nothing at all
```

The window that was being replaced was deleted with its analyser, so
the player was left with no tap on its own music.  Nothing was
listening to anything.

**The fix.**  There is one analyser per player and it belongs to the
engine — `AudioEngine.analyzer()`.  Both presentations borrow it, and
each is disconnected from it when it is destroyed.

---

## 2. The relic comes back awake

**The symptom.**  Going to the conventional interface and back left
the relic dormant.

**The cause — a different one.**  The relic wakes when the music
plays: `_on_state("playing")` asks for it.  A window that is made
while the music is *already* playing never gets that signal, because
the signals that would have said so had already fired.  The window
adopted the engine's playback state but never applied what the state
*means*.

**The fix.**  `_sync_engine_state()` applies the state as well as
adopting it, and the relic is put straight back to awake rather than
waking up all over again.

**The paused case.**  A relic is awake when the engine is playing and
dormant when it is stopped or paused.  The player opens paused, and
the skull is asleep until the music starts: waking it for a track that
is not playing would take away the moment the player is waiting for.

---

## 3. Clicking the track seeks

**The symptom.**  The progress slider only responded to the handle
being dragged.  A click somewhere else on the track did nothing.

**The cause.**  A stock `QSlider` only reports `sliderPressed` and
`sliderReleased` when the press lands on the **handle**.  A press on
the track pages the value by one step and emits `actionTriggered` —
and no release, so no seek.  The next playback tick then put the
handle back where it was, and the click looked like it had been
ignored.

**The fix.**  `src/oldskul/ui/widgets/seek_slider.py` asks for the
position that was clicked, as a fraction of the track, and leaves the
dragging to the slider.  The Skull Relic's own progress control has
always sought on the press, so the two now behave the same way.

The stock paging is not done at all: a press away from the handle
does not move the value by a step on its way to the click, so the
handle does not jump twice and the time does not show the wrong
figure for a moment.

The seek itself is the engine's: it is clamped to a hair short of the
end, so that a click at the very end does not run into the next
track, and a paused track stays paused.

---

## 4. The debug overlay is a developer's tool

**The symptom.**  The Debug Overlay was in the ordinary interface.

**What was actually there.**  Not an Options dialog: a `QAction` in
the Skull Relic's right-click menu, with `Ctrl+Shift+D` beside it.

**The fix.**  It is in the developer's panel now, with the rest of
them, and the ordinary interface says nothing about debugging.  The
overlay is put out again when the panel is closed: it is a
development aid and not a look the player should find afterwards.

**The key.**  `Ctrl+Shift+F12`.  The panel was already reachable
with a key and nothing else — there was no environment variable to
set, no registry entry to make and nothing to install — and there
still is not.

---

## 5. The conventional interface forgets the music

**The symptom.**  The conventional interface's progress bar was dead —
greyed out, and refusing to move — and its readout was empty.  The
window looked as though nothing were loaded, while the music was
playing perfectly well.

**The cause.**  The same one as section 2, in the other direction.  A
window that is made while the engine already holds the music misses
every signal the engine has already sent, and the conventional
interface did nothing about it:

* the player **starts**, and the session is restored — the track,
  where it had got to — *before* the window is made, so that the
  player comes back up where it was left;
* the player is **swapped** between the two presentations, and the
  window that is made is a new one.

The Skull Relic had always asked the engine what it was holding.
The conventional interface only ever listened, so it believed there
was no track at all: the readout was empty, the progress bar was
disabled, and the time read `0:00 / 0:00`.

**The fix.**  The conventional interface asks too —
`_sync_engine_state()` in `src/oldskul/ui/main_window.py`, the
counterpart of the relic's.  It takes the track, the length, the
place in it and the state of the transport, and puts them into the
window as it is made.

---

## What it costs

`scripts/measure_the_switching.py` switches between the presentations
and says what is left behind:

```
after the first window:      (0, 1)  72.5 MB
after   2 switches:  0 skull(s), 1 classic(s)  98.3 MB
after  10 switches:  0 skull(s), 1 classic(s)  100.3 MB
after  30 switches:  0 skull(s), 1 classic(s)  102.3 MB
after  60 switches:  0 skull(s), 1 classic(s)  104.2 MB
after 100 switches:  0 skull(s), 1 classic(s)  106.1 MB
after 150 switches:  0 skull(s), 1 classic(s)  107.3 MB

the windows that are still alive: 0 skull(s), 1 classic(s)
the memory now: 107.3 MB
the memory then: 72.5 MB
the growth: +34.8 MB

the player's tap on the music: there
```

No window is left behind, the memory settles, and the player's tap
on its own music is still there at the end of it.  The growth is the
first window's own cost - the shelf the player is left standing on -
and after the second switch it is under two megabytes a hundred.

**What it costs.**  The analyser used to be switched off while the
conventional interface's visualiser was out of sight.  It is not
switched off now: it belongs to the player, and whichever
presentation is up needs it.  A hidden widget is not painted, so the
visualiser itself still costs nothing while it cannot be seen -
but the analysis behind it runs for as long as the player is open.
That is a few percent of a core, and it is the price of the relic's
lighting being alive the moment the player comes back to it.
