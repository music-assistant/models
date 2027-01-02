"""Models for room correction: measuring sessions, their results and the saved corrections."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from mashumaro import DataClassDictMixin


class RoomCorrectionVariant(StrEnum):
    """
    A version of a room correction.

    The maps by version hold the version names as plain strings, so two versions a client does
    not know yet keep their names and values apart.
    """

    # no correction, played as loud as the selected version while comparing
    OFF = "off"
    # parametric EQ bands, the recommended version
    PARAMETRIC = "parametric"
    # a detailed level correction as FIR taps
    DETAILED = "detailed"
    # detailed, with the timing of the bass corrected too
    BASS_TIMING = "bass_timing"
    # detailed, with the timing of the whole range corrected too
    FULL_TIMING = "full_timing"
    # a version this client does not know
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionVariant:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionMode(StrEnum):
    """What a measurement corrects for."""

    # one seat, measured at spots around the listener's head
    SEAT = "seat"
    # the whole room, measured at the places people listen
    ROOM = "room"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionMode:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionState(StrEnum):
    """State of a room correction session."""

    WAITING_FOR_MIC = "waiting_for_mic"
    # test noise plays while the user sets the test volume
    LEVEL = "level"
    PHONE_CHECK = "phone_check"
    READY = "ready"
    MEASURING = "measuring"
    SPOT_DONE = "spot_done"
    COMPUTING = "computing"
    RESULT = "result"
    APPLIED = "applied"
    FAILED = "failed"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionState:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionErrorCode(StrEnum):
    """Why a command or a step failed, a session ended or a version is not allowed."""

    NO_VOLUME_CONTROL = "no_volume_control"
    GROUPED_PLAYER = "grouped_player"
    MULTI_CHANNEL_OUTPUT = "multi_channel_output"
    ROOM_MODE = "room_mode"
    QUICK = "quick"
    PHASE_UNUSABLE = "phase_unusable"
    NO_CAPTURE = "no_capture"
    CAPTURE_LOST = "capture_lost"
    INVALID_STATE = "invalid_state"
    UNKNOWN_SESSION = "unknown_session"
    UNKNOWN_PROFILE = "unknown_profile"
    UNKNOWN_VARIANT = "unknown_variant"
    TOO_FEW_SPOTS = "too_few_spots"
    PLAYBACK_FAILED = "playback_failed"
    ANALYSIS_FAILED = "analysis_failed"
    REPLACED = "replaced"
    SESSION_EXISTS = "session_exists"
    INVALID_CALIBRATION = "invalid_calibration"
    NO_PAIR_CANCEL = "no_pair_cancel"
    NOT_ADJUSTABLE = "not_adjustable"
    UNSAVED_RESULT = "unsaved_result"
    IDLE_CLOSED = "idle_closed"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionErrorCode:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionIssueSeverity(StrEnum):
    """How much an issue matters for its measurement step."""

    # a note, the step counts
    INFO = "info"
    # measure the step again, another try usually helps, or continue anyway
    REPEAT = "repeat"
    # measure the step again after changing something such as the volume, or continue anyway
    REFUSE = "refuse"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionIssueSeverity:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionIssueCode(StrEnum):
    """What an issue found in the recording of a measurement step is."""

    CLIPPING = "clipping"
    GAIN_CONTROL_COMPENSATED = "gain_control_compensated"
    GAIN_CONTROL_UNCHECKED = "gain_control_unchecked"
    GAIN_CONTROL_UNCORRECTABLE = "gain_control_uncorrectable"
    IMPULSE_NOISE = "impulse_noise"
    LEVEL_DEPENDENT = "level_dependent"
    PHONE_MOVED = "phone_moved"
    PHONE_UNSTEADY = "phone_unsteady"
    RECORDING_HICCUP = "recording_hiccup"
    RECORDING_REPAIRED = "recording_repaired"
    SAME_SPOT = "same_spot"
    SPEAKER_CHANGED = "speaker_changed"
    SPEAKER_LIMITER = "speaker_limiter"
    SPEAKER_NOT_HEARD = "speaker_not_heard"
    SPEAKER_RATE_UNSTEADY = "speaker_rate_unsteady"
    SUDDEN_SOUND = "sudden_sound"
    TOO_NOISY = "too_noisy"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionIssueCode:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionNoiseCause(StrEnum):
    """Why a spot is too noisy to measure."""

    SUDDEN_SOUNDS = "sudden_sounds"
    STEADY_NOISE = "steady_noise"
    WEAK_SPEAKER = "weak_speaker"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionNoiseCause:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionOption(StrEnum):
    """
    The design options of a result this version knows, which every version is designed with.

    The fields that carry options hold their names as plain strings, so an option a client does
    not know yet keeps its name and value.
    """

    # correct above the bass even from fewer than 3 spots
    FULL_RANGE = "full_range"
    # correct every measured frequency whatever its confidence, with wider limits
    STRONG_CORRECTION = "strong_correction"
    # trust the microphone fully from 20 Hz to 20 kHz
    IGNORE_MIC_LIMITS = "ignore_mic_limits"
    # cut the bass modes that ring alike at every spot
    RINGING_CORRECTION = "ringing_correction"
    # lift broad dips every spot agrees on by up to 6 dB
    DIP_LIFT = "dip_lift"
    # let the stereo pair cancel the modes it can
    PAIR_CANCEL = "pair_cancel"
    # boost no bass where the speaker was seen to process its own bass
    RESPECT_SPEAKER_BASS = "respect_speaker_bass"


class RoomCorrectionSpotStatus(StrEnum):
    """Status of a measured spot."""

    # recorded, its analysis runs in the background
    ANALYZING = "analyzing"
    OK = "ok"
    # left out, by the user or by the result
    DROPPED = "dropped"
    # to be measured again
    REPEAT = "repeat"
    # refused, then left out of the result with continue anyway
    FAILED = "failed"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionSpotStatus:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionSpotHint(StrEnum):
    """Where to hold the microphone for the next spot."""

    SEAT = "seat"
    LEFT = "left"
    RIGHT = "right"
    FORWARD = "forward"
    BACK = "back"
    ROOM_OTHER = "room_other"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionSpotHint:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionProgressStage(StrEnum):
    """The work a session's progress follows."""

    MEASURING = "measuring"
    ANALYZING = "analyzing"
    COMBINING = "combining"
    DESIGNING = "designing"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionProgressStage:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionCapturePlatform(StrEnum):
    """The kind of client that records a measurement."""

    ANDROID = "android"
    IOS = "ios"
    DESKTOP = "desktop"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionCapturePlatform:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionLevelHint(StrEnum):
    """How well the microphone hears the test signals at the current volume."""

    NOT_HEARD = "not_heard"
    TOO_QUIET = "too_quiet"
    GOOD = "good"
    TOO_LOUD = "too_loud"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionLevelHint:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class RoomCorrectionSoundPreset(StrEnum):
    """The target curve a correction is designed for."""

    NEUTRAL = "neutral"
    WARM = "warm"
    BRIGHT = "bright"
    # Neutral without following the speaker's own balance
    REFERENCE = "reference"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> RoomCorrectionSoundPreset:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


