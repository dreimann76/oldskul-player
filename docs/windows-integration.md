# Windows integration: the tray, and one player at a time

Two things make OldSkul feel like a program that belongs on a Windows
desktop rather than a script that happens to run there: it can be put
away in the system tray, and it will not start twice.

## The system tray

The player can live in the system tray.  The window goes, the music
does not, and the icon in the corner is the way back.

### What the icon offers

The tray icon is the player's own artwork - the same bronze skull that
is in the window and the taskbar - and its menu carries:

| Menu entry | What it does |
|---|---|
| **Show OldSkul** / **Hide OldSkul** | Brings the window onto the screen, or puts it away again.  The entry says which of the two it is about to do. |
| **Play** / **Pause** | Starts or stops the music.  The entry says which, and it follows the music as it plays. |
| **Next** | The next track. |
| **Previous** | The track before this one. |
| **Quit OldSkul** | Shuts the player down. |

Clicking the icon itself also brings the window back.  There is always
a way out of the tray.

### Closing the window

Closing the window puts the player away in the tray rather than ending
it.  The music goes on playing, and the session goes on being written
down, so a player that is put away and then killed comes back to
roughly where it was.

The floating playlist of the Skull Relic presentation goes with it: a
playlist with no player behind it is not a thing anybody asked for.
When the player comes back, the playlist comes back too, if it was
showing when the player was put away.

### A desktop without a tray

Some desktops have no system tray - a stripped-down Windows install, a
service session, some remote desktop configurations.  This is not an
error.  The player says so in the log and carries on without an icon,
and then closing the window ends the player, as it always has.  What it
will not do is leave a process running that nobody can get back to.

### Changing presentation

The tray icon belongs to the player rather than to a window, so
switching between the conventional interface and the Skull Relic
cannot leave two icons on the screen.  The one icon follows the
player from one presentation to the other.

### Quitting

**Quit OldSkul** shuts the player down deliberately:

1. the session is written out, *while the music is still where it was*
   - stopping the music first would lose the place in it;
2. the music stops;
3. the windows go, and the Skull Relic tidies up any recording that
   was running as it closes;
4. the icon goes, and the program ends.

### A recording that is running

The Skull Relic's Record Demo records what is on the screen.  A window
that is not on the screen is not what anybody wanted to record, so a
recording is given up when the player is put away or shut down.  That
kills the FFmpeg process and removes the temporary file, rather than
leaving either behind.

## One player at a time

Two copies of the player would fight: over the settings file, over
the place in the music, over the sound card and over the queue.  So
only one runs.

### What a second copy does

When OldSkul is started while it is already running, the second copy:

1. finds that the player is already running;
2. asks the running player to come to the front, so that the window
   appears rather than nothing happening;
3. quits, cleanly and quietly.

The running player's settings are not touched.  This is why the check
is made *before* the settings are read: a second copy that started and
wrote its own defaults would undo whatever the player that is running
has been doing.

### How the player knows

Two things are needed, and they are not the same thing.

**Ownership** - who is the real player - is decided by a lock file
created with `O_CREAT | O_EXCL`.  That is the one creation the
operating system makes atomic: exactly one of any number of processes
racing for it gets the file, and the rest are told it is taken.

It has to be a file rather than the local socket, because the socket
cannot say who owns it.  On Windows a second `QLocalServer.listen()`
on a name that is already taken *succeeds* - the first server keeps
the name and takes the connections - so "the name is taken" is not
something the socket can report.  Qt's own `QLockFile` cannot be used
either: it decides whether a lock is live by looking at the process
that owns it, and two processes starting at the same moment can each
decide the other is not there yet.

The lock file holds the process ID of the owner, so a player that was
*killed* rather than closed - whose lock file is left behind - does not
stop the next one from starting.  The file is beside the settings,
which are per user, and so is the lock.

**The message channel** is a separate thing: a local socket.  The
running player listens on it, and the second copy writes a short
message and leaves.  The socket is named after the user *and* the
session, so the message reaches the player on the same desktop and no
other.

The message is not sent and forgotten.  The player answers, and the
answer is what says the message was read: a socket that is closed
before the other end has read it never arrives, and the player would
be asked to come forward by a message that had gone missing.

### The scope

The lock is per **user**, and the socket is per user **and session**.

The lock has to be per user, because the settings file it protects is
per user: two copies in two sessions of one account would still be
fighting over the same settings, and stopping the second one is the
only way to stop that.  The socket is per session as well, so that the
"come to the front" request reaches the player on *this* desktop -
a window on another desktop cannot be brought forward by name.

A scope of its own can be asked for with the `OLDSKUL_INSTANCE_SCOPE`
environment variable.  It is for testing only, and nothing sets it in
normal use: the smoke test runs the packaged build while the user's
own player may well be running, and the two have to be two players as
far as the lock is concerned.  The settings are moved out of the way
too, with `OLDSKUL_CONFIG_DIR`, so that a smoke test cannot write over
the session the user's own player is in the middle of.

## The tests

The tray and the guard are both tested without a desktop.

- The tray's *menu* is built apart from the tray *icon*, so the
  actions, their labels and what they raise can be driven anywhere.
  Whether there is a tray is asked about rather than assumed, so both
  answers - a desktop with one and a desktop without - can be tried.
- The guard's tests use a lock file and a socket name of their own,
  so they never disturb a player that is really running.
- The second-instance test uses a **separate process**, because that is
  what a second copy is: two players, each with its own event loop.
  The running player's socket is answered by its event loop, so the
  message can only be delivered by another process.

Nothing in the tests touches the desktop, the cursor, the mouse or the
keyboard.
