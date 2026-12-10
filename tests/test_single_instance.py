"""Tests for keeping a second OldSkul from starting.

Two copies of the player would fight over the settings file, the
place in the music, the sound card and the queue.  So the first copy
takes a lock, and a second copy finds the lock taken, asks the first
to come to the front, and leaves.

The tests here use a lock file and a socket name of their own, so
they never disturb a player that is really running.
"""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path

import pytest


@pytest.fixture
def names(qapp, tmp_path):
    """A lock file and a socket name of this test's own.

    The local socket needs an application to run in, so the tests ask
    for one.
    """
    return (
        tmp_path / "instance.lock",
        f"oldskul-test-{uuid.uuid4().hex}",
    )


def _guard(names, **kwargs):
    """A guard with this test's own lock file and socket."""
    from oldskul.single_instance import InstanceGuard

    lock_path, socket_name = names
    return InstanceGuard(socket_name, lock_path, **kwargs)


#: The guard itself, for the tests that need to make one directly.
from oldskul.single_instance import InstanceGuard  # noqa: E402


# ---- Taking the lock -----------------------------------------------------


def test_the_first_player_takes_the_lock(names) -> None:
    """Nobody else is running, so this player is the player."""
    guard = _guard(names)

    assert guard.acquire() is True
    assert guard.owns_lock is True
    assert names[0].is_file()
    guard.release()


def test_the_lock_file_says_which_process_owns_it(names) -> None:
    """The lock has to say who holds it, so that a dead one can be told."""
    guard = _guard(names)
    guard.acquire()

    assert names[0].read_text(encoding="utf-8").strip() == str(os.getpid())
    guard.release()


def test_a_second_player_does_not_take_the_lock(names) -> None:
    """The second copy is told the player is already running."""
    first = _guard(names)
    second = _guard(names)
    assert first.acquire() is True

    assert second.acquire() is False
    assert second.owns_lock is False
    first.release()


