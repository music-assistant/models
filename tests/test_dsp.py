"""Tests for DSP models."""

import pytest

from music_assistant_models.dsp import (
    AudioChannel,
    BalanceFilter,
    CompressorFilter,
    ConvolutionFilter,
    CrossfeedFilter,
    DSPConfig,
    DSPFilterType,
    GainFilter,
    HighLowPassFilter,
    HighLowPassMode,
    HighLowPassSlope,
    LoudnessFilter,
    ParametricEQBand,
    ParametricEQFilter,
    SafetyLimiterFilter,
    SpeakerDistanceFilter,
    StereoWidthFilter,
    TransposeFilter,
)


def test_dsp_config_defaults() -> None:
    """DSP config serializes the default preset identity."""
    config = DSPConfig()

    assert config.to_dict() == {
        "enabled": False,
        "filters": [],
        "input_gain": 0.0,
        "output_gain": 0.0,
        "preset_id": None,
    }


def test_dsp_config_legacy_payload() -> None:
    """DSP config accepts payloads without a preset ID."""
    payload = {
        "enabled": True,
        "filters": [],
        "input_gain": -1.0,
        "output_gain": 2.0,
    }

    config = DSPConfig.from_dict(payload)

    assert config.preset_id is None
    assert config == DSPConfig(enabled=True, input_gain=-1.0, output_gain=2.0)


def test_loudness_filter_validate() -> None:
    """The loudness reference volume is a player volume, 1 to 100."""
    LoudnessFilter(enabled=True, reference_volume=100).validate()
    with pytest.raises(ValueError, match="Reference volume"):
        LoudnessFilter(enabled=True, reference_volume=0).validate()


def test_dsp_config_loudness_roundtrip() -> None:
    """A loudness filter round-trips to its class."""
    config = DSPConfig(enabled=True, filters=[LoudnessFilter(enabled=False, reference_volume=40)])
    serialized = config.to_dict()

    assert serialized["filters"][0]["type"] == "loudness"

    restored = DSPConfig.from_dict(serialized)

    assert restored == config
    assert isinstance(restored.filters[0], LoudnessFilter)


def test_dsp_config_rejects_second_loudness() -> None:
    """A DSP config holds at most one loudness filter."""
    with pytest.raises(ValueError, match="loudness"):
        DSPConfig(filters=[LoudnessFilter(enabled=True), LoudnessFilter(enabled=False)]).validate()


def test_dsp_config_preset_id_roundtrip() -> None:
    """DSP config retains a non-null preset ID."""
    config = DSPConfig(preset_id="preset-1")
    payload = config.to_dict()

    assert payload["preset_id"] == "preset-1"
    assert DSPConfig.from_dict(payload) == config


def test_dsp_config_gain_balance_roundtrip() -> None:
    """A DSPConfig with Gain and Balance filters round-trips to the correct classes."""
    config = DSPConfig(
        enabled=True,
        filters=[
            GainFilter(enabled=True, gain=-3.5),
            BalanceFilter(enabled=False, balance=25.0),
        ],
    )
    serialized = config.to_dict()

    assert serialized["filters"][0]["type"] == "gain"
    assert serialized["filters"][1]["type"] == "balance"

    restored = DSPConfig.from_dict(serialized)

    assert restored == config
    assert isinstance(restored.filters[0], GainFilter)
    assert isinstance(restored.filters[1], BalanceFilter)


def test_gain_filter_validate() -> None:
    """Gain validates within +-60 dB and rejects values outside."""
    GainFilter(enabled=True).validate()
    GainFilter(enabled=True, gain=-60.0).validate()
    GainFilter(enabled=True, gain=60.0).validate()

    with pytest.raises(ValueError, match="Gain"):
        GainFilter(enabled=True, gain=-60.1).validate()
    with pytest.raises(ValueError, match="Gain"):
        GainFilter(enabled=True, gain=60.1).validate()


def test_balance_filter_validate() -> None:
    """Balance validates within +-100 and rejects values outside."""
    BalanceFilter(enabled=True).validate()
    BalanceFilter(enabled=True, balance=-100.0).validate()
    BalanceFilter(enabled=True, balance=100.0).validate()

    with pytest.raises(ValueError, match="Balance"):
        BalanceFilter(enabled=True, balance=-100.1).validate()
    with pytest.raises(ValueError, match="Balance"):
        BalanceFilter(enabled=True, balance=100.1).validate()


