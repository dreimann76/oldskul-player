"""The Skull Relic window.

A frameless, translucent top-level window that renders the skull
artwork as its entire interface. The window's hit area is the artwork's
own silhouette, so the empty parts of the canvas are not clickable and
the skull appears to float on the desktop.

The window reuses the existing audio engine and playlist - it is a
different *presentation* of the same player, not a second player.
"""

from __future__ import annotations

import logging
import math
import os
import time
from pathlib import Path
from typing import Callable, Iterable, Optional

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QBrush,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QPainter,
    QPen,
    QPixmap,
    QRegion,
    QShortcut,
    QTransform,
)
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox, QWidget

from oldskul.audio.player import AudioEngine
from oldskul.collections.favorites import FavoritesController
from oldskul.collections.playlists import PlaylistService
from oldskul.playlist.loop_mode import LoopMode
from oldskul.playlist.model import Playlist
from oldskul.ui.playlist_actions import PlaylistActions
from oldskul.ui.collection_actions import CollectionActions
from oldskul.ui.collection_dialogs import CollectionCommands
from oldskul.ui.playlist_import import PlaylistImporter
from oldskul.ui.collections import (
    COMMAND_CLEAR,
    COMMAND_PLAY_COLLECTION,
    Collections,
)
from oldskul.ui.playlist_window import PlaylistWindow
from oldskul.ui.shortcuts import (
    SEEK_STEP,
    VOLUME_STEP,
    change_volume,
    cycle_repeat,
    install_shortcuts,
    seek_relative,
    toggle_mute,
    toggle_shuffle,
)
from oldskul.ui.topmost import set_topmost

from . import assets, heart, spectrum
from .appearance_selector import AppearanceSelector
from .artwork import SkullArtwork
from .awakened import AwakenedState, EyeLight, RelicOptions
from .debug_overlay import SkullDebugOverlay
from .discovery import BLOOM as HINT_BLOOM
from .discovery import ColdSkulHint, ICE_CYAN, hint_enabled
from .eyetext import (
    ArcPath,
    FORMAT_FONT_PX,
    GLOW_RATIO,
    MARQUEE_BAND_ABOVE,
    MARQUEE_BAND_BELOW,
    MARQUEE_BACKING,
    MARQUEE_BORDER,
    MARQUEE_FONT_PX,
    eye_patch_path,
    MARQUEE_SPEED,
    STEREO_FONT_PX,
    TEXT_AMBER,
    TEXT_LABEL,
    TIME_FONT_PX,
    draw_marquee,
    draw_text_in_zone,
    fit_font,
    format_time,
    pick_font,
)
from .geometry import ROLE_CONTROL, ROLE_DRAG, SkullGeometry, SkullGeometryError
from .pitch import Pitch, STRIPS
from .puzzle_controller import Flash, PuzzleController, State
from .puzzles import BURN, COLD, COLD_SKUL, HINT_SWEEP_STRENGTH
from .recording import (
    DEFAULT_FRAMING,
    FRAMINGS,
    DemoRecorder,
    RecordingError,
    RecordingIndicator,
    framing_by_name,
    verify_ffmpeg,
)
from .renderer import SkullRenderer
from .rune_lighting import RuneLighting, Sweep
from .rune_regions import KIND_JAW, by_id, rune_at
from .cinematic import AwakeningCinematic, soundtrack_path
from .encounter import EncounterController
from .final_transmission import FinalTransmission, TransmissionPlayback
from .forehead import (
    ACCENT_STRENGTH,
    HOVER_STRENGTH,
    NOTE_REGION,
    PULSE_SECONDS,
    PULSE_STRENGTH,
)
from .palette import (
    ALIEN,
    ALIEN_PALETTE,
    BLIZZARD,
    INFERNO,
    MODES,
    PALETTES,
    STANDARD,
    RelicPalette,
    palette_for,
)
from .rune_sounds import PURPOSE_NOTE, RuneSounds, sound_for
from oldskul.audio.voice import Voice

logger = logging.getLogger(__name__)


def _span_of(rune_ids: Iterable[str]) -> Optional[tuple[float, float]]:
    """The stretch of the jaw that a set of runes covers.

    It is in source-image pixels, and it is what the band of light runs
    across when it is not running across the whole jaw.
    """
    boxes = [
        rune.box for rune in (by_id(rune_id) for rune_id in rune_ids)
        if rune is not None
    ]
    if not boxes:
        return None
    return (min(box[0] for box in boxes), max(box[2] for box in boxes))

#: How far towards the alien the relic goes while the encounter lasts.
#:
#: It is not all the way: the encounter shows that something is
#: happening, and the Final Transmission is where the change is
#: finished.  What moves is the bronze's grade - the metal goes
#: blacker and the green comes out of it.
ENCOUNTER_ALIEN_MIX = 0.45

#: Where diagnostic screenshots are written. Outside the source tree.
SCREENSHOT_DIR = Path.home() / "AppData" / "Local" / "OldSkulPlayer" / "screenshots"

#: How far the pointer may move, in pixels, before a press on a rune
#: is taken to be a drag of the window rather than a touch.
RUNE_DRAG_SLOP = 6

#: How much of its light the relic keeps during the Third Encounter.
#:
#: The music has stopped and the relic is listening to something else,
#: so the relic itself goes dark.  Its eyes have their own light for
#: that, and the eyes are what answers.
#:
#: It is darker than it was: the bronze was still reading as bronze
#: through the first contact and the early conversation, and the
#: relic was meant to be a thing in the dark with eyes in it.  The
#: texture and the shading are still there - this is the artwork
#: being dimmed, not covered - and the eyes are not touched by it.
#:
#: The number is the artwork's own darkening, and the picture it
#: makes is about a fifth darker than the one the relic wore before:
#: the same texture, the same shading, the same engravings, with
#: less of the bronze's own light in them.
ENCOUNTER_DARKENING = 0.80

#: How much volume one pixel of drag changes.
VOLUME_PER_PIXEL = 0.5

#: The gap between repeats of the scrolling title, in font heights.
MARQUEE_GAP_FACTOR = 1.5

#: How many readout layers to keep before starting again.
#:
#: The clock is part of the layer's key, so the cache grows by an
#: entry every second unless it is emptied. Only the newest layer is
#: ever used again, so a handful is plenty.
READOUT_CACHE_LIMIT = 4

#: How long after the analyser's last spectrum the music still counts
#: as driving the redraw, in seconds.
#:
#: The analyser looks at the music about thirty times a second and the
#: window is redrawn when it does. The title scrolls with that same
#: redraw, so the idle tick that keeps the title moving when the music
#: has stopped only has to take over once the music has really stopped
#: asking. Sixty milliseconds is comfortably longer than the gap
#: between two analyses and comfortably shorter than the eye can see
#: a pause in the scroll.
SPECTRUM_FRESHNESS = 0.06

#: How far the soft panel behind a readout reaches beyond its zone, in
#: source-image pixels.
READOUT_MARGIN = 24.0

#: How finely the forward pitch is worked out, in degrees.
#:
#: The window's hit area is warped with the picture, and that is not
#: cheap enough to do every frame - so the angle is worked out in
#: steps. Half a degree is well under what the eye can see.
PITCH_STEP = 0.5

#: How long the music's average level is remembered for, in seconds.
#:
#: The breath is the music's level measured against the level the
#: music has been keeping over the last few seconds, so the relic
#: answers the *shape* of the music rather than how loud the
#: recording happens to be. A few seconds is long enough for a slow
#: average to be one, and short enough that it does not drift away
#: from the music over a whole track.
PULSE_AVERAGE_TIME = 2.5

#: How far the music's level has to move from its average for the
#: breath to reach the end of its travel.
#:
#: This is in the analyser's own units, where the music's level runs
#: from 0 to 1. The level is followed before it is measured, so this
#: is smaller than the music's own spread: it is about what a strong
#: passage does, and the breath uses most of its travel without
#: pinning itself at the end.
PULSE_SPAN = 0.08


def _seconds(value) -> float:
    """A playback time in seconds, or 0 when there is not one.

    The engine reports 0 for a media whose length is not known yet,
    and the tests stand in a fake player whose answers are not
    numbers at all.
    """
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return 0.0


