"""All DSP (Digital Signal Processing) related models."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from typing import Literal

from mashumaro import DataClassDictMixin

# ruff: noqa: S105


class AudioChannel(StrEnum):
    """Enum of all channel targets for DSP filters."""

    ALL = "ALL"
    FL = "FL"
    FR = "FR"
    FC = "FC"
    LFE = "LFE"
    BL = "BL"
    BR = "BR"
    SL = "SL"
    SR = "SR"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> AudioChannel:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


class DSPFilterType(StrEnum):
    """Enum of all supported DSP Filter Types."""

    PARAMETRIC_EQ = "parametric_eq"
    TONE_CONTROL = "tone_control"
    GAIN = "gain"
    BALANCE = "balance"
    CONVOLUTION = "convolution"
    HIGH_LOW_PASS = "high_low_pass"
    STEREO_WIDTH = "stereo_width"
    CROSSFEED = "crossfeed"
    TRANSPOSE = "transpose"
    SAFETY_LIMITER = "safety_limiter"
    COMPRESSOR = "compressor"
    LOUDNESS = "loudness"
    DELAY = "delay"
    BASS_MANAGEMENT = "bass_management"


@dataclass
class DSPFilterBase(DataClassDictMixin):
    """Base model for all DSP filters."""

    # Enable/disable this filter
    enabled: bool

    def validate(self) -> None:
        """Validate the DSP filter."""


class ParametricEQBandType(StrEnum):
    """Enum for Parametric EQ band types."""

    PEAK = "peak"
    HIGH_SHELF = "high_shelf"
    LOW_SHELF = "low_shelf"
    HIGH_PASS = "high_pass"
    LOW_PASS = "low_pass"
    NOTCH = "notch"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> ParametricEQBandType:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN


@dataclass
class ParametricEQBand(DataClassDictMixin):
    """Model for a single Parametric EQ band."""

    # Center frequency of the band in Hz
    frequency: float = 1000.0
    # Q factor, changes the bandwidth of the band
    q: float = 1.0
    # Gain in dB, can be negative or positive
    gain: float = 0.0
    # Equalizer band type, changes the behavior of the band
    type: ParametricEQBandType = ParametricEQBandType.PEAK
    # Enable/disable the band
    enabled: bool = True
    # Channel to apply the band to
    channel: AudioChannel = AudioChannel.ALL


@dataclass
class ParametricEQFilter(DSPFilterBase):
    """Model for a Parametric EQ filter."""

    preamp: float | None = 0.0
    # Additional per-channel preamp values, they are less efficient than the global preamp setting,
    # but are required for some use cases
    # AudioChannel.ALL is not allowed here, use the global preamp setting instead
    per_channel_preamp: dict[AudioChannel, float] = field(default_factory=dict)
    type: Literal[DSPFilterType.PARAMETRIC_EQ] = DSPFilterType.PARAMETRIC_EQ
    bands: list[ParametricEQBand] = field(default_factory=list)

    def validate(self) -> None:
        """Validate the Parametric EQ filter."""
        if self.preamp and (not -60.0 <= self.preamp <= 60.0):
            raise ValueError("Preamp must be in the range -60.0 to 60.0 dB")
        if AudioChannel.ALL in self.per_channel_preamp:
            raise ValueError("AudioChannel.ALL is not allowed in per_channel_preamp")
        if AudioChannel.UNKNOWN in self.per_channel_preamp:
            raise ValueError("AudioChannel.UNKNOWN is not allowed in per_channel_preamp")
        for gain in self.per_channel_preamp.values():
            if not -60.0 <= gain <= 60.0:
                raise ValueError("Preamp must be in the range -60.0 to 60.0 dB")
        # Validate bands
        for band in self.bands:
            if not 0.0 < band.frequency <= 100000.0:
                raise ValueError("Band frequency must be in the range 0.0 to 100000.0 Hz")
            if not 0.01 <= band.q <= 100.0:
                raise ValueError("Band Q factor must be in the range 0.01 to 100.0")
            if not -60.0 <= band.gain <= 60.0:
                raise ValueError("Band gain must be in the range -60.0 to 60.0 dB")


@dataclass
class ToneControlFilter(DSPFilterBase):
    """Model for a Tone Control filter."""

    type: Literal[DSPFilterType.TONE_CONTROL] = DSPFilterType.TONE_CONTROL
    # Bass level in dB, can be negative or positive
    bass_level: float = 0.0
    # Mid level in dB, can be negative or positive
    mid_level: float = 0.0
    # Treble level in dB, can be negative or positive
    treble_level: float = 0.0

    def validate(self) -> None:
        """Validate the Tone Control filter."""
        # Validate bass level
        if not -60.0 <= self.bass_level <= 60.0:
            raise ValueError("Bass level must be in the range -60.0 to 60.0 dB")
        # Validate mid level
        if not -60.0 <= self.mid_level <= 60.0:
            raise ValueError("Mid level must be in the range -60.0 to 60.0 dB")
        # Validate treble level
        if not -60.0 <= self.treble_level <= 60.0:
            raise ValueError("Treble level must be in the range -60.0 to 60.0 dB")


@dataclass
class GainFilter(DSPFilterBase):
    """Model for a Gain filter."""

    type: Literal[DSPFilterType.GAIN] = DSPFilterType.GAIN
    # Gain in dB, can be negative or positive
    gain: float = 0.0

    def validate(self) -> None:
        """Validate the Gain filter."""
        if not -60.0 <= self.gain <= 60.0:
            raise ValueError("Gain must be in the range -60.0 to 60.0 dB")


@dataclass
class BalanceFilter(DSPFilterBase):
    """Model for a stereo Balance filter."""

    type: Literal[DSPFilterType.BALANCE] = DSPFilterType.BALANCE
    # Balance position from -100 (full left) to +100 (full right), 0 is centered.
    # The channel opposite to the direction is attenuated.
    balance: float = 0.0

    def validate(self) -> None:
        """Validate the Balance filter."""
        if not -100.0 <= self.balance <= 100.0:
            raise ValueError("Balance must be in the range -100.0 to 100.0")


@dataclass
class ConvolutionFilter(DSPFilterBase):
    """Model for a Convolution (impulse response) filter."""

    type: Literal[DSPFilterType.CONVOLUTION] = DSPFilterType.CONVOLUTION
    # Identifier of the stored impulse response to convolve with.
    # Empty means none is selected yet; the server treats that as a no-op,
    # so it is not validated here.
    ir_id: str = ""
    # Output gain in dB applied after the convolution, can be negative or positive
    gain: float = 0.0
    # Mono impulse response per speaker, used on a stream wider than stereo.
    # An empty map leaves a stereo stream on ir_id and skips a wider stream.
    per_channel_irs: dict[AudioChannel, str] = field(default_factory=dict)

    def validate(self) -> None:
        """Validate the Convolution filter."""
        if not -60.0 <= self.gain <= 60.0:
            raise ValueError("Gain must be in the range -60.0 to 60.0 dB")
        if AudioChannel.ALL in self.per_channel_irs:
            raise ValueError("AudioChannel.ALL is not allowed in per_channel_irs")
        if AudioChannel.UNKNOWN in self.per_channel_irs:
            raise ValueError("AudioChannel.UNKNOWN is not allowed in per_channel_irs")


class HighLowPassMode(StrEnum):
    """Direction of a High/Low-pass filter."""

    HIGH_PASS = "high_pass"
    LOW_PASS = "low_pass"

    @classmethod
    def _missing_(cls, _: object) -> HighLowPassMode:
        """Set default enum member if an unknown value is provided."""
        return cls.HIGH_PASS


class HighLowPassSlope(IntEnum):
    """Steepness of a High/Low-pass filter, in dB per octave."""

    DB12 = 12
    DB24 = 24
    DB48 = 48

    @classmethod
    def _missing_(cls, _: object) -> HighLowPassSlope:
        """Set default enum member if an unknown value is provided."""
        return cls.DB12


@dataclass
class HighLowPassFilter(DSPFilterBase):
    """Model for a High-pass / Low-pass filter."""

    type: Literal[DSPFilterType.HIGH_LOW_PASS] = DSPFilterType.HIGH_LOW_PASS
    # High-pass removes content below the cutoff; low-pass removes content above it
    mode: HighLowPassMode = HighLowPassMode.HIGH_PASS
    # Cutoff (corner) frequency in Hz
    frequency: float = 80.0
    # Filter steepness in dB per octave
    slope: HighLowPassSlope = HighLowPassSlope.DB12
    # Channel the filter applies to. ALL keeps the previous behaviour of every channel.
    channel: AudioChannel = AudioChannel.ALL

    def validate(self) -> None:
        """Validate the High/Low-pass filter."""
        if not 20.0 <= self.frequency <= 20000.0:
            raise ValueError("Cutoff frequency must be in the range 20.0 to 20000.0 Hz")
        # An exact type check (not ==) so a raw 12.0 float cannot slip through
        # and get serialized back out as a float
        if type(self.slope) is not HighLowPassSlope:
            raise ValueError("Slope must be one of 12, 24 or 48 dB/octave")


@dataclass
class StereoWidthFilter(DSPFilterBase):
    """Model for a Stereo Width filter."""

    type: Literal[DSPFilterType.STEREO_WIDTH] = DSPFilterType.STEREO_WIDTH
    # Stereo width multiplier applied to the side (L-R) signal.
    # 1.0 = unchanged, 0.0 = mono (dual-mono), >1.0 = wider. The center
    # (mid) signal is left untouched.
    width: float = 1.0

    def validate(self) -> None:
        """Validate the Stereo Width filter."""
        if not 0.0 <= self.width <= 2.0:
            raise ValueError("Width must be in the range 0.0 to 2.0")


@dataclass
class CrossfeedFilter(DSPFilterBase):
    """Model for a headphone Crossfeed filter."""

    type: Literal[DSPFilterType.CROSSFEED] = DSPFilterType.CROSSFEED
    # Crossfeed strength; 0.0 = subtle, 1.0 = maximum blending of L/R.
    strength: float = 0.2
    # Soundstage wideness (maps to ffmpeg crossfeed "range").
    soundstage: float = 0.5

    def validate(self) -> None:
        """Validate the Crossfeed filter."""
        if not 0.0 <= self.strength <= 1.0:
            raise ValueError("Strength must be in the range 0.0 to 1.0")
        if not 0.0 <= self.soundstage <= 1.0:
            raise ValueError("Soundstage must be in the range 0.0 to 1.0")


@dataclass
class TransposeFilter(DSPFilterBase):
    """Model for a Transpose (pitch shift) filter."""

    type: Literal[DSPFilterType.TRANSPOSE] = DSPFilterType.TRANSPOSE
    # Shift in semitones, negative is down and positive is up. 0.0 leaves the
    # audio unchanged. Fractional values are allowed so alternative concert
    # pitches can be expressed (A=432Hz is roughly -0.318 semitones).
    semitones: float = 0.0

    def validate(self) -> None:
        """Validate the Transpose filter."""
        if not -12.0 <= self.semitones <= 12.0:
            raise ValueError("Semitones must be in the range -12.0 to 12.0")


@dataclass
class SafetyLimiterFilter(DSPFilterBase):
    """Model for a Safety Limiter filter."""

    type: Literal[DSPFilterType.SAFETY_LIMITER] = DSPFilterType.SAFETY_LIMITER
    # Output ceiling in dB (0 = full scale); the signal is held below this level.
    # Default matches the server's global output limiter ceiling.
    ceiling: float = -2.0

    def validate(self) -> None:
        """Validate the Safety Limiter filter."""
        if not -24.0 <= self.ceiling <= 0.0:
            raise ValueError("Ceiling must be in the range -24.0 to 0.0 dB")


@dataclass
class CompressorFilter(DSPFilterBase):
    """Model for a dynamic range Compressor filter."""

    type: Literal[DSPFilterType.COMPRESSOR] = DSPFilterType.COMPRESSOR
    # Level above which compression starts, in dB
    threshold: float = -18.0
    # Compression ratio (input:output above the threshold)
    ratio: float = 2.0
    # Attack time in milliseconds
    attack: float = 20.0
    # Release time in milliseconds
    release: float = 250.0
    # Knee width in dB (0 = hard knee); default matches ffmpeg's acompressor knee (~9 dB)
    knee: float = 9.0
    # Make-up gain in dB, applied after compression
    makeup: float = 0.0

    def validate(self) -> None:
        """Validate the Compressor filter."""
        if not -60.0 <= self.threshold <= 0.0:
            raise ValueError("Threshold must be in the range -60.0 to 0.0 dB")
        if not 1.0 <= self.ratio <= 20.0:
            raise ValueError("Ratio must be in the range 1.0 to 20.0")
        if not 0.01 <= self.attack <= 2000.0:
            raise ValueError("Attack must be in the range 0.01 to 2000.0 ms")
        if not 0.01 <= self.release <= 9000.0:
            raise ValueError("Release must be in the range 0.01 to 9000.0 ms")
        if not 0.0 <= self.knee <= 18.0:
            raise ValueError("Knee must be in the range 0.0 to 18.0 dB")
        if not 0.0 <= self.makeup <= 36.0:
            raise ValueError("Make-up gain must be in the range 0.0 to 36.0 dB")


@dataclass
class LoudnessFilter(DSPFilterBase):
    """Model for loudness, which adds bass as the player's volume drops."""

    type: Literal[DSPFilterType.LOUDNESS] = DSPFilterType.LOUDNESS
    # Volume (1-100) at which loudness adds no bass, None until loudness is switched on and the
    # server sets it from the player's volume
    reference_volume: int | None = None

    def validate(self) -> None:
        """Validate the Loudness filter."""
        if self.reference_volume is not None and not 1 <= self.reference_volume <= 100:
            raise ValueError("Reference volume must be in the range 1 to 100")


