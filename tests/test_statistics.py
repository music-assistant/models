"""Tests for the statistics models."""

from music_assistant_models.enums import MediaType
from music_assistant_models.media_items import ItemMapping
from music_assistant_models.statistics import (
    DistributionItem,
    HeatmapPoint,
    ListeningSummary,
    ListeningTimeItem,
    PlayHistoryItem,
    SeasonalWrap,
    TimeSeriesPoint,
    TopItemResult,
)

ARTIST = ItemMapping(media_type=MediaType.ARTIST, item_id="1", provider="library", name="Artist")
TRACK = ItemMapping(media_type=MediaType.TRACK, item_id="2", provider="library", name="Track")


def _summary(period: str, start: float, end: float) -> ListeningSummary:
    """Return a listening summary for the given period."""
    return ListeningSummary(
        period=period,
        period_start=start,
        period_end=end,
        total_listening_seconds=3600.0,
        total_plays=60,
        unique_tracks=40,
        unique_albums=12,
        unique_artists=8,
    )


def _wrap() -> SeasonalWrap:
    """Return a seasonal wrap without the optional parts."""
    return SeasonalWrap(
        summary=_summary("2026-12-01", 1_796_083_200.0, 1_803_859_200.0),
        days_listened=30,
        longest_streak=5,
        busiest_day=TimeSeriesPoint(timestamp="2027-01-10", value=12),
        top_artists=[TopItemResult(item=ARTIST, play_count=20, listening_seconds=4200.5)],
        top_tracks=[TopItemResult(item=TRACK, play_count=7, artists=[ARTIST])],
        genres=[DistributionItem(name="Rock", value=30)],
        decades=[DistributionItem(name="1990s", value=25)],
        listening_activity=[HeatmapPoint(hour=20, weekday=4, value=9)],
    )


def test_play_history_item_roundtrip_and_item_mapping_compatibility() -> None:
    """Dated events retain all the fields expected by existing history readers."""
    event = PlayHistoryItem(
        item_id="track-1",
        provider="test-provider",
        media_type=MediaType.TRACK,
        name="Test Track",
        event_id=42,
        played_at=1_789_000_000.5,
        available=False,
    )
    payload = event.to_dict()
    restored = PlayHistoryItem.from_dict(payload)
    assert restored.event_id == 42
    assert restored.played_at == 1_789_000_000.5
    assert restored.to_dict() == payload
    item_mapping = ItemMapping.from_dict(payload)
    assert item_mapping.item_id == event.item_id
    assert item_mapping.uri == event.uri
    assert not item_mapping.available


def test_play_history_item_preserves_uri_equality_and_hashing() -> None:
    """History entries keep the media reference's URI-based identity."""
    item = ItemMapping(
        item_id="track-1", provider="test-provider", media_type=MediaType.TRACK, name="Track"
    )
    first = PlayHistoryItem.from_dict(
        {**item.to_dict(), "event_id": 1, "played_at": 1_789_000_000.0}
    )
    second = PlayHistoryItem.from_dict(
        {**item.to_dict(), "event_id": 2, "played_at": 1_789_000_100.0}
    )
    assert first == second
    assert first == item
    assert item == first
    assert hash(first) == hash(second) == hash(item)
    assert len({item, first, second}) == 1


def test_listening_time_item_roundtrip_with_item() -> None:
    """A listening time row keeps its artist through serialization."""
    artist = ItemMapping(
        media_type=MediaType.ARTIST, item_id="1", provider="library", name="Test Artist"
    )
    row = ListeningTimeItem(name="Test Artist", minutes=12.5, item=artist)
    restored = ListeningTimeItem.from_dict(row.to_dict())
    assert restored.item is not None
    assert restored.item.item_id == "1"
    assert restored.item.provider == "library"
    assert restored.item.media_type == MediaType.ARTIST


def test_listening_time_item_without_item() -> None:
    """A row without an item (e.g. a genre) still deserializes from older payloads."""
    restored = ListeningTimeItem.from_dict({"name": "Rock", "minutes": 3.0})
    assert restored.item is None
    assert restored.minutes == 3.0


def test_top_item_result_from_older_payload() -> None:
    """A top item still deserializes from payloads without listening time or artists."""
    restored = TopItemResult.from_dict({"item": TRACK.to_dict(), "play_count": 3})
    assert restored.listening_seconds is None
    assert restored.artists is None


def test_seasonal_wrap_roundtrip() -> None:
    """A full wrap survives serialization."""
    wrap = _wrap()
    wrap.previous_summary = _summary("2026-09-01", 1_788_220_800.0, 1_796_083_200.0)
    wrap.new_artists = 4
    wrap.top_new_artist = TopItemResult(item=ARTIST, play_count=9, listening_seconds=1800)
    payload = wrap.to_dict()
    restored = SeasonalWrap.from_dict(payload)
    assert restored.to_dict() == payload
    assert restored.summary.period == "2026-12-01"
    assert restored.top_artists[0].listening_seconds == 4200.5
    assert restored.top_tracks[0].artists == [ARTIST]
    assert restored.previous_summary is not None
    assert restored.new_artists == 4
    assert restored.top_new_artist is not None


def test_seasonal_wrap_without_optional_parts() -> None:
    """A wrap deserializes without the previous season and discoveries."""
    payload = _wrap().to_dict()
    for key in ("previous_summary", "new_artists", "top_new_artist"):
        payload.pop(key)
    restored = SeasonalWrap.from_dict(payload)
    assert restored.previous_summary is None
    assert restored.new_artists is None
    assert restored.top_new_artist is None
    assert restored.days_listened == 30
