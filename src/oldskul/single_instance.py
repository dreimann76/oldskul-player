"""Keeping a second OldSkul from starting.

Two copies of the player would fight: over the settings file, over the
place in the music, over the sound card and over the queue.  So only
one may run.

Two things are needed, and they are not the same thing.

**Ownership** - who is the real player - is decided by a lock file
created with ``O_CREAT | O_EXCL``.  That is the one creation the
operating system makes atomic: exactly one of any number of processes
racing for it gets the file, and the rest are told it is taken.

It has to be a file rather than the local socket, because the socket
cannot say who owns it.  On Windows a second ``QLocalServer.listen()``
on a name that is already taken *succeeds* - the first server keeps
the name and takes the connections - so "the name is taken" is not
something the socket can report.  Qt's own ``QLockFile`` cannot be
used either: it decides whether a lock is live by looking at the
process that owns it, and two processes starting at the same moment
can each decide the other is not there yet.

The lock file holds the process ID of the owner, so that a player that
was killed rather than closed - whose lock file is left behind - does
not stop the next one from starting.  The file is per user, because
that is what the settings file it protects is per user: two copies in
two sessions of one account would still be fighting over it.

**The message channel** is a separate thing.  When a second copy
starts it has to ask the first to come to the front, and the way to
ask is a local socket: the first player listens on it, and the second
writes a short message and leaves.  The socket is named after the
user *and* the session, so that the message reaches the player on the
same desktop and no other.

So the order is: take the lock first, because that is the atomic
test of who may be the player; then, if the lock is already held,
ask over the socket.  A player takes the lock a moment before it
opens its socket, so a second copy that finds the lock held waits a
little for the socket to appear before deciding that nobody is
running.
"""

from __future__ import annotations

import getpass
import logging
import os
import re
import time
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

#: What a second copy sends to ask the first to come to the front.
ACTIVATE = b"activate"

#: What the first copy says back, to say it has read the message.
ACKNOWLEDGED = b"ok"

#: How long to wait for the first player to answer, in milliseconds.
CONNECT_TIMEOUT_MS = 500

#: How long to wait for the answer to the message, in milliseconds.
REPLY_TIMEOUT_MS = 500

#: How long to wait for a first player that is still opening its
#: socket, in milliseconds.
STARTUP_GRACE_MS = 3000

#: How often to try again while waiting for that socket.
RETRY_STEP_SECONDS = 0.1

#: How long the server waits for the message on a connection, in
#: milliseconds.  The message is written the moment the other side
#: connects, so this only has to cover the moment between the two.
READ_TIMEOUT_MS = 500

#: The name of the lock file, beside the settings it protects.
LOCK_FILENAME = "instance.lock"

#: The root of the local socket's name.
SOCKET_ROOT = "oldskul-player"

#: An environment variable that separates this player from others on
#: the same machine.
#:
#: It is for testing: the smoke test runs the packaged build while the
#: user's own player may well be running, and the two would otherwise
#: be one player as far as the lock is concerned.  Nothing sets it in
#: normal use.
SCOPE_ENV_VAR = "OLDSKUL_INSTANCE_SCOPE"


def current_user() -> str:
    """The name of the user running the player."""
    name = os.environ.get("USERNAME") or os.environ.get("USER")
    if not name:
        try:
            name = getpass.getuser()
        except Exception:  # pragma: no cover - defensive
            name = "unknown"
    return name


def current_session() -> str:
    """Something that tells one Windows session from another.

    Windows sets ``SESSIONNAME`` for the session it is in - "Console"
    for the desktop, "RDP-Tcp#3" for a remote one.  Two sessions of
    one user are two different desktops, and each wants its own
    player.
    """
    return os.environ.get("SESSIONNAME") or "default"