@dataclass(kw_only=True)
class RoomCorrectionSetting(DataClassDictMixin):
    """Whether a player plays room correction and the saved correction it plays."""

    # the player whose DSP config the asked player plays with, which owns the saved corrections
    player_id: str
    enabled: bool = False
    # kept while room correction is off
    profile_id: str | None = None
    # why room correction cannot play on the player as it is set up now, None while it can
    unavailable_reason: RoomCorrectionErrorCode | None = None


@dataclass(kw_only=True)
class RoomCorrectionSound(DataClassDictMixin):
    """The sound a correction is designed for: a target preset with bass and treble on top."""

    preset: RoomCorrectionSoundPreset = RoomCorrectionSoundPreset.NEUTRAL
    # both in steps of 1.5 dB, at most 15 dB either way
    bass_db: float = 0.0
    treble_db: float = 0.0


@dataclass(kw_only=True)
class RoomCorrectionDesign(DataClassDictMixin):
    """A sound with the design options a correction is designed with."""

    sound: RoomCorrectionSound = field(default_factory=RoomCorrectionSound)
    # by option name, see RoomCorrectionOption
    options: dict[str, bool] = field(default_factory=dict)


@dataclass(kw_only=True)
class RoomCorrectionSummary(DataClassDictMixin):
    """What a version corrects, in short."""

    # lowest and highest frequency in Hz, None when the version corrects nothing
    corrected_range_hz: list[float] | None = None
    # the gaps inside the corrected range that stay as they are
    unchanged_ranges_hz: list[list[float]] = field(default_factory=list)


