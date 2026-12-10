# Reliability

What the player does when something is wrong with the music, the
settings or the window. This is the first increment of the
post-artwork work: the everyday faults, and nothing else.

The faults were found by an audit of the player as it stood — see the
audit in the project history — and each one is now covered by a test.

## The music

**A file that will not play no longer stops the queue.** A track that
has gone from under the player, or that cannot be decoded, used to
report the error in the status bar for five seconds and then leave
the player silent, with the playlist's cursor sitting on the track
that had failed. The engine now moves on to the next track. The
playlist's cursor follows it, so the two never disagree about what is
playing.

**A queue of broken files ends.** Every failure counts against a
budget of twenty attempts, and the budget is restored when a track
really does play. A queue of nothing but broken files therefore stops
and says so, rather than spinning for ever.

**Shuffle plays each track once.** It used to pick a track at random
on every step, so a shuffled queue never ended — the player played for
ever, and the last track was as likely as any other to be the one
that came round. Shuffle now plays the queue in a random order, each
track once, and then the queue ends. With the loop on, a new cycle
begins instead.

**Previous means something under shuffle.** It used to pick a random
track, the same as Next. It now walks back through the history of
what has been played, so Previous returns to the track that was
playing before, and a Next after that returns to where it came from.

**A seek is clamped to the track.** A seek past the end used to run
straight into the next one, and a seek issued before the media had
loaded was dropped, so the bar showed a time the audio never reached.
Seeks are now clamped to the track, and one that arrives early is
remembered and carried out when the media is ready.

**A seek of a track that is already playing is carried out at once.**
This one was broken for a while, and it is worth saying why, because
the reason is not obvious. A seek used to be carried out only while
the media status was `LoadedMedia` — and that is only the *moment*
before a track starts playing. Once the music is going, the status is
`BufferedMedia`, and it stays there for as long as the track lasts. So
every seek of a playing track was treated as a seek of a track that
was not there yet: remembered, and then never carried out, because the
status it was waiting for did not come again.

The symptom was a slider that lit up and moved when it was dragged,
while the music stood still. The same fault was in the play request,
and in the session's restore of the place in the music — which is a
seek too, and is why the player could come back to the start of a
track it had been part-way through.

A seek is now carried out whenever the media is there, and is only
remembered when it is not: before the file has loaded, or while it is
still loading.

**The volume that is remembered is the one that was chosen.** The
audio output's own volume is zero while the player is muted, and that
was what was written to the settings — so quitting while muted saved
silence, and the player came up silent the next time. The level the
user chose is now kept apart from the level that can be heard.

## The settings

**The player starts whatever the settings file says.** A file that
named a theme which was not installed any more took the player down
before a window appeared. The player now falls back to the classic
theme, says so in the log, and remembers the fallback so that the
broken name is not tried again.

**Every setting is read back as the type the app expects.** The values
used to be copied across as they were found, so a volume of `"loud"`
reached the player as a string. Now the volume is a number between 0
and 100, the modes are the words they can be, the paths are a list of
strings, and anything that cannot be read is replaced by its default
rather than being allowed to fail later.

**The settings that are out there are read exactly as they were.** The
schema has grown to version 8, and a file written by an earlier version
loads with everything in it — the migration is additive, so a new
setting takes its default and nothing that was there before is lost or
changed. See [docs/session.md](docs/session.md).

## The log

The player is a windowed program. What it wrote to the console was
seen by nobody, and once it was packaged into an executable there was
no console at all — so a fault could not be read, and an exception
that nothing else caught was simply lost.

The log is now a file:

```
%APPDATA%\OldSkulPlayer\oldskul.log
```

It is **rotated**: it grows to half a megabyte and is then rolled over,
and two old files are kept beside it, so it cannot fill the disk. An
exception that nothing else caught is written down before the program
carries on, in the main thread and in the worker threads alike.

## The windows

Switching between the two presentations closed the old window but did
not destroy it. A closed window is a hidden window: its timers kept
running — the analyser's 33 millisecond tick and the skull's own — and
it stayed connected to the engine. The old window is now deleted, which
stops all of that.

## The tray and the second player

The player can be put away in the system tray, and only one copy of it
runs at a time. Both are described in
[docs/windows-integration.md](docs/windows-integration.md).

## The Windows media controls

The player takes part in the Windows media controls, so it appears in
the media flyout and Windows can drive it. It is described in
[docs/windows-media.md](docs/windows-media.md).

**Nothing about the playback engine changed.** The session is owned by
a Windows `MediaPlayer` that is never given a source, so it opens no
audio device and cannot compete with Qt for the sound card. Qt
Multimedia remains the only thing that plays music.

**A command that arrives on the wrong thread is not acted on there.**
Windows calls back on a thread of its own choosing; the command is
handed to Qt and delivered in the GUI thread, where the engine and the
windows live.

**A media key that arrives twice is only acted on once.** A media key
can reach the player as a Windows media command and again as a key
event for the focused window. The same command from two different
sources within a moment is done once; two presses of the same button
are still two commands.

## What this increment does not do

There is no album artwork in the media flyout: Windows wants album
art, and OldSkul has the skull rather than per-track pictures. The
only route the projection offers needs an extra package and an
asynchronous call — and it was measured dropping the session
altogether — so it is not used.

The hardware media keys are the shell's to give: Windows sends them
to the session it considers current, not necessarily to OldSkul's.
That is a question about Windows' policy, not about the code, and it
is left for a manual test.

The playlist's tools and the session have been dealt with since — see
[docs/playlist.md](docs/playlist.md) and [docs/session.md](docs/session.md).
