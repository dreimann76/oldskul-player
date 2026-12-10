# The collections

There are three things in the player that hold a list of tracks, and
they are not the same thing. Keeping them apart is the whole point of
this document.

| | what it is | can it be renamed? | can it be deleted? |
|---|---|---|---|
| **Now Playing** | the queue in front of the player | no | no |
| **Favorites** | one permanent collection | no | no |
| **Named Playlists** | collections the user makes | yes | yes |

**Now Playing** is not saved here at all. It belongs to the session -
it is the thing the player restores when it starts again, along with
the place in the music and the volume. It keeps its shuffle, its loop
mode, and its cursor.

**Favorites** are one collection that is always there. A track goes
into it and comes out of it. It cannot be renamed and it cannot be
deleted, because it is not a thing the user made - it is a thing the
user marked.

**Named Playlists** are the collections the user makes. Each one has a
name that can be changed and a life that can be ended.

## The interface

The playlist dock - the conventional window's dock and the Skull
Relic's floating playlist, which are the same widget - carries a
**selector** at the top. It offers:

- **Now Playing** - the queue in front of the player.
- **Favorites** - the permanent collection.
- the user's own playlists, in the order they were made.

Beside it is a button that opens the commands for the collection being
shown, a **play button** that starts the collection being looked at,
and a **+ button** that grows the collection being shown: files and
folders are added to it, and a new playlist can be made from it.

**A collection is where things are added.** *Now Playing* is the queue
in front of the player, and a named playlist is a list of its own;
whichever is on screen is the one that files and folders go into. The
**favorites are the exception**: they are marks put on tracks rather
than a list, so there is nowhere to add them to, and the + button says
so.

**Choosing a collection changes what the list shows and nothing else.**
The queue is not touched, the music does not stop, and the place in
the music does not move. The selector says which collection is being
looked at, so there is never any doubt about it.

A saved collection is shown from what is *remembered* about its
tracks - the path, the title and the artist - rather than from reading
the files again. A collection of a thousand tracks can then be shown
at once, and a collection whose drive is not connected still reads
sensibly.

The list shows a small **heart** beside a track that is a favourite.
The heart is drawn, not typed, so it is the same everywhere.

The track that is **playing** is drawn in the accent colour, in
whichever collection is being shown: the queue's own cursor for *Now
Playing*, and the file that is playing for a saved collection, which
has no cursor of its own. It is a second mark beside the list's
selection, so that the track that is playing can be found in a list of
a hundred without hunting for the cursor.

### The commands

The commands **name the collection they act on** - *Clear Now
Playing*, *Play Road Trip* - so that there is never any doubt which
one they are about.

| | |
|---|---|
| **New playlist…** | asks for a name and makes a new collection. |
| **Rename playlist…** | asks for a new name. The id does not change. |
| **Delete playlist…** | asks first. The tracks in it are not deleted, and the favorites are not touched. |
| **Clear *the collection's name*** | asks first, and empties the queue or the playlist being shown. |
| **Remove duplicate tracks** | takes the repeated copies out of the queue. It is greyed out when the queue has no repeated copies. |
| **Play *the collection's name*** | puts the collection into the queue **and starts the music**. |
| **Import M3U as playlist…** | reads an M3U file into a new collection. The queue is not touched. |
| **Export *the collection's name* as M3U…** | writes the collection out. The queue is not touched. |

Favorites are not renamed and are not deleted: they are not a thing
the user made, they are marks the user put on. Each mark is removed
on its own, by unmarking that track - there is no "empty the
favorites" command, because emptying them would say something the
user did not mean.

The list's own context menu carries the per-track commands: **Add to
Favorites** / **Remove from Favorites**, and **Add to playlist…**,
which offers the user's own playlists.

### Playing a collection

There is one way to put a collection into the queue:

* **Play the collection** - the play button beside the selector, or
  `Ctrl+Return` - replaces the queue **and starts the music**.

It is explicit: nothing puts a collection into the queue by itself.

* The queue becomes the collection's tracks, in the collection's
  order.
* The first track is loaded, ready to play.
* The music that was playing stops, because its track is no longer in
  the queue. The place in it is lost with it: there is nothing to go
  back to.
* Shuffle and the loop mode are kept - they are modes, not queue -
  but the shuffle history is forgotten, because the tracks it points
  at have moved.

**A combo box cannot be double-clicked.** The popup hides on the
first click, so the second click lands on the closed widget and opens
the popup again. The play button is there instead: it needs no
gesture at all, and it is always in the same place.

### Double-clicking a track

Double-clicking a track in the queue does what it has always done:
the cursor moves there and the music starts.

Double-clicking a track in a **saved collection plays that track and
leaves the queue alone.** Replacing the queue is *Play this
collection*, and a double-click should never do it by surprise.

### Dragging the rows into a new order

A row can be dragged into a new place in **Now Playing** and in a
**named playlist**.

The list shows the collection's own order for that: while the list is
sorted or filtered, dragging is not possible, because a sorted list
is not the collection and rearranging one would rearrange something
that is not there.

The track that is playing stays the track that is playing. The cursor
follows it to wherever it has moved to.

**Favorites keep the order they were marked in.** They are marks, not
a list, and the collection service does not rearrange them.