def test_convolution_filter_defaults() -> None:
    """Convolution constructs with its documented defaults and validates."""
    convolution = ConvolutionFilter(enabled=True)

    assert convolution.type == DSPFilterType.CONVOLUTION
    assert convolution.ir_id == ""
    assert convolution.gain == 0.0

    convolution.validate()


def test_convolution_filter_validate() -> None:
    """Gain validates within +-60 dB and rejects values outside."""
    ConvolutionFilter(enabled=True, gain=-60.0).validate()
    ConvolutionFilter(enabled=True, gain=60.0).validate()

    with pytest.raises(ValueError, match="Gain"):
        ConvolutionFilter(enabled=True, gain=-60.1).validate()
    with pytest.raises(ValueError, match="Gain"):
        ConvolutionFilter(enabled=True, gain=60.1).validate()


def test_dsp_config_convolution_roundtrip() -> None:
    """A DSPConfig with a Convolution filter round-trips to the correct class."""
    config = DSPConfig(
        enabled=True,
        filters=[
            ConvolutionFilter(enabled=True, ir_id="ir-abc123", gain=-3.0),
        ],
    )
    serialized = config.to_dict()

    assert serialized["filters"][0]["type"] == "convolution"

    restored = DSPConfig.from_dict(serialized)

    assert restored == config
    assert isinstance(restored.filters[0], ConvolutionFilter)


def test_dsp_config_safety_limiter_compressor_roundtrip() -> None:
    """A DSPConfig with Safety Limiter and Compressor filters round-trips to the correct classes."""
    config = DSPConfig(
        enabled=True,
        filters=[
            SafetyLimiterFilter(enabled=True, ceiling=-3.0),
            CompressorFilter(enabled=False, threshold=-20.0, ratio=4.0),
        ],
    )
    serialized = config.to_dict()

    assert serialized["filters"][0]["type"] == "safety_limiter"
    assert serialized["filters"][1]["type"] == "compressor"

    restored = DSPConfig.from_dict(serialized)

    assert restored == config
    assert isinstance(restored.filters[0], SafetyLimiterFilter)
    assert isinstance(restored.filters[1], CompressorFilter)


def test_dsp_config_stereo_width_crossfeed_roundtrip() -> None:
    """A DSPConfig with StereoWidth and Crossfeed filters round-trips to the correct classes."""
    config = DSPConfig(
        enabled=True,
        filters=[
            StereoWidthFilter(enabled=True, width=1.5),
            CrossfeedFilter(enabled=False, strength=0.4, soundstage=0.6),
        ],
    )
    serialized = config.to_dict()

    assert serialized["filters"][0]["type"] == "stereo_width"
    assert serialized["filters"][1]["type"] == "crossfeed"

    restored = DSPConfig.from_dict(serialized)

    assert restored == config
    assert isinstance(restored.filters[0], StereoWidthFilter)
    assert isinstance(restored.filters[1], CrossfeedFilter)


def test_high_low_pass_valid() -> None:
    """A configured High/Low-pass filter validates without raising."""
    f = HighLowPassFilter(
        enabled=True,
        mode=HighLowPassMode.LOW_PASS,
        frequency=12000.0,
        slope=HighLowPassSlope.DB24,
    )
    f.validate()


def test_high_low_pass_defaults() -> None:
    """High/Low-pass constructs with its documented defaults and validates."""
    f = HighLowPassFilter(enabled=True)

    assert f.type == DSPFilterType.HIGH_LOW_PASS
    assert f.mode is HighLowPassMode.HIGH_PASS
    assert f.frequency == 80.0
    assert f.slope is HighLowPassSlope.DB12

    f.validate()


def test_high_low_pass_bad_frequency() -> None:
    """Cutoff frequencies outside the audible band are rejected."""
    for freq in (10.0, 25000.0):
        with pytest.raises(ValueError, match="Cutoff frequency"):
            HighLowPassFilter(enabled=True, frequency=freq).validate()


def test_high_low_pass_bad_slope() -> None:
    """Slopes outside the allowed {12, 24, 48} set are rejected."""
    for slope in (6, 18, 96, 12.0):
        with pytest.raises(ValueError, match="Slope"):
            HighLowPassFilter(enabled=True, slope=slope).validate()  # type: ignore[arg-type]