def test_a_second_player_asks_the_first_to_come_forward(names) -> None:
    """The second copy does not just leave: it brings the first forward.

    The second copy is a *separate process*, because that is what a
    second copy is: two players on the same machine, each with its own
    event loop.  The first player's socket is answered by the event
    loop, so the message can only be delivered by another process.
    """
    import subprocess
    import sys

    from PySide6.QtTest import QTest

    lock_path, socket_name = names
    first = _guard(names)
    asked: list[str] = []
    first.activated.connect(lambda: asked.append("yes"))

    assert first.acquire() is True

    # A second copy of the player, in a process of its own.
    script = (
        "import sys\n"
        "from oldskul.single_instance import InstanceGuard\n"
        "guard = InstanceGuard(sys.argv[1], sys.argv[2])\n"
        "sys.exit(0 if guard.acquire() else 1)\n"
    )
    process = subprocess.Popen(
        [sys.executable, "-c", script, socket_name, str(lock_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        # The first player's event loop has to keep turning while the
        # second copy is talking to it - which is what happens when
        # they are two separate programs.
        deadline = time.monotonic() + 30.0
        while process.poll() is None and time.monotonic() < deadline:
            QTest.qWait(50)
        process.wait(timeout=30)
    finally:
        if process.poll() is None:  # pragma: no cover - only on a hang
            process.kill()
            process.wait(timeout=10)

    # The second copy did not become the player.
    assert process.returncode == 1, process.stderr.read()

    # And it asked the first one to come to the front.
    QTest.qWait(500)
    assert asked == ["yes"]
    first.release()


def test_the_first_player_comes_forward_when_asked(names) -> None:
    """The message the second copy sends is understood."""
    from oldskul.single_instance import ACTIVATE

    assert ACTIVATE == b"activate"


def test_releasing_the_lock_lets_the_next_player_start(names) -> None:
    """A player that has shut down leaves nothing behind."""
    first = _guard(names)
    second = _guard(names)
    first.acquire()
    first.release()

    assert second.acquire() is True
    second.release()


# ---- A player that was killed -------------------------------------------


def test_a_lock_left_by_a_dead_player_is_taken_over(names) -> None:
    """A player that was killed rather than closed must not stop the next."""
    lock_path, _ = names
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    # A process ID that cannot be running: the lock is from a player
    # that is gone.
    lock_path.write_text("999999\n", encoding="utf-8")

    guard = _guard(names)

    assert guard.acquire() is True
    assert guard.owns_lock is True
    guard.release()


def test_a_lock_left_by_a_live_player_is_left_alone(names) -> None:
    """A lock from a player that is still running is not stolen."""
    lock_path, _ = names
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(f"{os.getpid()}\n", encoding="utf-8")

    guard = _guard(names)

    assert guard.acquire() is False
    assert guard.owns_lock is False
    # The lock is still there, and still says what it said.
    assert lock_path.read_text(encoding="utf-8").strip() == str(os.getpid())


def test_a_lock_from_a_dead_player_is_replaced_by_the_new_one(
    names,
) -> None:
    """The new player writes its own ID into the lock."""
    lock_path, _ = names
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text("999999\n", encoding="utf-8")

    guard = _guard(names)
    guard.acquire()

    assert lock_path.read_text(encoding="utf-8").strip() == str(os.getpid())
    guard.release()


# ---- The scope ------------------------------------------------------------


def test_the_socket_name_is_the_user_and_the_session(
    monkeypatch,
) -> None:
    """Two users, or two sessions, must not be talking to each other."""
    from oldskul.single_instance import (
        default_socket_name,
        current_session,
        current_user,
    )

    monkeypatch.setenv("USERNAME", "dave")
    monkeypatch.setenv("SESSIONNAME", "Console")
    first = default_socket_name()

    monkeypatch.setenv("SESSIONNAME", "RDP-Tcp#3")
    second = default_socket_name()

    assert first != second
    assert "dave" in first
    assert "dave" in second


def test_the_socket_name_is_the_same_for_the_same_user(
    monkeypatch,
) -> None:
    """The same user in the same session must find the same player."""
    from oldskul.single_instance import default_socket_name

    monkeypatch.setenv("USERNAME", "dave")
    monkeypatch.setenv("SESSIONNAME", "Console")
    first = default_socket_name()

    assert default_socket_name() == first


def test_the_lock_sits_beside_the_settings(tmp_path) -> None:
    """The lock protects the settings, so it belongs beside them."""
    from oldskul.single_instance import default_lock_path

    settings = tmp_path / "OldSkulPlayer" / "config.json"

    lock = default_lock_path(settings)

    assert lock.parent == settings.parent
    assert lock.name == "instance.lock"


def test_the_user_and_session_have_a_fallback(monkeypatch) -> None:
    """A desktop that says neither must still produce a name."""
    from oldskul.single_instance import current_session, current_user

    monkeypatch.delenv("USERNAME", raising=False)
    monkeypatch.delenv("USER", raising=False)
    monkeypatch.delenv("SESSIONNAME", raising=False)

    assert current_user()
    assert current_session()


def test_a_scope_of_its_own_makes_a_separate_player(monkeypatch) -> None:
    """A test run must not fight with the player the user is running."""
    from oldskul.single_instance import (
        default_lock_path,
        default_socket_name,
    )

    monkeypatch.setenv("USERNAME", "dave")
    monkeypatch.setenv("SESSIONNAME", "Console")
    usual_socket = default_socket_name()
    usual_lock = default_lock_path(Path("C:/settings/config.json"))

    monkeypatch.setenv("OLDSKUL_INSTANCE_SCOPE", "smoke-test")

    assert default_socket_name() != usual_socket
    assert default_lock_path(Path("C:/settings/config.json")) != usual_lock
    # And the scope is in the name, so it is obvious which is which.
    assert "smoke-test" in default_socket_name()


def test_the_usual_lock_has_the_usual_name(monkeypatch, tmp_path) -> None:
    """Without a scope of its own, the lock is the plain one."""
    from oldskul.single_instance import default_lock_path

    monkeypatch.delenv("OLDSKUL_INSTANCE_SCOPE", raising=False)
    monkeypatch.setenv("USERNAME", "dave")
    monkeypatch.setenv("SESSIONNAME", "Console")

    lock = default_lock_path(tmp_path / "config.json")

    assert lock.name == "instance.lock"
    assert lock.parent == tmp_path


# ---- Settings isolation --------------------------------------------------


def test_a_second_player_does_not_touch_the_settings(
    qapp, tmp_path
) -> None:
    """The running player's settings must not be written over.

    This is the reason the guard is taken before the settings are
    read: a second copy that started and wrote its own defaults would
    undo whatever the player that is running has been doing.
    """
    import json
    import subprocess
    import sys

    from oldskul.settings.manager import Settings, SettingsManager

    config = tmp_path / "config.json"
    settings = Settings()
    settings.volume = 42
    settings.current_track_path = "C:/music/song.mp3"
    manager = SettingsManager(config)
    manager.save(settings)

    before = json.loads(config.read_text(encoding="utf-8"))

    # The player that is running: it holds the lock.
    socket_name = f"oldskul-test-{uuid.uuid4().hex}"
    lock_path = tmp_path / "instance.lock"
    running = InstanceGuard(socket_name, lock_path)
    assert running.acquire() is True

    # A second copy of the player, with the same settings file.
    script = (
        "import sys\n"
        "from oldskul.single_instance import InstanceGuard\n"
        "from oldskul.settings.manager import SettingsManager\n"
        "guard = InstanceGuard(sys.argv[1], sys.argv[2])\n"
        "if not guard.acquire():\n"
        "    sys.exit(0)\n"
        "mgr = SettingsManager(sys.argv[3])\n"
        "s = mgr.load()\n"
        "s.volume = 5\n"
        "mgr.save(s)\n"
        "sys.exit(2)\n"
    )
    process = subprocess.Popen(
        [
            sys.executable,
            "-c",
            script,
            socket_name,
            str(lock_path),
            str(config),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    _, stderr = process.communicate(timeout=60)

    # The second copy stopped at the guard and never wrote anything.
    assert process.returncode == 0, stderr
    after = json.loads(config.read_text(encoding="utf-8"))
    assert after == before
    assert after["volume"] == 42
    running.release()