@dataclass(kw_only=True)
class RoomCorrectionProfile(DataClassDictMixin):
    """A saved room correction of a player."""

    profile_id: str
    name: str
    # epoch seconds
    created_at: float
    # the measurement it was saved from
    session_id: str
    variant: RoomCorrectionVariant = RoomCorrectionVariant.PARAMETRIC
    sound: RoomCorrectionSound = field(default_factory=RoomCorrectionSound)
    # by option name, see RoomCorrectionOption
    options: dict[str, bool] = field(default_factory=dict)
    # its bands can be downloaded as an Equalizer APO file
    equalizer_apo: bool = False
    # the recordings of its measurement can be downloaded
    recordings_kept: bool = False


@dataclass(kw_only=True)
class RoomCorrectionCalibration(DataClassDictMixin):
    """A stored microphone calibration file."""

    calibration_id: str
    name: str


@dataclass(kw_only=True)
class RoomCorrectionCapture(DataClassDictMixin):
    """The client that records a session."""

    connected: bool = False
    platform: RoomCorrectionCapturePlatform = RoomCorrectionCapturePlatform.UNKNOWN
    model: str = ""
    # the microphone level, updated about once a second
    level_dbfs: float | None = None


@dataclass(kw_only=True)
class RoomCorrectionQuietCheck(DataClassDictMixin):
    """How quiet the room was during the phone check."""

    ok: bool


@dataclass(kw_only=True)
class RoomCorrectionQuietLive(DataClassDictMixin):
    """The quiet check while it records."""

    # quiet enough below this, None without an earlier check to take it from
    limit_dbfs: float | None = None


@dataclass(kw_only=True)
class RoomCorrectionLevelCheck(DataClassDictMixin):
    """How well the microphone heard the test signals of the phone check."""

    ok: bool
    # too_loud or too_quiet, None when the test volume is fine
    hint: RoomCorrectionLevelHint | None = None


@dataclass(kw_only=True)
class RoomCorrectionSelfTest(DataClassDictMixin):
    """Whether the microphone changes its own gain, which the measurement has to correct."""

    ok: bool
    # the analysis corrected the microphone's gain changes
    compensated: bool = False


@dataclass(kw_only=True)
class RoomCorrectionChecks(DataClassDictMixin):
    """The results of the phone check at the current test volume, all None before it ran."""

    quiet: RoomCorrectionQuietCheck | None = None
    # only while the quiet check records
    quiet_live: RoomCorrectionQuietLive | None = None
    level: RoomCorrectionLevelCheck | None = None
    self_test: RoomCorrectionSelfTest | None = None


@dataclass(kw_only=True)
class RoomCorrectionIssue(DataClassDictMixin):
    """
    A problem found in the recording of a measurement step, the client maps its code to text.

    Unlike an error, a step can have several issues and still count, as their severity says.
    """

    code: RoomCorrectionIssueCode
    severity: RoomCorrectionIssueSeverity
    # the speaker's name, see AudioChannel for the known names
    channel: str | None = None
    # the earlier spot a same_spot issue matches, counts from 0
    spot: int | None = None
    cause: RoomCorrectionNoiseCause | None = None
    # low and high Hz of each band the issue concerns: where the noise wins or the tone changes
    # with the volume
    ranges_hz: list[list[float]] | None = None