def test_high_low_pass_unknown_slope_defaults() -> None:
    """An unknown slope value falls back to 12 dB/octave."""
    assert HighLowPassSlope(18) is HighLowPassSlope.DB12


def test_high_low_pass_slope_serializes_as_int() -> None:
    """The slope stays a plain int on the wire."""
    f = HighLowPassFilter(enabled=True, slope=HighLowPassSlope.DB48)
    serialized = f.to_dict()

    assert serialized["slope"] == 48
    assert type(serialized["slope"]) is int
    assert HighLowPassFilter.from_dict(serialized).slope is HighLowPassSlope.DB48


def test_high_low_pass_unknown_mode_defaults() -> None:
    """An unknown mode value falls back to high-pass."""
    assert HighLowPassMode("sideways") is HighLowPassMode.HIGH_PASS


def test_dsp_config_high_low_pass_roundtrip() -> None:
    """A DSPConfig with a High/Low-pass filter round-trips to the correct class."""
    config = DSPConfig(
        enabled=True,
        filters=[
            HighLowPassFilter(
                enabled=True,
                mode=HighLowPassMode.LOW_PASS,
                frequency=8000.0,
                slope=HighLowPassSlope.DB48,
            ),
        ],
    )
    serialized = config.to_dict()

    assert serialized["filters"][0]["type"] == "high_low_pass"

    restored = DSPConfig.from_dict(serialized)

    assert restored == config
    assert isinstance(restored.filters[0], HighLowPassFilter)


def test_stereo_width_filter_defaults() -> None:
    """Stereo Width constructs with its documented defaults and validates."""
    stereo_width = StereoWidthFilter(enabled=True)

    assert stereo_width.type == "stereo_width"
    assert stereo_width.width == 1.0

    stereo_width.validate()


def test_stereo_width_filter_validate() -> None:
    """Width validates within 0.0..2.0 and rejects values outside."""
    StereoWidthFilter(enabled=True, width=0.0).validate()
    StereoWidthFilter(enabled=True, width=2.0).validate()

    with pytest.raises(ValueError, match="Width"):
        StereoWidthFilter(enabled=True, width=-0.1).validate()
    with pytest.raises(ValueError, match="Width"):
        StereoWidthFilter(enabled=True, width=2.1).validate()


def test_crossfeed_filter_defaults() -> None:
    """Crossfeed constructs with its documented defaults and validates."""
    crossfeed = CrossfeedFilter(enabled=True)

    assert crossfeed.type == "crossfeed"
    assert crossfeed.strength == 0.2
    assert crossfeed.soundstage == 0.5

    crossfeed.validate()


def test_crossfeed_filter_validate() -> None:
    """Each Crossfeed field validates within 0.0..1.0 and rejects values just outside."""
    # An in-range configuration passes.
    CrossfeedFilter(enabled=True, strength=0.5, soundstage=0.5).validate()

    # strength: 0.0 .. 1.0
    CrossfeedFilter(enabled=True, strength=0.0).validate()
    CrossfeedFilter(enabled=True, strength=1.0).validate()
    with pytest.raises(ValueError, match="Strength"):
        CrossfeedFilter(enabled=True, strength=-0.1).validate()
    with pytest.raises(ValueError, match="Strength"):
        CrossfeedFilter(enabled=True, strength=1.1).validate()

    # soundstage: 0.0 .. 1.0
    CrossfeedFilter(enabled=True, soundstage=0.0).validate()
    CrossfeedFilter(enabled=True, soundstage=1.0).validate()
    with pytest.raises(ValueError, match="Soundstage"):
        CrossfeedFilter(enabled=True, soundstage=-0.1).validate()
    with pytest.raises(ValueError, match="Soundstage"):
        CrossfeedFilter(enabled=True, soundstage=1.1).validate()


def test_transpose_filter_defaults() -> None:
    """Transpose constructs with its documented defaults and validates."""
    transpose = TransposeFilter(enabled=True)

    assert transpose.type == "transpose"
    assert transpose.semitones == 0.0

    transpose.validate()


