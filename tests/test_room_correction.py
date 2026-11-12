"""Tests for the room correction models."""

import inspect
from enum import StrEnum

import pytest

from music_assistant_models import room_correction
from music_assistant_models.room_correction import (
    RoomCorrectionErrorCode,
    RoomCorrectionSession,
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
    assert session.result is not None
    variants = session.result.variants
    assert variants[RoomCorrectionVariant.BASS_TIMING].not_allowed == RoomCorrectionErrorCode.QUICK
    assert RoomCorrectionSession.from_dict(session.to_dict()) == session


@pytest.mark.parametrize(
    "enum",
    [
        member
        for _, member in inspect.getmembers(room_correction, inspect.isclass)
        if issubclass(member, StrEnum) and member.__module__ == room_correction.__name__
    ],
)
def test_unknown_value_reads_as_unknown(enum: type[StrEnum]) -> None:
    """A value this client does not know reads as unknown instead of failing."""
    assert enum("P") == enum("unknown")
