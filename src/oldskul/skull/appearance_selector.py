"""The appearance selector: the door that is not a door.

It is opened by holding the note on the skull's forehead, and it is
the **only** ordinary way to change what the relic is wearing.  The
options dialog says nothing about it: an appearance is not a setting,
it is something the player finds, and the way to it is the skull
itself.

**Only what has been found is shown.**  There is no list of the
appearances that have not: nothing is locked, nothing is a silhouette,
nothing is a question mark, and nothing is a hint.  A player who has
found one thing is shown that one thing, and no more.

Each appearance can be **activated** - put on at once, with no
awakening and without the music being touched - or its **awakening
can be replayed**, so that the change can be seen again without the
ritual being played.  The standard appearance has no awakening to
replay, and is given only the first.

Opening the selector does not pause the music, and neither does
closing it: the music is the player's, and the relic is only being
looked at.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from oldskul.ui.window_chrome import set_dark_title_bar

from .palette import ALIEN, BLIZZARD, INFERNO, STANDARD

#: The name each appearance is shown under.
#:
#: These are the *looks*, and not the rituals that unlock them: the
#: selector is about what the relic is wearing.
APPEARANCE_LABELS = {
    STANDARD: "Standard",
    BLIZZARD: "Blizzard",
    INFERNO: "Inferno",
    ALIEN: "AlienSkul",
}

#: The selector's own colours: the relic's darkness, and its bronze.
#:
#: The dialog is the skull's own business, so it is dark whatever the
#: player's theme is, and it is small.
STYLESHEET = """
QDialog {
    background-color: #17110b;
    color: #e8d9bd;
}
QLabel {
    color: #e8d9bd;
    font-size: 12px;
}
QPushButton {
    background-color: #2a1f14;
    color: #e8d9bd;
    border: 1px solid #6b4f2a;
    border-radius: 3px;
    padding: 3px 10px;
}
QPushButton:hover {
    background-color: #3a2a19;
    border-color: #b07a3a;
}
QPushButton:pressed {
    background-color: #241a10;
}
"""


class AppearanceSelector(QDialog):
    """The appearances that have been found, and what can be done to them.

    The dialog is given the window that owns it, and asks it to do the
    work: it knows what has been found, and it is the only thing that
    can put the relic into a look.
    """

    def __init__(self, window, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._window = window

        self.setWindowTitle("Appearance")
        # The title bar is Windows' own, in its dark colours.
        set_dark_title_bar(self)
        self.setModal(False)
        self.setStyleSheet(STYLESHEET)
        # Small enough to be a corner of the skull rather than a
        # window of its own.
        self.setMinimumWidth(320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        for mode in self._appearances():
            layout.addLayout(self._build_row(mode))

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close = QPushButton("Close", self)
        close.clicked.connect(self.close)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    # ---- What is in it ----------------------------------------------------

    def _appearances(self) -> list[str]:
        """The appearances that have been found, in the order shown."""
        return list(self._window.appearances())

    def _build_row(self, mode: str) -> QHBoxLayout:
        """One appearance: its name, and what can be done with it."""
        row = QHBoxLayout()
        label = QLabel(APPEARANCE_LABELS.get(mode, mode), self)
        label.setMinimumWidth(90)
        row.addWidget(label)

        activate = QPushButton("Activate", self)
        activate.setToolTip(
            "Put the relic in this look at once.  Nothing is played, "
            "and the music is not touched."
        )
        activate.clicked.connect(
            lambda _checked=False, m=mode: self._activate(m)
        )
        row.addWidget(activate)

        if mode != STANDARD:
            # The standard look is not an awakening: there is nothing
            # to replay for it.
            replay = QPushButton("Replay Awakening", self)
            replay.setToolTip(
                "See this awakening again.  The ritual is not played."
            )
            replay.clicked.connect(
                lambda _checked=False, m=mode: self._replay(m)
            )
            row.addWidget(replay)

        row.addStretch(1)
        return row

    # ---- What it does -----------------------------------------------------

    def _activate(self, mode: str) -> None:
        """Put the relic in this look, at once."""
        self._window.activate_appearance(mode)
        self.close()

    def _replay(self, mode: str) -> None:
        """See this awakening again."""
        self.close()
        self._window.replay_awakening(mode)
