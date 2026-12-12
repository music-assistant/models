"""Tests for the PlayerControl model serialization contract."""

from music_assistant_models.player_control import PlayerControl


async def _step() -> None:
    """Stand-in for a server-only relative-volume callback."""


def test_volume_step_capability_round_trips_without_callbacks() -> None:
    """Expose step support to clients while keeping callbacks server-side."""
    control = PlayerControl(
        id="media_player.cxnv2",
        provider="hass",  # codespell:ignore hass
        name="CXNv2",
        supports_volume_step=True,
        volume_up=_step,
        volume_down=_step,
    )

    payload = control.to_dict()

    assert payload["supports_volume_step"] is True
    assert "volume_up" not in payload
    assert "volume_down" not in payload
    assert PlayerControl.from_dict(payload).supports_volume_step is True

    legacy_payload = payload.copy()
    legacy_payload.pop("supports_volume_step")
    assert PlayerControl.from_dict(legacy_payload).supports_volume_step is False