A file dragged in from the desktop is not a reorder. It carries
something else entirely, and the list lets it past to whoever handles
files.

## Where they are kept

The collections are kept in a file of their own:

```
%APPDATA%\OldSkulPlayer\collections.json
```

beside `config.json`, and not inside it.

The reason is that the two files have very different jobs. The settings
are the player's own business - the volume, the window's place on the
screen - and they are written often, every time the volume moves. The
collections are the user's own work, and they are worth keeping safe:
a file that is written atomically, and that has a known-good copy
beside it, can be read back after anything at all.

Keeping them apart also means a settings file that goes wrong cannot
take the favourites with it, and a collection file that goes wrong
cannot reset the volume.

`config.json` is at **schema 9** and knows nothing about collections.
The collections file carries its own version, currently **1**.

## The file

```json
{
  "schema_version": 1,
  "favorites": [
    {
      "path": "C:\\Music\\song.mp3",
      "title": "A song",
      "artist": "Someone",
      "added": "2026-11-14T09:15:00+00:00"
    }
  ],
  "playlists": [
    {
      "id": "pl_3f2a9c1b4e7d",
      "name": "Late night",
      "created": "2026-11-14T09:20:00+00:00",
      "tracks": [
        {"path": "C:\\Music\\other.mp3", "title": "Other", "artist": "Someone"}
      ]
    }
  ]
}
```

The favourites are a plain list, because there is only one of them.
The named playlists are a list of objects, each with an **id** of its
own.

### The id

A playlist is named by its id, and the id does not change when the
playlist is renamed. The name is for the user; the id is for the
player. Anything holding on to a playlist - the player's own state, a
row in a list of collections - keeps pointing at the same one after it
has been renamed.

The id is a name and not a number (`pl_` and twelve hex digits), so two
playlists made in the same moment cannot collide.

## How a track is identified

A track is a file, and a file is named by its path. But a path can be
written down in more than one way - `C:\Music\Song.mp3` and
`c:/music/song.mp3` are the same file on Windows - and the same file
can sit in the queue twice.

So every path has an **identity**: the key two paths are compared by.
It is computed the way the platform itself names files -
case-insensitively on Windows, exactly on the systems whose filesystems
are case-sensitive. A collection written on one system and read on
another is matched by that system's own rules, which is the best that
can be done: the paths themselves name different files.

**Two queue entries that point at one file share one favourite.** The
marking is on the file, not on the row.

The path that is *stored* is always the one that was given. A collection
still reads sensibly when the drive it points at is not connected, and
the file is found again when the drive comes back.

## A drive that is not connected

Nothing is deleted because a file cannot be found.

The store never asks whether a file exists before it is written down or
read back. A favourite whose file is on a drive that has been
unplugged stays a favourite, with its path and its title, and is found
again when the drive is plugged back in.

## Duplicates

**The queue may hold the same file twice.** A queue is a list of what
is going to play, and it is allowed to repeat itself.

**A saved playlist may not.** A file is either in it or it is not.
Adding a file that is already in the playlist says so rather than
doing it again, and the count of what was added is returned to the
caller.

**The favourites may not either.** Marking a track that is already
marked does nothing.

## Writing it down

The write is atomic: the file is written beside itself under another
name and then moved into place with `os.replace`, which is atomic on
Windows and on POSIX alike. A file that is half-written can therefore
never be the file that is read.

The last file that was written *successfully* is kept beside it as
`collections.json.good`, and is what a corrupt file falls back on. The
good copy is only ever written from a file that wrote successfully, so
**a corrupt file can never become the known-good copy**.

A favourite is written down **as soon as it is marked**. It is the
user's own work, and it should survive a crash that happens a second
later.

## When the file is broken

A file that cannot be read - it is not JSON, it is not a table, it is
from a version this player does not know - is set aside as
`collections.json.bak`, and the known-good copy is read instead. Without
a good copy the collections start empty.

Nothing here raises. A broken collections file must never stop the
player from starting.

Entries that are malformed *within* a good file are dropped: an entry
that is not a table, one with no path, one with a path that is not
text. The entries that are good are kept.

## Loading a playlist

Putting a named playlist into Now Playing is an **explicit command**:
*Play* - the collection's own name and all. Nothing loads a playlist by itself, and looking
at a saved collection never replaces what is playing and never
interrupts the music. The rules are in **Playing a collection**, above.

A file in the playlist that cannot be found is still put in the queue,
with the title and the artist that were remembered for it.

## The Skull Relic's heart

The bronze heart in the nasal cavity is the way a favourite is marked
in the Skull Relic, and it is the *same* collection the conventional
window shows. One player, one set of favourites.

The heart stands for the track that is playing. When the track
changes, the heart shows that track's marking and not the last one's.
With no track loaded there is nothing to mark, so the click does
nothing.

The heart does not keep the marking itself. The favourites controller
holds the truth and the heart is told what it is, so that the gem and
the light show the right thing.

## The menu

The playlist's context menu - the same menu in the conventional window
and in the Skull Relic's floating playlist - carries **Add to
Favorites** and **Remove from Favorites**. The wording follows the
track: a track that is already marked is offered for removal.

`Ctrl+D` does the same thing from the keyboard. It acts on the row that
is selected, and on the track that is playing when nothing is selected.
