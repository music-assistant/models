"""Tests for the durations of media items, queue items and streams."""

from typing import Any

import orjson
import pytest

from music_assistant_models.enums import MediaType
from music_assistant_models.media_items import (
    Audiobook,
    AudiobookSummary,
    AudioFormat,
    AudioSource,
    ItemMapping,
    MediaCollectionMetadata,
    PodcastEpisode,
    Radio,
    RadioSummary,
    SoundEffect,
    Track,
    TrackSummary,
)
from music_assistant_models.playback_progress_report import MediaItemPlaybackProgressReport
from music_assistant_models.player import PlayerMedia
from music_assistant_models.queue_item import QueueItem
from music_assistant_models.streamdetails import StreamDetails, StreamMetadata

_ITEM: dict[str, Any] = {
    "item_id": "1",
    "provider": "test",
    "name": "Item",
    "provider_mappings": set(),
}
_PODCAST = ItemMapping(media_type=MediaType.PODCAST, item_id="2", provider="test", name="Podcast")
_PROGRESS_REPORT: dict[str, Any] = {
    "uri": "test://track/1",
    "media_type": MediaType.TRACK,
    "name": "Item",
    "seconds_played": 10,
    "fully_played": False,
    "is_playing": True,
}

# each entry: the model, the other arguments it needs and the name of its duration field
_NULLABLE: list[tuple[type[Any], dict[str, Any], str]] = [
    (Radio, _ITEM, "duration"),
    (RadioSummary, _ITEM, "duration"),
    (AudioSource, _ITEM, "duration"),
    (MediaCollectionMetadata, {}, "duration"),
    (PlayerMedia, {"uri": "test://track/1"}, "duration"),
    (PlayerMedia, {"uri": "test://track/1"}, "stream_duration"),
    (QueueItem, {"queue_id": "q1", "queue_item_id": "qi1", "name": "Item"}, "duration"),
    (StreamMetadata, {"title": "Item"}, "duration"),
    (
        StreamDetails,
        {"provider": "test", "item_id": "1", "audio_format": AudioFormat()},
        "duration",
    ),
]
_NOT_NULLABLE: list[tuple[type[Any], dict[str, Any], str]] = [
    (Track, _ITEM, "duration"),
    (TrackSummary, _ITEM, "duration"),
    (Audiobook, _ITEM, "duration"),
    (AudiobookSummary, _ITEM, "duration"),
    (PodcastEpisode, {**_ITEM, "position": 1, "podcast": _PODCAST}, "duration"),
    (SoundEffect, _ITEM, "duration"),
    (MediaItemPlaybackProgressReport, _PROGRESS_REPORT, "duration"),
]
_ALL = _NULLABLE + _NOT_NULLABLE
# the models that can be created without a duration
_WITH_DEFAULT = [
    entry for entry in _ALL if entry[0] not in (QueueItem, MediaItemPlaybackProgressReport)
]


def _payload(model: type[Any], kwargs: dict[str, Any], field: str, value: Any) -> dict[str, Any]:
    """Return the dict of a model that holds the given value for its duration field as is."""
    return {**model(**kwargs, **{field: 0}).to_dict(), field: value}


@pytest.mark.parametrize(("model", "kwargs", "field"), _ALL)
def test_fraction_survives_roundtrip(model: type[Any], kwargs: dict[str, Any], field: str) -> None:
    """A duration keeps its fraction of a second through a serialize round-trip."""
    item = model(**kwargs, **{field: 275.243})
    assert getattr(model.from_dict(item.to_dict()), field) == 275.243


@pytest.mark.parametrize(("model", "kwargs", "field"), _ALL)
def test_whole_number_loads_as_float(model: type[Any], kwargs: dict[str, Any], field: str) -> None:
    """A duration in whole seconds, as older data holds it, loads as a float."""
    duration = getattr(model.from_dict(_payload(model, kwargs, field, 275)), field)
    assert duration == 275
    assert isinstance(duration, float)


@pytest.mark.parametrize(("model", "kwargs", "field"), _ALL)
def test_loaded_whole_number_is_written_with_a_fraction(
    model: type[Any], kwargs: dict[str, Any], field: str
) -> None:
    """A duration that was loaded as a whole number goes out to JSON as 275.0."""
    loaded = model.from_dict(orjson.loads(orjson.dumps(_payload(model, kwargs, field, 275))))
    assert f'"{field}":275.0' in orjson.dumps(loaded.to_dict()).decode()


@pytest.mark.parametrize(("model", "kwargs", "field"), _NULLABLE)
def test_null_duration_loads_as_none(model: type[Any], kwargs: dict[str, Any], field: str) -> None:
    """An unknown duration stays None."""
    assert getattr(model.from_dict(_payload(model, kwargs, field, None)), field) is None


@pytest.mark.parametrize(("model", "kwargs", "field"), _WITH_DEFAULT)
def test_payload_without_duration_loads_the_default(
    model: type[Any], kwargs: dict[str, Any], field: str
) -> None:
    """A payload without the duration key loads with the default of the model."""
    payload = _payload(model, kwargs, field, 275)
    del payload[field]
    assert getattr(model.from_dict(payload), field) == getattr(model(**kwargs), field)


@pytest.mark.parametrize("duration", [275, 275.243])
def test_queue_item_duration_survives_cache_roundtrip(duration: float) -> None:
    """A queue item and its media item keep their duration through the queue cache."""
    queue_item = QueueItem.from_media_item("q1", Track(**_ITEM, duration=duration))
    restored = QueueItem.from_cache(queue_item.to_cache())
    assert restored.duration == duration
    assert isinstance(restored.duration, float)
    assert restored.media_item is not None
    assert restored.media_item.duration == duration
    assert isinstance(restored.media_item.duration, float)
