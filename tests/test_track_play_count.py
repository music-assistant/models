"""Tests for the play count a Track reports."""

from music_assistant_models.media_items import Track


def _track(**kwargs: object) -> Track:
    """Build a minimal track, as a provider would hand one over."""
    return Track(
        item_id="1",
        provider="test",
        name="Track",
        provider_mappings=set(),
        **kwargs,  # type: ignore[arg-type]
    )


def test_play_count_defaults_to_zero() -> None:
    """A track that was never counted reads as played zero times."""
    assert _track().play_count == 0


def test_play_count_round_trips() -> None:
    """The play count survives serialization, like every other Track field."""
    track = _track(play_count=7)
    assert Track.from_dict(track.to_dict()) == track
    assert Track.from_dict(track.to_dict()).play_count == 7


def test_play_count_defaults_without_the_field() -> None:
    """A payload written before the field existed reads back as zero."""
    track = Track.from_dict(
        {"item_id": "1", "provider": "test", "name": "Old", "provider_mappings": []}
    )
    assert track.play_count == 0