@dataclass(kw_only=True)
class RoomCorrectionSpot(DataClassDictMixin):
    """A measured spot."""

    # counts from 0
    index: int
    status: RoomCorrectionSpotStatus
    issues: list[RoomCorrectionIssue] = field(default_factory=list)


@dataclass(kw_only=True)
class RoomCorrectionSweep(DataClassDictMixin):
    """The test sweep the player plays now."""

    # the speaker's name, see AudioChannel
    channel: str
    # counts from 0
    repeat: int
    repeats: int
    # the seat's quieter sweep after the repeats of the first spot
    level_check: bool = False


@dataclass(kw_only=True)
class RoomCorrectionLiveLevel(DataClassDictMixin):
    """How well the microphone hears the test noise of the volume step, kept after it stops."""

    # the worst octave over the room's own noise
    snr_db: float
    hint: RoomCorrectionLevelHint
    seconds_left: int
    # the noise stopped on its own after the time limit
    timed_out: bool = False


@dataclass(kw_only=True)
class RoomCorrectionProgress(DataClassDictMixin):
    """How far the running work is."""

    stage: RoomCorrectionProgressStage
    # 0 to 1, of the stage or, while computing, of the whole computation
    fraction: float
    # until the running work is done: a spot until its analysis, else the whole computation,
    # None without an estimate
    seconds_left: int | None = None
    # until the running step is done: the recording while measuring, else the stage
    step_seconds_left: int | None = None


@dataclass(kw_only=True)
class RoomCorrectionVariantInfo(DataClassDictMixin):
    """What a result offers of one version."""

    # why it is not offered, None when it is: room_mode, quick or phase_unusable
    not_allowed: RoomCorrectionErrorCode | None = None


@dataclass(kw_only=True)
class RoomCorrectionRingingMode(DataClassDictMixin):
    """A bass mode that keeps sounding, before and after the ringing correction cuts it."""

    freq_hz: float
    # the speakers' names, see AudioChannel
    channels: list[str]
    before_s: float
    after_s: float


@dataclass(kw_only=True)
class RoomCorrectionChannelTiming(DataClassDictMixin):
    """How late the bass of a speaker arrives at the seat compared to 2-8 kHz."""

    before_ms: float
    # by timing version name, see RoomCorrectionVariant
    after_ms: dict[str, float] = field(default_factory=dict)


@dataclass(kw_only=True)
class RoomCorrectionCentering(DataClassDictMixin):
    """How the right speaker compares to the left one at the seat."""

    # positive when the right speaker plays louder
    level_db: float
    # positive when the right speaker arrives later
    delay_ms: float
    # the versions hold the earlier speaker back, only in a seat session
    delay_applied: bool = False


@dataclass(kw_only=True)
class RoomCorrectionReflection(DataClassDictMixin):
    """An early reflection the measured spots show, strong enough to point out."""

    # how much longer its path is than the direct sound's
    extra_cm: float
    # the names of the speakers it follows, see AudioChannel
    channels: list[str]
    # how many of the measured spots showed it
    spots: int
    spots_total: int


@dataclass(kw_only=True)
class RoomCorrectionEarlySound(DataClassDictMixin):
    """
    The energy over the first milliseconds at the first kept spot, usually the seat.

    In dB relative to the direct sound. Unlike the reflections, it is one spot's whole curve.
    """

    ms: list[float]
    db: list[float]


@dataclass(kw_only=True)
class RoomCorrectionRoomChannel(DataClassDictMixin):
    """One speaker in the room before and after a version, its curves on the view's frequencies."""

    before_db: list[float]
    # without the version's overall level change
    after_db: list[float]


@dataclass(kw_only=True)
class RoomCorrectionAboutRoom(DataClassDictMixin):
    """The room before and after the selected version, for the view that explains the room."""

    freq_hz: list[float]
    # by speaker name, see AudioChannel
    channels: dict[str, RoomCorrectionRoomChannel] = field(default_factory=dict)