class SkullPlayerWindow(QWidget):
    """The skull-shaped player window.

    Signals
    -------
    classic_requested()
        Emitted when the user asks to go back to the conventional
        interface. The host swaps this window for a ``MainWindow``.
    """

    classic_requested = Signal()

    #: Emitted when something the session remembers has changed: the
    #: volume, the modes, the queue, what is playing, whether the
    #: playlist is showing. The host writes the settings out after a
    #: moment.
    session_changed = Signal()

    #: Emitted when the user asks for the player to stay above ordinary
    #: windows, or to stop doing so.
    always_on_top_requested = Signal(bool)

    def __init__(
        self,
        engine: AudioEngine,
        playlist: Playlist,
        theme=None,
        parent: Optional[QWidget] = None,
        options: Optional[RelicOptions] = None,
        on_options_changed: Optional[Callable[[RelicOptions], None]] = None,
        ffmpeg_path: str = "",
        on_ffmpeg_changed: Optional[Callable[[str], None]] = None,
        framing: str = "",
        on_framing_changed: Optional[Callable[[str], None]] = None,
        favorites: Optional[FavoritesController] = None,
        collections: Optional[Collections] = None,
        unlocked_runes: Optional[Iterable[str]] = None,
        alien_unlocked: bool = False,
        developer_settings=None,
        rune_sounds_enabled: bool = True,
        rune_sounds_level: str = "medium",
        on_puzzle_changed: Optional[Callable[[dict], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._playlist = playlist
        # The things that can be done to the playlist: removing a
        # track, emptying the list, looking at a track. The same rules
        # as in the conventional window.
        self._playlist_actions = PlaylistActions(
            playlist, engine, self, favorites=favorites
        )
        # The favourites.  The heart in the nasal cavity is the way
        # they are marked, and it is the same list the conventional
        # window shows - the player has one set of favourites, not one
        # per presentation.
        self._favorites = favorites
        # The collections: the queue, the favourites and the user's own
        # playlists.  The host owns them, so that this window and the
        # conventional one are looking at the same ones.
        self._collections = collections
        if self._collections is None and favorites is not None:
            # A window on its own still needs somewhere to keep the
            # favourites, and somewhere to keep the playlists.
            self._collections = Collections(
                PlaylistService(favorites.store),
                favorites,
                playlist,
                engine,
            )
        self._collection_actions = None
        self._collection_commands = None
        if self._collections is not None:
            self._collection_actions = CollectionActions(
                self._collections, self._playlist_actions
            )
            self._collection_commands = CollectionCommands(
                self._collection_actions, self
            )
        # Bringing files and folders into the collection being shown.
        # The dialogs and the scan are the same in both presentations.
        self._importer = PlaylistImporter(
            playlist,
            engine,
            self,
            actions=self._collection_actions,
        )
        self._importer.message.connect(self._on_import_message)
        self._importer.added.connect(self._on_import_added)
        self._importer.failed.connect(self._on_import_failed)
        self._theme = theme
        # The relic's tuning. The options are edited in place by the
        # live-controls dialog, so the painting always reads the
        # current values and there is no copy to keep in step.
        self._options = options if options is not None else RelicOptions()
        self._on_options_changed = on_options_changed
        self._options_dialog = None
        # The hidden rituals.  The controller knows what a ritual is
        # doing; this window draws the light it asks for and passes on
        # what the player does with the runes.  The two never talk
        # about pictures or sound.
        self._puzzle = PuzzleController(
            on_flashes=self._on_puzzle_flashes,
            on_tone=self._on_puzzle_tone,
            on_stage=self._on_puzzle_stage,
            on_complete=self._on_puzzle_complete,
        )
        for key in unlocked_runes or ():
            self._puzzle.mark_unlocked(key)
        # The Third Encounter.  It is started by playing five notes in
        # an order nothing tells the player about, and it is the only
        # thing in the player that is not announced.
        self._encounter = EncounterController(
            engine=self._engine,
            on_flashes=self._on_encounter_flashes,
            on_tone=self._on_encounter_tone,
            on_first_contact=self._on_encounter_first_contact,
            on_lost_contact=self._on_encounter_lost_contact,
            on_complete=self._on_encounter_complete,
        )
        self._encounter.music_fading_out.connect(self._on_music_fading)
        self._encounter.music_paused.connect(self._on_music_paused)
        self._encounter.music_resumed.connect(self._on_music_resumed)
        self._encounter.started.connect(self._on_encounter_started)
        self._encounter.finished.connect(self._on_encounter_finished)
        # The Final Transmission: what the conversation is worth.  It
        # is the encounter's own reward, and it is played over the
        # pause the encounter made - it does not stop the music again.
        self._final = FinalTransmission(self)
        self._final.finished.connect(self._on_final_transmission_finished)
        self._final.stopped.connect(self._on_final_transmission_stopped)
        # Whether the Third Encounter has been won.  The relic wears
        # AlienSkul for good once it has.
        self._alien_unlocked = bool(alien_unlocked)
        # The developer's settings, and the panel they are in.  The
        # panel is only made when it is asked for, and only when the
        # environment says there is a developer.
        self._developer_settings = developer_settings
        self._developer_panel = None
        # The developer's settings are how the game is played, and they
        # were remembered: they are given to the game now.
        self._apply_the_developer_settings()
        # The look the relic was wearing before the conversation was
        # won: the transmission moves from there to the alien one, so
        # that the change can be seen.
        self._alien_from: Optional[RelicPalette] = None
        # The note on the forehead, and the control it becomes once
        # something has been found.  Nothing about the note is said
        # until then.
        self._note_hover = False
        self._note_press = False
        self._note_origin: Optional[QPoint] = None
        self._appearance_selector: Optional[AppearanceSelector] = None
        # How much of the note's discovery pulse is left, and whether
        # it has been given yet.
        self._note_pulse = 0.0
        self._note_pulse_given = False
        # The appearance being replayed, and the one that was being
        # worn before the replay began.
        self._replay_mode: Optional[str] = None
        self._replay_from: Optional[str] = None
        # Whether the Final Transmission is being replayed on its own,
        # rather than being the encounter's reward.
        self._alien_replay = False
        # The voices the encounter speaks with, made when they are
        # first wanted.
        self._encounter_voices: dict[str, Voice] = {}
        self._puzzle_lighting = RuneLighting()
        # The hint that draws the eye to ColdSkul's rune, for a player
        # who has not found it yet.
        self._cold_hint = ColdSkulHint(COLD_SKUL.initiator)
        self._rune_sounds = RuneSounds(self)
        self._rune_sounds_enabled = bool(rune_sounds_enabled)
        self._rune_sounds_level = str(rune_sounds_level or "medium")
        self._apply_rune_sound_settings()
        self._on_puzzle_changed = on_puzzle_changed
        # The rune the pointer is holding down, if it is holding one.
        self._rune_press: Optional[str] = None
        self._rune_origin: Optional[QPoint] = None
        # How long the window has been open, for the light's shimmer.
        self._puzzle_elapsed = 0.0
        # The silhouette the runes' light is kept inside, and the scale
        # it was built for.
        self._puzzle_clip_region = None
        self._puzzle_clip_scale = 0.0
        # The FFmpeg the user chose for recording, and the way to tell
        # the application that it has changed.
        self._ffmpeg_path = str(ffmpeg_path or "")
        self._on_ffmpeg_changed = on_ffmpeg_changed
        # How the demos are framed, and the way to tell the
        # application that it has changed.
        self._framing = str(framing or DEFAULT_FRAMING)
        self._on_framing_changed = on_framing_changed

        self._geometry: Optional[SkullGeometry] = None
        self._renderer: Optional[SkullRenderer] = None
        self._overlay: Optional[SkullDebugOverlay] = None
        self._mask_region: Optional[QRegion] = None

        self._scale_factor = 1.0
        self._debug_enabled = False
        self._drag_origin: Optional[QPoint] = None
        self._mouse_pos: Optional[tuple[float, float]] = None
        self._hovered: Optional[str] = None

        # Control interaction state.
        self._pressed: Optional[str] = None
        self._drag_mode: Optional[str] = None
        self._volume_anchor: tuple[QPoint, int] = (QPoint(), 0)
        self._seek_fraction = 0.0

        # Playback state.
        self._play_state = "stopped"
        self._position = 0.0
        self._duration = 0.0
        self._seek_dirty = False

        # The scrolling title, in source-image pixels along the curve.
        self._marquee_text = ""
        self._marquee_offset = 0.0
        self._marquee_anchor = 0.0
        # The curve and the strip it rides in, by scale. They do not
        # change while the title scrolls.
        self._marquee_cache: dict[float, tuple] = {}
        # The S's readouts, drawn into a layer that is only redrawn
        # when the text itself changes.
        #
        # The clock is part of the key, so the cache would otherwise
        # grow by an entry every second and never stop - and every
        # entry holds a picture. Only the last few are kept.
        self._readout_cache: dict[tuple, tuple[QPixmap, QPointF]] = {}

        self._playlist_window: Optional[PlaylistWindow] = None
        # Asked before the window closes, so that closing it can mean
        # "put the player away in the tray" rather than "shut down".
        self._close_handler = None
        # Whether the player stays above ordinary windows.
        self._always_on_top = False

        # The Awakened Relic: the skull's posture while the music plays.
        self._relic = AwakenedState(self._options)
        # The bronze heart in the nasal cavity. It keeps its own state,
        # but it is driven from the relic's timer, so there is only
        # ever one animation loop.
        self._heart = heart.HeartState()
        # The forward pitch: the head's movement while the music plays.
        # The pitch itself is worked out from the relic's value, and
        # kept until it changes.
        self._pitch: Optional[Pitch] = None
        self._pitch_level: Optional[float] = None
        self._pitch_size: tuple[int, int] = (0, 0)
        # The picture is drawn into this and then warped, when the head
        # is pitched. It is kept, so that a frame does not have to make
        # one.
        self._frame: Optional[QImage] = None
        # The finished picture, the one the window shows. The recording
        # takes this rather than the window, so that what is recorded
        # is what was painted - and the window is not painted a second
        # time to get it.
        self._picture: Optional[QImage] = None
        # The recorder, and the small label that says a recording is
        # running. Both are only there while a recording is.
        self._recorder = DemoRecorder(
            self._engine,
            ffmpeg_path=self._ffmpeg_path,
            framing=framing_by_name(self._framing),
        )
        self._indicator: Optional[RecordingIndicator] = None
        self._relic_timer = QTimer(self)
        self._relic_timer.setInterval(16)
        self._relic_timer.timeout.connect(self._on_relic_tick)
        # How long "stopped" has to last before the relic sleeps.
        self._sleep_timer = QTimer(self)
        self._sleep_timer.setSingleShot(True)
        self._sleep_timer.setInterval(180)
        self._sleep_timer.timeout.connect(self._on_relic_sleep)

        # The spectrum that lights the S, and the level that lights the
        # eyes. The analyser taps the decoded stream, so the display
        # follows the music rather than a synthesised pattern.
        self._spectrum: list[float] = []
        self._spectrum_left: list[float] = []
        self._spectrum_right: list[float] = []
        self._level = 0.0
        self._channels: list[float] = []
        # When the music last asked for a redraw, and when the title
        # last moved. Both are times, not counts: the title scrolls at
        # the same speed whatever is asking for the redraw.
        self._spectrum_at = 0.0
        self._marquee_moved_at = time.monotonic()
        # Where the music is now compared with where it has been, in
        # ``[-1, 1]``: negative when the music has fallen, positive
        # when it has risen.
        #
        # This is the breath, and it is measured against the music
        # itself rather than against an absolute level, so the relic
        # answers the shape of the music and not how loud the
        # recording happens to be.
        self._pulse = 0.0
        # The music's own energy, followed rather than snapped to, and
        # the slow average it is compared with.
        self._pulse_level = 0.0
        self._pulse_average = 0.0
        self._pulse_started = False
        self._pulse_at = time.monotonic()
        # The analyser belongs to the player and is shared with the
        # conventional interface: a QMediaPlayer has one audio buffer
        # output and no more, so an analyser of this window's own would
        # take the tap on the decoded stream away from that one - and
        # taking it away again when this window was destroyed is what
        # left the relic's music lighting dead after a switch.
        self._analyzer = self._engine.analyzer()
        self._analyzer.spectrum_changed.connect(self._on_spectrum)
        self._analyzer.spectrum_channels_changed.connect(
            self._on_channel_spectra
        )
        self._analyzer.level_changed.connect(self._on_level)
        self._analyzer.raw_level_changed.connect(self._on_raw_level)
        self._analyzer.channel_levels_changed.connect(self._on_channel_levels)

        self.setWindowTitle("OldSkul Player - Skull Relic")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)

        # The look the relic is wearing, and the cinematic that changes
        # it.  The cinematic is told about the player's own commands,
        # so that it can step aside when the player wants something
        # else.
        self._relic_mode = STANDARD
        self._palette = palette_for(STANDARD)
        self._palette_step = -1
        # The sound the running awakening is making, so that a cut
        # short soundtrack can be found again.
        self._cinematic_soundtrack: Optional[str] = None
        self._cinematic = AwakeningCinematic(self._engine, self)
        self._cinematic.completed.connect(self._on_awakening_completed)
        # A cancelled awakening that was a replay puts the relic back
        # the way it was.
        self._cinematic.cancelled.connect(self._on_cinematic_cancelled)
        # What the cinematic does to the music and to the soundtrack is
        # told to the recorder, so that a recording made across an
        # awakening has the same sound in it as the awakening did.
        self._cinematic.music_fading_out.connect(self._on_music_fading)
        self._cinematic.music_paused.connect(self._on_music_paused)
        self._cinematic.music_fade_abandoned.connect(
            self._on_cinematic_fade_abandoned
        )
        self._cinematic.music_resumed.connect(self._on_music_resumed)
        self._cinematic.soundtrack_started.connect(self._on_cinematic_soundtrack)
        self._cinematic.soundtrack_stopped.connect(
            self._on_cinematic_soundtrack_stopped
        )
        self._engine.command_issued.connect(self._on_playback_command)

        self._load_artwork()
        self._build_shortcuts()
        self._wire_engine()

        # The seek bar follows playback, but there is no need to redraw
        # for every position tick. The marquee scrolls, so the window
        # is repainted while there is something to scroll.
        self._tick = QTimer(self)
        self._tick.setInterval(40)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start()

    # ---- Construction ----------------------------------------------------

    def _load_artwork(self) -> None:
        """Load the artwork and layout, or leave the window unusable.

        A failure here is not fatal: the caller checks
        :meth:`is_ready` and falls back to the conventional interface.
        """
        try:
            image = assets.load_base_image()
            geometry = assets.load_layout()
            geometry.validate_against_artwork(image.width(), image.height())
        except SkullGeometryError as exc:
            logger.error("Skull Relic artwork/geometry unavailable: %s", exc)
            self._load_error = str(exc)
            return

        self._load_error = None
        self._geometry = geometry
        self._artwork = SkullArtwork(image, geometry)
        self._renderer = SkullRenderer(self._artwork)
        self._overlay = SkullDebugOverlay(geometry, self._renderer)
        # The runes' light is shaped from the artwork's own engraving,
        # so the window has to be given the picture.
        self._puzzle_lighting.set_artwork(image)

        width, height = geometry.window_size_for(self._scale_factor)
        self.resize(width, height)
        self._apply_mask()

    def is_ready(self) -> bool:
        """Whether the skull interface can be shown."""
        return self._geometry is not None and self._renderer is not None

    def load_error(self) -> str:
        """Why the skull interface is unavailable, if it is."""
        return getattr(self, "_load_error", "") or ""

    def _build_shortcuts(self) -> None:
        """Window-level shortcuts.

        The keys are the ones the conventional interface answers to,
        so that the player feels like the same program whichever
        interface is up.  ``Ctrl+J`` opens the Awakened Relic's live
        controls here: the Skull has no visualiser to show and hide,
        and the relic is the thing worth adjusting.
        """
        install_shortcuts(
            self,
            {
                "Ctrl+L": self.toggle_playlist,
                "Ctrl+J": self._on_relic_shortcut,
                "Ctrl+Shift+F12": self._on_developer_shortcut,
                "Ctrl+M": self._on_mute_shortcut,
                "Ctrl+Left": self._on_previous_shortcut,
                "Ctrl+Right": self._on_next_shortcut,
                "Ctrl+S": self._on_shuffle_shortcut,
                "Ctrl+R": self._on_repeat_shortcut,
                "Ctrl+D": self._on_toggle_favorite_shortcut,
                "Ctrl+Return": self._on_play_collection_shortcut,
                "Space": self._on_space,
                "Left": lambda: self._on_seek_shortcut(-SEEK_STEP),
                "Right": lambda: self._on_seek_shortcut(SEEK_STEP),
                "Up": lambda: self._on_volume_shortcut(VOLUME_STEP),
                "Down": lambda: self._on_volume_shortcut(-VOLUME_STEP),
            },
        )

    def _on_developer_shortcut(self) -> None:
        """The developer's panel.

        The key opens it whenever the Skull Relic window has the
        focus: there is no environment variable to set, nothing to
        write down and nothing to install.  Nothing in the ordinary
        interface says that the key is there, and no menu offers it.
        """
        self._show_the_developer_panel()

    def _show_the_developer_panel(self) -> None:
        """Open the developer's panel."""
        from .developer_panel import DeveloperPanel

        if self._developer_panel is None:
            self._developer_panel = DeveloperPanel(
                self,
                self.developer_tools(),
                self._developer_settings_manager(),
                parent=self,
            )
        self._developer_panel.show_the_settings()
        self._developer_panel.show()
        self._developer_panel.raise_()
        self._developer_panel.activateWindow()

    def _apply_the_developer_settings(self) -> None:
        """Give the developer's settings to the game, if there are any."""
        manager = self._developer_settings
        if manager is None:
            return
        from .developer_panel import apply_all
        from .puzzle_dev import tools_for

        apply_all(self, tools_for(self._puzzle, self._encounter),
                  manager.settings)

    def _developer_settings_manager(self):
        """The developer's own settings, kept apart from the player's."""
        if self._developer_settings is not None:
            return self._developer_settings
        from oldskul.settings.developer import DeveloperSettingsManager

        manager = DeveloperSettingsManager()
        manager.load()
        self._developer_settings = manager
        return manager

    def _wire_engine(self) -> None:
        """Follow the engine's playback state."""
        self._engine.position_changed.connect(self._on_position)
        self._engine.duration_changed.connect(self._on_duration)
        self._engine.state_changed.connect(self._on_state)
        self._engine.track_changed.connect(self._on_track_changed)
        self._sync_engine_state()
        # The heart shows the current track's marking, so it has to be
        # told what that marking is - including for a track that was
        # already loaded when the window was made.
        self._refresh_heart_favorite()

    def _sync_engine_state(self) -> None:
        """Adopt the engine's playback state.

        The window is created when the player switches to this
        presentation, which can happen while a track is already loaded
        and playing. The engine's signals have already fired by then,
        so the window has to ask for the state rather than wait to be
        told it - otherwise it believes there is no track, and the seek
        bar refuses to move.
        """
        self._duration = _seconds(self._engine.duration())
        self._position = _seconds(self._engine.position())
        self._play_state = self._engine.playback_state()
        self._seek_dirty = True
        # The state is not only a label: it decides the relic's
        # posture, and the signals that would have said so have
        # already fired.  A relic that was awake when the player went
        # back to the conventional interface has to be awake when they
        # come back - and awake *now*, rather than waking up all over
        # again.
        if self._play_state == "playing":
            self.set_relic_awakened(1.0)

    # ---- The favourites ----------------------------------------------------

    def _on_track_changed(self, track) -> None:
        """A different track is loaded.

        The heart stands for the track that is playing, so the gem has
        to show *that* track's marking and not the last one's.
        """
        self._refresh_heart_favorite()

    def _refresh_heart_favorite(self, pulse: bool = False) -> None:
        """Show the heart the current track's marking.

        With no track loaded there is nothing to be a favourite of, so
        the heart is unmarked.
        """
        track = self._engine.current_track()
        favorite = False
        if track is not None and self._favorites is not None:
            favorite = self._favorites.is_favorite(track.path)
        self._heart.set_favorite(favorite, pulse=pulse)
        self.update()

    def _toggle_current_favorite(self) -> bool:
        """Mark the current track as a favourite, or unmark it.

        Says whether it is a favourite afterwards.  With no track
        loaded there is nothing to mark, so the click does nothing -
        which is better than marking a track that is not there.
        """
        track = self._engine.current_track()
        if track is None:
            return False
        if self._favorites is None:
            # No collection to keep it in: the heart keeps its own
            # marking, which is how it worked before the favourites
            # were saved.
            return self._heart.toggle()
        favorite = self._favorites.toggle(
            track.path, track.title or track.path.stem, track.artist
        )
        self._heart.set_favorite(favorite, pulse=True)
        return favorite

    def is_current_favorite(self) -> bool:
        """Whether the track that is playing is a favourite."""
        track = self._engine.current_track()
        if track is None or self._favorites is None:
            return False
        return self._favorites.is_favorite(track.path)

    # ---- Geometry --------------------------------------------------------

    def geometry_(self) -> Optional[SkullGeometry]:
        """The parsed layout."""
        return self._geometry

    def scale_factor(self) -> float:
        """The current preset scale (1.0 == the default width)."""
        return self._scale_factor

    def _art_scale(self) -> float:
        """Source-image pixels to window pixels."""
        if self._geometry is None:
            return 1.0
        return self._geometry.scale_for_width(self.width())

    def _apply_mask(self) -> None:
        """Give the window the artwork's silhouette as its hit area."""
        if self._geometry is None or self._renderer is None:
            return
        try:
            region = assets.artwork_silhouette_region(
                self._geometry.alpha_threshold
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Could not build the skull silhouette: %s", exc)
            return
        scale = self._art_scale()
        transform = QTransform()
        transform.scale(scale, scale)
        self._mask_region = transform.map(region)
        # The head's movement carries the silhouette with it: the window
        # is only as big as the skull it is showing.
        pitch = self._pitch
        if pitch is not None and not pitch.is_identity():
            self._mask_region = pitch.map_region(self._mask_region)
        self.setMask(self._mask_region)

    def set_scale_factor(self, factor: float) -> None:
        """Apply one of the preset scales."""
        if self._geometry is None:
            return
        if factor not in self._geometry.scales:
            logger.warning(
                "Scale %g is not one of the configured presets %s",
                factor,
                self._geometry.scales,
            )
            return
        self._scale_factor = factor
        width, height = self._geometry.window_size_for(factor)
        self.resize(width, height)
        self._apply_mask()
        self.update()

    # ---- Engine events ---------------------------------------------------

    def _on_position(self, seconds: float) -> None:
        self._position = seconds
        self._seek_dirty = True

    def _on_duration(self, seconds: float) -> None:
        self._duration = seconds
        self._seek_dirty = True

    def _on_state(self, state: str) -> None:
        self._play_state = state
        # The transport state, not the button, decides the posture:
        # playing wakes the relic and pausing holds it awake.
        if state == "playing":
            self._sleep_timer.stop()
            self._set_relic_awake(True)
        elif state == "stopped":
            # Loading the next track passes through "stopped" for a
            # moment, so the relic only goes back to sleep if it is
            # still stopped a moment later. An automatic next track
            # therefore never makes the skull nod again.
            self._sleep_timer.start()
        self.update()

    # ---- The Awakened Relic ----------------------------------------------

    def pitch_angle(self) -> float:
        """How far the head is down, in degrees.

        The pitch follows the head's own clock, which is slower than
        the light's: the head comes down as the relic wakes and comes
        back up as it sleeps. It stays down for as long as the relic is
        awake - it is a posture, not a nod - but it takes its time
        getting there.
        """
        angle = self._relic.pose_eased() * self._relic.options.pitch
        # The transmission has one deliberate movement in it: the head
        # comes forward for the first deep note and settles back.
        angle += self._final.pitch()
        # And the encounter dips the head when it acknowledges an
        # answer, between the rounds.
        return angle + self._encounter.pitch()

    def _current_pitch(self) -> Pitch:
        """The pitch the picture is drawn with.

        The angle is quantised, because the window's hit area is
        warped with it and that is not cheap enough to do every frame.
        """
        angle = self.pitch_angle()
        level = int(round(angle / PITCH_STEP)) * PITCH_STEP
        size = (self.width(), self.height())
        if (
            self._pitch is not None
            and self._pitch_level == level
            and self._pitch_size == size
        ):
            return self._pitch
        self._pitch_level = level
        self._pitch_size = size
        self._pitch = Pitch(
            float(size[0]),
            float(size[1]),
            self._eye_line(),
            self._brow_line(),
            level,
        )
        # The window's hit area follows the head, so it has to be
        # rebuilt when the head moves - and when the head comes back
        # up, the hit area has to come back with it.
        self._apply_mask()
        return self._pitch

    def _eye_line(self) -> float:
        """Where the head turns on: the line of the eyes."""
        if self._geometry is None:
            return self.height() / 2.0
        box = self._geometry.regions["eye_left_mask"].bounding_box()
        return box[1] * self._art_scale()

    def _brow_line(self) -> float:
        """Where the brow's ridge is, in the window's pixels.

        The ridge is the part of the face that stands proud of it, and
        it is what comes down over the socket when the head lowers.
        """
        if self._geometry is None:
            return self.height() * 0.25
        box = self._geometry.regions["brow_left"].bounding_box()
        return box[1] * self._art_scale()

    def _unpitch(self, x: float, y: float) -> tuple[float, float]:
        """A point on the screen, taken back to where it was drawn."""
        pitch = self._pitch
        if pitch is None or pitch.is_identity():
            return x, y
        return pitch.inverse(x, y)

    def _on_relic_sleep(self) -> None:
        """The music really has stopped; put the relic back to sleep."""
        self._set_relic_awake(False)

    def _set_relic_awake(self, awake: bool) -> None:
        """Ask the relic to wake up or go back to sleep."""
        self._relic.set_awake(awake)
        self._start_animator()

    def _start_animator(self) -> None:
        """Make sure the animation timer is running.

        The relic and the heart share one clock, so that there is only
        ever one animation loop.
        """
        if self._relic_timer.isActive():
            return
        self._relic_timer.start()

    def _on_relic_tick(self) -> None:
        """Move the awakening along, and stop when it has settled."""
        seconds = self._relic_timer.interval() / 1000.0
        self._relic.update(seconds)
        self._heart.update(seconds)
        self.update()
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            # A recording needs pictures even when nothing is moving,
            # so the window keeps painting for as long as one is
            # running.
            #
            # A window that is not on the screen is not painted at
            # all, though: the pictures a recording is made of come
            # from the paint event, and there is no paint event for a
            # hidden window.  So when the skull is hidden, the
            # picture is drawn here instead and handed to the
            # recorder - the same picture, drawn the same way, and
            # the recording keeps working with the skull in the tray.
            if not self.isVisible():
                self._capture_picture(self._render_picture())
            return
        # The head settles after the light does, and the heart has an
        # emergence of its own, so the timer runs until all of them
        # have come to rest.
        if self._relic.settled() and self._heart.settled():
            self._relic_timer.stop()

    def relic_awakened(self) -> float:
        """How awakened the relic is, from 0 (dormant) to 1."""
        return self._relic.eased()

    def set_relic_awakened(self, value: float) -> None:
        """Put the relic in a given state straight away."""
        self._relic.set_awake(value > 0.5)
        self._relic.update(10.0)
        self.update()

    def _on_spectrum(self, bins: list) -> None:
        """New spectrum data; the S lights up with it."""
        self._spectrum = list(bins)
        self._spectrum_at = time.monotonic()
        # The title scrolls with the music's own tick. The idle tick
        # used to scroll it as well, and the two together meant the
        # window was redrawn about forty times a second when the music
        # was already asking for thirty of them.
        if self._marquee_text:
            self._advance_marquee()
        self.update()

    def _on_channel_spectra(self, left: list, right: list) -> None:
        """The two channels' own spectra, for the two eyes.

        Each eye follows its own channel, so a track that is loud on
        the left and bright on the right shows the two differently. A
        mono source gives the second eye nothing of its own, and it
        falls back to the combined spectrum rather than being given a
        difference it does not have.
        """
        self._spectrum_left = list(left)
        self._spectrum_right = list(right)
        self.update()

    def _on_level(self, level: float) -> None:
        """New loudness; the eyes glow with it."""
        self._level = max(0.0, min(1.0, float(level)))
        self.update()

    def _on_channel_levels(self, levels: list) -> None:
        """New per-channel levels; the S's meter reads them."""
        self._channels = [max(0.0, min(1.0, float(v))) for v in levels]
        self.update()

    def _on_raw_level(self, level: float) -> None:
        """The music's own energy; the bronze breathes with it.

        The energy is followed rather than snapped to: it takes a beat
        up quickly and lets go of one slowly, so a transient lifts the
        bronze and does not leave it flickering.

        The breath is that energy measured against itself - where the
        music is now compared with the level it has been keeping over
        the last few seconds. That is what makes it a breath and not a
        brightness: the relic swells and sinks around a resting point,
        so turning the strength up makes the movement bigger and
        leaves the resting brightness where it was.

        A sensitivity of zero means no reaction at all: the bronze
        holds its awakened baseline whatever the music is doing.
        """
        target = max(0.0, min(1.0, float(level)))
        sensitivity = max(0.0, min(1.0, self._relic.options.sensitivity))
        if sensitivity <= 0.002:
            if self._pulse != 0.0:
                self._pulse = 0.0
                self._pulse_level = 0.0
                self._pulse_average = 0.0
                self._pulse_started = False
                self.update()
            return

        now = time.monotonic()
        elapsed = max(0.0, now - self._pulse_at)
        self._pulse_at = now

        if not self._pulse_started:
            # The first time the music is heard, the average is the
            # music: there is nothing yet for the breath to be
            # measured against, and starting from silence would put
            # the bronze at the end of its travel until the average
            # caught up.
            self._pulse_level = target
            self._pulse_average = target
            self._pulse_started = True
        else:
            attack = 0.10 + 0.40 * sensitivity
            release = 0.02 + 0.10 * sensitivity
            share = attack if target > self._pulse_level else release
            self._pulse_level += (target - self._pulse_level) * share
            self._pulse_average += (
                self._pulse_level - self._pulse_average
            ) * (1.0 - math.exp(-elapsed / PULSE_AVERAGE_TIME))

        # The deviation from the music's own average, and how much of
        # the travel it is worth. A higher sensitivity means less
        # movement is needed for the whole breath, so the relic follows
        # the music more closely.
        span = PULSE_SPAN * (1.5 - sensitivity)
        deviation = (self._pulse_level - self._pulse_average) / span
        self._pulse += (deviation - self._pulse) * 0.35
        self._pulse = max(-1.0, min(1.0, self._pulse))
        self.update()

    def pulse(self) -> float:
        """The breath, in ``[-1, 1]``.

        Zero is the bronze at its resting brightness, positive is the
        music risen above where it has been and negative is the music
        fallen below it.
        """
        return self._pulse

    def set_channel_levels(self, levels) -> None:
        """Show given channel levels, rather than the live ones."""
        self._channels = [max(0.0, min(1.0, float(v))) for v in levels]
        self.update()

    def set_spectrum(self, bins) -> None:
        """Show a given spectrum, rather than the live one.

        Used by the capture script, so a screenshot can show the
        display without the music playing.
        """
        self._spectrum = list(bins)
        self.update()

    def set_channel_spectra(self, left, right) -> None:
        """Show given per-channel spectra, rather than the live ones.

        Used by the capture script and the tests, so that a screenshot
        can show the two eyes showing different music without a stereo
        track playing.
        """
        self._spectrum_left = list(left)
        self._spectrum_right = list(right)
        self.update()

    def set_level(self, level: float) -> None:
        """Show a given loudness, rather than the live one."""
        self._level = max(0.0, min(1.0, float(level)))
        self.update()

    def _on_tick(self) -> None:
        """Redraw only when something worth showing has changed."""
        dirty = self._seek_dirty
        self._seek_dirty = False
        if self._marquee_text and not self._music_is_driving():
            # The music is not asking for a redraw, so the title scrolls
            # here instead. While it is playing, its own tick scrolls
            # the title and redraws the window once for both.
            self._advance_marquee()
            dirty = True
        # The ritual has its own clock, which runs whether the music is
        # playing or not: a ritual is played with the music stopped as
        # happily as with it playing.
        if self._advance_puzzle(self._tick.interval() / 1000.0):
            dirty = True
        # The note's discovery pulse is counted down here.
        if self._note_pulse > 0.0:
            self._note_pulse = max(
                0.0, self._note_pulse - self._tick.interval() / 1000.0
            )
            dirty = True
        if dirty:
            self.update()
        self._watch_recording()

    def _music_is_driving(self) -> bool:
        """Whether the music asked for a redraw very recently.

        The analyser looks at the music about thirty times a second,
        and the window is redrawn when it does. The title scrolls with
        that same redraw, so the idle tick only has to scroll the title
        when the music has stopped asking.
        """
        return (time.monotonic() - self._spectrum_at) < SPECTRUM_FRESHNESS

    def _advance_marquee(self) -> None:
        """Scroll the title along the curve."""
        # The scroll is timed rather than counted, so the title moves
        # at the same speed whether it is moved by the music's tick or
        # by the idle tick that keeps it moving when the music has
        # stopped.
        now = time.monotonic()
        elapsed = now - self._marquee_moved_at
        self._marquee_moved_at = now
        self._marquee_offset += MARQUEE_SPEED * elapsed
        # The path length is in source pixels too, so the scroll speed
        # does not change when the window is resized. The scroll is
        # cyclic, so the phase is kept relative to where the title
        # entered the socket.
        period = self._marquee_period()
        if period > 0:
            anchor = self._marquee_anchor
            self._marquee_offset = anchor + (self._marquee_offset - anchor) % period

    def _marquee_period(self) -> float:
        """How far the title travels before it repeats, in source pixels."""
        if not self._marquee_text or self._geometry is None:
            return 0.0
        scale = self._art_scale()
        if scale <= 0:
            return 0.0
        font = self._marquee_font(scale)
        advance = QFontMetricsF(font).horizontalAdvance(self._marquee_text)
        advance += font.pixelSize() * MARQUEE_GAP_FACTOR
        return advance / scale

    def _on_space(self) -> None:
        """Space toggles playback."""
        if self._engine.current_track() is not None:
            self._engine.toggle()

    # ---- The keys --------------------------------------------------------

    def _on_mute_shortcut(self) -> None:
        """Ctrl+M mutes the music, or takes the mute off."""
        toggle_mute(self._engine)
        self.update()
        self.session_changed.emit()

    def _on_relic_shortcut(self) -> None:
        """Ctrl+J opens the Awakened Relic's live controls, or closes them.

        The Skull has no visualiser to show and hide, so the key that
        opens one in the conventional interface opens the relic's own
        controls here.
        """
        self.toggle_relic_options()

    def _on_next_shortcut(self) -> None:
        """Ctrl+Right moves on to the next track."""
        if not self._playlist.tracks:
            return
        if self._engine.next_track(self._playlist) is not None:
            self.session_changed.emit()

    def _on_previous_shortcut(self) -> None:
        """Ctrl+Left goes back to the track before this one."""
        if not self._playlist.tracks:
            return
        if self._engine.previous_track(self._playlist) is not None:
            self.session_changed.emit()

    def _on_shuffle_shortcut(self) -> None:
        """Ctrl+S turns the shuffle on, or off."""
        toggle_shuffle(self._playlist)
        self.update()
        self.session_changed.emit()

    def _on_repeat_shortcut(self) -> None:
        """Ctrl+R cycles the repeat mode: off, all, one, off."""
        self._cycle_repeat()

    def _on_seek_shortcut(self, delta: int) -> None:
        """The left and right arrows seek."""
        seek_relative(self._engine, delta)
        self._seek_dirty = True
        self.update()

    def _on_volume_shortcut(self, delta: int) -> None:
        """The up and down arrows move the volume."""
        change_volume(self._engine, delta)
        self.update()
        self.session_changed.emit()

    # ---- Playback state --------------------------------------------------

    def seek_fraction(self) -> float:
        """How far through the track playback is, 0..1."""
        if self._duration <= 0:
            return 0.0
        return max(0.0, min(1.0, self._position / self._duration))

    def can_seek(self) -> bool:
        """Whether the track has a known duration to seek within."""
        return self._duration > 0 and self._engine.current_track() is not None

    def shows_play_glyph(self) -> bool:
        """Whether the play/pause socket shows a play triangle.

        The artwork bakes in a pause symbol, which is what you want
        while the music is playing.
        """
        return self._play_state != "playing"

    def shuffle_active(self) -> bool:
        return bool(self._playlist.shuffle)

    def repeat_active(self) -> bool:
        return self._playlist.loop_mode != LoopMode.OFF

    def repeat_mode(self) -> LoopMode:
        return self._playlist.loop_mode

    def volume_level(self) -> float:
        """The volume the player chose, 0..1.

        This is the *listening* level and not the level coming out of
        the speakers, so that a cinematic fading the music out does not
        make the dial move.
        """
        return self._engine.listening_level() / 100.0

    # ---- Interaction -----------------------------------------------------

    def _region_at(self, pos: QPoint):
        """The region under a window-space point.

        The point is taken back through the pitch first, so that a
        click lands on the control the user aimed at and not on the
        one that would have been there before the head came down.
        """
        if self._geometry is None:
            return None
        scale = self._art_scale()
        x, y = self._unpitch(float(pos.x()), float(pos.y()))
        sx, sy = self._geometry.window_to_source(x, y, scale)
        return self._geometry.region_at(sx, sy, scale)

    def _source_pos(self, pos: QPoint) -> tuple[float, float]:
        x, y = self._unpitch(float(pos.x()), float(pos.y()))
        return self._geometry.window_to_source(x, y, self._art_scale())

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return

        # A rune takes the press.  The ritual is played by touching the
        # engraving, and holding the rune that starts one is what sets
        # it off.  The press does not stop the window being dragged
        # from the same place: if the pointer moves, it was a drag and
        # not a press on a rune.
        rune_id = self._rune_at(event.position().toPoint())
        if rune_id is not None:
            self._rune_press = rune_id
            self._rune_origin = event.globalPosition().toPoint()
            self._puzzle.hold_start(rune_id)
            self._play_rune_note(rune_id)
            self._start_animator()

        # The note on the forehead.
        #
        # **Before anything has been found it is only artwork**: there
        # is no light on it, the pointer over it is an ordinary
        # pointer, and a click on it does nothing at all.
        #
        # **Once something has been found it is a control**: the
        # pointer over it is a hand, and a click on it opens the
        # selector.
        #
        # The press is *not* taken from the forehead's drag: a press
        # on the note that moves is a drag of the window, as it has
        # always been - the note is in the middle of the forehead,
        # which is where the window is grabbed from - and only a press
        # that stays put is a click.
        if self._note_at(event.position().toPoint()):
            self._note_press = True
            self._note_origin = event.globalPosition().toPoint()

        region = self._region_at(event.position().toPoint())
        if region is not None and region.role == ROLE_DRAG:
            self._drag_mode = "window"
            self._drag_origin = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()
            return

        if region is not None and region.role == ROLE_CONTROL:
            self._pressed = region.id
            self._drag_mode = region.id
            if region.id == "control_volume":
                self._volume_anchor = (
                    event.globalPosition().toPoint(),
                    self._engine.listening_level(),
                )
            elif region.id == "control_seek":
                self._seek_fraction = self._seek_fraction_at(
                    self._source_pos(event.position().toPoint())[0]
                )
                self._apply_seek()
            event.accept()
            return

        # The heart is not a control region, so it is tested on its own
        # - and only once the pointer is not over something else.
        if self._heart_at(event.position().toPoint()):
            self._toggle_current_favorite()
            # The marking is animated - the gem changes colour and the
            # light pulses - so the clock has to be running for the
            # click to be seen.  Without this the heart would keep the
            # state it had, and turning it off would not put it back.
            self._start_animator()
            self.update()
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt API)
        position = event.position()
        self._mouse_pos = (position.x(), position.y())

        if self._drag_mode == "window" and self._drag_origin is not None:
            target = event.globalPosition().toPoint() - self._drag_origin
            self.move(target)
            event.accept()
            return

        if self._drag_mode == "control_volume":
            # The dial reads downwards - its gauge fills from the top
            # down - so dragging down raises the volume. Sliding to the
            # right does the same, and sliding left lowers it.
            position = event.globalPosition().toPoint()
            anchor = self._volume_anchor[0]
            delta = (
                position.y() - anchor.y() + position.x() - anchor.x()
            )
            self._set_volume(
                self._volume_anchor[1] + int(delta * VOLUME_PER_PIXEL)
            )
            event.accept()
            return

        if self._drag_mode == "control_seek":
            self._seek_fraction = self._seek_fraction_at(
                self._source_pos(position.toPoint())[0]
            )
            self._apply_seek()
            event.accept()
            return

        region = self._region_at(position.toPoint())
        new_hovered = region.id if region is not None else None
        heart_changed = self._update_heart_hover(position.toPoint())
        note_changed = self._update_note_hover(position.toPoint())
        # A rune that is being pressed is not a rune that is being
        # pointed at: if the pointer has moved, the player is dragging
        # the window and not touching a rune.
        if self._rune_press is not None:
            moved = event.globalPosition().toPoint() - self._rune_origin
            if (
                abs(moved.x()) > RUNE_DRAG_SLOP
                or abs(moved.y()) > RUNE_DRAG_SLOP
            ):
                self._release_rune()
        rune_id = self._rune_at(position.toPoint())
        rune_changed = self._puzzle_lighting.set_hover(rune_id)
        # A press on the note that moves is a drag of the window, and
        # not a click on the note.
        if self._note_press:
            moved = event.globalPosition().toPoint() - self._note_origin
            if (
                abs(moved.x()) > RUNE_DRAG_SLOP
                or abs(moved.y()) > RUNE_DRAG_SLOP
            ):
                self._note_press = False
        shape = self._cursor_shape(position.toPoint(), region, rune_id)
        if (
            new_hovered != self._hovered
            or heart_changed
            or rune_changed
            or note_changed
            or shape != self.cursor().shape()
        ):
            self._hovered = new_hovered
            self.setCursor(shape)
            self.update()
        super().mouseMoveEvent(event)

    def _cursor_shape(self, pos: QPoint, region, rune_id) -> Qt.CursorShape:
        """The pointer to show at this place.

        The note on the forehead is the one place with a pointer of
        its own: before anything has been found it is an ordinary
        pointer, because the note is only artwork, and afterwards it
        is a hand, because the note is a control.
        """
        if self._note_at(pos):
            if self._the_note_is_wanted():
                return Qt.PointingHandCursor
            return Qt.ArrowCursor
        if region is not None or self._heart.hovered() or rune_id:
            return Qt.PointingHandCursor
        return Qt.ArrowCursor

    def _release_rune(self, tapped: bool = False) -> None:
        """The pointer has come off a rune.

        A tap - a press that did not turn into a hold - is an answer.
        A hold is not: the controller has already had its say about
        what the hold meant, and the hold is not an answer.
        """
        rune_id = self._rune_press
        self._rune_press = None
        self._rune_origin = None
        if rune_id is None:
            return
        # Whether this was a tap and not a hold: the controller is
        # still holding the rune if the hold has not run its course.
        is_tap = tapped and self._puzzle.holding() == rune_id
        if is_tap:
            self._puzzle.press(rune_id)
        if tapped and not self._puzzle.is_busy() and not self._cinematic.is_busy():
            # The Third Encounter listens for its five notes, and only
            # when a ritual is not already under way: the two must not
            # be heard at the same time.
            self._encounter.press(rune_id)
        if is_tap:
            self._count_an_exploratory_click(rune_id)
        self._puzzle.hold_end(rune_id)

    def _count_an_exploratory_click(self, rune_id: str) -> None:
        """A tap on a rune, while nothing is going on.

        This is what the ColdSkul hint counts.  A tap on a jaw rune is
        the player exploring the relic, and after a few of them the
        relic points at the rune that starts the frost ritual.

        Nothing that is not the player's own exploring is counted: a
        ritual, the encounter, a cinematic and the final transmission
        all have the jaw to themselves, and the developer's tools are
        not a player.
        """
        if not hint_enabled():
            return
        if self._puzzle.is_busy() or self._encounter.is_busy():
            return
        if self._cinematic.is_busy() or self._final.is_busy():
            return
        if self._replay_mode is not None:
            return
        if self._puzzle.is_unlocked(COLD):
            return
        rune = by_id(rune_id)
        if rune is None or rune.kind != KIND_JAW:
            return
        if self._cold_hint.clicked():
            logger.info("The ColdSkul hint is being shown")
            self._start_animator()
            self.update()

    def _update_heart_hover(self, pos: QPoint) -> bool:
        """Has the pointer come to the cavity?

        The cavity and the heart are tested together, so that moving
        the pointer off the cavity and onto the heart it is hiding in
        does not flicker.

        Returns whether the hover state changed.
        """
        if self._geometry is None or self._drag_mode is not None:
            return False
        sx, sy = self._source_pos(pos)
        over = heart.over_heart_or_cavity(sx, sy, self._heart.emerge())
        if over == self._heart.hovered():
            return False
        self._heart.set_hovered(over)
        # The heart's emergence is driven from the relic's timer, so
        # that timer has to be running.
        self._start_animator()
        return True

    def _heart_at(self, pos: QPoint) -> bool:
        """Is the pointer over the heart, where it can be clicked?

        The heart has to be out of the cavity before it can be marked,
        and clicking it does not disturb its emergence.
        """
        if self._geometry is None or not self._heart.is_out():
            return False
        sx, sy = self._source_pos(pos)
        return heart.heart_contains(sx, sy, self._heart.emerge())

    def _update_note_hover(self, pos: QPoint) -> bool:
        """Is the pointer over the note on the forehead?

        Before anything has been found the note is not a control, and
        the pointer over it is an ordinary pointer: nothing is lit and
        the cursor does not change.

        Returns whether the hover state changed.
        """
        if not self._the_note_is_wanted():
            if self._note_hover:
                self._note_hover = False
                return True
            return False
        over = self._note_at(pos)
        if over == self._note_hover:
            return False
        self._note_hover = over
        return True

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """The pointer has left the skull: put the heart back in."""
        if self._heart.hovered():
            self._heart.set_hovered(False)
            self._start_animator()
            self.update()
        if self._note_hover:
            self._note_hover = False
            self.setCursor(Qt.ArrowCursor)
            self.update()
        if self._puzzle_lighting.set_hover(None):
            self.update()
        # The control the pointer was over is not under it any more.
        # Without this the glow stays on that control until the pointer
        # comes back and moves - and a recording, where the pointer
        # never moves, has it baked into every frame.
        if self._hovered is not None:
            self._hovered = None
            self.setCursor(Qt.ArrowCursor)
            self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt API)
        released = self._pressed
        self._pressed = None
        self._drag_mode = None
        self._drag_origin = None

        # A click on the note opens the selector.  The press has to
        # have been on the note, it must not have been dragged away,
        # the pointer must still be on it, and the note must be
        # wanted at all.
        on_the_note = self._note_press
        self._note_press = False
        self._note_origin = None
        if (
            on_the_note
            and self._the_note_is_wanted()
            and self._note_at(event.position().toPoint())
        ):
            self._open_the_appearance_selector()

        # A tap on a rune is an answer.  A hold has already been seen
        # by the controller, and is not an answer.
        self._release_rune(tapped=True)

        if released is not None:
            region = self._region_at(event.position().toPoint())
            # Only act if the pointer is still over the control it
            # pressed, so a drag away cancels the click.
            if region is not None and region.id == released:
                self._activate(released)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (Qt API)
        region = self._region_at(event.position().toPoint())
        if region is not None and region.id in (
            "control_volume",
            "control_mute",
        ):
            self._engine.set_muted(not self._engine.is_muted())
            self.update()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """The wheel over the volume dial changes the volume.

        The dial reads downwards, so the wheel follows the dial rather
        than the other way about: scrolling up lowers the volume.
        """
        region = self._region_at(event.position().toPoint())
        if region is not None and region.id == "control_volume":
            steps = -event.angleDelta().y() / 120.0
            self._set_volume(self._engine.listening_level() + int(steps * 5))
            event.accept()
            return
        super().wheelEvent(event)

    # ---- The hidden rituals -----------------------------------------------

    def puzzle_state(self) -> dict:
        """What the rituals remember, for the settings."""
        return {
            "coldskul_unlocked": self._puzzle.is_unlocked(COLD),
            "burnskul_unlocked": self._puzzle.is_unlocked(BURN),
            "alien_unlocked": self._alien_unlocked,
            "rune_sounds_enabled": self._rune_sounds_enabled,
            "rune_sounds_level": self._rune_sounds_level,
            "relic_mode": self._relic_mode,
        }

    def puzzle_unlocked(self, key: str) -> bool:
        """Whether a ritual has been found."""
        return self._puzzle.is_unlocked(key)

    def unlocked_puzzles(self) -> list[str]:
        """The rituals that have been found."""
        return [
            key for key in (COLD, BURN) if self._puzzle.is_unlocked(key)
        ]

    def replay_puzzle(self, key: str) -> bool:
        """Play a ritual again, from its first stage.

        The reward it gave is not taken away: a ritual that has been
        found stays found.
        """
        if not self._puzzle.start_puzzle(key):
            return False
        self._start_animator()
        self.update()
        return True

    def reset_puzzle_progress(self) -> None:
        """Forget every ritual, and put every light out.

        Everything the skull has taught goes: the two rituals, the
        conversation, and the looks they gave.  What the player has
        found is not kept - this is the way back to the beginning,
        and the player is asked before it happens.

        Nothing else is touched: the music, the playlists, the
        volume and the ordinary preferences are the player's, and they
        stay exactly where they were.
        """
        self._cancel_the_activity()
        self._puzzle.reset_progress()
        self._alien_unlocked = False
        self._alien_from = None
        # And the relic goes back to the look it had before any
        # ritual was found, because the modes went with the rituals.
        self.set_relic_mode(STANDARD)
        # The selector has nothing left to show but the standard
        # look, so it is closed.
        if self._appearance_selector is not None:
            self._appearance_selector.close()
        self._notify_puzzle_changed()
        self.update()

    def reset_puzzle_attempts(self) -> None:
        """Give up on any attempt, and clear the failure state.

        The attempts go: a ritual that was half done is not half done
        any more, and the conversation's mistakes are forgotten.  What
        has been found is **not** taken away, and neither is the look
        the relic is wearing.

        The music and the playback settings are not touched either.
        """
        self._cancel_the_activity()
        self._notify_puzzle_changed()
        self.update()

    def _cancel_the_activity(self) -> None:
        """Stop whatever is going on, and put the music back.

        A ritual, the conversation, an awakening and a replay are all
        stopped, and the music is given back the way it was found.
        """
        self._puzzle.cancel()
        if self._encounter.is_busy():
            self._encounter.cancel()
        self._final.cancel()
        # A replay that was under way is called off, and the look the
        # relic was wearing before it began is put back.  The replay
        # is forgotten before the cinematic is cancelled, so that the
        # cancellation does not do it twice.
        back, self._replay_from = self._replay_from, None
        self._replay_mode = None
        self._alien_replay = False
        self._cinematic.cancel()
        self._note_press = False
        if back is not None:
            self.set_relic_mode(back)

    def set_rune_sounds(self, enabled: bool, level: str) -> None:
        """Turn the runes' sounds on or off, and set how loud they are."""
        self._rune_sounds_enabled = bool(enabled)
        self._rune_sounds_level = str(level or "medium")
        self._apply_rune_sound_settings()
        self._notify_puzzle_changed()

    def puzzle_controller(self) -> PuzzleController:
        """The controller, for the developer tools."""
        return self._puzzle

    def developer_tools(self):
        """The developer's tools, for the developer's panel.

        The panel is the only door to them and it is opened by a key,
        so they are here whenever they are asked for.  The environment
        variable is how the *headless* tests ask for them, and nothing
        else: there is nothing to set before the player is started.
        """
        from .puzzle_dev import tools_for

        return tools_for(self._puzzle, self._encounter)

    # ---- The appearances --------------------------------------------------

    def appearances(self) -> list[str]:
        """The appearances that have been found.

        The standard look is always there; the others are only there
        once they have been earned.  Nothing that has not been found
        is listed, and nothing is said about it.
        """
        found = [STANDARD]
        if self._puzzle.is_unlocked(COLD):
            found.append(BLIZZARD)
        if self._puzzle.is_unlocked(BURN):
            found.append(INFERNO)
        if self._alien_unlocked:
            found.append(ALIEN)
        return found

    def activate_appearance(self, mode: str) -> bool:
        """Put the relic in an appearance, at once.

        Nothing is played: no awakening, no puzzle, and the music is
        not touched.  The look changes and that is all, and it is
        remembered for the next time the player is started.

        False when the appearance has not been found.
        """
        mode = str(mode or "")
        if mode != STANDARD and mode not in self.appearances():
            return False
        if self._replay_mode is not None:
            # Another appearance has been chosen while a replay was
            # under way: the replay is called off, and the look that
            # has just been chosen is the one that is wanted.
            self._cinematic.cancel()
        self.set_relic_mode(mode)
        return True

    def start_ritual(self, key: str) -> bool:
        """Play a ritual from its first stage.

        The reward a ritual gave is not taken away: a ritual that has
        been found stays found.
        """
        return self.replay_puzzle(key)

    def replay_awakening(self, mode: str) -> bool:
        """See an appearance's awakening again.

        The ritual is **not** played: the awakening is played on its
        own, so that the change can be seen again without the puzzle
        being in the way.  Nothing about the puzzle is touched - no
        sequence is made, no mistake is counted, and nothing that was
        found is taken away.

        False when the appearance has not been found, or when
        something else is already under way.
        """
        mode = str(mode or "")
        if mode == ALIEN:
            return self._replay_the_transmission()
        if mode not in (COLD, BURN):
            return False
        if not self._puzzle.is_unlocked(mode):
            return False
        if not self._nothing_is_under_way():
            return False
        soundtrack = soundtrack_path(mode)
        if soundtrack is None:
            logger.warning("There is no soundtrack for %r", mode)
            return False
        self._begin_a_replay(mode)
        self._cinematic.set_soundtrack_volume(self._effects_volume())
        if not self._cinematic.start(mode, soundtrack):
            self._end_a_replay()
            return False
        return True

    def _replay_the_transmission(self) -> bool:
        """See the Final Transmission again, on its own.

        The encounter is not played again: the transmission begins
        where the encounter would have begun it, and the music is
        faded out and brought back around it in the same way - the
        same envelope the other two awakenings have, and not a second
        fade controller.
        """
        if not self._alien_unlocked:
            return False
        if not self._nothing_is_under_way():
            return False
        from .rune_sounds import sample_file

        path = sample_file("final_transmission")
        if path is None:
            logger.warning("The final transmission is not there")
            return False
        self._begin_a_replay(ALIEN)
        # The transmission wears the alien look as it goes, and it
        # moves from the look the relic had before it.
        self._alien_from = palette_for(STANDARD)
        self._alien_replay = True
        playback = TransmissionPlayback(
            self._final, path, self._effects_volume()
        )
        if not self._cinematic.start_with(ALIEN, playback):
            self._end_a_replay()
            return False
        return True

    def _nothing_is_under_way(self) -> bool:
        """Whether nothing else is being played at the moment."""
        return not (
            self._puzzle.is_busy()
            or self._encounter.is_busy()
            or self._final.is_busy()
            or self._cinematic.is_busy()
        )

    def _begin_a_replay(self, mode: str) -> None:
        """Get ready to replay an awakening.

        The relic goes back to the look it had before any awakening,
        so that the change can be seen even when the appearance being
        replayed is the one it is already wearing.  The look it was
        wearing is kept, so that it can be put back if the replay is
        called off.
        """
        self._replay_mode = mode
        self._replay_from = self._relic_mode
        self._apply_the_mode(STANDARD)

    def _end_a_replay(self) -> None:
        """A replay has been called off: put the look back.

        Nothing is left half changed: the relic goes back to the look
        it was wearing before the replay began, and everything that
        was found is still found.
        """
        mode, self._replay_mode = self._replay_mode, None
        back, self._replay_from = self._replay_from, None
        self._alien_replay = False
        if mode is None or back is None:
            return
        self.set_relic_mode(back)

    def _on_cinematic_cancelled(self) -> None:
        """The cinematic has been called off.

        A replay that was called off puts the relic back the way it
        was: nothing is left half changed.
        """
        if self._replay_mode is None:
            return
        logger.info("The replay of %r is called off", self._replay_mode)
        self._end_a_replay()

    # ---- The note on the forehead -----------------------------------------

    def _the_note_is_wanted(self) -> bool:
        """Whether the note on the forehead does anything yet.

        Before anything has been found it is only artwork, and it
        must stay that way: no tooltip, no light, no cursor, no
        click, no hold, and nothing in any menu.
        """
        return (
            bool(self._puzzle.is_unlocked(COLD))
            or bool(self._puzzle.is_unlocked(BURN))
            or bool(self._alien_unlocked)
        )

    def _note_at(self, pos: QPoint) -> bool:
        """Is the pointer on the note engraved in the forehead?

        The point is taken back through the pitch and the scale, so
        that the note is found where the player aimed at it, at every
        size and in every posture.
        """
        if self._geometry is None:
            return False
        region = self._geometry.regions.get(NOTE_REGION)
        if region is None:
            return False
        sx, sy = self._source_pos(pos)
        return region.contains(sx, sy)

    def _open_the_appearance_selector(self) -> AppearanceSelector:
        """The note has been clicked: open the selector.

        There is only ever one of them: clicking the note again brings
        the one that is open to the front rather than making another.
        """
        if self._appearance_selector is not None:
            # There is only ever one of them.
            self._appearance_selector.raise_()
            self._appearance_selector.activateWindow()
            return self._appearance_selector
        selector = AppearanceSelector(self, self)
        selector.finished.connect(self._on_the_selector_finished)
        self._appearance_selector = selector
        selector.show()
        return selector

    def _on_the_selector_finished(self) -> None:
        """The selector has been closed."""
        self._appearance_selector = None

    def _pulse_the_note(self) -> None:
        """The relic has just changed into something new.

        The note on the forehead pulses once, so that the player who
        has just found something is shown that there is more to find.
        It is said once, and then never again.
        """
        if self._note_pulse_given:
            return
        self._note_pulse_given = True
        self._note_pulse = PULSE_SECONDS
        self._start_animator()
        self.update()

    # ---- What the controller asks for ---------------------------------------

    def _on_puzzle_flashes(self, flashes) -> None:
        """The controller has changed which runes are lit."""
        self.update()

    def _on_puzzle_tone(self, tone: str, purpose: str) -> None:
        """The controller wants a sound, and says what it is for.

        The reason is what decides the sound: the skull's
        demonstration is the shofar, a wrong answer is a damped knock,
        and the beginning and the end of a ritual are its chime.
        """
        puzzle = self._puzzle.puzzle()
        name = sound_for(purpose, tone, puzzle.key if puzzle is not None else None)
        if name:
            self._rune_sounds.play(name)

    def _play_rune_note(self, rune_id: str) -> None:
        """The sound of a rune being touched.

        The short bronze bell, at the note the rune holds.  It is made
        the moment the rune is touched, so that it answers at once -
        and nothing is stacked on it: there is no click underneath it
        and nothing on top of it.
        """
        name = sound_for(PURPOSE_NOTE, rune_id)
        if name:
            self._rune_sounds.play(name)

    def _on_rune_sound(self, name: str, volume: float) -> None:
        """A rune sound has been played.

        The recorder is told about it, so that the sound can be put
        into the recording at the moment it was heard - which is the
        moment the picture the player was looking at belongs to.
        """
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.add_event(name, volume)

    def _on_puzzle_stage(self, stage) -> None:
        """A stage of a ritual is done."""
        logger.info("The stage %r is done", stage.name)

    def _on_puzzle_complete(self, puzzle) -> None:
        """A ritual has been finished.

        It is remembered from now on, and the interface will offer it
        again - but only from now on.  Before it is found, nothing
        says that it is there.
        """
        logger.info("The ritual %r is complete", puzzle.name)
        self._puzzle.mark_unlocked(puzzle.key)
        self._notify_puzzle_changed()
        self._start_the_awakening(puzzle.key)

    def relic_mode(self) -> str:
        """The look the relic is wearing."""
        return self._relic_mode

    def set_relic_mode(self, mode: str) -> None:
        """Put the relic in a mode.

        An unknown mode is the standard look, so that a settings file
        edited by hand cannot leave the relic in a look of its own.
        """
        mode = str(mode or STANDARD)
        if mode not in PALETTES:
            mode = STANDARD
        self._apply_the_mode(mode)
        self._notify_puzzle_changed()
        self.update()

    def _apply_the_mode(self, mode: str) -> None:
        """Put the relic in a mode, without saying anything.

        The look is changed and the renderer is told, but nothing is
        written down.  A replay puts the relic back to the standard
        look while it runs, and that is not the player's choice and
        must not be remembered as one.
        """
        self._relic_mode = mode
        self._palette = palette_for(mode)
        self._palette_step = -1
        renderer = getattr(self, "_renderer", None)
        if renderer is not None:
            renderer.set_palette(self._palette)

    def _start_the_awakening(self, mode: str) -> None:
        """Run the awakening for a ritual that has been finished."""
        soundtrack = soundtrack_path(mode)
        if soundtrack is None:
            logger.warning("There is no soundtrack for %r", mode)
            return
        # The soundtrack is a sound effect, and it sounds at the level
        # the other effects sound at - so that a recording of it says
        # what was heard.
        self._cinematic.set_soundtrack_volume(self._effects_volume())
        self._cinematic.start(mode, soundtrack)

    def _effects_volume(self) -> float:
        """How loud the sound effects are.

        The awakening's soundtrack is one of them.
        """
        if not self._rune_sounds_enabled:
            return 0.0
        return self._rune_sounds.volume()

    def _on_playback_command(self, command: str) -> None:
        """The player has asked for something: get out of the way.

        A stop, a pause or a change of track during an awakening ends
        it, and the music is not resumed: the player has said no.  The
        same goes for an encounter: the player's own commands come
        first, and nothing the relic is doing goes on without them.

        A **play** is a different thing.  The relic took the music
        away - the encounter stops it, and the awakening stops it for
        the transformation - so a player who asks for it back is not
        saying no to the relic: they are asking for what the relic
        took.  During an awakening the music comes back and the
        awakening goes on, because the transformation is a reward that
        has already been earned.  During an encounter the encounter
        gives way, and the music the player asked for is there.
        """
        if self._final.is_busy():
            # The transmission is the encounter's reward, or a
            # replay's, and the player's own command comes first.
            logger.info(
                "The player asked for %r; the transmission is stopped",
                command,
            )
            if self._cinematic.is_busy():
                # A replay: the whole replay is called off, and the
                # music is not brought back - the player has said no.
                self._cinematic.cancel()
            else:
                # The encounter's own reward: the music is left where
                # the player put it.
                self._final.cancel()
            return
        if command == "play" and self._cinematic.is_busy():
            logger.info(
                "The player asked for the music; the awakening goes on"
            )
            self._cinematic.release_the_music()
            return
        if self._encounter.is_busy():
            logger.info(
                "The player asked for %r; the encounter is cancelled", command
            )
            # The player's own command comes first: a pause is a pause,
            # and the relic must not start the music again under it.
            self._encounter.cancel(put_the_music_back=False)
            self._stop_the_voices()
        if not self._cinematic.is_busy():
            return
        logger.info(
            "The player asked for %r; the awakening is cancelled", command
        )
        self._cinematic.cancel()

    def _relic_light(self) -> float:
        """How lit the relic is.

        During an awakening the music is paused, so the relic would go
        back to sleep - and it must not, because the whole point is
        that it is waking up into something new.

        During the Third Encounter the relic goes the other way: it
        goes *down*.  The music has stopped and something else is
        speaking, and the relic is dark while it listens.  The eyes
        have their own light for that, and are not touched by this.
        """
        value = self._relic.eased()
        if self._final.is_busy():
            # The transmission takes the relic further down: the metal
            # goes black, and the green comes out of what is left.
            return value * self._final.darkening()
        if self._encounter.is_busy():
            return value * ENCOUNTER_DARKENING
        if self._cinematic.is_transforming():
            return max(value, self._cinematic.light())
        return value

    def _active_palette(self) -> RelicPalette:
        """The colours the relic is wearing right now.

        While the relic is becoming something else, the colours are
        somewhere between the two looks.  The blend is stepped, so that
        the bronze's grade is not remade on every frame.

        The Third Encounter is not a look the relic *has* - it is a
        look the relic is *wearing* for as long as the encounter lasts,
        and it goes back to what it was when the encounter is over.
        """
        renderer = getattr(self, "_renderer", None)
        if self._final.is_busy():
            # The Final Transmission is where the change is finished:
            # the look moves the rest of the way to the alien one,
            # across the phases of the soundtrack.
            return self._the_alien_look(self._final.commitment())
        if self._alien_replay:
            # The transmission is over, but the replay is not: the
            # relic is wearing the alien look until it settles.
            return self._the_alien_look(1.0)
        if self._encounter.is_busy():
            # The encounter's own look: part of the way to the alien
            # one.  The relic does not become something else, it is
            # covered by something else for a while - and the rest of
            # the way is the transmission's work.
            return self._the_alien_look(ENCOUNTER_ALIEN_MIX)
        if not self._cinematic.is_transforming():
            # An awakening that was cancelled leaves the renderer
            # holding a palette from halfway through the change, so
            # the relic's own look is put back on it.
            if renderer is not None and renderer.palette() is not self._palette:
                renderer.set_palette(self._palette)
                self._palette_step = -1
            return self._palette
        if renderer is None:
            return self._palette
        step = int(round(self._cinematic.blend() * 32.0))
        if step != self._palette_step:
            self._palette_step = step
            renderer.set_palette(RelicPalette.blend(
                self._palette,
                palette_for(self._cinematic.mode()),
                step / 32.0,
            ))
        return renderer.palette()

    def _final_flashes(self) -> list:
        """The runes the transmission is lighting.

        The lights travel along the five notes of the motif, in the
        jaw and on the forehead together, so that the pattern moves
        across the skull rather than in one place.
        """
        from .encounter import Flash

        colour = tuple(ALIEN_PALETTE.key)
        out = []
        for rune_id, level in self._final.lit_runes():
            out.append(
                Flash(
                    rune_id,
                    colour,
                    remaining=0.12,
                    strength=level,
                    total=0.12,
                )
            )
        return out

    def _the_alien_look(self, mix: float) -> RelicPalette:
        """The relic's look, part of the way to the alien one.

        What moves is the bronze's grade: the metal goes blacker and
        the green comes out of it, and the texture and the cracks and
        the engraving are all still there.  The blend is stepped, so
        that the grade is not remade on every frame.
        """
        renderer = getattr(self, "_renderer", None)
        base = self._alien_from if self._alien_from is not None else self._palette
        share = max(0.0, min(1.0, float(mix)))
        step = int(round(share * 32.0))
        if step != self._palette_step:
            self._palette_step = step
            if renderer is not None:
                renderer.set_palette(RelicPalette.blend(
                    base, ALIEN_PALETTE, step / 32.0
                ))
        if renderer is not None:
            return renderer.palette()
        return RelicPalette.blend(base, ALIEN_PALETTE, share)

    def _on_awakening_completed(self, mode: str) -> None:
        """The awakening has run: the relic is in its new mode."""
        logger.info("The awakening of %r is complete", mode)
        self.set_relic_mode(mode)
        # A replay is over: the appearance it was replaying is the
        # one the relic is wearing now.
        self._replay_mode = None
        self._replay_from = None
        self._alien_replay = False
        # The relic has just changed into something new: the note on
        # the forehead pulses once, to show that there is more to
        # find.
        self._pulse_the_note()
        self._notify_puzzle_changed()

    # ---- What the cinematic and the encounter do, told to the recorder ----

    def _on_music_fading(self, fade: float) -> None:
        """Something has begun fading the music out."""
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.note_music_fading_out(fade)

    def _on_music_paused(self) -> None:
        """Something has faded the music out and stopped it."""
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.note_music_paused()

    def _on_cinematic_fade_abandoned(self) -> None:
        """The cinematic was cancelled while the music was fading."""
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.note_music_fade_abandoned()

    def _on_music_resumed(self, position: float, fade: float) -> None:
        """Something has put the music back."""
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.note_music_resumed(position, fade)

    def _on_cinematic_soundtrack(
        self, mode: str, volume: float, duration: float
    ) -> None:
        """The awakening's soundtrack has begun to sound.

        It is put into the recording as an ordinary sound, at the
        moment it was heard and at the level it was heard at.
        """
        from .rune_sounds import awakening_sample

        name = awakening_sample(mode)
        if name is None and mode == ALIEN:
            # The Third Encounter's soundtrack is the transmission
            # itself, and it goes into the recording under its own
            # name.
            name = "final_transmission"
        self._cinematic_soundtrack = name
        if name is None:
            logger.warning("There is no sound for the awakening of %r", mode)
            return
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.add_event(name, volume, duration)

    def _on_cinematic_soundtrack_stopped(self) -> None:
        """The soundtrack was cut short."""
        name = self._cinematic_soundtrack
        if not name:
            return
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.cut_event(name, recorder.video_time())

    # ---- The Third Encounter ----------------------------------------------

    def _on_encounter_flashes(self, flashes) -> None:
        """The encounter has changed which runes are lit."""
        self.update()

    def _on_encounter_tone(self, tone: str, purpose: str) -> None:
        """The encounter wants a sound.

        The reason decides the sound, exactly as it does for the
        rituals: a note is the bronze bell, a demonstration is the
        shofar, and a mistake is the damped knock.
        """
        name = sound_for(purpose, tone, None)
        if name:
            self._rune_sounds.play(name)

    def _on_encounter_started(self) -> None:
        """The encounter has begun.

        The voice is given to its player now, so that it is loaded and
        ready by the time the relic answers: a player asked to play a
        file it has not loaded yet will not play it.
        """
        logger.info("The Third Encounter has begun")
        voice = self._encounter_voice("first_contact")
        if voice is not None:
            voice.prepare()
        self.update()

    def _on_encounter_finished(self, won: bool) -> None:
        """The encounter is over."""
        logger.info(
            "The Third Encounter is over: %s", "won" if won else "lost"
        )
        self.update()

    def _on_encounter_first_contact(self) -> None:
        """The relic is answering with its voice.

        The voice is a sound like any other, so it goes into the
        recording at the moment it was heard and at the level it was
        heard at.
        """
        voice = self._encounter_voice("first_contact")
        if voice is None:
            self._encounter.first_contact_started(0.0)
            return
        volume = self._effects_volume()
        voice.play(volume)
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.add_event("first_contact", volume, voice.length())
        # The encounter keeps the count, so that the eyes answer the
        # voice that is sounding.
        self._encounter.first_contact_started(voice.length())

    def _on_encounter_lost_contact(self) -> None:
        """The link has been lost."""
        voice = self._encounter_voice("lost_contact")
        volume = self._effects_volume()
        duration = None
        if voice is not None:
            voice.play(volume)
            duration = voice.length()
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.add_event("lost_contact", volume, duration)

    def _on_encounter_complete(self) -> bool:
        """The conversation has been won.

        The reward is the Final Transmission.  The unlock is recorded
        **now**, before the transmission is started, so that a
        transmission that cannot be played does not take the reward
        with it: the player has won it either way.

        True when the reward has taken the music over - the
        transmission is played over the pause the encounter made, and
        the music is put back when it is over.
        """
        logger.info("The conversation has been won")
        self._alien_unlocked = True
        # The look the relic was wearing is kept, so that the
        # transmission can be seen moving from it to the alien one.
        self._alien_from = self._palette
        self.set_relic_mode(ALIEN)
        self._notify_puzzle_changed()
        return self._start_the_final_transmission()

    def _start_the_final_transmission(self) -> bool:
        """Play the Final Transmission, over the encounter's pause.

        The music is not touched: the encounter stopped it, and the
        transmission is played over that pause.  The music comes back
        when the transmission is over, with the encounter's own fade -
        so that there is one fade and not two.
        """
        from .rune_sounds import sample_file

        path = sample_file("final_transmission")
        if path is None:
            logger.warning("The final transmission is not there")
            return False
        volume = self._effects_volume()
        if not self._final.start(path, volume=volume):
            return False
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.add_event(
                "final_transmission", volume, self._final.file_length()
            )
        self.update()
        return True

    def _on_final_transmission_finished(self) -> None:
        """The transmission is over: the relic is AlienSkul for good.

        The music comes back with the encounter's own fade, and the
        analyser goes back to the music.
        """
        logger.info("The final transmission is over")
        self._alien_from = None
        self._palette_step = -1
        # The relic has just changed into something new: the note on
        # the forehead pulses once, to show that there is more to
        # find.
        self._pulse_the_note()
        if not self._alien_replay:
            # The encounter's own reward: the music comes back with
            # the encounter's fade.  A replay is not the encounter's:
            # the cinematic around it is what brings the music back,
            # and there is one fade and not two.
            self._encounter.put_the_music_back()
        self.update()

    def _on_final_transmission_stopped(self) -> None:
        """The transmission was stopped before its end.

        What has been earned is not taken back: the unlock stays and
        the relic keeps the look it was given.  The music is left
        where the player put it, and the gain goes back so that it can
        be heard.
        """
        recorder = self._recorder
        if (
            recorder is not None
            and recorder.is_recording()
            and not self._cinematic.is_busy()
        ):
            # A transmission that was part of a replay is cut by the
            # cinematic, which is the thing that stopped it.
            recorder.cut_event("final_transmission", recorder.video_time())
        self._alien_from = None
        self._palette_step = -1
        self._engine.set_gain(1.0)
        self.update()

    def _encounter_voice(self, name: str) -> Optional[Voice]:
        """The voice the encounter speaks with, made when it is wanted.

        The file is the one in the package, so that what the recorder
        is given is the file that was played.
        """
        voice = self._encounter_voices.get(name)
        if voice is not None:
            return voice
        from .rune_sounds import sample_file

        path = sample_file(name)
        if path is None:
            logger.warning("The voice %r is not there", name)
            return None
        voice = Voice(path, self)
        self._encounter_voices[name] = voice
        return voice

    def _feed_the_voice(self) -> None:
        """The voice that is sounding is fed to the analyser.

        The music is stopped while the relic answers, so the analyser
        would otherwise have nothing to look at - and the eyes are
        meant to answer the voice.
        """
        position = self._encounter.voice_position()
        if position <= 0.0:
            return
        voice = self._encounter_voices.get("first_contact")
        if voice is not None:
            voice.feed(self._analyzer, position)

    def _feed_the_transmission(self) -> None:
        """The transmission is the analyser's material while it sounds.

        The music is stopped - the encounter stopped it - and the eyes
        are meant to answer the transmission, so its samples go to the
        same analyser the music would have gone to.
        """
        if not self._final.is_busy():
            return
        self._final.feed(self._analyzer)

    def _notify_puzzle_changed(self) -> None:
        """Tell the world that what the rituals remember has changed."""
        if self._on_puzzle_changed is not None:
            self._on_puzzle_changed(self.puzzle_state())

    def _apply_rune_sound_settings(self) -> None:
        """Give the sounds their level."""
        from .rune_sounds import volume_for_level

        self._rune_sounds.set_enabled(self._rune_sounds_enabled)
        self._rune_sounds.set_volume(
            volume_for_level(self._rune_sounds_level)
        )
        # A running awakening is a sound effect too, and it follows
        # the level the others follow.
        cinematic = getattr(self, "_cinematic", None)
        if cinematic is not None:
            cinematic.set_soundtrack_volume(self._effects_volume())

    def _advance_puzzle(self, seconds: float) -> bool:
        """Move a ritual on, and say whether anything is showing.

        The clock is always turned: a hold that is being timed has to
        be timed even while nothing else is happening.
        """
        self._puzzle_elapsed += seconds
        self._puzzle.update(seconds)
        self._cinematic.update(seconds)
        self._encounter.update(seconds)
        self._final.update(seconds)
        # The ColdSkul hint is on its own clock: it is a light that
        # comes up, is held, and goes out, and it is not part of any
        # ritual.
        if self._puzzle.is_busy():
            # A ritual has the jaw to itself, so the hint stops.
            self._cold_hint.stop()
        elif self._cold_hint.update(seconds):
            self.update()
        # The voice that is sounding is the analyser's material while
        # it sounds: the music is stopped, and the eyes are meant to
        # answer the voice.
        self._feed_the_voice()
        self._feed_the_transmission()
        return (
            self._puzzle.is_busy()
            or self._encounter.is_busy()
            or bool(self._encounter.flashes())
            or self._final.is_busy()
        )

    def _rune_at(self, pos: QPoint) -> Optional[str]:
        """The rune under a window-space point, if there is one.

        The point is taken back through the pitch and the scale first,
        so that the rune under the pointer is the rune the player
        aimed at - the same way the controls and the heart are found.
        """
        if self._geometry is None:
            return None
        sx, sy = self._source_pos(pos)
        rune = rune_at(sx, sy)
        return rune.id if rune is not None else None

    # ---- Control actions -------------------------------------------------

    def _activate(self, region_id: str) -> None:
        """Act on a control that was pressed and released."""
        if region_id == "control_prev":
            self._engine.previous_track(self._playlist)
        elif region_id == "control_play_pause":
            if self._engine.current_track() is not None:
                self._engine.toggle()
        elif region_id == "control_stop":
            self._engine.stop()
        elif region_id == "control_next":
            self._engine.next_track(self._playlist)
        elif region_id == "control_shuffle":
            self._playlist.shuffle = not self._playlist.shuffle
            self.update()
            self.session_changed.emit()
        elif region_id == "control_repeat":
            self._cycle_repeat()
        elif region_id == "control_mute":
            self._engine.set_muted(not self._engine.is_muted())
            self.update()
            self.session_changed.emit()
        elif region_id == "control_volume":
            # A plain click on the dial is not a mute toggle - the
            # double-click is.
            self.update()

    def _cycle_repeat(self) -> None:
        """Off -> All -> One -> Off."""
        cycle_repeat(self._playlist)
        self.update()
        self.session_changed.emit()

    def _set_volume(self, value: int) -> None:
        value = max(0, min(100, int(value)))
        self._engine.set_volume(value)
        self.update()
        self.session_changed.emit()

    def _seek_fraction_at(self, source_x: float) -> float:
        """Map an x position along the seek track to a fraction.

        The thumb's travel is the same span the renderer uses, so
        clicking the bar lands the thumb exactly where it was clicked.
        """
        if self._geometry is None:
            return 0.0
        start, end = self._geometry.seek_travel()
        if end <= start:
            return 0.0
        return max(0.0, min(1.0, (source_x - start) / (end - start)))

    def _apply_seek(self) -> None:
        """Seek the engine to the current fraction."""
        if not self.can_seek():
            return
        self._engine.seek(self._seek_fraction * self._duration)
        self._seek_dirty = True

    # ---- Context menu ----------------------------------------------------

    def show_relic_options(self) -> None:
        """Open the Awakened Relic's live controls.

        The dialog is not modal, so the skull keeps playing and
        repainting behind it and the user can see what a slider does
        while they move it.

        There is nothing in it about the rituals, the appearances or
        the secrets: the options are for the relic's light and its
        movement, and the developer's tools live in the developer's
        panel.
        """
        from .options_dialog import RelicOptionsDialog

        if self._options_dialog is None:
            self._options_dialog = RelicOptionsDialog(
                self._options, self, theme=self._theme,
                rituals=self,
            )
            self._options_dialog.changed.connect(
                self._on_relic_options_changed
            )
        self._options_dialog.show()
        self._options_dialog.raise_()
        self._options_dialog.activateWindow()

    def toggle_relic_options(self) -> None:
        """Open the Awakened Relic's controls, or close them again.

        A panel that opens and cannot be dismissed by the key that
        opened it is a panel with to be closed by the mouse.  The
        dialog is only hidden, not destroyed, so the sliders keep
        their state and it comes straight back.
        """
        dialog = self._options_dialog
        if dialog is not None and dialog.isVisible():
            dialog.hide()
            return
        self.show_relic_options()

    def _on_relic_options_changed(self, options: RelicOptions) -> None:
        """A control has moved: repaint, and let the settings be saved."""
        self.update()
        if self._on_options_changed is not None:
            self._on_options_changed(options)

    def relic_options(self) -> RelicOptions:
        """The relic's current tuning."""
        return self._options

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt API)
        menu = QMenu(self)
        self._fill_context_menu(menu)
        menu.exec(event.globalPos())

    def _fill_context_menu(self, menu: QMenu) -> None:
        """Populate the right-click menu."""
        classic = QAction("Classic Interface", self)
        classic.triggered.connect(self._on_classic_requested)
        menu.addAction(classic)

        playlist_action = QAction("Playlist", self)
        playlist_action.setCheckable(True)
        playlist_action.setChecked(self.playlist_visible())
        playlist_action.toggled.connect(self.set_playlist_visible)
        menu.addAction(playlist_action)

        scale_menu = menu.addMenu("Scale")
        group = QActionGroup(self)
        group.setExclusive(True)
        for factor in self._geometry.scales if self._geometry else ():
            action = QAction(f"{factor * 100:.0f}%", self)
            action.setCheckable(True)
            action.setChecked(abs(factor - self._scale_factor) < 1e-6)
            action.triggered.connect(
                lambda _checked=False, f=factor: self.set_scale_factor(f)
            )
            group.addAction(action)
            scale_menu.addAction(action)

        # The debug overlay is not offered here.  It is a developer's
        # tool, and it lives in the developer's panel with the rest of
        # them: the ordinary interface says nothing about debugging.

        # Whether the player stays above ordinary windows.
        topmost = QAction("Always on Top", self)
        topmost.setCheckable(True)
        topmost.setChecked(self._always_on_top)
        topmost.toggled.connect(self._on_always_on_top_toggled)
        menu.addAction(topmost)

        options_menu = menu.addMenu("Options")
        relic = QAction("Awakened Relic", self)
        relic.triggered.connect(self.show_relic_options)
        options_menu.addAction(relic)

        record_menu = menu.addMenu("Record Demo")
        if self._recorder is not None and self._recorder.is_recording():
            stop = QAction("Stop & Save", self)
            stop.triggered.connect(self.stop_recording)
            record_menu.addAction(stop)
        else:
            start = QAction("Start Recording", self)
            start.triggered.connect(self.start_recording)
            record_menu.addAction(start)

        framing_menu = record_menu.addMenu("Framing")
        framing_group = QActionGroup(self)
        framing_group.setExclusive(True)
        for name, (label, _width, _height) in FRAMINGS.items():
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(self._framing == name)
            action.triggered.connect(
                lambda _checked, chosen=name: self.set_framing(chosen)
            )
            framing_group.addAction(action)
            framing_menu.addAction(action)

        shot = QAction("Capture Screenshot", self)
        shot.triggered.connect(lambda: self.capture_screenshot())
        menu.addAction(shot)

        menu.addSeparator()

        minimize = QAction("Minimize", self)
        minimize.triggered.connect(self.showMinimized)
        menu.addAction(minimize)

        close = QAction("Close", self)
        close.triggered.connect(self.close)
        menu.addAction(close)

    def _on_classic_requested(self) -> None:
        """Ask the host to swap back to the conventional interface."""
        self.classic_requested.emit()

    # ---- Debug overlay ---------------------------------------------------

    def toggle_debug_overlay(self) -> None:
        """Flip the developer overlay."""
        self.set_debug_overlay(not self._debug_enabled)

    def set_debug_overlay(self, enabled: bool) -> None:
        changed = bool(enabled) != self._debug_enabled
        self._debug_enabled = bool(enabled)
        self.update()
        if changed:
            self.session_changed.emit()

    def debug_overlay_enabled(self) -> bool:
        return self._debug_enabled

    # ---- Playlist --------------------------------------------------------

    def playlist_window(self) -> Optional[PlaylistWindow]:
        """The floating playlist window, created on first use."""
        if self._playlist_window is None:
            window = PlaylistWindow("Playlist", theme=self._theme)
            window.set_playlist(self._playlist)
            window.track_activated.connect(self._on_playlist_track_activated)
            window.remove_requested.connect(self._on_remove_tracks)
            window.clear_requested.connect(self._on_clear_playlist)
            window.folder_requested.connect(self._on_open_folder)
            window.properties_requested.connect(self._on_show_properties)
            window.favorite_requested.connect(self._on_toggle_favorite)
            window.reorder_requested.connect(self._on_reorder)
            window.add_to_playlist_requested.connect(self._on_add_to_playlist)
            window.import_requested.connect(self._on_import_requested)
            window.collection_selected.connect(self._on_collection_selected)
            window.command_requested.connect(self._on_collection_command)
            if self._favorites is not None:
                window.set_favorites(self._favorites)
            if self._collections is not None:
                window.set_collections(self._collections)
            # The playlist goes with the player: if the player stays
            # above the other windows, so does the playlist, or it
            # gets lost behind them.
            set_topmost(window, self._always_on_top)
            self._playlist_window = window
        return self._playlist_window

    def floating_playlist(self) -> Optional[PlaylistWindow]:
        """The floating playlist, if it has been made.

        Unlike :meth:`playlist_window` this does not make one: the
        player asks it to find out whether there is a floating playlist
        to put away, and there is no sense in making one only to hide
        it again.
        """
        return self._playlist_window

    def set_close_handler(self, handler) -> None:
        """Ask the window to consult ``handler`` when the user closes it.

        The handler is called with this window and returns ``True`` to
        say that the close has been dealt with and the window should
        stay open - which is what the player does when it is being put
        away in the tray rather than shut down.
        """
        self._close_handler = handler

    def prepare_to_hide(self) -> None:
        """Get ready to be put away rather than shut down.

        A recording that is running takes an FFmpeg process and a
        temporary file with it.  Neither should be left behind, and a
        recording of a window that is not on the screen is not a
        recording anybody wanted, so it is given up.
        """
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            logger.info("Giving up on a recording: the player is being hidden")
            recorder.cancel()
        self._rune_sounds.clear_event_sink()
        self._hide_indicator()

    # ---- Always on top ---------------------------------------------------

    def set_always_on_top(self, on: bool) -> None:
        """Keep the player above ordinary windows, or take it back down.

        The right-click menu is built afresh each time, so it reads
        the state when it is drawn and there is nothing to keep in
        step.
        """
        on = bool(on)
        self._always_on_top = on
        set_topmost(self, on)

    def always_on_top(self) -> bool:
        """Whether the player stays above ordinary windows."""
        return self._always_on_top

    def _on_always_on_top_toggled(self, on: bool) -> None:
        """The user ticked or unticked the menu entry."""
        self._always_on_top = bool(on)
        set_topmost(self, self._always_on_top)
        self.always_on_top_requested.emit(self._always_on_top)

    def playlist_visible(self) -> bool:
        """Whether the playlist window is on screen."""
        return (
            self._playlist_window is not None
            and self._playlist_window.isVisible()
        )

    def set_playlist_visible(self, visible: bool) -> None:
        """Show or hide the playlist without destroying its state."""
        changed = bool(visible) != self.playlist_visible()
        if visible:
            window = self.playlist_window()
            window.show()
            window.raise_()
            window.activateWindow()
        elif self._playlist_window is not None:
            self._playlist_window.hide()
        if changed:
            self.session_changed.emit()

    def toggle_playlist(self) -> None:
        """Flip playlist visibility."""
        self.set_playlist_visible(not self.playlist_visible())

    def _on_playlist_track_activated(self, row: int) -> None:
        """The user double-clicked a row in the playlist.

        In the queue this is what it has always done.  In a saved
        collection the track is played and the queue is left alone.
        """
        if self._collection_actions is not None:
            self._collection_actions.play_track(row)
            self._sync_playlist_view()
            return
        try:
            track = self._playlist.set_current(row)
        except IndexError:
            return
        self._engine.load(track.path)
        self._engine.play()

    # ---- The playlist's tools --------------------------------------------

    def _on_import_requested(self, what: str) -> None:
        """The user asked for files or a folder to be brought in.

        They go into the collection being shown: the queue in front of
        the player, or one of the user's own playlists.
        """
        if what == "files":
            self._importer.choose_files()
        elif what == "folder":
            self._importer.choose_folder()

    def _on_import_message(self, message: str) -> None:
        """Say something about the import, where the user can see it."""
        window = self._playlist_window
        if window is not None:
            window.pane().set_status(message)
        logger.info("%s", message)

    def _on_import_added(self, count: int) -> None:
        """Tracks have been added; show them."""
        self._sync_playlist_view()
        self._refresh_collections()
        self.session_changed.emit()

    def _on_import_failed(self, message: str) -> None:
        """The scan could not be done."""
        QMessageBox.warning(self, "Add to the playlist", f"Could not scan: {message}")

    def _on_remove_tracks(self, rows: list) -> None:
        """Take tracks out of the collection being shown."""
        if self._collection_actions is not None:
            removed = self._collection_actions.remove_tracks(rows)
        else:
            removed = self._playlist_actions.remove(rows)
        if not removed:
            return
        self._sync_playlist_view()
        self._refresh_collections()
        self.session_changed.emit()
        logger.info("Removed %d track(s) from the playlist", removed)

    def _on_clear_playlist(self) -> None:
        """Empty the collection being shown, after asking."""
        if self._collection_commands is not None:
            message = self._collection_commands.run(COMMAND_CLEAR)
            if message:
                logger.info("%s", message)
            self._refresh_collections()
            self._sync_playlist_view()
            self.session_changed.emit()
            return
        if not self._playlist_actions.confirm_clear():
            return
        count = self._playlist_actions.clear()
        self._sync_playlist_view()
        self.session_changed.emit()
        logger.info("Removed %d track(s) from the playlist", count)

    def _on_open_folder(self, row: int) -> None:
        """Open the folder a track is in."""
        if self._collection_actions is not None:
            self._collection_actions.open_folder(row)
        else:
            self._playlist_actions.open_folder(row)

    def _on_show_properties(self, row: int) -> None:
        """Show what is known about a track."""
        if self._collection_actions is not None:
            text = self._collection_actions.properties_text(row)
        else:
            text = self._playlist_actions.properties_text(row)
        if not text:
            return
        QMessageBox.information(self, "Track properties", text)

    # ---- The collections -------------------------------------------------

    def _on_collection_selected(self, key: str) -> None:
        """The user chose a different collection to show.

        The queue is not touched and the music does not stop.
        """
        if self._collections is None:
            return
        self._collections.browser.select(key)
        window = self._playlist_window
        if window is not None:
            # The list is bound to the collection being shown, so that
            # the tracks of the playlist are there to be looked at -
            # and edited - before anything is played.
            window.pane().show_collection()
        self._sync_playlist_view()

    def _on_collection_command(self, name: str, argument) -> None:
        """A command from the collection menu."""
        if self._collection_commands is None:
            return
        message = self._collection_commands.run(name, argument)
        if message:
            logger.info("%s", message)
        self._refresh_collections()
        self._sync_playlist_view()
        self.session_changed.emit()

    def _on_play_collection_shortcut(self) -> None:
        """Start the collection being looked at.

        The same thing the play button does, for the times when the
        hands are on the keyboard.
        """
        self._on_collection_command(COMMAND_PLAY_COLLECTION, None)

    def _on_reorder(self, rows: list) -> None:
        """The user dragged the rows into a new order."""
        if self._collection_actions is None:
            return
        if not self._collection_actions.reorder(rows):
            return
        self._refresh_collections()
        self._sync_playlist_view()
        self.session_changed.emit()

    def _on_add_to_playlist(self, playlist_id: str) -> None:
        """Put the selected tracks into a playlist."""
        if self._collection_actions is None:
            return
        window = self._playlist_window
        if window is None:
            return
        rows = window.view().selected_rows()
        added = self._collection_actions.add_selected_to_playlist(
            playlist_id, rows
        )
        name = self._collection_actions.playlist_name_for(playlist_id)
        logger.info("Added %d track(s) to %r", added, name)

    def _refresh_collections(self) -> None:
        """The collections may have changed; show them again."""
        window = self._playlist_window
        if window is None:
            return
        window.refresh()
        window.view().refresh_favorites()

    def _on_toggle_favorite(self, row: int) -> None:
        """Mark a track as a favourite, or unmark it."""
        if self._collection_actions is None:
            return
        marked = self._collection_actions.toggle_favorite(row)
        self._refresh_favorite_state()
        self._refresh_collections()
        logger.info(
            "%s the favourite", "Added" if marked else "Removed"
        )

    def _on_toggle_favorite_shortcut(self) -> None:
        """Mark the track that is playing, or unmark it.

        This is what the heart does when it is clicked, so the key and
        the heart cannot disagree.
        """
        self._toggle_current_favorite()
        self._start_animator()
        self.update()

    def _refresh_favorite_state(self) -> None:
        """Repaint the floating playlist, so that the marking is shown."""
        window = self._playlist_window
        if window is not None:
            window.view().refresh_favorites()

    def _sync_playlist_view(self) -> None:
        """Bring the floating playlist up to date with the playlist."""
        window = self._playlist_window
        if window is not None:
            window.view().sync()

    # ---- Painting --------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        if self._renderer is not None:
            picture = self._render_picture()
            painter.drawImage(0, 0, picture)
            self._capture_picture(picture)

        if self._debug_enabled and self._overlay is not None:
            self._overlay.paint(
                painter,
                self._art_scale(),
                self._scale_factor,
                self._mouse_pos,
                self._hovered,
            )
        painter.end()

    def _render_picture(self) -> QImage:
        """Draw the relic into a picture and hand it back.

        This is the whole of what is shown on the screen, drawn
        wherever it is wanted rather than only when the widget is
        painted.  A window that is not on the screen is not painted at
        all, and a recording that waits for a paint event waits for
        ever - so the recording asks for the picture itself.
        """
        picture = self._picture_image()
        pitch = self._current_pitch()
        if pitch.is_identity():
            inner = QPainter(picture)
            inner.setRenderHint(QPainter.Antialiasing, True)
            inner.setRenderHint(QPainter.SmoothPixmapTransform, True)
            self._paint_relic(inner)
            inner.end()
        else:
            # The head is down, so the picture is drawn flat and
            # then warped into the posture. Everything that is drawn
            # goes with it - the light, the text, the controls -
            # because they are all part of the same surface.
            frame = self._pitch_frame()
            inner = QPainter(frame)
            inner.setRenderHint(QPainter.Antialiasing, True)
            inner.setRenderHint(QPainter.SmoothPixmapTransform, True)
            self._paint_relic(inner)
            inner.end()
            warped = QPainter(picture)
            self._blit_pitched(warped, frame, pitch)
            warped.end()
        return picture

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """Tidy up before the window goes.

        A recording that is still running takes an FFmpeg process and
        a temporary file with it, and neither should be left behind.
        """
        handler = self._close_handler
        if handler is not None and handler(self):
            # The player is being put away rather than shut down, so
            # the window stays.  The host has already tidied up the
            # recording on its way past.
            event.ignore()
            return
        self._hide_indicator()
        self._end_the_encounter()
        if self._cinematic.is_busy():
            # An awakening or a replay is under way, and the window
            # is going away.  It is called off: the soundtrack stops,
            # the gain goes back, and the relic goes back to the look
            # it was wearing.  The music is not started again - the
            # player did not ask for it.
            self._cinematic.cancel()
        if self._appearance_selector is not None:
            # The selector belongs to the window, and it goes with it.
            self._appearance_selector.close()
            self._appearance_selector = None
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.cancel()
        self._rune_sounds.clear_event_sink()
        indicator = self._indicator
        if indicator is not None:
            indicator.close()
            self._indicator = None
        super().closeEvent(event)

    def _end_the_encounter(self) -> None:
        """The window is going: give the music back.

        The encounter stopped the music, and the window is going away
        - because the player is putting it away, or because the other
        presentation is coming up.  Neither of those is the player
        saying no to the music, so the music goes back where it was.

        Without this the music would stay stopped for good: the
        encounter that stopped it is going away with the window.
        """
        if self._final.is_busy():
            # The transmission is playing over the encounter's pause,
            # and the window is going away: the transmission is stopped
            # and the music is given back, because the encounter that
            # stopped it is going away with the window.
            logger.info("The window is going; the transmission is ended")
            self._final.cancel()
            self._encounter.put_the_music_back(with_a_fade=False)
        if not self._encounter.is_busy():
            return
        logger.info("The window is going; the encounter is ended")
        # There is no clock left to run the fade the music comes back
        # with, so it comes back at the level it was at.
        self._encounter.cancel(with_a_fade=False)
        self._stop_the_voices()

    def _stop_the_voices(self) -> None:
        """The relic stops speaking.

        The encounter is over and the voice is still sounding: the
        relic would go on talking to a player who has already said
        that the conversation is over.
        """
        for voice in self._encounter_voices.values():
            voice.stop()

    def _picture_image(self) -> QImage:
        """The picture, composed away from the screen.

        The window shows this, and the recording takes it. Painting it
        here rather than onto the window means the recorder does not
        have to ask the window to paint itself a second time.
        """
        picture = self._picture
        if picture is None or picture.size() != self.size():
            picture = QImage(self.size(), QImage.Format_ARGB32_Premultiplied)
            self._picture = picture
        picture.fill(Qt.transparent)
        return picture

    def _capture_picture(self, picture: QImage) -> None:
        """Offer the picture to the recorder, if one is running."""
        recorder = self._recorder
        if recorder is not None and recorder.is_recording():
            recorder.capture(picture)

    def _pitch_frame(self) -> QImage:
        """The picture, drawn flat and waiting to be warped.

        The frame is **cleared** every time it is asked for.  It is the
        same buffer from one frame to the next, and the picture drawn
        into it is warped by whatever the pitch happens to be - so a
        frame that is not cleared keeps the last one's light, and the
        light that is left over is the light of a *different* pose,
        warped by this one's.  That is a smear of light across the
        picture that belongs to no single moment, and it is what a
        recording keeps, because a recording is made of these frames.
        """
        frame = self._frame
        if frame is None or frame.size() != self.size():
            frame = QImage(self.size(), QImage.Format_ARGB32_Premultiplied)
            self._frame = frame
        frame.fill(Qt.transparent)
        return frame

    def _blit_pitched(self, painter, frame, pitch) -> None:
        """Draw the flat picture through the pitch.

        The picture is drawn in bands, each with its own affine
        transform taken from the exact perspective at that band's
        height, so that the bands tile without a seam.
        """
        painter.setRenderHint(QPainter.Antialiasing, False)
        for strip in range(STRIPS):
            top, bottom = pitch.band_bounds(strip)
            painter.save()
            painter.setTransform(pitch.band_transform(strip))
            painter.setClipRect(QRectF(0.0, top, self.width(), bottom - top))
            painter.drawImage(0, 0, frame)
            painter.restore()
        painter.setRenderHint(QPainter.Antialiasing, True)

    def _paint_relic(self, painter) -> None:
        """Draw the skull: the artwork, the light and the live parts."""
        if self._renderer is not None:
            scale = self._art_scale()
            muted = self._engine.is_muted()
            # The colours the relic is wearing, which an awakening may
            # be changing.
            self._active_palette()
            relic = self._relic_light()
            # The head's own blend: how far it has come down.
            pose = self._relic.pose_eased()
            self._renderer.paint_base(
                painter,
                self.rect(),
                show_play=self.shows_play_glyph(),
                muted=muted,
                darken=relic * self._relic.options.darkening,
                pulse=relic * self._pulse,
                depth=relic * self._relic.options.pulse,
            )
            # The brow's shadow deepens as the head comes down over
            # the socket, so it follows the head's own clock and not
            # the light's.
            self._renderer.paint_socket_depth(
                painter,
                scale,
                pose * self._relic.options.tilt,
                hooding=self._relic.options.hooding,
            )
            left, right = self._eye_lights()
            # The bronze heart in the nasal cavity. It is painted
            # before the relic's light, so that the light coming down
            # the sinuses falls on it as well.
            self._renderer.paint_heart(
                painter,
                scale,
                emerge=self._heart.emerge(),
                lit=self._heart.gem_lit(),
                pulse=self._heart.pulse(),
                darken=relic * self._relic.options.darkening,
            )
            self._renderer.paint_relic_light(
                painter,
                scale,
                left,
                right,
                glow=self._relic.options.glow,
                spill=self._relic.options.spill,
                bloom=self._relic.options.bloom,
                emission=self._relic.options.emission,
                emission_floor=self._relic.options.emission_floor,
                socket_fill=self._relic.options.socket_fill,
                nasal=self._relic.options.nasal_glow,
            )
            self._paint_eye_text(painter, scale)
            self._paint_toggles(painter, scale, muted)
            self._paint_runes(painter, scale)
            self._renderer.paint_seek(
                painter,
                scale,
                self.seek_fraction(),
                enabled=self.can_seek(),
            )
            self._renderer.paint_volume(
                painter, scale, self.volume_level()
            )
            self._paint_feedback(painter, scale)
            if self.repeat_mode() == LoopMode.ONE:
                # The '1' goes in the hollow of the repeat loop, and it
                # is drawn after the glow so the glow does not wash it
                # out.
                self._renderer.paint_repeat_badge(painter, scale)

    def _awakening_flashes(self) -> list:
        """The runes lit by an awakening.

        The whole of the jaw and the forehead is lit, in the colour of
        the look the relic is becoming, and it fades with the
        awakening rather than being switched off at the end of it.
        """
        from .rune_regions import ALL_RUNES

        amount = self._cinematic.rune_light()
        if amount <= 0.0:
            return []
        palette = self._active_palette()
        # The key is already a colour from 0 to 1, which is the form a
        # flash carries it in.
        colour = tuple(palette.key)
        return [
            Flash(
                rune.id,
                colour,
                remaining=9999.0,
                strength=amount,
                total=9999.0,
            )
            for rune in ALL_RUNES
        ]

    def _cold_hint_flashes(self) -> list[Flash]:
        """The ColdSkul hint's light, if it is showing.

        It is the same light every other rune in the relic uses, so it
        falls on the engraving that is already there and does not
        change the artwork.  The bloom is short, so that the light
        stays on the rune and does not wash over the ones beside it.
        """
        if self._puzzle.is_busy():
            # A ritual has the jaw to itself.
            return []
        flashes: list[Flash] = []
        strength = self._cold_hint.strength()
        # While the rune is being held there is a faint light on it,
        # so that the player can see that the hold has been noticed.
        # The hold is what starts the ritual, and it is unchanged.
        if (
            not self._puzzle.is_unlocked(COLD)
            and self._puzzle.holding() == self._cold_hint.rune_id
        ):
            strength = max(strength, 0.30)
        if strength > 0.0:
            flashes.append(
                Flash(
                    self._cold_hint.rune_id,
                    ICE_CYAN,
                    remaining=9999.0,
                    strength=strength,
                    total=9999.0,
                    bloom=HINT_BLOOM,
                )
            )
        return flashes

    def _paint_runes(self, painter, scale: float) -> None:
        """The light on the runes.

        The artwork is never changed: the light is painted **over** the
        engraving that is already there, and it is painted into the
        same picture as everything else, so the head's movement carries
        it with the rest of the relic.
        """
        puzzle = self._puzzle
        sweep = None
        progress = puzzle.sweep_progress()
        current = puzzle.puzzle()
        if progress is not None and current is not None:
            position = progress
            if not current.sweep_left_to_right:
                position = 1.0 - progress
            sweep = Sweep(current.colour, position)
        hint = puzzle.hint_sweep()
        if hint is not None and current is not None:
            # The band that runs backwards across the stage's runes.
            # It is the sign that the answer is not in the order the
            # runes were shown in.
            progress, runes = hint
            sweep = Sweep(
                current.colour,
                1.0 - progress,
                strength=HINT_SWEEP_STRENGTH,
                span=_span_of(runes),
            )
        flashes = list(puzzle.flashes())
        ours = True
        if self._final.is_busy():
            # The transmission's own lights: the motif travelling along
            # the jaw, with the forehead answering it.
            flashes = self._final_flashes()
            ours = False
        elif self._cinematic.is_transforming():
            flashes = self._awakening_flashes()
            ours = False
        elif self._encounter.is_busy() or self._encounter.lit_runes():
            # The encounter's own runes, in their own colours.  A
            # ritual is not under way at the same time, so the two
            # never both light the jaw.
            flashes = list(self._encounter.flashes())
            ours = False
        if ours:
            flashes.extend(self._cold_hint_flashes())
        self._puzzle_lighting.set_clip(self._puzzle_clip(scale))
        self._puzzle_lighting.paint(
            painter,
            scale,
            flashes,
            sweep=sweep,
            elapsed=self._puzzle_elapsed,
        )

    def _puzzle_clip(self, scale: float):
        """The skull's silhouette, so the light does not fall outside it.

        The region is kept until the picture is scaled again.
        """
        if self._geometry is None:
            return None
        if (
            self._puzzle_clip_region is not None
            and self._puzzle_clip_scale == scale
        ):
            return self._puzzle_clip_region
        region = assets.artwork_silhouette_region(
            self._geometry.alpha_threshold
        )
        transform = QTransform()
        transform.scale(scale, scale)
        self._puzzle_clip_region = transform.map(region)
        self._puzzle_clip_scale = scale
        return self._puzzle_clip_region

    def _eye_lights(self):
        """The light each emitter is showing.

        The eyes are separate emitters, each following its own channel,
        so a track that is louder on the left lights the left eye more.

        There is no third light for the nose. The nasal cavity is lit
        by the two eyes, down the sinuses, so it is worked out from
        them rather than being asked for here.

        Mono material gives both eyes the same level - there is no
        separation to show, and none is invented.
        """
        relic = self._relic.eased()
        left = self._channels[0] if len(self._channels) > 0 else self._level
        right = self._channels[1] if len(self._channels) > 1 else left
        bands = self._relic_bands()
        # Each eye follows its own channel's spectrum, so that the two
        # show the music's own distribution rather than a copy of each
        # other. A mono source has no distribution of its own to show,
        # and falls back to the combined spectrum.
        left_bands = self._relic_channel_bands(self._spectrum_left, bands)
        right_bands = self._relic_channel_bands(self._spectrum_right, bands)
        if self._final.is_busy():
            # The transmission is what the eyes are answering.  The
            # analyser has been given the soundtrack's own samples, so
            # each eye is following its own channel of it.
            #
            # The light is kept in hand: the peak is bright, but the
            # eye's own geometry is still there under it, and the
            # silence leaves only a trace.
            glow = self._final.eye_level()
            colour = ALIEN_PALETTE.key_colour()
            return (
                EyeLight(left_bands, glow * (0.4 + left * 0.8), colour),
                EyeLight(right_bands, glow * (0.4 + right * 0.8), colour),
            )
        if self._encounter.is_busy():
            # The encounter's own light: an eerie emerald, and the
            # voice that is sounding.  The music has stopped, so the
            # eyes are answering the relic and not the music.
            glow = self._encounter_eye_amount()
            colour = ALIEN_PALETTE.key_colour()
            return (
                EyeLight(left_bands, glow + left * glow * 2.0, colour),
                EyeLight(right_bands, glow + right * glow * 2.0, colour),
            )
        if self._cinematic.is_transforming():
            # The awakening has paused the music, so the music's colour
            # is gone and the eye would go dark in the middle of the
            # thing that is waking it up.  The awakening lights the
            # eye in the colour of the look the relic is becoming.
            amount = self._cinematic.light()
            palette = self._active_palette()
            colour = palette.key_colour()
            return (
                EyeLight(left_bands, max(left * relic, amount), colour),
                EyeLight(right_bands, max(right * relic, amount), colour),
            )
        return (
            EyeLight(left_bands, left * relic),
            EyeLight(right_bands, right * relic),
        )

    def _encounter_eye_amount(self) -> float:
        """How brightly the encounter's eyes are lit.

        The eyes ask for an answer by pulsing, and they flinch when the
        player gets it wrong.  Neither is loud: the light is there to
        be noticed, and not to take the relic over.
        """
        base = 0.42
        state = self._encounter.eyes()
        if state == "asking":
            # The invitation: a slow pulse, so that it is a rhythm and
            # not a flicker.
            base += 0.22 * math.sin(self._puzzle_elapsed * 5.0)
        elif state == "startled":
            base = 0.12
        elif state == "success":
            # The round was given back correctly: a bright pulse of
            # emerald, and then the quiet again.  It is brief, and it
            # is not a flicker.
            base += 0.46 * abs(math.sin(self._puzzle_elapsed * 6.0))
        return max(0.0, base)

    def _relic_channel_bands(
        self, channel: list[float], fallback: list[float]
    ) -> list[float]:
        """One channel's spectrum, on the relic's own terms."""
        if not channel:
            return fallback
        tilt = self._analyzer.band_tilt_db()
        window = spectrum.ANALYSER_WINDOW_DB
        return [
            max(0.0, min(1.0, float(value) - (
                tilt[index] / window if index < len(tilt) else 0.0
            )))
            for index, value in enumerate(channel)
        ]

    def _relic_bands(self) -> list[float]:
        """The spectrum, as the music's and not as the display's.

        The analyser tilts its bands up by a decibel and a half an
        octave, so that the treble is visible in the spectrum display
        rather than being a footnote under the bass. That is right for
        a display and wrong here: what the relic shows is supposed to
        be the music, and a band fifteen decibels down has to look
        fifteen decibels down.

        So the tilt is taken back off before the colours are worked
        out. Without that, the treble of an ordinary recording sits
        only a few decibels below the bass, and the socket comes out
        rose and violet rather than crimson.
        """
        tilt = self._analyzer.band_tilt_db()
        window = spectrum.ANALYSER_WINDOW_DB
        bands = []
        for index, value in enumerate(self._spectrum):
            raised = tilt[index] if index < len(tilt) else 0.0
            bands.append(
                max(0.0, min(1.0, float(value) - raised / window))
            )
        return bands

    def _paint_toggles(
        self, painter: QPainter, scale: float, muted: bool
    ) -> None:
        """Show which of the three toggles are on.

        A glyph that is off is greyed out and slashed through. The mute
        glyph is the exception: its own sound waves say what it means,
        so it is greyed and the waves are taken away instead.

        Repeat-one is the same loop as repeat-all with a 1 in the
        middle of it, which is what tells the two apart.
        """
        if self._renderer is None:
            return

        if not self.shuffle_active():
            self._renderer.paint_glyph_off(painter, scale, "glyph_shuffle")
        if not self.repeat_active():
            self._renderer.paint_glyph_off(painter, scale, "glyph_repeat")
        if muted:
            self._renderer.paint_glyph_off(
                painter, scale, "glyph_mute", slash=False
            )

    def _paint_feedback(self, painter: QPainter, scale: float) -> None:
        """Draw the hover, press and active-state glows."""
        if self._geometry is None or self._renderer is None:
            return

        # A control that is on shows a steady glow of its own.
        if self.shuffle_active():
            self._renderer.paint_glow(
                painter, self._geometry.region("control_shuffle"), scale, 0.55
            )
        if self.repeat_active():
            strength = 0.75 if self.repeat_mode() == LoopMode.ONE else 0.45
            self._renderer.paint_glow(
                painter, self._geometry.region("control_repeat"), scale, strength
            )

        if self._hovered is not None:
            try:
                region = self._geometry.region(self._hovered)
            except SkullGeometryError:
                region = None
            if region is not None and region.role == ROLE_CONTROL:
                self._renderer.paint_glow(painter, region, scale, 0.35)

        if self._pressed is not None:
            try:
                region = self._geometry.region(self._pressed)
            except SkullGeometryError:
                region = None
            if region is not None and region.role == ROLE_CONTROL:
                self._renderer.paint_glow(painter, region, scale, 0.85)

        # The note on the forehead.  Before anything has been found it
        # is not lit at all; afterwards it carries a quiet accent of
        # the relic's own colour, brighter under the pointer, and it
        # pulses once the first time the relic changes into something
        # new.  The light is kept inside the engraving, so it cannot
        # reach the runes beside it.
        if self._the_note_is_wanted():
            note = self._geometry.regions.get(NOTE_REGION)
            if note is not None:
                strength = HOVER_STRENGTH if self._note_hover else ACCENT_STRENGTH
                if self._note_pulse > 0.0:
                    strength = max(
                        strength,
                        PULSE_STRENGTH * (self._note_pulse / PULSE_SECONDS),
                    )
                self._renderer.paint_note_glow(
                    painter,
                    note,
                    scale,
                    self._renderer.palette().key,
                    strength,
                )

    # ---- Eye text --------------------------------------------------------

    def _marquee_font(self, scale: float) -> QFont:
        """The font for the scrolling title."""
        return pick_font(round(MARQUEE_FONT_PX * scale))

    def _marquee_title(self) -> str:
        """The text that scrolls inside the O."""
        track = self._engine.current_track()
        if track is None:
            return "OldSkul Player"
        title = track.title or track.path.stem
        if track.artist:
            return f"{track.artist} - {title}"
        return title

    def _format_summary(self) -> str:
        """The container and bitrate, e.g. ``MP3 320k``."""
        track = self._engine.current_track()
        if track is None:
            return ""
        parts = []
        if track.format:
            parts.append(track.format)
        if track.bitrate:
            parts.append(f"{track.bitrate}k")
        return " ".join(parts)

    def _stereo_summary(self) -> str:
        """The channel layout, e.g. ``STEREO``."""
        track = self._engine.current_track()
        if track is None or track.channels <= 0:
            return ""
        if track.channels == 1:
            return "MONO"
        return "STEREO"

    def _time_summary(self) -> str:
        """Elapsed and total time."""
        if self._engine.current_track() is None:
            return "--:--"
        if self._duration <= 0:
            return format_time(self._position)
        return f"{format_time(self._position)} / {format_time(self._duration)}"

    def _paint_eye_text(self, painter: QPainter, scale: float) -> None:
        """Draw the title in the O and the readouts in the S."""
        if self._geometry is None:
            return

        self._paint_marquee(painter, scale)

        # The readouts change once a second at most, so they are drawn
        # into a layer of their own and then simply laid down.
        layer, offset = self._readout_layer(scale)
        if layer is not None:
            painter.drawPixmap(offset, layer)

    def _readout_layer(self, scale: float):
        """The S's readouts, drawn once and then blitted.

        The time changes once a second and the format and the channel
        layout hardly ever change, so there is no sense in redrawing
        them - and the soft dark panel behind them - on every frame.
        """
        texts = (
            self._time_summary(),
            self._format_summary(),
            self._stereo_summary(),
        )
        key = (round(scale, 4),) + texts
        cached = self._readout_cache.get(key)
        if cached is not None:
            return cached

        geometry = self._geometry
        if geometry is None:
            return None, QPointF()
        layer = QPixmap(self._readout_size(scale))
        layer.fill(Qt.transparent)
        painter = QPainter(layer)
        offset = self._readout_offset(scale)
        painter.translate(-offset.x(), -offset.y())

        for region_id, text, font_px, colour, align, padding in (
            ("zone_right_time", texts[0], TIME_FONT_PX,
             TEXT_AMBER, Qt.AlignCenter, 0.0),
            ("zone_right_format", texts[1], FORMAT_FONT_PX,
             TEXT_LABEL, Qt.AlignLeft, 8.0),
            ("zone_right_stereo", texts[2], STEREO_FONT_PX,
             TEXT_LABEL, Qt.AlignCenter, 0.0),
        ):
            region = geometry.regions.get(region_id)
            if region is None or region.kind != "rect":
                continue
            x0, y0, x1, y1 = region.bounding_box()
            zone = QRectF(
                x0 * scale, y0 * scale, (x1 - x0) * scale, (y1 - y0) * scale
            )
            font = pick_font(round(font_px * scale))
            font = fit_font(text, font, zone.width() - 2 * padding, 6)
            draw_text_in_zone(
                painter,
                text,
                zone,
                font,
                colour=colour,
                glow_width=font.pixelSize() * GLOW_RATIO,
                align=align,
                padding=padding,
            )
        painter.end()

        if len(self._readout_cache) >= READOUT_CACHE_LIMIT:
            # The clock changes the key every second, so the cache is
            # emptied rather than left to grow: every entry holds a
            # picture, and only the newest one is ever used again.
            self._readout_cache.clear()
        self._readout_cache[key] = (layer, offset)
        return layer, offset

    def _readout_bounds(self, scale: float):
        """Where the S's readouts live, in window pixels."""
        geometry = self._geometry
        if geometry is None:
            return 0.0, 0.0, 1.0, 1.0
        left = top = float("inf")
        right = bottom = float("-inf")
        for region_id in ("zone_right_time", "zone_right_format",
                          "zone_right_stereo"):
            region = geometry.regions.get(region_id)
            if region is None:
                continue
            x0, y0, x1, y1 = region.bounding_box()
            left = min(left, x0)
            top = min(top, y0)
            right = max(right, x1)
            bottom = max(bottom, y1)
        if left > right:
            return 0.0, 0.0, 1.0, 1.0
        # Room for the soft panel behind the text, which reaches a
        # little beyond the zone it belongs to.
        margin = READOUT_MARGIN * scale
        return (
            left * scale - margin,
            top * scale - margin,
            right * scale + margin,
            bottom * scale + margin,
        )

    def _readout_offset(self, scale: float) -> QPointF:
        left, top, _, _ = self._readout_bounds(scale)
        return QPointF(left, top)

    def _readout_size(self, scale: float) -> QSize:
        left, top, right, bottom = self._readout_bounds(scale)
        return QSize(
            max(1, int(round(right - left))), max(1, int(round(bottom - top)))
        )

    def _paint_marquee(self, painter: QPainter, scale: float) -> None:
        """Draw the scrolling title inside the O's socket."""
        geometry = self._geometry
        if geometry is None:
            return
        path_region = geometry.regions.get("marquee_left")
        clip_region = geometry.regions.get("zone_left_text")
        if path_region is None or path_region.kind != "arc":
            return
        if clip_region is None or clip_region.kind != "ellipse":
            return

        text = self._marquee_title()
        path, shape = self._marquee_geometry(scale)
        if path is None or shape is None:
            return
        font = self._marquee_font(scale)

        if text != self._marquee_text:
            # A new title starts just inside the eye-patch, so it slides
            # in rather than appearing part-scrolled or clipped by the
            # patch's edge.
            self._marquee_text = text
            metrics = QFontMetricsF(font)
            first = metrics.horizontalAdvance(text[0]) if text else 0.0
            self._marquee_anchor = (first * 0.5) / scale
            self._marquee_offset = self._marquee_anchor

        painter.save()
        pen = QPen(
            MARQUEE_BORDER,
            max(1.0, 3.0 * scale),
            Qt.SolidLine,
            Qt.RoundCap,
            Qt.RoundJoin,
        )
        painter.setPen(pen)
        painter.setBrush(QBrush(MARQUEE_BACKING))
        painter.drawPath(shape)
        painter.setClipPath(shape, Qt.IntersectClip)
        draw_marquee(
            painter,
            text,
            path,
            self._marquee_offset * scale,
            font,
            TEXT_AMBER,
            glow_width=font.pixelSize() * GLOW_RATIO,
            gap=font.pixelSize() * MARQUEE_GAP_FACTOR,
        )
        painter.restore()

    def _marquee_geometry(self, scale: float):
        """The curve the title runs on, and the strip it rides in.

        Neither of them changes while the title scrolls, and both are
        expensive to work out - the arc is sampled at seven hundred
        points and the strip is built from them - so they are kept.
        """
        key = round(scale, 4)
        cached = self._marquee_cache.get(key)
        if cached is not None:
            return cached

        geometry = self._geometry
        if geometry is None:
            return None, None
        path_region = geometry.regions.get("marquee_left")
        if path_region is None or path_region.kind != "arc":
            return None, None
        (cx, cy), (rx, ry), (start, span) = path_region.points
        path = ArcPath(
            cx * scale, cy * scale, rx * scale, ry * scale, start, span
        )
        # The eye-patch: a dark strip laid across the eye along the
        # curve the title runs on. It reaches out past the pupil on
        # both sides, so it reads as a patch rather than as text in a
        # hole - and the upper part of the pupil stays visible above
        # it. The title is clipped inside the strip.
        shape = eye_patch_path(
            path,
            MARQUEE_BAND_ABOVE * scale,
            bulge=10.0 * scale,
            lead=30.0 * scale,
            below=MARQUEE_BAND_BELOW * scale,
        )
        self._marquee_cache[key] = (path, shape)
        return path, shape

    # ---- Screenshots -----------------------------------------------------

    def capture_screenshot(
        self,
        path: Optional[Path] = None,
        with_overlay: bool = False,
    ) -> Optional[Path]:
        """Save a screenshot of the window.

        With ``with_overlay`` the developer overlay is drawn into the
        capture, then removed again. Screenshots go to the application
        data folder by default, never into the source tree.
        """
        if path is None:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            path = SCREENSHOT_DIR / "skull.png"

        was_enabled = self._debug_enabled
        if with_overlay and not was_enabled:
            self._debug_enabled = True

        pixmap = self.grab()
        pixmap.save(str(path), "PNG")

        if with_overlay and not was_enabled:
            self._debug_enabled = False
            self.update()

        logger.info("Saved skull screenshot to %s", path)
        return path

    # ---- Recording -------------------------------------------------------

    def start_recording(self) -> None:
        """Begin recording the relic and the music that is playing.

        The recording is the running picture - the same paint path the
        window uses - and the music is taken from the file that is
        playing, so that the sound and the picture can be put back
        together afterwards.
        """
        recorder = self._recorder
        if recorder is None:
            return
        try:
            recorder.start()
        except RecordingError as exc:
            logger.warning("Could not start recording: %s", exc)
            self._report_recording_problem(str(exc))
            return
        # The recording may begin before the music does, so the window
        # has to keep painting: the dormant relic is what is being
        # recorded until the music starts.
        if not self._relic_timer.isActive():
            self._relic_timer.start()
        # The rune sounds are reported to the recorder while it runs,
        # so that they can be put into the file at the moment they
        # were heard.
        self._rune_sounds.set_event_sink(self._on_rune_sound)
        self._show_indicator()
        logger.info("Recording started")

    def stop_recording(self) -> None:
        """Finish the recording and offer to open where it went."""
        self._finish_recording(None)

    def set_framing(self, name: str) -> None:
        """Frame the demos this way from now on.

        The choice is remembered, so it is only needed once - the
        point of choosing it.
        """
        if name not in FRAMINGS:
            name = DEFAULT_FRAMING
        self._framing = name
        if self._recorder is not None:
            self._recorder.set_framing(framing_by_name(name))
        if self._on_framing_changed is not None:
            self._on_framing_changed(name)
        logger.info("Demos framed as %s", name)

    def framing(self) -> str:
        """How the demos are framed."""
        return self._framing

    def _finish_recording(self, reason: Optional[str]) -> None:
        """Stop the recording, save it, and say where it went."""
        recorder = self._recorder
        if recorder is None or not recorder.is_recording():
            self._hide_indicator()
            return
        self._hide_indicator()
        # The sounds are only reported while a recording is running,
        # so that nothing is recorded outside one.
        self._rune_sounds.clear_event_sink()
        # A recording with no sound in it is not what the user asked
        # for unless they asked for it, so they are asked.  A dormant
        # recording - one made while the music was stopped, which is
        # how the awakening is captured - is the case where it is
        # wanted, and the user says so.
        silent = not recorder.has_sound()
        if silent and not self._confirm_silent_recording():
            logger.info("The recording was thrown away: it had no sound")
            recorder.cancel()
            return
        try:
            path = recorder.stop(allow_silent=silent)
        except RecordingError as exc:
            logger.warning("The recording failed: %s", exc)
            self._report_recording_problem(str(exc))
            return
        if path is None:
            return
        if reason:
            logger.info("The recording ended early: %s", reason)
        self._offer_the_recording(
            path,
            silent=silent,
            music=recorder.has_music(),
            dropped=recorder.dropped_events(),
            notes=recorder.notes(),
        )

    def _confirm_silent_recording(self) -> bool:
        """Ask whether a recording with no sound is still wanted.

        A recording that is only a picture is not what "Record Demo"
        means to most people, and one that is saved without being
        asked for is a file they did not want and may not find.  So it
        is asked for, plainly, and the answer is what happens.
        """
        answer = QMessageBox.question(
            self,
            "Record Demo",
            "The recording has no sound.\n\n"
            "The music is taken from the file that is playing, and it "
            "was not playing while the recording was being made - so "
            "there is nothing to put beside the picture.\n\n"
            "Keep the recording without sound?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes

    def _watch_recording(self) -> None:
        """Keep an eye on a recording that is running.

        A recording whose sound does not match its picture is worse
        than no recording, so the recording ends - and keeps what it
        has - if the music is paused, seeked, stopped, changed or
        played at a different speed.
        """
        recorder = self._recorder
        if recorder is None or not recorder.is_recording():
            return
        reason = recorder.playback_broke()
        if reason:
            self._finish_recording(reason)
            return
        indicator = self._indicator
        if indicator is not None:
            indicator.set_elapsed(recorder.elapsed())

    def _show_indicator(self) -> None:
        """Put the little recording label beside the skull."""
        indicator = self._indicator
        if indicator is None:
            indicator = RecordingIndicator()
            self._indicator = indicator
        indicator.set_elapsed(0.0)
        indicator.move(self.geometry().right() + 8, self.geometry().top() + 8)
        indicator.show()

    def _hide_indicator(self) -> None:
        """Take the recording label away."""
        indicator = self._indicator
        if indicator is not None:
            indicator.hide()

    def _report_recording_problem(self, message: str) -> None:
        """Tell the user that a recording did not work.

        When the reason is that there is no FFmpeg, the message offers
        to go and find one, and the choice is remembered so that it is
        only needed once.
        """
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Record Demo")
        box.setText(message)
        browse = None
        if "FFmpeg" in message:
            browse = box.addButton(
                "Browse for FFmpeg...", QMessageBox.ButtonRole.ActionRole
            )
        box.addButton("Close", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if browse is not None and box.clickedButton() is browse:
            self._browse_for_ffmpeg()

    def _browse_for_ffmpeg(self) -> None:
        """Let the user point at an FFmpeg, and remember it.

        The file is run before it is accepted: a file that is there but
        would not work is worse than no file at all, because the
        recording would fail later with a worse message.
        """
        start = self._recorder.ffmpeg_path() if self._recorder else ""
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Choose FFmpeg",
            str(Path(start).parent) if start else "",
            "Programs (*.exe);;All files (*)",
        )
        if not chosen:
            return
        problem = verify_ffmpeg(Path(chosen))
        if problem:
            QMessageBox.warning(
                self,
                "Record Demo",
                f"That FFmpeg would not work:\n{chosen}\n\n{problem}",
            )
            return
        self._ffmpeg_path = chosen
        if self._recorder is not None:
            self._recorder.set_ffmpeg_path(chosen)
        if self._on_ffmpeg_changed is not None:
            self._on_ffmpeg_changed(chosen)
        logger.info("FFmpeg set to %s", chosen)

    def _offer_the_recording(
        self,
        path: Path,
        silent: bool = False,
        music: bool = True,
        dropped: int = 0,
        notes: Optional[list[str]] = None,
    ) -> None:
        """Say where the recording went, and offer to open it.

        A recording with no sound is said so, and said why: the player
        is told that the music never started, because a silent file in
        the Videos folder with nothing said about it is the kind of
        thing that looks like a fault.

        Sounds that were left out are said so too.  A sound that is
        quietly not in the file is a sound the player cannot account
        for.

        And so is anything the recording cannot show.  A recording that
        is not quite what was heard says so rather than passing for
        one that is.
        """
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle("Record Demo")
        if silent:
            box.setText(
                f"The recording is saved as:\n{path}\n\n"
                "It has no sound: the music never started while it was "
                "being recorded.  Press play during the recording and "
                "the sound will be in it."
            )
        elif not music:
            box.setText(
                f"The recording is saved as:\n{path}\n\n"
                "It has no music: the music never started while it was "
                "being recorded.  The rune sounds are in it."
            )
        else:
            box.setText(f"The recording is saved as:\n{path}")
        said = []
        if dropped:
            said.append(
                f"{dropped} of the rune sounds fell outside the recording "
                "and are not in it: they were heard after the last frame."
            )
        for note in notes or ():
            said.append(note)
        if said:
            box.setInformativeText("\n\n".join(said))
        open_button = box.addButton(
            "Open Folder", QMessageBox.ButtonRole.AcceptRole
        )
        box.addButton("Close", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is open_button:
            self._open_folder(path.parent)

    @staticmethod
    def _open_folder(folder: Path) -> None:
        """Open a folder in the file manager."""
        try:
            os.startfile(str(folder))  # noqa: S606 - Windows' own shell
        except (AttributeError, OSError) as exc:  # pragma: no cover
            logger.warning("Could not open %s: %s", folder, exc)

    # ---- Persistence -----------------------------------------------------

    def save_state(self) -> dict:
        """Collect the state that should survive a restart."""
        state = {
            "skull_scale": self._scale_factor,
            "skull_x": self.x(),
            "skull_y": self.y(),
            "skull_playlist_visible": self.playlist_visible(),
            "skull_debug_overlay": self.debug_overlay_enabled(),
            "ffmpeg_path": self._ffmpeg_path,
        }
        if self._playlist_window is not None:
            state["skull_playlist_x"] = self._playlist_window.x()
            state["skull_playlist_y"] = self._playlist_window.y()
            state["skull_playlist_w"] = self._playlist_window.width()
            state["skull_playlist_h"] = self._playlist_window.height()
        return state

    def restore_state(self, state: dict) -> None:
        """Restore position, scale and playlist geometry."""
        mode = state.get("relic_mode")
        if isinstance(mode, str) and mode:
            # A mode that was never unlocked is not put on: the file
            # may have been edited by hand, and the player is not to
            # be shown a ritual they have not found.
            if (
                mode == STANDARD
                or self._puzzle.is_unlocked(mode)
                or (mode == ALIEN and self._alien_unlocked)
            ):
                self.set_relic_mode(mode)
        factor = state.get("skull_scale")
        if isinstance(factor, (int, float)):
            self.set_scale_factor(float(factor))

        x = state.get("skull_x")
        y = state.get("skull_y")
        if isinstance(x, int) and isinstance(y, int):
            self.move(x, y)
            self._ensure_on_screen()

        if state.get("skull_playlist_visible"):
            window = self.playlist_window()
            px = state.get("skull_playlist_x")
            py = state.get("skull_playlist_y")
            if isinstance(px, int) and isinstance(py, int):
                window.move(px, py)
            pw = state.get("skull_playlist_w")
            ph = state.get("skull_playlist_h")
            if isinstance(pw, int) and isinstance(ph, int) and pw > 0 and ph > 0:
                window.resize(pw, ph)
            window.show()

    def _ensure_on_screen(self) -> None:
        """Move the window onto a visible screen if it is off-desktop."""
        screens = QGuiApplication.screens()
        if not screens:
            return
        frame = self.frameGeometry()
        for screen in screens:
            available = screen.availableGeometry()
            if available.intersects(frame):
                return
        # Nowhere visible: centre on the primary screen.
        primary = QGuiApplication.primaryScreen()
        if primary is None:
            return
        available = primary.availableGeometry()
        self.move(
            available.center().x() - self.width() // 2,
            available.center().y() - self.height() // 2,
        )
