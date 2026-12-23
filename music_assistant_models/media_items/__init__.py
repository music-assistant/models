"""Common/shared (serializable) Models (dataclassses) for Music Assistant."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, TypeGuard

from mashumaro import DataClassDictMixin

from music_assistant_models.access import PlaylistAccess
from music_assistant_models.enums import MediaType
from music_assistant_models.errors import InvalidDataError
from music_assistant_models.unique_list import UniqueList

from .audio_format import AudioFormat
from .classical import (
    ClassicalComposer,
    ClassicalComposerFilters,
    ClassicalInstrument,
    ClassicalPerformer,
    ClassicalPerformerFilters,
    ClassicalWorkEntry,
    ClassicalWorkFilters,
)
from .media_item import (
    Album,
    Artist,
    Audiobook,
    AudioSource,
    BrowseFolder,
    Credit,
    Genre,
    ItemMapping,
    MediaCollection,
    MediaItem,
    MediaItemType,
    PlayableMediaItemType,
    Playlist,
    Podcast,
    PodcastEpisode,
    Radio,
    RecommendationFolder,
    Recording,
    RecordingCoverage,
    RecordingHeading,
    SoundEffect,
    Track,
    Work,
)
from .metadata import (
    AudioMetadata,
    MediaCollectionMetadata,
    MediaItemBookmark,
    MediaItemChapter,
    MediaItemCollection,
    MediaItemImage,
    MediaItemLink,
    MediaItemLyrics,
    MediaItemLyricsAgent,
    MediaItemLyricsLine,
    MediaItemLyricsWord,
    MediaItemMetadata,
    MediaItemPalette,
    MediaItemTranscriptCue,
    WorkMovement,
)
from .provider_mapping import ProviderMapping
from .summary import (
    AlbumSummary,
    ArtistSummary,
    AudiobookSummary,
    GenreSummary,
    ItemMappingSummary,
    MediaItemMetadataSummary,
    MediaItemSummaryType,
    PlaylistSummary,
    PodcastSummary,
    RadioSummary,
    SummaryDialect,
    TrackSummary,
    WorkSummary,
)

__all__ = [
    "Album",
    "AlbumSummary",
    "Artist",
    "ArtistSummary",
    "AudioFormat",
    "AudioMetadata",
    "AudioSource",
    "Audiobook",
    "AudiobookSummary",
    "BrowseFolder",
    "ClassicalComposer",
    "ClassicalComposerFilters",
    "ClassicalInstrument",
    "ClassicalPerformer",
    "ClassicalPerformerFilters",
    "ClassicalWorkEntry",
    "ClassicalWorkFilters",
    "Credit",
    "Genre",
    "GenreSummary",
    "ItemMapping",
    "ItemMappingSummary",
    "MediaCollection",
    "MediaCollectionMetadata",
    "MediaItem",
    "MediaItemBookmark",
    "MediaItemChapter",
    "MediaItemCollection",
    "MediaItemImage",
    "MediaItemLink",
    "MediaItemLyrics",
    "MediaItemLyricsAgent",
    "MediaItemLyricsLine",
    "MediaItemLyricsWord",
    "MediaItemMetadata",
    "MediaItemMetadataSummary",
    "MediaItemPalette",
    "MediaItemSummaryType",
    "MediaItemTranscriptCue",
    "MediaItemType",
    "PlayableMediaItemType",
    "Playlist",
    "PlaylistAccess",
    "PlaylistSummary",
    "Podcast",
    "PodcastEpisode",
    "PodcastSummary",
    "ProviderMapping",
    "Radio",
    "RadioSummary",
    "RecommendationFolder",
    "Recording",
    "RecordingCoverage",
    "RecordingHeading",
    "SoundEffect",
    "SummaryDialect",
    "Track",
    "TrackSummary",
    "UniqueList",
    "Work",
    "WorkMovement",
    "WorkSummary",
]


@dataclass(kw_only=True)
class SearchResults(DataClassDictMixin):
    """Model for results from a search query."""

    artists: Sequence[Artist | ItemMapping] = field(default_factory=list)
    albums: Sequence[Album | ItemMapping] = field(default_factory=list)
    genres: Sequence[Genre | ItemMapping] = field(default_factory=list)
    tracks: Sequence[Track | ItemMapping] = field(default_factory=list)
    playlists: Sequence[Playlist | ItemMapping] = field(default_factory=list)
    radio: Sequence[Radio | ItemMapping] = field(default_factory=list)
    audiobooks: Sequence[Audiobook | ItemMapping] = field(default_factory=list)
    podcasts: Sequence[Podcast | ItemMapping] = field(default_factory=list)
    sound_effects: Sequence[SoundEffect | ItemMapping] = field(default_factory=list)


def media_from_dict(media_item: dict[str, Any]) -> MediaItemType | ItemMapping:
    """Return MediaItem from dict."""
    if "provider_mappings" not in media_item:
        return ItemMapping.from_dict(media_item)
    if media_item["media_type"] == "artist":
        return Artist.from_dict(media_item)
    if media_item["media_type"] == "album":
        return Album.from_dict(media_item)
    if media_item["media_type"] == "genre":
        return Genre.from_dict(media_item)
    if media_item["media_type"] == "track":
        return Track.from_dict(media_item)
    if media_item["media_type"] == "work":
        return Work.from_dict(media_item)
    if media_item["media_type"] == "playlist":
        return Playlist.from_dict(media_item)
    if media_item["media_type"] == "radio":
        return Radio.from_dict(media_item)
    if media_item["media_type"] == "audiobook":
        return Audiobook.from_dict(media_item)
    if media_item["media_type"] == "podcast":
        return Podcast.from_dict(media_item)
    if media_item["media_type"] == "podcast_episode":
        return PodcastEpisode.from_dict(media_item)
    if media_item["media_type"] == "sound_effect":
        return SoundEffect.from_dict(media_item)
    if media_item["media_type"] == "audio_source":
        return AudioSource.from_dict(media_item)
    if media_item["media_type"] == "collection":
        return MediaCollection.from_dict(media_item)
    raise InvalidDataError("Unknown media type")


def is_track(val: MediaItem) -> TypeGuard[Track]:
    """Return true if this MediaItem is a track."""
    return val.media_type == MediaType.TRACK


def is_audio_source(val: MediaItem) -> TypeGuard[AudioSource]:
    """Return true if this MediaItem is an AudioSource."""
    return val.media_type == MediaType.AUDIO_SOURCE
