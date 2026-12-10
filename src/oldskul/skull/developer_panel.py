"""The developer's panel: a bench, not a menu.

The panel is opened by ``Ctrl+Shift+F12`` while the Skull Relic
window has the focus, and by nothing else: there is no environment
variable to set, nothing to install and nothing to write down.

Nothing about the panel is advertised: it is not in a menu, it has no
tooltip, and the ordinary options do not mention it.  A player who
does not know it is there is not shown it.

**What is in it.**  The three rituals - ColdSkul, BurnSkul and the
Third Encounter - and, for each of them, the numbers that decide how
the game is played: how long a rune is held, how long a clue's runes
are lit for, how many wrong answers are forgiven, how long the
answer clock runs, and how long the moment between the rounds is.

Beside the settings there are the **actions**: start a ritual, start
the encounter without finding the secret, jump to a stage, show the
clue again, preview an awakening, give up on the attempts, and - after
asking - take every secret back.

**What is not in it.**  The player's progress.  The panel cannot
unlock a ritual and cannot change what the relic is wearing: it
changes how the game is played, and never what it has given.  The
developer's own settings are kept in their own file, beside the
player's and not in it.
"""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from oldskul.settings.developer import BY_KEY, KNOBS, Knob
from oldskul.skull.puzzle_controller import PuzzleTimings, TIMINGS

logger = logging.getLogger(__name__)

#: The rituals the panel has a section for.
RITUALS = (
    ("coldskul", "ColdSkul - The Frost Ritual"),
    ("burnskul", "BurnSkul - The Ember Ritual"),
    ("encounter", "The Third Encounter"),
)

#: The awakenings that can be previewed, and what they are called.
#:
#: The preview plays the awakening on its own: the ritual is not
#: played, and nothing about the puzzle is changed.
PREVIEWS = (
    ("coldskul", "ColdSkul"),
    ("burnskul", "BurnSkul"),
    ("thirdencounter", "AlienSkul"),
)


