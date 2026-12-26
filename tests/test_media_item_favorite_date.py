"""Tests for the date an item was favorited (liked)."""

from datetime import UTC, datetime

from music_assistant_models.media_items import Track

LIKED_AT = datetime(2026, 12, 27, 10, 30, tzinfo=UTC)


def _track(**kwargs: object) -> Track:
    """Build a minimal liked track, as the library would serve one."""
    return Track(
        item_id="1",
        provider="library",
        name="Test Track",
        favorite=True,
        date_favorited=LIKED_AT,
        provider_mappings=set(),
        **kwargs,  # type: ignore[arg-type]
    )


def test_date_favorited_defaults_to_none() -> None:
    """An item never liked carries no favorite date."""
    track = Track(item_id="1", provider="library", name="Test Track", provider_mappings=set())
    assert track.date_favorited is None


def test_date_favorited_survives_roundtrip() -> None:
    """The moment of the like is preserved through serialization, like date_added."""
    loaded = Track.from_dict(_track().to_dict())
    assert loaded.date_favorited == LIKED_AT
    assert loaded.favorite is True


def test_date_favorited_defaults_without_the_field() -> None:
    """A payload written before the field existed reads back as unset."""
    track = Track.from_dict(
        {
            "item_id": "1",
            "provider": "library",
            "name": "Old",
            "favorite": True,
            "provider_mappings": [],
        }
    )
    assert track.date_favorited is None