def test_transpose_filter_roundtrip() -> None:
    """A Transpose filter round-trips through to_dict/from_dict."""
    transpose = TransposeFilter(enabled=True, semitones=-3.0)
    payload = transpose.to_dict()

    assert payload["type"] == "transpose"
    assert payload["semitones"] == -3.0
    assert TransposeFilter.from_dict(payload) == transpose


def test_transpose_filter_validate() -> None:
    """Semitones validates within +-12 and rejects values outside."""
    TransposeFilter(enabled=True, semitones=-12.0).validate()
    # Alternative concert pitch (A=432Hz) is a fraction of a semitone.
    TransposeFilter(enabled=True, semitones=-0.318).validate()
    TransposeFilter(enabled=True, semitones=0.0).validate()
    TransposeFilter(enabled=True, semitones=12.0).validate()

    with pytest.raises(ValueError, match="Semitones"):
        TransposeFilter(enabled=True, semitones=-12.1).validate()
    with pytest.raises(ValueError, match="Semitones"):
        TransposeFilter(enabled=True, semitones=12.1).validate()


def test_dsp_config_transpose_roundtrip() -> None:
    """A DSPConfig containing a Transpose filter resolves back to TransposeFilter."""
    config = DSPConfig(
        enabled=True,
        filters=[TransposeFilter(enabled=True, semitones=2.0)],
    )
    serialized = config.to_dict()

    assert serialized["filters"][0]["type"] == "transpose"

    restored = DSPConfig.from_dict(serialized)

    assert restored == config
    assert isinstance(restored.filters[0], TransposeFilter)


def test_safety_limiter_filter_defaults() -> None:
    """Safety Limiter constructs with its documented defaults and validates."""
    safety_limiter = SafetyLimiterFilter(enabled=True)

    assert safety_limiter.type == "safety_limiter"
    assert safety_limiter.ceiling == -2.0

    safety_limiter.validate()


def test_safety_limiter_filter_validate() -> None:
    """Ceiling validates within -24..0 dB and rejects values outside."""
    SafetyLimiterFilter(enabled=True, ceiling=-2.0).validate()
    SafetyLimiterFilter(enabled=True, ceiling=-24.0).validate()
    SafetyLimiterFilter(enabled=True, ceiling=0.0).validate()

    with pytest.raises(ValueError, match="Ceiling"):
        SafetyLimiterFilter(enabled=True, ceiling=-24.1).validate()
    with pytest.raises(ValueError, match="Ceiling"):
        SafetyLimiterFilter(enabled=True, ceiling=0.1).validate()


def test_compressor_filter_defaults() -> None:
    """Compressor constructs with its documented defaults and validates."""
    compressor = CompressorFilter(enabled=True)

    assert compressor.type == "compressor"
    assert compressor.threshold == -18.0
    assert compressor.ratio == 2.0
    assert compressor.attack == 20.0
    assert compressor.release == 250.0
    assert compressor.knee == 9.0
    assert compressor.makeup == 0.0

    compressor.validate()


