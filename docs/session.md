# The session

Coming back to the player should feel like coming back to a room you
left: the music where it was, the queue as it was, the settings as you
left them. Nothing plays by itself - the player opens paused, ready to
resume, and the music begins again when you say so.

## What is remembered

| | |
|---|---|
| the queue | the tracks, in the order they will play |
| the track that was playing | by its path, and by its row in the queue |
| the place in it | how far into the track the music had got |
| the volume and the mute | the level you chose, and whether it was muted |
| the modes | shuffle, and the loop mode |
| the presentation | the conventional window, or Skull Relic |
| the window | where it was, and how big |
| the playlist | whether it was showing |

## Finding the track that was playing

The track is identified by its **path**. The path is what says which
file it was, and it survives everything that can happen to a queue -
it can be sorted, filtered, have tracks taken out of it, and the file
is still the file.

The **row** is the fallback, and it does two jobs:

* when the same file is in the queue twice, the row says which of the
  two copies was playing; and
* when there is no path to go by, the row is all there is.

The row is deliberately *not* used when the path is known but has gone.
The queue is rebuilt from the paths that still exist, so a row that
held the track last time may well be a different track now. A file
that has been deleted is simply not restored: the player comes up with
the queue as it was, paused, and nothing is loaded that was not asked
for.

A file that has been **moved** is a different matter. Its old path is
no use, but it is still on disk, so it can still be played - it just
is not in the queue, so nothing is highlighted.

## The window and the music

The session is restored **before** the window is made — that is the
whole point of it: the player comes up with the music it was left
with.  So by the time a window exists, the engine has already
announced the track, its length and where the music had got to, and
those announcements have already been made to nobody.

A window therefore **asks** the player what it is holding, rather
than waiting to be told.  Both presentations do this: the Skull
Relic always has, and the conventional interface does now.  Without
it, a window made after the music has started believes there is
nothing loaded — the readout is empty, the progress bar is dead, and
the player is looking at a window that has forgotten the song.

## Writing it down

Three things are written, and they are written at different times.

**After a change.** Dragging the volume slider would write the file on
every frame otherwise, so the write is *debounced*: the change starts
a short delay, and the delay is restarted if another change comes
along. One drag, one write.

**Now and then while the music plays.** Every few seconds the place in
the music is written down, so that a player that is *killed* rather
than closed comes back to roughly where it was. Nothing is written
unless the music has actually moved - a player that is playing but
stuck would otherwise rewrite the same file for ever.

**On the way out.** Everything is written once more, so that the last
change is never the one that gets lost.

All of it happens on the GUI thread, so there is only ever one writer
and the settings file is never half-replaced.

## When the settings file is broken

The player keeps two copies of its settings:

* `config.json` - the one it is using.
* `config.json.good` - the last one that was written *successfully*.

The good copy is only ever written from a file that wrote successfully,
so **a corrupt file can never become the known-good copy**. When the
primary file cannot be read - it is not JSON, it is not a table, it is
from a future version - the player falls back to the good copy and
says so in the log. Without a good copy, it starts with the defaults,
which is all it can do.

The corrupt file itself is kept beside them, as `config.json.bak`, so
that it can be looked at.

## The schema

The settings file carries a version number, and each version is
migrated forward in memory when it is read. The migration is
**additive**: a new setting takes its default, and nothing that was
there before is lost or changed. A file from a version the player does
not know is backed up and ignored, rather than guessed at.

Schema 8 is the version that carries the session.

## The settings that were not being used

Three settings were being written but never read, or read but never
written. They are now both:

* `last_directory` - the folder the last file was chosen from. The
  file dialogs now open there, and it is remembered.
* `skull_debug_overlay` - whether the developer overlay was showing in
  Skull Relic. It was being read at startup and thrown away.
* the playlist dock's visibility - whether the conventional window's
  playlist was showing.