@dataclass(kw_only=True)
class RoomCorrectionResult(DataClassDictMixin):
    """The result of a measurement, for its current sound and design options."""

    # by version name, see RoomCorrectionVariant
    variants: dict[str, RoomCorrectionVariantInfo]
    # for the selected version
    summary: RoomCorrectionSummary
    about_room: RoomCorrectionAboutRoom
    # how many dB quieter each designed version plays than the player without correction, by
    # version name
    quieter_db: dict[str, float] = field(default_factory=dict)
    recommended: RoomCorrectionVariant = RoomCorrectionVariant.PARAMETRIC
    # the version picked on the result page, never off, designed first after the design changes
    selected: RoomCorrectionVariant = RoomCorrectionVariant.PARAMETRIC
    design: RoomCorrectionDesign = field(default_factory=RoomCorrectionDesign)
    # the names of the options that can change the design of this result now, in the order to
    # show them
    available_options: list[str] = field(default_factory=list)
    # by option name
    default_options: dict[str, bool] = field(default_factory=dict)
    # corrects only the bass, for the current options
    quick: bool = False
    # Neutral, Warm and Bright follow the speaker's own balance, else Neutral equals Reference
    follows_speaker: bool = True
    # by speaker name, see AudioChannel, None for a room measurement, a quick result, or timing
    # that could not be measured
    timing: dict[str, RoomCorrectionChannelTiming] | None = None
    ringing: list[RoomCorrectionRingingMode] = field(default_factory=list)
    # None unless the session measured just a left and a right speaker
    centering: RoomCorrectionCentering | None = None
    reflections: list[RoomCorrectionReflection] = field(default_factory=list)
    # the speaker was seen to process its own bass
    speaker_bass: bool = False
    # by speaker name, see AudioChannel, a speaker whose recording is too short is left out
    early_sound: dict[str, RoomCorrectionEarlySound] = field(default_factory=dict)


@dataclass(kw_only=True)
class RoomCorrectionSession(DataClassDictMixin):
    """A room correction session: a measurement, or a saved correction opened to change it."""

    session_id: str
    player_id: str
    mode: RoomCorrectionMode
    # the names of the speakers it measures, see AudioChannel
    channels: list[str]
    state: RoomCorrectionState
    # from 0, a spot to measure again comes first
    next_spot: int = 0
    spots_recommended: int = 0
    # the result is computed once this many spots are measured
    spots_max: int = 0
    spot_hint: RoomCorrectionSpotHint = RoomCorrectionSpotHint.SEAT
    # the phone check passed, or the user continued past it
    phone_checked: bool = False
    # the commands of the measuring steps the session accepts now
    can_measure: bool = False
    can_set_volume: bool = False
    can_start_level: bool = False
    can_skip: bool = False
    can_continue_anyway: bool = False
    can_finish: bool = False
    # the volume the test signals play at, 0 in a session of profiles/edit
    volume: int = 0
    # seconds until the recommended spots are measured and analyzed, None
    # before the phone check passed and once measuring ended
    measurement_seconds_left: int | None = None
    capture: RoomCorrectionCapture | None = None
    calibration: RoomCorrectionCalibration | None = None
    checks: RoomCorrectionChecks = field(default_factory=RoomCorrectionChecks)
    # the issues of the latest step
    issues: list[RoomCorrectionIssue] = field(default_factory=list)
    spots: list[RoomCorrectionSpot] = field(default_factory=list)
    sweep: RoomCorrectionSweep | None = None
    live_level: RoomCorrectionLiveLevel | None = None
    result: RoomCorrectionResult | None = None
    # the saved correction a session of profiles/edit changes, None for a measurement
    profile_id: str | None = None
    # the version the player previews, None while it plays its own sound
    preview: RoomCorrectionVariant | None = None
    # a preview or design switch was accepted and is not heard yet
    preview_switching: bool = False
    # epoch seconds
    started_at: float = 0.0
    progress: RoomCorrectionProgress | None = None
    # why the last step failed or the session ended, cleared once a step succeeds
    error: RoomCorrectionErrorCode | None = None
    # started with keep_recordings: its recordings are written to the server and can be
    # downloaded while they are kept
    recordings_kept: bool = False
