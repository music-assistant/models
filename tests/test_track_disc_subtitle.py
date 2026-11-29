"""Serialization of an optional track's album-disc subtitle."""

from music_assistant_models.media_items import Track


def test_track_without_disc_subtitle_remains_compatible() -> None:
    """Old track payloads need no new required fields."""
    track = Track.from_dict(
        {"item_id": "1", "provider": "local", "name": "Track", "provider_mappings": []}
    )
    assert track.disc_subtitle is None
    track.disc_subtitle = "Act I"
    assert Track.from_dict(track.to_dict()).disc_subtitle == "Act I"