def _tidy(text: str) -> str:
    """Make a name safe to use in a socket name."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", text) or "unknown"


def default_scope() -> str:
    """What tells this player apart from other players.

    It is the user and the session, unless the scope has been set
    outright - which only the tests do.
    """
    scope = os.environ.get(SCOPE_ENV_VAR)
    if scope:
        return _tidy(scope)
    return f"{_tidy(current_user())}-{_tidy(current_session())}"


def default_socket_name() -> str:
    """The local socket name for this user in this session."""
    return f"{SOCKET_ROOT}-{default_scope()}"


def default_lock_path(settings_path: Path) -> Path:
    """Where the lock file goes: beside the settings it protects."""
    folder = Path(settings_path).parent
    scope = default_scope()
    usual = f"{_tidy(current_user())}-{_tidy(current_session())}"
    if scope == usual:
        return folder / LOCK_FILENAME
    # A scope of its own, so that a test run does not fight with the
    # player the user has running.
    return folder / f"{Path(LOCK_FILENAME).stem}-{scope}.lock"


def _process_is_running(pid: int) -> bool:
    """Whether a process with this ID is running.

    On Windows this asks the kernel directly, rather than sending the
    process a signal: a signal would kill it.
    """
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            import ctypes

            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not handle:
                return False
            try:
                code = ctypes.c_ulong()
                ok = ctypes.windll.kernel32.GetExitCodeProcess(
                    handle, ctypes.byref(code)
                )
                # 259 is STILL_ACTIVE: the process is running.
                return bool(ok) and code.value == 259
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        os.kill(pid, 0)
    except (OSError, ValueError):
        return False
    return True


def _read_pid(path: Path) -> Optional[int]:
    """The process ID recorded in a lock file, if it holds one."""
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        return int(text.splitlines()[0])
    except (IndexError, ValueError):
        return None


class InstanceGuard(QObject):
    """Keeps a second OldSkul from starting.

    The guard is the first thing the player does: it either becomes the
    one player, or it asks the player that is already running to come
    to the front and then quits itself.

    Parameters
    ----------
    socket_name
        The local socket the player listens on.  It must be the same
        for every copy of the player on this desktop.
    lock_path
        Where the lock file lives.  It must be the same for every copy
        of the player for this user.
    """

    #: Another copy of the player asked this one to come to the front.
    activated = Signal()

    def __init__(
        self,
        socket_name: str,
        lock_path: Path,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._socket_name = socket_name
        self._lock_path = Path(lock_path)
        self._server: Optional[QLocalServer] = None
        self._owns_lock = False

    # ---- Public API -----------------------------------------------------

    def acquire(self) -> bool:
        """Try to become the one player.

        Returns ``True`` when this process is the player, and ``False``
        when another one is already running - in which case that one
        has been asked to come to the front.
        """
        if self._take_lock():
            self._start_listening()
            return True

        # Somebody else has the lock.  Ask them to come to the front.
        if self._ask_to_come_to_front():
            return False

        # They may simply not have opened their socket yet.
        if self._wait_and_ask():
            return False

        # Nobody answered and the lock is not wanted by anyone living:
        # it belongs to a player that was killed.
        if self._remove_stale_lock() and self._take_lock():
            self._start_listening()
            return True

        logger.warning("Could not take the player lock; another one has it")
        return False

    def release(self) -> None:
        """Give the lock back and stop listening."""
        if self._server is not None:
            self._server.close()
            self._server = None
        if self._owns_lock:
            self._owns_lock = False
            try:
                self._lock_path.unlink()
            except OSError:
                pass

    @property
    def owns_lock(self) -> bool:
        """Whether this process is the one player."""
        return self._owns_lock

    @property
    def socket_name(self) -> str:
        """The local socket this player listens on."""
        return self._socket_name

    # ---- The socket -----------------------------------------------------

    def _ask_to_come_to_front(self) -> bool:
        """Tell the running player to show itself.

        Returns ``True`` when the socket was answered, which means
        there is a player running.

        The message is not sent and forgotten: the player answers, and
        the answer is what says the message was read.  A socket that is
        closed before the other end has read it never arrives, and the
        player would be asked to come forward by a message that had
        gone missing.  So the answer is waited for - and when it does
        not come, that is said plainly rather than claimed as a
        delivery.
        """
        socket = QLocalSocket()
        socket.connectToServer(self._socket_name)
        if not socket.waitForConnected(CONNECT_TIMEOUT_MS):
            socket.abort()
            return False
        socket.write(ACTIVATE)
        socket.flush()
        socket.waitForBytesWritten(CONNECT_TIMEOUT_MS)
        # Wait for the answer.  The player reads the message, then says
        # so; only then is it safe to let go of the socket.
        answered = socket.waitForReadyRead(REPLY_TIMEOUT_MS)
        if answered:
            socket.readAll()
        socket.disconnectFromServer()
        if answered:
            logger.info("Asked the running player to come to the front")
        else:
            logger.warning(
                "A player is running, but it did not answer; the message "
                "may not have reached it"
            )
        return True

    def _wait_and_ask(self) -> bool:
        """Wait for the player that holds the lock to open its socket.

        A player takes the lock a moment before it opens its socket,
        and a second copy arriving in that moment must not decide that
        nobody is running.
        """
        waited = 0.0
        while waited < STARTUP_GRACE_MS / 1000.0:
            time.sleep(RETRY_STEP_SECONDS)
            waited += RETRY_STEP_SECONDS
            if self._ask_to_come_to_front():
                return True
            if not self._lock_holder_is_alive():
                return False
        return False

    def _start_listening(self) -> None:
        """Open the socket the next copy of the player will talk to."""
        # A socket left behind by a player that was killed would stop
        # the new one from listening.
        QLocalServer.removeServer(self._socket_name)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        server.newConnection.connect(self._on_new_connection)
        if not server.listen(self._socket_name):
            logger.warning(
                "Could not listen on %s (%s); a second copy of the player "
                "will not be able to reach this one",
                self._socket_name,
                server.serverError(),
            )
            return
        self._server = server
        logger.info("Listening for other copies of the player")

    def _on_new_connection(self) -> None:
        """Someone has connected to the socket."""
        server = self._server
        if server is None:
            # The player is shutting down; there is nobody to tell.
            return
        connection = server.nextPendingConnection()
        if connection is None:
            return
        # The message is read on the signal rather than by waiting for
        # it: the player that is running must not sit still while
        # another copy is talking to it.
        connection.readyRead.connect(lambda: self._on_ready_read(connection))

    def _on_ready_read(self, connection) -> None:
        """Read what the other copy said."""
        data = bytes(connection.readAll())
        if not data:
            # Nothing has arrived yet.  The connection is left open: it
            # is how the message will arrive.
            return
        if ACTIVATE in data:
            logger.info("Another copy of the player asked us to come forward")
            self.activated.emit()
        # Say that the message has been read, so that the other end
        # knows it can go.
        connection.write(ACKNOWLEDGED)
        connection.flush()
        connection.waitForBytesWritten(CONNECT_TIMEOUT_MS)
        connection.disconnectFromServer()

    # ---- The lock -------------------------------------------------------

    def _take_lock(self) -> bool:
        """Take the lock file, if it can be taken.

        The creation is exclusive, so only one of any number of
        processes racing for the lock gets it.
        """
        try:
            self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            logger.warning("Could not make the lock's folder: %s", exc)
            return False
        try:
            handle = os.open(
                str(self._lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY
            )
        except FileExistsError:
            return False
        except OSError as exc:
            logger.warning("Could not make the lock file: %s", exc)
            return False
        try:
            os.write(handle, f"{os.getpid()}\n".encode("utf-8"))
        finally:
            os.close(handle)
        self._owns_lock = True
        logger.info("This is the only copy of the player")
        return True

    def _lock_holder_is_alive(self) -> bool:
        """Whether the process that holds the lock is still running."""
        pid = _read_pid(self._lock_path)
        if pid is None:
            # A lock file we cannot read is a lock we cannot judge.
            # Assume the worst, and leave it alone.
            return True
        if pid == os.getpid():
            return True
        return _process_is_running(pid)

    def _remove_stale_lock(self) -> bool:
        """Remove a lock file left behind by a player that is gone.

        The file is read again immediately before it is removed, and
        removed only if it still says what it said before.  Otherwise a
        new player that had just taken the lock would have it taken
        away from under it.
        """
        pid = _read_pid(self._lock_path)
        if pid is None or _process_is_running(pid):
            return False
        try:
            before = self._lock_path.read_bytes()
        except OSError:
            return False
        try:
            after = self._lock_path.read_bytes()
        except OSError:
            return False
        if before != after:
            return False
        try:
            self._lock_path.unlink()
        except OSError:
            return False
        logger.info("Removed a lock left by a player that is gone (pid %s)", pid)
        return True