def test_compressor_filter_validate() -> None:
    """Each Compressor field validates within its range and rejects values just outside."""
    # An in-range configuration passes.
    CompressorFilter(
        enabled=True,
        threshold=-24.0,
        ratio=6.0,
        attack=10.0,
        release=100.0,
        knee=6.0,
        makeup=3.0,
    ).validate()

    # threshold: -60.0 .. 0.0 dB
    CompressorFilter(enabled=True, threshold=-60.0).validate()
    CompressorFilter(enabled=True, threshold=0.0).validate()
    with pytest.raises(ValueError, match="Threshold"):
        CompressorFilter(enabled=True, threshold=-60.1).validate()
    with pytest.raises(ValueError, match="Threshold"):
        CompressorFilter(enabled=True, threshold=0.1).validate()

    # ratio: 1.0 .. 20.0
    CompressorFilter(enabled=True, ratio=1.0).validate()
    CompressorFilter(enabled=True, ratio=20.0).validate()
    with pytest.raises(ValueError, match="Ratio"):
        CompressorFilter(enabled=True, ratio=0.9).validate()
    with pytest.raises(ValueError, match="Ratio"):
        CompressorFilter(enabled=True, ratio=20.1).validate()

    # attack: 0.01 .. 2000.0 ms
    CompressorFilter(enabled=True, attack=0.01).validate()
    CompressorFilter(enabled=True, attack=2000.0).validate()
    with pytest.raises(ValueError, match="Attack"):
        CompressorFilter(enabled=True, attack=0.0).validate()
    with pytest.raises(ValueError, match="Attack"):
        CompressorFilter(enabled=True, attack=2000.1).validate()

    # release: 0.01 .. 9000.0 ms
    CompressorFilter(enabled=True, release=0.01).validate()
    CompressorFilter(enabled=True, release=9000.0).validate()
    with pytest.raises(ValueError, match="Release"):
        CompressorFilter(enabled=True, release=0.0).validate()
    with pytest.raises(ValueError, match="Release"):
        CompressorFilter(enabled=True, release=9000.1).validate()

    # knee: 0.0 .. 18.0 dB
    CompressorFilter(enabled=True, knee=0.0).validate()
    CompressorFilter(enabled=True, knee=18.0).validate()
    with pytest.raises(ValueError, match="Knee"):
        CompressorFilter(enabled=True, knee=-0.1).validate()
    with pytest.raises(ValueError, match="Knee"):
        CompressorFilter(enabled=True, knee=18.1).validate()

    # makeup: 0.0 .. 36.0 dB
    CompressorFilter(enabled=True, makeup=0.0).validate()
    CompressorFilter(enabled=True, makeup=36.0).validate()
    with pytest.raises(ValueError, match="Make-up gain"):
        CompressorFilter(enabled=True, makeup=-0.1).validate()
    with pytest.raises(ValueError, match="Make-up gain"):
        CompressorFilter(enabled=True, makeup=36.1).validate()


def test_unknown_audio_channel_is_not_all() -> None:
    """An unknown channel name stays unused instead of becoming every channel."""
    assert AudioChannel("FC") is AudioChannel.FC
    assert AudioChannel("not-a-speaker") is AudioChannel.UNKNOWN
    band = ParametricEQBand.from_dict({"channel": "BL"})
    assert band.channel is AudioChannel.BL
    unknown = ParametricEQBand.from_dict({"channel": "height"})
    assert unknown.channel is AudioChannel.UNKNOWN


def test_legacy_left_right_bands_roundtrip() -> None:
    """Stored ALL, FL and FR bands keep their names."""
    config = DSPConfig(
        enabled=True,
        filters=[
            ParametricEQFilter(
                enabled=True,
                bands=[
                    ParametricEQBand(channel=AudioChannel.ALL),
                    ParametricEQBand(channel=AudioChannel.FL),
                    ParametricEQBand(channel=AudioChannel.FR),
                ],
            )
        ],
    )
    restored = DSPConfig.from_dict(config.to_dict())
    assert [band.channel for band in restored.filters[0].bands] == [
        AudioChannel.ALL,
        AudioChannel.FL,
        AudioChannel.FR,
    ]


def test_speaker_distance_roundtrip() -> None:
    """A speaker distance filter and the per-speaker targets round-trip to their classes."""
    config = DSPConfig(
        enabled=True,
        filters=[
            SpeakerDistanceFilter(enabled=True, distances={AudioChannel.FC: 1.5}),
            HighLowPassFilter(enabled=True, channel=AudioChannel.LFE),
            ConvolutionFilter(enabled=True, per_channel_irs={AudioChannel.FC: "ir-fc"}),
        ],
    )
    restored = DSPConfig.from_dict(config.to_dict())
    assert restored == config
    assert isinstance(restored.filters[0], SpeakerDistanceFilter)
    assert restored.to_dict()["filters"][0]["type"] == "speaker_distance"


def test_speaker_distance_filter_validate() -> None:
    """Distance validates within 0 to 50 metres, on a speaker."""
    SpeakerDistanceFilter(
        enabled=True, distances={AudioChannel.FL: 0.0, AudioChannel.FR: 50.0}
    ).validate()
    with pytest.raises(ValueError, match="Distance"):
        SpeakerDistanceFilter(enabled=True, distances={AudioChannel.FL: 50.1}).validate()
    with pytest.raises(ValueError, match="Distance"):
        SpeakerDistanceFilter(enabled=True, distances={AudioChannel.BL: -0.1}).validate()
    with pytest.raises(ValueError, match="ALL"):
        SpeakerDistanceFilter(enabled=True, distances={AudioChannel.ALL: 1.0}).validate()
    with pytest.raises(ValueError, match="UNKNOWN"):
        SpeakerDistanceFilter(enabled=True, distances={AudioChannel.UNKNOWN: 1.0}).validate()


