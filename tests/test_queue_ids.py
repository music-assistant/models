"""Tests for the id API clients know a queue by."""

from collections.abc import Iterator

import pytest

from music_assistant_models.config_entries import PlayerQueueConfig
from music_assistant_models.enums import EventType, PlayerType
from music_assistant_models.event import MassEvent
from music_assistant_models.player import DeviceInfo, Player, PlayerMedia
from music_assistant_models.player_queue import PlayerQueue
from music_assistant_models.queue_ids import CLIENT_QUEUE_ID_RESOLVER, client_queue_id
from music_assistant_models.queue_item import QueueItem

QUEUE_ID = "queue-of-kitchen"
PLAYER_ID = "kitchen"


def _client_id(queue_id: str) -> str:
    return PLAYER_ID if queue_id == QUEUE_ID else queue_id


@pytest.fixture
def resolver() -> Iterator[None]:
    """Serialize the way the server does for an API client."""
    token = CLIENT_QUEUE_ID_RESOLVER.set(_client_id)
    try:
        yield
    finally:
        CLIENT_QUEUE_ID_RESOLVER.reset(token)


def _queue_item(queue_item_id: str) -> QueueItem:
    return QueueItem(queue_id=QUEUE_ID, queue_item_id=queue_item_id, name="Track", duration=180)


def _queue() -> PlayerQueue:
    return PlayerQueue(
        queue_id=QUEUE_ID,
        active=True,
        display_name="Kitchen",
        available=True,
        items=2,
        current_item=_queue_item("current"),
        next_item=_queue_item("next"),
    )


def _player(active_source: str | None, source_id: str | None) -> Player:
    return Player(
        player_id=PLAYER_ID,
        provider="test_provider",
        type=PlayerType.PLAYER,
        name="Kitchen",
        available=True,
        device_info=DeviceInfo(),
        active_source=active_source,
        current_media=PlayerMedia(uri="library://track/1", source_id=source_id),
    )


def test_ids_stay_as_they_are_without_a_resolver() -> None:
    """Outside API serialization a queue keeps its own id everywhere."""
    queue = _queue().to_dict()
    player = _player(QUEUE_ID, QUEUE_ID).to_dict()

    assert client_queue_id(QUEUE_ID) == QUEUE_ID
    assert queue["queue_id"] == QUEUE_ID
    assert queue["current_item"]["queue_id"] == QUEUE_ID
    assert queue["next_item"]["queue_id"] == QUEUE_ID
    assert _queue_item("stored").to_cache()["queue_id"] == QUEUE_ID
    assert PlayerQueueConfig(values={}, queue_id=QUEUE_ID).to_raw()["queue_id"] == QUEUE_ID
    assert player["active_source"] == QUEUE_ID
    assert player["current_media"]["source_id"] == QUEUE_ID


@pytest.mark.usefixtures("resolver")
def test_a_queue_and_its_items_go_by_the_client_id() -> None:
    """A queue and the items in it name the queue by the id of the client."""
    queue = _queue().to_dict()

    assert queue["queue_id"] == PLAYER_ID
    assert queue["current_item"]["queue_id"] == PLAYER_ID
    assert queue["next_item"]["queue_id"] == PLAYER_ID
    assert [item.to_dict()["queue_id"] for item in (_queue_item("a"), _queue_item("b"))] == [
        PLAYER_ID,
        PLAYER_ID,
    ]


@pytest.mark.usefixtures("resolver")
def test_the_config_of_a_queue_goes_by_the_client_id() -> None:
    """The settings of a queue name the queue by the id of the client."""
    config = PlayerQueueConfig(values={}, queue_id=QUEUE_ID).to_dict()

    assert config["queue_id"] == PLAYER_ID


@pytest.mark.usefixtures("resolver")
def test_a_queue_in_an_event_goes_by_the_client_id() -> None:
    """The queue an event carries is translated, the object id is left to the server."""
    event = MassEvent(event=EventType.QUEUE_UPDATED, object_id=QUEUE_ID, data=_queue()).to_dict()

    assert event["data"]["queue_id"] == PLAYER_ID
    assert event["data"]["current_item"]["queue_id"] == PLAYER_ID
    assert event["object_id"] == QUEUE_ID


@pytest.mark.usefixtures("resolver")
def test_a_player_names_its_queue_by_the_client_id() -> None:
    """The active source and the source of the loaded media go by the id of the client."""
    player = _player(QUEUE_ID, QUEUE_ID).to_dict()

    assert player["active_source"] == PLAYER_ID
    assert player["current_media"]["source_id"] == PLAYER_ID
    assert PlayerMedia(uri="x", source_id=QUEUE_ID).to_dict()["source_id"] == PLAYER_ID


@pytest.mark.usefixtures("resolver")
def test_a_source_that_is_no_queue_stays_as_it_is() -> None:
    """A source the resolver does not know, or no source at all, is left alone."""
    other_source = _player("line_in", "line_in").to_dict()
    no_source = _player(None, None).to_dict()

    assert other_source["active_source"] == "line_in"
    assert other_source["current_media"]["source_id"] == "line_in"
    assert no_source["active_source"] is None
    assert no_source["current_media"]["source_id"] is None


@pytest.mark.usefixtures("resolver")
def test_the_object_itself_keeps_its_own_id() -> None:
    """Serializing for a client changes the output only, not the queue or the player."""
    queue = _queue()
    player = _player(QUEUE_ID, QUEUE_ID)
    queue.to_dict()
    player.to_dict()

    assert queue.queue_id == QUEUE_ID
    assert queue.current_item is not None
    assert queue.current_item.queue_id == QUEUE_ID
    assert player.active_source == QUEUE_ID
    assert player.current_media is not None
    assert player.current_media.source_id == QUEUE_ID
