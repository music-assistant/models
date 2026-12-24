"""Tests for the room correction models."""

import inspect
from enum import StrEnum

import pytest

from music_assistant_models import room_correction
from music_assistant_models.room_correction import (
    RoomCorrectionErrorCode,
    RoomCorrectionOption,
    RoomCorrectionProfile,
    RoomCorrectionResult,
    RoomCorrectionSession,
    RoomCorrectionSetting,
    RoomCorrectionState,
    RoomCorrectionVariant,
)


def test_session_round_trips_with_a_result() -> None:
    """A session with a result reads back as the server sent it, versions as keys included."""
    data = {
        "session_id": "abc",
        "player_id": "player",
        "mode": "seat",
        "channels": ["FL", "FR"],
        "state": "result",
        "preview": "parametric",
        "recordings_kept": True,
        "result": {
            "variants": {"parametric": {}, "bass_timing": {"not_allowed": "quick"}},
            "design": {"options": {"pair_cancel": True}},
            "timing": {"FL": {"before_ms": 4.0, "after_ms": {"bass_timing": 1.0}}},
            "summary": {},
            "about_room": {"freq_hz": [100.0]},
        },
    }

    session = RoomCorrectionSession.from_dict(data)

    assert session.state == RoomCorrectionState.RESULT
    assert session.recordings_kept
    assert session.result is not None
    variants = session.result.variants
    assert variants[RoomCorrectionVariant.BASS_TIMING].not_allowed == RoomCorrectionErrorCode.QUICK
    assert RoomCorrectionSession.from_dict(session.to_dict()) == session


def test_setting_carries_why_room_correction_cannot_play() -> None:
    """A setting reads back the reason it cannot play, and one without a reason has none."""
    data = {
        "player_id": "player",
        "enabled": True,
        "profile_id": "p",
        "unavailable_reason": "multi_channel_output",
    }

    setting = RoomCorrectionSetting.from_dict(data)

    assert setting.unavailable_reason == RoomCorrectionErrorCode.MULTI_CHANNEL_OUTPUT
    assert RoomCorrectionSetting.from_dict(setting.to_dict()) == setting
    assert RoomCorrectionSetting.from_dict({"player_id": "player"}).unavailable_reason is None


@pytest.mark.parametrize(
    "enum",
    [
        member
        for _, member in inspect.getmembers(room_correction, inspect.isclass)
        if issubclass(member, StrEnum)
        and member.__module__ == room_correction.__name__
        # no field parses into it, the options travel as plain names
        and member is not RoomCorrectionOption
    ],
)
def test_unknown_value_reads_as_unknown(enum: type[StrEnum]) -> None:
    """A value this client does not know reads as unknown instead of failing."""
    assert enum("P") == enum("unknown")


def test_unknown_options_keep_their_names_and_values() -> None:
    """Options this client does not know read back under their own names with their values."""
    options = {"future_a": True, "future_b": False, "full_range": True}
    result = {
        "variants": {},
        "summary": {},
        "about_room": {"freq_hz": [100.0]},
        "design": {"options": options},
        "available_options": list(options),
        "default_options": options,
    }
    profile = {
        "profile_id": "p",
        "name": "Living room",
        "created_at": 0.0,
        "session_id": "abc",
        "options": options,
    }

    read_result = RoomCorrectionResult.from_dict(result).to_dict()
    read_profile = RoomCorrectionProfile.from_dict(profile).to_dict()

    assert read_result["design"]["options"] == options
    assert read_result["available_options"] == list(options)
    assert read_result["default_options"] == options
    assert read_profile["options"] == options


def test_unknown_speakers_and_versions_keep_their_names_and_values() -> None:
    """Speakers and versions this client does not know read back under their own names."""
    speakers = ["FL", "future_a", "future_b"]
    versions = {"parametric": 1.0, "future_x": 2.0, "future_y": 3.0}
    issue = {"code": "speaker_not_heard", "severity": "info", "channel": "future_a"}
    data = {
        "session_id": "abc",
        "player_id": "player",
        "mode": "seat",
        "channels": speakers,
        "state": "result",
        "issues": [issue],
        "sweep": {"channel": "future_b", "repeat": 0, "repeats": 1},
        "result": {
            "variants": {name: {} for name in versions},
            "quieter_db": versions,
            "summary": {},
            "about_room": {
                "freq_hz": [100.0],
                "channels": {name: {"before_db": [0.0], "after_db": [0.0]} for name in speakers},
            },
            "timing": {name: {"before_ms": 4.0, "after_ms": versions} for name in speakers},
            "ringing": [{"freq_hz": 40.0, "channels": speakers, "before_s": 1.0, "after_s": 0.5}],
            "reflections": [{"extra_cm": 80.0, "channels": speakers, "spots": 2, "spots_total": 3}],
            "early_sound": {name: {"ms": [0.0], "db": [0.0]} for name in speakers},
        },
    }

    read = RoomCorrectionSession.from_dict(data).to_dict()

    assert read["channels"] == speakers
    assert read["issues"][0]["channel"] == "future_a"
    assert read["sweep"]["channel"] == "future_b"
    result = read["result"]
    assert list(result["variants"]) == list(versions)
    assert result["quieter_db"] == versions
    assert list(result["about_room"]["channels"]) == speakers
    assert list(result["timing"]) == speakers
    assert all(timing["after_ms"] == versions for timing in result["timing"].values())
    assert result["ringing"][0]["channels"] == speakers
    assert result["reflections"][0]["channels"] == speakers
    assert list(result["early_sound"]) == speakers