@dataclass
class DelayFilter(DSPFilterBase):
    """Model for a per-speaker distance delay."""

    type: Literal[DSPFilterType.DELAY] = DSPFilterType.DELAY
    # Distance from the listener to each speaker, in metres. The nearest speaker
    # is delayed by 0 and every other speaker is delayed by the extra path.
    distances: dict[AudioChannel, float] = field(default_factory=dict)

    def validate(self) -> None:
        """Validate the Delay filter."""
        if AudioChannel.ALL in self.distances:
            raise ValueError("AudioChannel.ALL is not allowed in distances")
        if AudioChannel.UNKNOWN in self.distances:
            raise ValueError("AudioChannel.UNKNOWN is not allowed in distances")
        for distance in self.distances.values():
            if not 0.0 <= distance <= 50.0:
                raise ValueError("Distance must be in the range 0.0 to 50.0 metres")


@dataclass
class BassManagementFilter(DSPFilterBase):
    """Model for bass management on a surround stream."""

    type: Literal[DSPFilterType.BASS_MANAGEMENT] = DSPFilterType.BASS_MANAGEMENT
    # Crossover frequency in Hz
    frequency: float = 80.0
    # Gain applied to the LFE channel after the bass is summed, in dB
    lfe_gain: float = 0.0

    def validate(self) -> None:
        """Validate the Bass Management filter."""
        if not 20.0 <= self.frequency <= 200.0:
            raise ValueError("Crossover frequency must be in the range 20.0 to 200.0 Hz")
        if not -60.0 <= self.lfe_gain <= 12.0:
            raise ValueError("LFE gain must be in the range -60.0 to 12.0 dB")


