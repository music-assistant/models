"""Tests for MediaCollection."""

from typing import Any

import orjson

from music_assistant_models.enums import CollectionType, MediaType
from music_assistant_models.helpers import get_serializable_value
from music_assistant_models.media_items import (
    Audiobook,
    MediaCollection,
    MediaCollectionMetadata,
    MediaItemCollection,
    MediaItemMetadata,
    SearchResults,
    media_from_dict,
)
from music_assistant_models.media_items.media_item import ItemMapping
from music_assistant_models.unique_list import UniqueList


def _make_media_collection_audiobook() -> MediaCollection:
    return MediaCollection(
        item_id="audiobook_collection",
        provider="library",
        name="Audiobook Collection",
        collection_type=CollectionType.SERIES,
        provider_mappings=set(),
        items=UniqueList(
            [
                Audiobook(item_id="a1", provider="library", name="book 1", provider_mappings=set()),
                Audiobook(item_id="a2", provider="library", name="book 2", provider_mappings=set()),
            ]
        ),
        metadata=MediaCollectionMetadata(
            total_items=3, duration=36000, fully_played=False, in_progress=True
        ),
    )


def test_media_type_media_collection_roundtrips() -> None:
    """MediaType.COLLECTION is reachable and round-trips through StrEnum."""
    assert MediaType("collection") is MediaType.COLLECTION
    assert MediaType.COLLECTION.value == "collection"


def test_media_collection_defaults() -> None:
    """MediaCollection has sane defaults aligned with the model contract."""
    item = MediaCollection(
        item_id="x",
        provider="y",
        name="z",
        provider_mappings=set(),
    )
    assert item.media_type == MediaType.COLLECTION
    assert item.uri == "y://collection/x"
    assert item.items == []


def test_media_collection_serialize_roundtrip() -> None:
    """MediaCollection survives a to_dict -> from_dict round-trip."""
    original = _make_media_collection_audiobook()
    data = original.to_dict()
    restored = MediaCollection.from_dict(data)
    assert restored.to_dict() == data
    assert isinstance(restored.metadata, MediaCollectionMetadata)
    assert restored.metadata.in_progress is True
    assert restored.collection_type is CollectionType.SERIES
    # a server older than the field, and one with a newer type
    del data["collection_type"]
    assert MediaCollection.from_dict(data).collection_type is CollectionType.COLLECTION
    data["collection_type"] = "box_set"
    assert MediaCollection.from_dict(data).collection_type is CollectionType.UNKNOWN
    # a client that only knows the plain metadata still reads it
    assert MediaItemMetadata.from_dict(data["metadata"]).images is None


def test_media_collection_metadata_takes_plain_metadata_updates() -> None:
    """Plain metadata updates a collection's metadata and keeps its own fields."""
    metadata = MediaCollectionMetadata(total_items=3)
    metadata.update(MediaItemMetadata(description="A series"))
    assert metadata.description == "A series"
    assert metadata.total_items == 3


def test_media_from_dict_returns_media_collection_audiobook() -> None:
    """media_from_dict deserializes media_collection payloads to MediaCollection."""
    result = media_from_dict(_make_media_collection_audiobook().to_dict())
    assert isinstance(result, MediaCollection)
    assert result.media_type == MediaType.COLLECTION
    assert isinstance(result.items[0], Audiobook)


def test_item_mapping_for_media_collection() -> None:
    """A MediaCollection can be reduced to an ItemMapping like other media items."""
    mapping = ItemMapping.from_item(_make_media_collection_audiobook())
    assert mapping.media_type == MediaType.COLLECTION
    assert mapping.item_id == "audiobook_collection"


def test_serialization_to_and_from_json() -> None:
    """Verify serialization strategy of MediaCollection."""
    original = _make_media_collection_audiobook()
    json_string = orjson.dumps(get_serializable_value(original))
    assert original == MediaCollection.from_dict(orjson.loads(json_string))


def test_nested_collection_roundtrips() -> None:
    """A collection inside a collection keeps its own items."""
    original = MediaCollection(
        item_id="folder",
        provider="library",
        name="Folder",
        provider_mappings=set(),
        items=UniqueList(
            [
                _make_media_collection_audiobook(),
                Audiobook(item_id="a3", provider="library", name="book 3", provider_mappings=set()),
            ]
        ),
    )
    data = orjson.loads(orjson.dumps(get_serializable_value(original)))
    restored: MediaCollection[Any] = MediaCollection.from_dict(data)
    subfolder, book = restored.items
    assert isinstance(book, Audiobook)
    assert isinstance(subfolder, MediaCollection)
    assert [item.name for item in subfolder.items] == ["book 1", "book 2"]
    assert subfolder.metadata.total_items == 3


def test_search_results_with_a_collection() -> None:
    """A found collection keeps its items, and an older server sends no collections."""
    original = SearchResults(collections=[_make_media_collection_audiobook()])
    data = orjson.loads(orjson.dumps(get_serializable_value(original)))
    (found,) = SearchResults.from_dict(data).collections
    assert found.collection_type is CollectionType.SERIES
    assert [item.name for item in found.items] == ["book 1", "book 2"]
    del data["collections"]
    assert SearchResults.from_dict(data).collections == []


def test_item_collection_without_folder_fields() -> None:
    """An entry stored before the folder fields existed is a top level series."""
    assert MediaItemCollection.from_dict({"title": "Series", "sequence": 1}) == MediaItemCollection(
        title="Series",
        collection_type=CollectionType.SERIES,
        sequence=1,
        parents=[],
        provider_instance=None,
        parent_sequences=[],
    )


def test_item_collection_folders_with_the_same_title() -> None:
    """Folders of the same title stay apart by their parents and account."""
    folders = [
        MediaItemCollection(title="Rock"),
        MediaItemCollection(title="Rock", provider_instance="account_1"),
        MediaItemCollection(title="Rock", provider_instance="account_2"),
        MediaItemCollection(title="Rock", parents=["90s"], provider_instance="account_1"),
        MediaItemCollection(
            title="Rock",
            parents=["80s", "90s"],
            provider_instance="account_1",
            parent_sequences=[2.5, None],
        ),
    ]
    metadata = MediaItemMetadata(collections=UniqueList(folders))
    restored = MediaItemMetadata.from_dict(orjson.loads(orjson.dumps(metadata.to_dict())))
    assert restored.collections == folders
    assert len({hash(folder) for folder in folders}) == len(folders)
