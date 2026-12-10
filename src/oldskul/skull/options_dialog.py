"""The Awakened Relic's live tuning controls.

The relic's lighting and animation are all driven by one dataclass,
:class:`~oldskul.skull.awakened.RelicOptions`, and this dialog is a
set of sliders over it. Nothing here paints anything: the dialog
changes a number and the skull's own painting picks it up on the next
frame, so what the user sees while dragging a slider is the real
rendering path and not a preview of it.

The controls are the *existing* parameters. There is no second set of
"user-facing" values mapped onto them, so a slider and the thing it
drives can never disagree about what the default is.

**Nothing about the rituals is said here.**  There is no mention of
the hidden rituals, of the conversation, of the appearances the relic
can wear, of replaying an awakening, or of taking any of it back -
before anything has been found, or after.  The options are for the
relic's light and its movement, and nothing else.  The appearance is
changed through the skull itself, and the developer's work is done in
the developer's panel.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from oldskul.ui.window_chrome import set_dark_title_bar

from .awakened import RelicOptions

#: The levels the rune sounds can be at.
SOUND_LEVELS = ("off", "low", "medium", "high")


@dataclass(frozen=True)
class Control:
    """One slider: what it drives, and how it is shown.

    ``option`` is the name of the field in :class:`RelicOptions`;
    ``default`` is the value the *Reset* button puts back.
    """

    option: str
    label: str
    minimum: float
    maximum: float
    default: float
    #: How the value is written out beside the slider.
    suffix: str = ""
    #: The number of steps the slider moves in.
    steps: int = 100
    tooltip: str = ""


#: The values the *Reset* button puts back.
#:
#: They are the defaults of :class:`~oldskul.skull.awakened.RelicOptions`,
#: read from there rather than written out again, so that the two
#: cannot drift apart.
_DEFAULTS = RelicOptions()

#: The controls, in the order they are shown.
#:
#: The ranges are the useful span of each parameter rather than its
#: whole theoretical one: the reflection and the bloom are already
#: scaled by their own shares in the renderer, so a slider that went
#: to ten would spend most of its travel in a range where nothing
#: visible happens.
CONTROLS: tuple[Control, ...] = (
    Control(
        "darkening",
        "Playback Darkening",
        0.0, 1.0, _DEFAULTS.darkening,
        suffix="%",
        tooltip=(
            "How far the bronze darkens while the music plays. Zero "
            "leaves the bronze at its resting brightness."
        ),
    ),
    Control(
        "pulse",
        "Body Pulse Strength",
        0.0, 1.0, _DEFAULTS.pulse,
        suffix="%",
        tooltip=(
            "How big the bronze's breath is. Zero holds a constant "
            "awakened baseline. This is the depth of the breath and "
            "not its level: the resting brightness stays where it is "
            "and only the movement gets bigger."
        ),
    ),
    Control(
        "emission",
        "Eye Emission Intensity",
        0.0, 1.0, _DEFAULTS.emission,
        suffix="%",
        tooltip=(
            "How much of the letterform's own bronze the light "
            "replaces. Zero leaves the letters unlit bronze."
        ),
    ),
    Control(
        "spill",
        "Bronze Reflection Strength",
        0.0, 3.0, _DEFAULTS.spill,
        suffix="%",
        steps=300,
        tooltip=(
            "How strongly the light bounces off the bronze around the "
            "eyes. Zero leaves the bronze lit only by the artwork. The "
            "reflection is weak by nature - it is light off metal, not "
            "a coloured panel - so the lower half of the travel is "
            "subtle and the upper half is where it shows."
        ),
    ),
    Control(
        "bloom",
        "Eye Bloom / Radiance",
        0.0, 2.0, _DEFAULTS.bloom,
        suffix="%",
        steps=200,
        tooltip=(
            "The radiance in the air around the emitters. Zero leaves "
            "the light inside the sockets."
        ),
    ),
    Control(
        "sensitivity",
        "Audio-Reactive Sensitivity",
        0.0, 1.0, _DEFAULTS.sensitivity,
        suffix="%",
        tooltip=(
            "How sharply the relic follows the music. Zero means no "
            "reaction at all; higher values take a beat up quickly "
            "and let one go slowly."
        ),
    ),
    Control(
        "nasal_glow",
        "Nasal Cavity Glow",
        0.0, 2.0, _DEFAULTS.nasal_glow,
        suffix="%",
        steps=200,
        tooltip=(
            "How much of the eyes' light reaches the nasal cavity. "
            "Zero puts the cavity out and the nose goes back to being "
            "a dark hole in the face."
        ),
    ),
    Control(
        "pitch",
        "Forward Pitch",
        0.0, 24.0, _DEFAULTS.pitch,
        suffix="°",
        steps=48,
        tooltip=(
            "How far the head comes down while the relic is awake, in "
            "degrees. Zero leaves the posture alone and keeps the "
            "light."
        ),
    ),
    Control(
        "awaken_time",
        "Awakening Duration",
        0.10, 2.00, _DEFAULTS.awaken_time,
        suffix=" s",
        steps=190,
        tooltip=(
            "How long the awakening takes. The reversal is always a "
            "little quicker, so stopping feels decisive."
        ),
    ),
)


def _percent(value: float) -> str:
    """A 0..1 value as a percentage."""
    return f"{value * 100:.0f}%"


def _format(control: Control, value: float) -> str:
    """The value as it is shown beside the slider."""
    if control.option == "pitch":
        return f"{value:.0f}{control.suffix}"
    if control.option == "awaken_time":
        return f"{value:.2f}{control.suffix}"
    return _percent(value)


class RelicOptionsDialog(QDialog):
    """Live controls for the Awakened Relic.

    The options are edited **in place**: the dialog holds the same
    :class:`RelicOptions` the renderer reads, so a slider that moves
    is a change the next frame picks up. ``changed`` is emitted
    afterwards so that the settings can be written out.
    """

    #: Emitted with the options after any control has moved.
    changed = Signal(object)

    def __init__(
        self,
        options: RelicOptions,
        parent: Optional[QWidget] = None,
        theme=None,
        rituals=None,
    ) -> None:
        super().__init__(parent)
        self._options = options
        self._sliders: dict[str, QSlider] = {}
        self._readouts: dict[str, QLabel] = {}
        # The skull, for the sounds of the engraving.  Nothing else
        # about it is asked for, and nothing else is said.
        self._rituals = rituals
        self._sounds_enabled: Optional[QCheckBox] = None
        self._sounds_level: Optional[QComboBox] = None
        self._sounds_loading = False

        self.setWindowTitle("Awakened Relic")
        # The title bar is Windows' own, in its dark colours.
        set_dark_title_bar(self)
        if theme is not None:
            # The window is the player's own: the same palette as the
            # rest of it, so that the dark title bar has a dark window
            # to sit on.
            from oldskul.ui.theme_manager import ThemeManager

            self.setStyleSheet(ThemeManager().qss(theme))
        self.setModal(False)
        # Wide enough that the labels and the values are not fighting
        # for the same space.
        self.setMinimumWidth(430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        heading = QLabel(
            "These take effect at once, while the music plays.", self
        )
        heading.setWordWrap(True)
        layout.addWidget(heading)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        for row, control in enumerate(CONTROLS):
            grid.addWidget(QLabel(control.label, self), row, 0)

            slider = QSlider(Qt.Horizontal, self)
            slider.setMinimum(0)
            slider.setMaximum(control.steps)
            slider.setValue(self._to_step(control))
            slider.setToolTip(control.tooltip)
            slider.valueChanged.connect(
                lambda _value, c=control: self._on_slider_moved(c)
            )
            grid.addWidget(slider, row, 1)
            self._sliders[control.option] = slider

            readout = QLabel(_format(control, self._value(control)), self)
            readout.setMinimumWidth(56)
            readout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(readout, row, 2)
            self._readouts[control.option] = readout

        layout.addLayout(grid)

        sounds_box = self._build_sounds()
        if sounds_box is not None:
            layout.addWidget(sounds_box)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        reset = QPushButton("Reset to Defaults", self)
        reset.clicked.connect(self.reset_to_defaults)
        buttons.addWidget(reset)
        close = QPushButton("Close", self)
        close.clicked.connect(self.close)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    # ---- The controls ----------------------------------------------------

    def _value(self, control: Control) -> float:
        """The option's current value."""
        return float(getattr(self._options, control.option))

    def _to_step(self, control: Control) -> int:
        """The option's value as a slider step."""
        span = control.maximum - control.minimum
        if span <= 0:
            return 0
        fraction = (self._value(control) - control.minimum) / span
        return int(round(fraction * control.steps))

    def _to_value(self, control: Control, step: int) -> float:
        """A slider step as the option's value."""
        span = control.maximum - control.minimum
        value = control.minimum + span * (step / max(1, control.steps))
        return max(control.minimum, min(control.maximum, value))

    def _on_slider_moved(self, control: Control) -> None:
        """A slider moved: write the value and tell the world."""
        slider = self._sliders[control.option]
        value = self._to_value(control, slider.value())
        setattr(self._options, control.option, value)
        self._readouts[control.option].setText(_format(control, value))
        self.changed.emit(self._options)

    def reset_to_defaults(self) -> None:
        """Put every control back where it started."""
        defaults = RelicOptions()
        for control in CONTROLS:
            value = float(getattr(defaults, control.option))
            setattr(self._options, control.option, value)
            slider = self._sliders[control.option]
            # The slider's own change is not blocked: writing the same
            # value back is harmless, and it keeps the two in step.
            slider.setValue(self._to_step(control))
            self._readouts[control.option].setText(
                _format(control, value)
            )
        self.changed.emit(self._options)

    # ---- The sounds -------------------------------------------------------

    def _build_sounds(self) -> Optional[QGroupBox]:
        """The engraving's own sounds: on or off, and how loud.

        This is a preference about the sound the runes make when they
        are touched.  It is here for every player, and it says nothing
        at all about what is or is not found.
        """
        rituals = self._rituals
        if rituals is None:
            return None
        box = QGroupBox("Sounds", self)
        layout = QVBoxLayout(box)
        layout.setSpacing(6)

        state = rituals.puzzle_state()
        row = QHBoxLayout()
        enabled = QCheckBox("Rune sounds", box)
        level = QComboBox(box)
        # While the controls are being built, their changes are the
        # dialog reading the settings back, not the player changing
        # them - so nothing is written out.
        self._sounds_loading = True
        try:
            enabled.setChecked(bool(state.get("rune_sounds_enabled", True)))
            level.addItems([name.capitalize() for name in SOUND_LEVELS])
            current = str(state.get("rune_sounds_level", "medium")).lower()
            level.setCurrentText(current.capitalize())
        finally:
            self._sounds_loading = False
        enabled.toggled.connect(self._on_sounds_changed)
        level.currentTextChanged.connect(self._on_sounds_changed)
        level.setEnabled(enabled.isChecked())
        enabled.toggled.connect(level.setEnabled)
        row.addWidget(enabled)
        row.addWidget(level)
        row.addStretch(1)
        layout.addLayout(row)
        self._sounds_enabled = enabled
        self._sounds_level = level
        return box

    def _on_sounds_changed(self, _value=None) -> None:
        """The runes' sounds have been turned up or down."""
        if self._rituals is None or self._sounds_loading:
            return
        if self._sounds_enabled is None or self._sounds_level is None:
            return
        level = self._sounds_level.currentText().lower()
        self._rituals.set_rune_sounds(
            self._sounds_enabled.isChecked(), level
        )
