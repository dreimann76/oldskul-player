"""The application's log, and the capture of what nothing else caught.

The player is a windowed program. What it writes to the console is
seen by nobody, and once it has been packaged into an executable there
is no console at all - so the log is a file, and it is bounded, and it
sits beside the settings where it can be found.

An exception that nothing else caught would, without this, go to a
console that is not there. It is written down first, and the program
then carries on as Qt expects it to.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
import threading
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

#: How the log lines are written.
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

#: How large the log may grow before it is rotated.
LOG_MAX_BYTES = 512 * 1024

#: How many old files are kept beside it. Three files of half a
#: megabyte is a bounded amount of disk, and enough to see what
#: happened.
LOG_BACKUP_COUNT = 2


def configure_logging(
    log_path: Optional[Path] = None, level: int = logging.INFO
) -> Optional[Path]:
    """Send the log to a rotating file, as well as to the console.

    The file is rotated when it grows past :data:`LOG_MAX_BYTES`, and
    only :data:`LOG_BACKUP_COUNT` old files are kept, so the log cannot
    fill the disk.

    Returns the path of the log file, or ``None`` when there is no file
    to write to - which is not a reason to stop the player.
    """
    root = logging.getLogger()
    root.setLevel(level)
    if log_path is None:
        return None
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
    except OSError as exc:
        logger.warning("Could not open the log file %s: %s", log_path, exc)
        return None
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    root.addHandler(handler)
    logger.info("The log is at %s", log_path)
    return log_path


def install_excepthook() -> None:
    """Write down an exception that nothing else caught.

    Both the main thread and the worker threads are covered. The
    original handler still runs afterwards, so the program's behaviour
    is unchanged - the traceback is simply recorded first.
    """
    original = sys.excepthook

    def hook(exc_type, exc_value, tb) -> None:
        if not issubclass(exc_type, KeyboardInterrupt):
            logging.getLogger("oldskul").critical(
                "Unhandled exception", exc_info=(exc_type, exc_value, tb)
            )
        original(exc_type, exc_value, tb)

    sys.excepthook = hook

    def thread_hook(args) -> None:
        if issubclass(args.exc_type, SystemExit):
            return
        name = getattr(args.thread, "name", "?")
        logging.getLogger("oldskul").critical(
            "Unhandled exception in thread %s", name,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    threading.excepthook = thread_hook
