"""Model a QueueItem."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Self
from uuid import uuid4

from mashumaro import DataClassDictMixin

from .constants import EXTRA_ATTRIBUTES_TYPES
from .enums import MediaType
from .media_items import (
    ItemMapping,
    MediaItemImage,
    PlayableMediaItemType,
    UniqueList,
    is_track,
    media_from_dict,
)
from .queue_ids import client_queue_id
from .streamdetails import StreamDetails


@dataclass(kw_only=True)
class QueueItemOrigin(DataClassDictMixin):
    """Where a queue item was played from, and the copy that listing had for it."""

    container: ItemMapping | None = None  # album, playlist, folder, podcast or audiobook
    # the copy of the item in the container's listing, if known
    provider_instance: str | None = None
    item_id: str | None = None


@dataclass
class QueueItem(DataClassDictMixin):
    """Representation of a queue item."""

    queue_id: str
    queue_item_id: str
    name: str
    duration: float | None
    sort_index: int = 0
    streamdetails: StreamDetails | None = None
    media_item: PlayableMediaItemType | None = None
    image: MediaItemImage | None = None
    index: int = 0
    # the available flag can be used to mark items that are not available/playable anymore
    available: bool = True
    origin: QueueItemOrigin | None = None
    # the user whose progress and play history a play of this item counts for
    userid: str | None = None
    # set on an item Autoplay added after what was picked to play, so clients can show it apart
    added_by_autoplay: bool = False

    # extra_attributes: additional attributes for this QueueItem to store/forward
    # additional data that is not part of the standard model
    # must be serializable types only
    extra_attributes: dict[str, EXTRA_ATTRIBUTES_TYPES] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Set default values."""
        if not self.name and self.streamdetails and self.streamdetails.stream_title:
            self.name = self.streamdetails.stream_title
        if not self.name:
            self.name = self.uri

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Name the queue by the id API clients know it by."""
        d["queue_id"] = client_queue_id(d["queue_id"])
        return d

    @property
    def uri(self) -> str:
        """Return uri for this QueueItem (for logging purposes)."""
        if self.media_item and self.media_item.uri:
            return self.media_item.uri
        return self.queue_item_id

    @property
    def media_type(self) -> MediaType:
        """Return MediaType for this QueueItem (for convenience purposes)."""
        if self.media_item:
            return self.media_item.media_type
        if self.streamdetails:
            return self.streamdetails.media_type
        return MediaType.UNKNOWN

    @classmethod
    def from_media_item(cls, queue_id: str, media_item: PlayableMediaItemType) -> QueueItem:
        """Construct QueueItem from track/radio item."""
        if is_track(media_item) and hasattr(media_item, "artists"):
            artists = "/".join(x.name for x in media_item.artists)
            name = f"{artists} - {media_item.name}"
            if media_item.version:
                name = f"{name} ({media_item.version})"
            # save a lot of data/bandwidth by simplifying nested objects
            media_item.artists = UniqueList([ItemMapping.from_item(x) for x in media_item.artists])
            if media_item.album:
                media_item.album = ItemMapping.from_item(media_item.album)
        else:
            name = media_item.name
        return cls(
            queue_id=queue_id,
            queue_item_id=uuid4().hex,
            name=name,
            duration=media_item.duration,
            media_item=media_item,
            image=get_image(media_item),
        )

    def to_cache(self) -> dict[str, Any]:
        """Return the dict that is suitable for storing into the cache db."""
        base = self.to_dict()
        base.pop("streamdetails", None)
        return base

    @classmethod
    def from_cache(cls, d: dict[Any, Any]) -> Self:
        """Restore a QueueItem from a cache dict.

        Note: We manually deserialize media_item because mashumaro doesn't correctly
        deserialize union types - it picks the first type in the union (Track)
        regardless of the actual media_type field value.
        """
        d.pop("streamdetails", None)
        # Extract and manually deserialize media_item with correct type discrimination
        media_item_dict = d.pop("media_item", None)
        result = cls.from_dict(d)
        if media_item_dict and isinstance(media_item_dict, dict):
            result.media_item = media_from_dict(media_item_dict)  # type: ignore[assignment]
        return result


def get_image(media_item: PlayableMediaItemType | None) -> MediaItemImage | None:
    """Find the Image for the MediaItem."""
    if not media_item:
        return None
    if media_item.image:
        return media_item.image
    if media_item.media_type == MediaType.TRACK and (album := getattr(media_item, "album", None)):
        return get_image(album)
    if media_item.media_type == MediaType.PODCAST_EPISODE and (
        podcast := getattr(media_item, "podcast", None)
    ):
        return get_image(podcast)
    return None
