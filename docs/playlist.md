# The playlist

The queue of tracks: finding them, ordering them, and taking them out
again.

The playlist is two things at once, and keeping them apart is most of
the design here.

* **The playlist** is the queue. It holds the tracks in the order they
  will play, it has a cursor on the track that is playing, and it is
  what is saved between sessions.
* **The list** is what the user sees: the playlist, filtered and
  sorted.

The list is a `QSortFilterProxyModel` over the playlist's model. The
proxy changes only the *view* — **sorting the list never changes the
order the music plays in**, and the track that is playing stays the
track that is playing wherever the sort has moved it.

Above the list is the **collection selector**: the queue, the
favorites, and the user's own playlists. Choosing one changes what
the list shows and nothing else — the queue is not touched and the
music does not stop. See `docs/collections.md`.

## The window itself

The floating playlist window is a **normal** window: it has a title
bar, it can be dragged, resized, snapped and focused, and the buttons
at the top right are Windows' own. Nothing about it is drawn by hand.

The one thing that is changed is the **colour of the title bar**, which
is asked for from Windows itself — the native dark-title-bar
attribute, so that the frame, the buttons, the dragging, the resizing
and the snapping are all exactly what they were. A system that does
not have the attribute is left alone.

The attribute belongs to the window's native handle, and a window that
changes its flags gets a new one, so it is asked for again whenever
the window is shown and whenever *Always on Top* is toggled.

The **scrollbar** is the player's own: a charcoal track and a muted
bronze thumb, which brightens when the pointer is over it. The
arrows at either end are not drawn — they are the brightest thing on
the window, and a scrollbar does not need them. Scrolling by the
wheel, by dragging, by the keyboard and by clicking the track all work
as they always did.

## Finding

The filter box above the list matches the track's **title**, its
**artist** and its **file name**, case apart. It is a plain filter over
the rows, so it is quick however long the list is, and it updates as
the user types.

## Ordering

The sort box offers four orders: the playlist's own, the title, the
artist and the duration. The button beside it reverses whichever order
is in force.

The playlist's own order is the one the music plays in, and it is
always available: picking it puts the list back exactly as the queue
holds it.

## Which row is meant

The list may be sorted or filtered, so a row on the screen is not
necessarily the same track as the row of the same number in the
playlist. Everything that goes back to the player is translated, so a
track that is playing stays the track that is playing however the list
is arranged.

The **context menu** is about the row **under the pointer**. The
keyboard cursor may well be somewhere else — the user may have
right-clicked a row without clicking it — and the thing they asked for
is the thing they pointed at. *Play*, *Open containing folder* and
*Properties…* all act on that row.

## Which track is playing

The track that is playing is drawn in the **accent colour**, in
whichever collection is being shown: the queue's own cursor for *Now
Playing*, and the file that is playing for a saved collection, which
has no cursor of its own.

It is a second mark beside the list's selection, so that the track
that is playing can be found in a list of a hundred without hunting
for the cursor.

## Moving the tracks

A row can be dragged into a new place, but **only while the list is
showing the collection's own order** — not sorted, and not filtered.
A sorted list is not the collection, and rearranging one would
rearrange something that is not there.

The track that is playing stays the track that is playing: the cursor
follows it to wherever it has moved to.

A file dragged in from the desktop is not a move. It carries something
else entirely, and the list lets it past to the window, which adds it
to the queue as it always has.

## Taking tracks out

A right-click on the list offers:

- **Play** — the track under the pointer.
- **Remove from *the collection's name*** — the selection. Several tracks can be
  selected at once (Ctrl and Shift), and **Delete** does the same from
  the keyboard.
- **Add to Favorites** / **Remove from Favorites** — marks the track
  under the pointer as one of the player's favourites, or unmarks it.
  The wording follows the track. **Ctrl+D** does the same from the
  keyboard, on the selected row, or on the track that is playing when
  nothing is selected.
- **Open containing folder** — opens the track's folder in the
  desktop's file manager.
- **Properties…** — the name, the folder, the tags, the format, the
  length, the size and the bitrate.
- **Clear *the collection's name*** — empties the queue, after asking.

The favourites are the player's own collection, shared by both
presentations — see `docs/collections.md`.

**Enter** plays the selected track.

### What happens to what is playing

| | |
|---|---|
| Removing a track that is **not** playing | the playback is left alone, and the cursor moves with the tracks |
| Removing the track that **is** playing | the playback **stops**, and the cursor is cleared |
| Clearing the playlist | the playback stops, and the cursor is cleared |

Stopping rather than carrying on is deliberate: nothing is left
pointing at a file that is no longer in the queue, and the list is not
left showing a highlight for a track that is not playing.

The shuffle history is forgotten whenever the list changes. It points
at tracks by their number, and removing a track moves them all along.

## A file that is in the queue twice

The queue may hold the same file twice. That is a queue: a list of
what is going to play, and it is allowed to repeat itself.

But a file that gets in twice by accident is not what anyone meant,
and it should not be a mystery. When something is added to the queue,
the player says how many of the files were **already in it** — so
adding a folder that is already there is visible rather than
confusing.

**Remove duplicate tracks**, in the collection menu, takes the
repeated copies out. The first copy of each file is the one that is
kept, and the track that is playing stays the track that is playing:
the first copy of the file is still there, so the music carries on and
the cursor follows it.

The saved collections cannot hold the same file twice at all — that is
what the collection service is for — so the command is only offered
for the queue, and it is **greyed out when there is nothing to
remove**: a command that cannot do anything is noise in a menu.

## The keyboard

The window's shortcuts are application-wide, which used to mean that
**Up and Down changed the volume even while the user was moving the
selection in the playlist**. The list now claims the keys it uses —
Up, Down, Page Up, Page Down, Home and End — so the selection moves
and the volume stays where it is. Everywhere else the shortcuts are
exactly as they were.

There are no system-wide hooks: nothing is registered outside the
application.

## Adding music

The **+ button** beside the collection selector grows the collection
that is being shown. Its menu offers:

- **Add files…** — choose files, and they are added;
- **Add folder…** — choose a folder, and everything under it is added;
- **New playlist…** — make a playlist, and it is shown straight away,
  so that the music can be put into it without another step.

**The tracks go into the collection being shown.** *Now Playing* is
the queue in front of the player, and one of the user's own playlists
is a list of its own; whichever is on screen is the one that is added
to. The **favorites are the exception**: they are marks put on tracks
rather than a list, so there is nowhere to add them to, and the button
says so.

Which collection it is is decided when the import is *started*, so that
the tracks land where the user was looking when they asked for them,
whatever they look at while the scan runs.

Folders are scanned recursively, for MP3, WAV and FLAC. The scan runs
**away from the GUI thread**, because reading the metadata of a
thousand files takes a second or two and the window must not stop dead
while it happens.

The scan can be given up on: it stops between files, and what it has
found by then is still delivered. Starting a scan while one is running
cancels the one that is. The worker sends one message with the whole
list rather than a message per file, so a big folder cannot drown the
GUI thread in events, and the tracks arrive in the order they were
dropped.

The list itself is updated in place: a thousand tracks are added with
one row insertion, rather than a thousand model resets.

The player says what it did — *Added 12 item(s) to Road Trip* — and,
when a file was already there, says so as well. The queue may hold the
same file twice, because that is a queue; a saved playlist holds each
file once.

Both presentations say it the same way. The conventional window has a
status bar for it; the Skull Relic does not, so its floating playlist
window has a status line of its own.

## Both presentations

The conventional window's playlist dock and the Skull Relic's floating
playlist window show the same pane and share one set of rules, so a
track behaves the same whichever list it is removed from.