# Type alias for all possible DSP filters
DSPFilter = (
    ParametricEQFilter
    | ToneControlFilter
    | GainFilter
    | BalanceFilter
    | ConvolutionFilter
    | HighLowPassFilter
    | StereoWidthFilter
    | CrossfeedFilter
    | TransposeFilter
    | SafetyLimiterFilter
    | CompressorFilter
    | LoudnessFilter
    | DelayFilter
    | BassManagementFilter
)


@dataclass
class DSPConfig(DataClassDictMixin):
    """Model for a complete DSP configuration."""

    # Enable/disable the complete DSP configuration
    enabled: bool = False
    # List of DSP filters that are applied in order, with at most one loudness filter
    filters: list[DSPFilter] = field(default_factory=list)
    # deprecated: replaced by a Gain filter at the start of the filters, no longer applied
    # TODO: remove after the 2.13 release
    input_gain: float = 0.0
    # deprecated: replaced by a Gain filter at the end of the filters, ahead of a last Safety
    # Limiter, no longer applied
    # TODO: remove after the 2.13 release
    output_gain: float = 0.0
    # ID of the selected preset; cleared when the user changes DSP settings manually.
    preset_id: str | None = None

    def validate(self) -> None:
        """Validate the DSP configuration."""
        # Validate input gain
        if not -60.0 <= self.input_gain <= 60.0:
            raise ValueError("Input gain must be in the range -60.0 to 60.0 dB")
        # Validate output gain
        if not -60.0 <= self.output_gain <= 60.0:
            raise ValueError("Output gain must be in the range -60.0 to 60.0 dB")
        if sum(isinstance(f, LoudnessFilter) for f in self.filters) > 1:
            raise ValueError("Only one loudness filter is allowed")
        # Validate filters
        for f in self.filters:
            f.validate()


@dataclass
class DSPConfigPreset(DataClassDictMixin):
    """Model for a persisted DSP config preset."""

    # User friendly name displayed in the UI
    name: str
    # The config
    config: DSPConfig
    # Unique ID used to represent the preset
    preset_id: str | None = None

    def validate(self) -> None:
        """Validate the DSP preset and configuration."""
        if not self.name or len(self.name) == 0:
            raise ValueError("Preset name is required")

        self.config.validate()


class DSPState(StrEnum):
    """Enum of all DSP processing states."""

    ENABLED = "enabled"
    DISABLED = "disabled"
    DISABLED_BY_UNSUPPORTED_GROUP = "disabled_by_unsupported_group"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, _: object) -> DSPState:
        """Set default enum member if an unknown value is provided."""
        return cls.UNKNOWN