def test_dsp_config_rejects_second_speaker_distance() -> None:
    """A DSP config holds at most one speaker distance filter."""
    with pytest.raises(ValueError, match="speaker distance"):
        DSPConfig(
            filters=[SpeakerDistanceFilter(enabled=True), SpeakerDistanceFilter(enabled=False)]
        ).validate()
    DSPConfig(filters=[SpeakerDistanceFilter(enabled=True)]).validate()


def test_speaker_maps_refuse_all_and_unknown() -> None:
    """A per-speaker preamp and impulse response name one speaker."""
    ParametricEQFilter(enabled=True, per_channel_preamp={AudioChannel.LFE: -6.0}).validate()
    ConvolutionFilter(enabled=True, per_channel_irs={AudioChannel.SR: "ir"}).validate()
    for channel in (AudioChannel.ALL, AudioChannel.UNKNOWN):
        with pytest.raises(ValueError, match=channel.name):
            ParametricEQFilter(enabled=True, per_channel_preamp={channel: -6.0}).validate()
        with pytest.raises(ValueError, match=channel.name):
            ConvolutionFilter(enabled=True, per_channel_irs={channel: "ir"}).validate()


# A config with every filter type, as stored before the filters could target a speaker
STORED_BEFORE_SPEAKERS = {
    "enabled": True,
    "filters": [
        {"enabled": True, "type": "gain", "gain": -3.0},
        {
            "enabled": True,
            "preamp": -2.0,
            "per_channel_preamp": {"FL": -1.5, "FR": 0.5},
            "type": "parametric_eq",
            "bands": [
                {
                    "frequency": 100.0,
                    "q": 0.7,
                    "gain": 3.0,
                    "type": "low_shelf",
                    "enabled": True,
                    "channel": "ALL",
                },
                {
                    "frequency": 2000.0,
                    "q": 1.0,
                    "gain": -4.0,
                    "type": "peak",
                    "enabled": True,
                    "channel": "FL",
                },
                {
                    "frequency": 8000.0,
                    "q": 1.0,
                    "gain": 2.0,
                    "type": "high_shelf",
                    "enabled": False,
                    "channel": "FR",
                },
            ],
        },
        {
            "enabled": True,
            "type": "tone_control",
            "bass_level": 2.0,
            "mid_level": -1.0,
            "treble_level": 1.5,
        },
        {"enabled": True, "type": "balance", "balance": -20.0},
        {"enabled": True, "type": "convolution", "ir_id": "0123456789abcdef", "gain": -1.0},
        {
            "enabled": True,
            "type": "high_low_pass",
            "mode": "high_pass",
            "frequency": 60.0,
            "slope": 24,
        },
        {"enabled": False, "type": "stereo_width", "width": 1.3},
        {"enabled": True, "type": "crossfeed", "strength": 0.3, "soundstage": 0.6},
        {"enabled": True, "type": "transpose", "semitones": -0.318},
        {
            "enabled": True,
            "type": "compressor",
            "threshold": -20.0,
            "ratio": 3.0,
            "attack": 20.0,
            "release": 250.0,
            "knee": 9.0,
            "makeup": 0.0,
        },
        {"enabled": True, "type": "loudness", "reference_volume": 60},
        {"enabled": True, "type": "safety_limiter", "ceiling": -1.0},
    ],
    "input_gain": 0.0,
    "output_gain": 0.0,
    "preset_id": "p1",
}


def test_stored_config_loads_and_saves_unchanged() -> None:
    """A stored config keeps its meaning; a save adds only the defaults of the new fields."""
    config = DSPConfig.from_dict(STORED_BEFORE_SPEAKERS)
    config.validate()
    saved = config.to_dict()
    added = {
        "high_low_pass": {"channel": "ALL"},
        "convolution": {"per_channel_irs": {}},
    }
    expected = {
        **STORED_BEFORE_SPEAKERS,
        "filters": [
            {**stored, **added.get(stored["type"], {})}
            for stored in STORED_BEFORE_SPEAKERS["filters"]
        ],
    }
    assert saved == expected
    assert DSPConfig.from_dict(saved) == config