class DeveloperPanel(QDialog):
    """The developer's settings, for the three rituals.

    The panel holds the settings and applies them; the window that
    owns it is given to it so that the actions can be carried out.
    """

    def __init__(
        self,
        window,
        tools,
        settings,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._window = window
        self._tools = tools
        self._settings = settings
        self._fields: dict[str, QLineEdit] = {}

        self.setWindowTitle("Developer")
        self.setModal(False)
        self.setMinimumWidth(560)
        theme = getattr(window, "_theme", None)
        if theme is not None:
            # The panel is the player's own window as far as it goes:
            # the same colours as the rest of the player.
            from oldskul.ui.theme_manager import ThemeManager

            self.setStyleSheet(ThemeManager().qss(theme))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        heading = QLabel(
            "These are the developer's settings.  They are kept in "
            "their own file, and they do not touch what the player "
            "has found.",
            self,
        )
        heading.setWordWrap(True)
        layout.addWidget(heading)

        area = QScrollArea(self)
        area.setWidgetResizable(True)
        body = QWidget(area)
        body_layout = QVBoxLayout(body)
        body_layout.setSpacing(10)

        for key, name in RITUALS:
            box = QGroupBox(name, body)
            box_layout = QVBoxLayout(box)
            box_layout.setSpacing(6)
            for knob in _knobs_for(key):
                box_layout.addLayout(self._build_knob(box, knob))
            body_layout.addWidget(box)

        body_layout.addWidget(self._build_developer(body))
        body_layout.addWidget(self._build_actions(body))
        area.setWidget(body)
        layout.addWidget(area, 1)

        self._state_label = QLabel("", self)
        self._state_label.setWordWrap(True)
        layout.addWidget(self._state_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        reset = QPushButton("Reset to Defaults", self)
        reset.clicked.connect(self.reset_to_defaults)
        buttons.addWidget(reset)
        close = QPushButton("Close", self)
        close.clicked.connect(self.close)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        self.show_the_settings()

    # ---- The settings ------------------------------------------------------

    def show_the_settings(self) -> None:
        """Write the settings into the boxes."""
        for key, field in self._fields.items():
            field.setText(str(self._settings.settings.get(key)))
        self._debug_overlay.setChecked(self._debug_overlay_is_on())

    def _debug_overlay_is_on(self) -> bool:
        """Whether the developer overlay is showing."""
        getter = getattr(self._window, "debug_overlay_enabled", None)
        return bool(getter()) if callable(getter) else False

    def _build_developer(self, box: QWidget) -> QGroupBox:
        """The developer's tools that are not numbers.

        The debug overlay used to be in the relic's own right-click
        menu.  It is a development aid and not a look the player should
        find, so it lives here with the rest of them, and the ordinary
        interface says nothing about it.
        """
        group = QGroupBox("Developer", box)
        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        self._debug_overlay = QCheckBox("Debug Overlay", group)
        self._debug_overlay.setToolTip(
            "Draw the relic's layout regions, and where the pointer is."
        )
        self._debug_overlay.toggled.connect(self._set_debug_overlay)
        layout.addWidget(self._debug_overlay)

        note = QLabel(
            "The overlay is put out again when this panel is closed.",
            group,
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        return group

    def _set_debug_overlay(self, enabled: bool) -> None:
        """Show or hide the developer overlay."""
        setter = getattr(self._window, "set_debug_overlay", None)
        if setter is None:
            return
        try:
            setter(bool(enabled))
        except RuntimeError:
            # The window that owns this panel has gone, and there is
            # nothing left to light up.
            pass

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """Put the overlay away when the panel is closed.

        The overlay is a development aid, and it is not a look the
        player should find afterwards: it goes out with the bench it
        belongs to.
        """
        self._set_debug_overlay(False)
        super().closeEvent(event)

    def _build_knob(self, box: QGroupBox, knob: Knob) -> QHBoxLayout:
        """One setting: its name, its value, and a button to set it."""
        row = QHBoxLayout()
        label = QLabel(knob.label, box)
        label.setMinimumWidth(230)
        row.addWidget(label)

        if knob.kind == "number":
            field = QLineEdit(box)
            field.setMaximumWidth(90)
            field.setToolTip(
                f"A number between {knob.low:g} and {knob.high:g}."
            )
            set_button = QPushButton("Set", box)
            set_button.clicked.connect(
                lambda _checked=False, k=knob.key: self._set_knob(k)
            )
            row.addWidget(field)
            row.addWidget(set_button)
        else:
            field = QLineEdit(box)
            field.setToolTip(knob.label)
            set_button = QPushButton("Set", box)
            set_button.clicked.connect(
                lambda _checked=False, k=knob.key: self._set_knob(k)
            )
            row.addWidget(field, 1)
            row.addWidget(set_button)
        row.addStretch(1)
        self._fields[knob.key] = field
        return row

    def _set_knob(self, key: str) -> None:
        """Set one setting, and apply it."""
        field = self._fields.get(key)
        if field is None:
            return
        before = self._settings.settings.get(key)
        try:
            value = self._settings.settings.set(key, field.text())
        except ValueError as exc:
            self._state_label.setText(f"it was not changed: {exc}")
            self.show_the_settings()
            return
        self._settings.save()
        problem = self._apply(key, value)
        if problem is not None:
            # The game would not take it: the setting goes back to
            # what it was, and the refusal is said.
            self._settings.settings.set(key, before)
            self._settings.save()
            self._state_label.setText(f"it was not changed: {problem}")
            self.show_the_settings()
            return
        self._state_label.setText(f"{BY_KEY[key].label} is now {value}.")

    def _apply(self, key: str, value) -> Optional[str]:
        """Give one setting to the game.

        Returns a message when the setting could not be given, and
        ``None`` when it could.
        """
        return apply_setting(
            self._window, self._tools, self._settings.settings, key, value
        )

    def reset_to_defaults(self) -> None:
        """Put every setting back to what it was."""
        self._settings.reset()
        problems = []
        for key in list(self._fields):
            problem = self._apply(key, self._settings.settings.get(key))
            if problem is not None:
                problems.append(problem)
        self.show_the_settings()
        if problems:
            self._state_label.setText(
                "it was not changed: " + "; ".join(problems)
            )
            return
        self._state_label.setText("the settings are back to what they were.")

    # ---- The actions -------------------------------------------------------

    def _build_actions(self, box: QWidget) -> QGroupBox:
        """The things a developer can do at once."""
        group = QGroupBox("Actions", box)
        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        row = QHBoxLayout()
        for key, name in (("coldskul", "ColdSkul"), ("burnskul", "BurnSkul")):
            button = QPushButton(f"Start {name}", group)
            button.clicked.connect(
                lambda _checked=False, k=key: self._start_ritual(k)
            )
            row.addWidget(button)
        encounter = QPushButton("Start the encounter", group)
        encounter.clicked.connect(self._start_the_encounter)
        row.addWidget(encounter)
        row.addStretch(1)
        layout.addLayout(row)

        row = QHBoxLayout()
        for index in (1, 2, 3):
            button = QPushButton(f"Stage {index}", group)
            button.clicked.connect(
                lambda _checked=False, i=index: self._jump(i)
            )
            row.addWidget(button)
        replay = QPushButton("Show the clue again", group)
        replay.clicked.connect(self._replay)
        row.addWidget(replay)
        layout.addLayout(row)

        row = QHBoxLayout()
        for mode, name in PREVIEWS:
            button = QPushButton(f"Preview {name}'s awakening", group)
            button.clicked.connect(
                lambda _checked=False, m=mode: self._preview(m)
            )
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)

        row = QHBoxLayout()
        attempts = QPushButton("Reset puzzle attempts", group)
        attempts.clicked.connect(self._reset_the_attempts)
        row.addWidget(attempts)
        secrets = QPushButton("Reset All Secrets", group)
        secrets.clicked.connect(self._reset_the_secrets)
        row.addWidget(secrets)
        row.addStretch(1)
        layout.addLayout(row)
        return group

    def _start_ritual(self, key: str) -> None:
        """Start a ritual from its first stage."""
        if self._tools is None:
            return
        self._tools.start(key)
        self._state_label.setText(f"{key} has begun.")

    def _start_the_encounter(self) -> None:
        """Begin the Third Encounter, without finding the secret."""
        if self._tools is None:
            return
        self._tools.start_encounter()
        self._state_label.setText("the encounter has begun.")

    def _jump(self, index: int) -> None:
        """Go straight to a stage."""
        if self._tools is None:
            return
        self._tools.jump(index)
        self._state_label.setText(f"stage {index}.")

    def _replay(self) -> None:
        """Show the clue again."""
        if self._tools is None:
            return
        self._tools.replay()
        self._state_label.setText("the clue is being shown again.")

    def _preview(self, mode: str) -> None:
        """See an awakening again, without playing the ritual."""
        window = self._window
        replay = getattr(window, "replay_awakening", None)
        if replay is None:
            return
        if replay(mode):
            self._state_label.setText(
                f"the {mode} awakening is being shown."
            )
        else:
            self._state_label.setText(
                f"the {mode} awakening could not be shown."
            )

    def _reset_the_attempts(self) -> None:
        """Give up on any attempt, and clear the failure state.

        What has been found is not taken away: only the attempt and
        the mistakes are cleared.
        """
        window = self._window
        reset = getattr(window, "reset_puzzle_attempts", None)
        if reset is None:
            return
        reset()
        self._state_label.setText("the attempts have been given up on.")

    def _reset_the_secrets(self) -> None:
        """Take everything back, after the developer has said so.

        The music, the playlists and the ordinary preferences are not
        touched: only what the skull has taught.
        """
        window = self._window
        reset = getattr(window, "reset_puzzle_progress", None)
        if reset is None:
            return
        answer = QMessageBox.question(
            self,
            "Reset all the secrets?",
            "This takes back everything the skull has taught: the "
            "rituals, the conversation, and the looks they gave.\n\n"
            "There is no way back from this.\n\nGo on?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            self._state_label.setText("nothing has been taken back.")
            return
        reset()
        self._state_label.setText("everything has been taken back.")


def apply_setting(window, tools, settings, key: str, value) -> Optional[str]:
    """Give one setting to the game.

    Returns a message when the setting could not be given, and
    ``None`` when it could.
    """
    encounter = getattr(window, "_encounter", None)
    if key == "encounter.round_lengths" and tools is not None:
        # The encounter's own controls are used, so that there is one
        # place the difficulty is set.
        try:
            tools.set_round_lengths(str(value))
        except ValueError as exc:
            return str(exc)
        return None
    if key == "encounter.failures_allowed" and tools is not None:
        try:
            tools.set_failures_allowed(str(int(float(value))))
        except ValueError as exc:
            return str(exc)
        return None
    if key == "encounter.input_timeout" and encounter is not None:
        encounter.input_timeout = float(value)
        return None
    if key == "encounter.inter_round" and encounter is not None:
        encounter.inter_round = float(value)
        return None
    ritual = key.split(".", 1)[0]
    if ritual in TIMINGS:
        timings = _timings_for(settings, ritual)
        TIMINGS[ritual] = timings
        controller = getattr(window, "_puzzle", None)
        if controller is not None:
            controller.set_timings(timings)
    return None


def apply_all(window, tools, settings) -> None:
    """Give every setting to the game.

    This is what happens when the player starts: the developer's
    settings were remembered, and the game is played at them.
    """
    for key in BY_KEY:
        apply_setting(window, tools, settings, key, settings.get(key))


def _knobs_for(ritual: str) -> list[Knob]:
    """The settings of one ritual."""
    return [knob for knob in KNOBS if knob.key.startswith(f"{ritual}.")]


def _timings_for(settings, ritual: str) -> PuzzleTimings:
    """The timings a ritual is played at, from the settings."""
    def value(name: str, default: float) -> float:
        key = f"{ritual}.{name}"
        if key not in BY_KEY:
            return default
        return float(settings.get(key))

    return PuzzleTimings(
        hold_seconds=value("hold", PuzzleTimings.hold_seconds),
        sweep_seconds=value("sweep", PuzzleTimings.sweep_seconds),
        clue_step_seconds=value("clue_step", PuzzleTimings.clue_step_seconds),
        clue_gap_seconds=value("clue_gap", PuzzleTimings.clue_gap_seconds),
        clue_tail_seconds=value("clue_tail", PuzzleTimings.clue_tail_seconds),
    )
