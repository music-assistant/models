"""Models and helpers for media items."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any, TypeVar, cast

from mashumaro import DataClassDictMixin, field_options
from mashumaro.types import SerializationStrategy

from music_assistant_models.access import PlaylistAccess
from music_assistant_models.enums import (
    AlbumType,
    ArtistRole,
    ArtistType,
    ExternalID,
    ImageType,
    MediaType,
    Period,
    RecommendationFolderType,
    RecordingCoverageKind,
    RecordingHeadingKind,
    WorkType,
)
from music_assistant_models.errors import InvalidDataError
from music_assistant_models.helpers import (
    create_sort_name,
    create_uri,
    get_global_cache_value,
    is_valid_uuid,
    remove_diacritics,
)
from music_assistant_models.translations import resolve_translation, translations_active
from music_assistant_models.unique_list import UniqueList

from .metadata import (
    AudioMetadata,
    MediaCollectionMetadata,
    MediaItemImage,
    MediaItemMetadata,
    WorkMovement,
)
from .provider_mapping import ProviderMapping

# The media types a playlist is allowed to hold.
PLAYLIST_SUPPORTED_MEDIATYPES = frozenset(
    {
        MediaType.AUDIOBOOK,
        MediaType.PODCAST_EPISODE,
        MediaType.RADIO,
        MediaType.SOUND_EFFECT,
        MediaType.TRACK,
    }
)


@dataclass(kw_only=True)
class _MediaItemBase(DataClassDictMixin):
    """Base representation of a Media Item or ItemMapping item object."""

    item_id: str
    provider: str  # provider instance id or provider domain
    name: str  # the (English) display name; always set
    version: str = ""
    # sort_name will be auto generated if omitted
    sort_name: str | None = None
    # uri is auto generated, do not override unless really needed
    uri: str | None = None
    external_ids: set[tuple[ExternalID, str]] = field(default_factory=set)
    # is_playable: if the item is playable (can be used in play_media command)
    is_playable: bool = True
    media_type: MediaType = MediaType.UNKNOWN

    def __post_init__(self) -> None:
        """Call after init."""
        if self.uri is None:
            self.uri = create_uri(self.media_type, self.provider, self.item_id)
        if self.sort_name is None:
            self.sort_name = create_sort_name(self.name)

    def get_external_id(self, external_id_type: ExternalID) -> str | None:
        """Get (the first instance) of given External ID or None if not found."""
        for ext_id in self.external_ids:
            if ext_id[0] != external_id_type:
                continue
            return ext_id[1]
        return None

    def add_external_id(self, external_id_type: ExternalID, value: str) -> None:
        """Add ExternalID."""
        if external_id_type.is_musicbrainz and not is_valid_uuid(value):
            msg = f"Invalid MusicBrainz identifier: {value}"
            raise InvalidDataError(msg)
        if external_id_type.is_unique and (
            existing := next((x for x in self.external_ids if x[0] == external_id_type), None)
        ):
            self.external_ids.remove(existing)
        self.external_ids.add((external_id_type, value))

    @property
    def mbid(self) -> str | None:
        """Return MusicBrainz ID."""
        if self.media_type == MediaType.ARTIST:
            return self.get_external_id(ExternalID.MB_ARTIST)
        if self.media_type == MediaType.ALBUM:
            return self.get_external_id(ExternalID.MB_ALBUM)
        if self.media_type == MediaType.TRACK:
            return self.get_external_id(ExternalID.MB_RECORDING)
        if self.media_type == MediaType.WORK:
            return self.get_external_id(ExternalID.MB_WORK)
        return None

    @mbid.setter
    def mbid(self, value: str) -> None:
        """Set MusicBrainz External ID."""
        if self.media_type == MediaType.ARTIST:
            self.add_external_id(ExternalID.MB_ARTIST, value)
        elif self.media_type == MediaType.ALBUM:
            self.add_external_id(ExternalID.MB_ALBUM, value)
        elif self.media_type == MediaType.TRACK:
            # NOTE: for tracks we use the recording id to
            # differentiate a unique recording
            # and not the track id (as that is just the reference
            #  of the recording on a specific album)
            self.add_external_id(ExternalID.MB_RECORDING, value)
            return
        elif self.media_type == MediaType.WORK:
            self.add_external_id(ExternalID.MB_WORK, value)

    def __hash__(self) -> int:
        """Return custom hash."""
        return hash(self.uri)

    def __eq__(self, other: object) -> bool:
        """Check equality of two items."""
        if not isinstance(other, MediaItem | ItemMapping):
            return NotImplemented
        return self.uri == other.uri


@dataclass(kw_only=True, eq=False)
class _LocalizableName:
    """
    Mixin for media items whose ``name`` is localizable via a translation key.

    Carries an optional ``translation_key`` that overrides the in-code (English) ``name`` for the
    connection locale during outbound API serialization, plus the hook that performs it. Mixed
    into the media item types that actually have a curated, localizable name (genres, podcasts,
    and item mappings standing in for them); the everyday media types (artists, albums, tracks, …)
    carry user/provider data names and never set a key, so they don't get this machinery. Items
    whose title also takes positional placeholders use ``_LocalizableTitle`` instead.

    ``media_type`` and ``provider`` are always provided by the ``_MediaItemBase`` this mixin is
    combined with; they're read off ``self`` below (hence the localized ``# type: ignore`` hints).
    Declaring them here as well would make them look like dataclass fields without a default and
    break the inherited defaults on subclasses (e.g. ItemMapping's optional ``media_type``).
    """

    # translation_key: optional key to localize `name` (e.g. for "Your Mixes"); resolved to the
    # connection locale at serialization, overriding the in-code `name`.
    translation_key: str | None = None

    @property
    def _translation_group(self) -> str:
        """
        Namespace segment for a bare translation_key (defaults to the media type).

        Keyed by media type so names group as ``media.<type>.<key>`` (e.g. ``media.genre.jazz``).
        Special subclasses override this when their media_type doesn't capture the distinction
        (e.g. recommendation folders, which share ``MediaType.FOLDER`` with browse folders).
        """
        media_type: MediaType = self.media_type  # type: ignore[attr-defined]  # from _MediaItemBase
        return media_type.value

    def _translation_base(self) -> str | None:
        """Return the translation key base for this item's translation_key (None if unset)."""
        if self.translation_key is None:
            return None
        # the group is always derived from the media type; translation_key is just the slug
        return f"media.{self._translation_group}.{self.translation_key}"

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Localize name/subtitle/description when a translation resolver is set."""
        self._resolve_translation(d)
        return d

    def _resolve_translation(self, d: dict[str, Any]) -> None:
        """
        Replace name/subtitle/description in the serialized dict with localized strings.

        When a `translation_key` is set and a resolver is active, the top-level name/subtitle and
        the nested metadata.description are localized for the connection locale; otherwise the
        in-code values are preserved. On localized API output the internal
        translation_key/translation_params are stripped; they are retained in plain to_dict()
        calls used for internal round-tripping (caching, item mappings).
        """
        base = self._translation_base()
        # translation_params only exists on _LocalizableTitle subclasses; provider/media_type come
        # from the _MediaItemBase this mixin is combined with
        params = getattr(self, "translation_params", None)
        owner: str = self.provider  # type: ignore[attr-defined]
        if base is not None:
            for field_name in ("name", "subtitle"):
                if field_name not in d:
                    continue
                localized = resolve_translation(f"{base}.{field_name}", owner=owner, params=params)
                if localized is not None:
                    d[field_name] = localized
            # description lives on the nested metadata object (MediaItemMetadata), not top-level
            if isinstance(metadata := d.get("metadata"), dict):
                localized = resolve_translation(f"{base}.description", owner=owner, params=params)
                if localized is not None:
                    metadata["description"] = localized
        if translations_active():
            d.pop("translation_key", None)
            d.pop("translation_params", None)


@dataclass(kw_only=True, eq=False)
class _LocalizableTitle(_LocalizableName):
    """
    Mixin for localizable items whose title may also take positional parameters.

    Extends :class:`_LocalizableName` with ``translation_params`` for ``{0}``/``{1}`` placeholders
    in the translated string (e.g. "Pandora Station {0}", "Flow: {0}"). Mixed into the types that
    can carry a dynamic, provider-derived title: radio stations, playlists, and the browse /
    recommendation folders. Plain library item types (genres) never need params.
    """

    # translation_params: optional positional arguments for {0}/{1} placeholders in the
    # translated string (e.g. "Pandora Station {0}").
    translation_params: list[str] | None = None


@dataclass(kw_only=True)
class MediaItem(_MediaItemBase):
    """Base representation of a media item."""

    __eq__ = _MediaItemBase.__eq__

    provider_mappings: set[ProviderMapping]
    # optional fields below
    metadata: MediaItemMetadata = field(default_factory=MediaItemMetadata)
    # True is a like, False a dislike, None means the user expressed nothing
    favorite: bool | None = None
    position: int | None = None  # required for playlist tracks, optional for all other
    date_added: datetime | None = None  # added to library, or to the playlist for playlist tracks

    def __hash__(self) -> int:
        """Return hash of MediaItem."""
        return super().__hash__()

    @property
    def available(self) -> bool:
        """Return (calculated) availability."""
        if not (available_providers := get_global_cache_value("available_providers")):
            # this is probably the client
            return any(x.available for x in self.provider_mappings)
        if TYPE_CHECKING:
            available_providers = cast("set[str]", available_providers)
        for x in self.provider_mappings:
            if x.available and x.provider_instance in available_providers:
                return True
        return False

    @property
    def image(self) -> MediaItemImage | None:
        """Return (first/random) image/thumb from metadata (if any)."""
        if self.metadata is None or self.metadata.images is None:
            return None
        return next((x for x in self.metadata.images if x.type == ImageType.THUMB), None)


@dataclass(kw_only=True)
class Genre(_LocalizableName, MediaItem):
    """Model for a Genre."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.GENRE
    # content_type namespaces the genre's taxonomy: None = music/general (back-compat),
    # MediaType.PODCAST / MediaType.AUDIOBOOK for the disjoint spoken-word taxonomies.
    content_type: MediaType | None = None
    genre_aliases: set[str] | None = None

    @property
    def _translation_group(self) -> str:
        """
        Namespace spoken-word genres separately so the same name can exist per taxonomy.

        Music genres (content_type None) keep the bare ``genre`` group (``media.genre.<key>``);
        podcast/audiobook genres get ``podcast_genre`` / ``audiobook_genre`` so e.g. "History"
        can exist in both without a translation-key collision.
        """
        if self.content_type is not None:
            return f"{self.content_type.value}_genre"
        return "genre"

    def __post_init__(self) -> None:
        """Call after init."""
        super().__post_init__()
        if self.translation_key is None:
            normalized_name = remove_diacritics(self.name.strip()).lower()
            normalized_name = normalized_name.replace("&", "_and_")
            normalized_name = normalized_name.replace(" ", "_").replace("-", "_")
            normalized_name = re.sub(r"[^a-z0-9_]", "", normalized_name)
            self.translation_key = normalized_name


@dataclass(kw_only=True)
class ItemMapping(_LocalizableName, _MediaItemBase):
    """Representation of a minimized item object."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    available: bool = True
    image: MediaItemImage | None = None
    year: int | None = None

    @classmethod
    def from_item(cls, item: MediaItem | ItemMapping) -> ItemMapping:
        """Create ItemMapping object from regular item."""
        if isinstance(item, ItemMapping):
            return item
        thumb_image = None
        if item.metadata and item.metadata.images:
            for img in item.metadata.images:
                if img.type != ImageType.THUMB:
                    continue
                thumb_image = img
                break
        return cls.from_dict(
            {**item.to_dict(), "image": thumb_image.to_dict() if thumb_image else None}
        )


@dataclass(kw_only=True)
class Artist(MediaItem):
    """Model for an artist."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.ARTIST
    artist_type: ArtistType = ArtistType.SINGER
    period: Period | None = None
    is_classical: bool = False


@dataclass(kw_only=True)
class Credit(DataClassDictMixin):
    """A single role-tagged artist credit on a track."""

    artist: Artist | ItemMapping
    role: ArtistRole
    instrument: str | None = None  # only meaningful for SOLOIST / PERFORMER
    position: int = 0  # ordering within a role group; lower first
    # the instrument as shown after the artist's name, such as "tenor" for "tenor vocals", empty
    # when nothing shows or the name already says it; set per request, never stored
    instrument_label: str = ""


@dataclass(kw_only=True)
class Album(MediaItem):
    """Model for an album."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.ALBUM
    year: int | None = None
    artists: UniqueList[Artist | ItemMapping] = field(default_factory=UniqueList)
    album_type: AlbumType = AlbumType.UNKNOWN
    is_classical: bool = False

    @property
    def artist_str(self) -> str:
        """Return (combined) artist string for track."""
        return "/".join(x.name for x in self.artists)


@dataclass(kw_only=True)
class Track(MediaItem):
    """Model for a track."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.TRACK
    duration: float = 0
    artists: UniqueList[Artist | ItemMapping] = field(default_factory=UniqueList)
    last_played: int = 0  # only available for library/database items
    album: Album | ItemMapping | None = None  # required for album tracks
    disc_number: int = 0  # required for album tracks
    track_number: int = 0  # required for album tracks
    # only populated when a FULL track is requested (get_track), not on track listings
    audio_metadata: AudioMetadata | None = None
    disc_subtitle: str | None = None  # the named disc within this album, not the recording
    credits: list[Credit] = field(default_factory=list)
    # a provider describes a work the library does not hold yet as a full Work
    work: Work | ItemMapping | None = None
    movement_number: int | None = None
    movement_total: int | None = None
    movement_name: str | None = None  # e.g. "I. Allegro con brio"
    is_classical: bool = False

    @property
    def image(self) -> MediaItemImage | None:
        """Return (first) image from metadata (prefer album)."""
        if self.album is not None and self.album.image:
            return self.album.image
        return super().image

    @property
    def artist_str(self) -> str:
        """Return (combined) artist string for track."""
        return "/".join(x.name for x in self.artists)

    @property
    def composers(self) -> list[Artist | ItemMapping]:
        """Return artists credited as composers, in tagged order."""
        return [
            c.artist
            for c in sorted(self.credits, key=lambda x: x.position)
            if c.role == ArtistRole.COMPOSER
        ]


@dataclass(kw_only=True)
class Work(MediaItem):
    """
    Model for a musical Work (composition), distinct from any specific recording of it.

    Recordings of the same work share one Work. Movements of a multi-part work link to
    their parent Work via parent_work.
    """

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.WORK
    composers: UniqueList[Artist | ItemMapping] = field(default_factory=UniqueList)
    catalog_numbers: list[str] = field(default_factory=list)  # ["Op. 67", "BWV 1041", "K. 525"]
    work_type: WorkType | None = None
    parent_work: ItemMapping | None = None  # for movements / sub-works
    # the related works below are slim works that carry their composers
    arrangement_of: UniqueList[Work | ItemMapping] = field(default_factory=UniqueList)
    arrangements: UniqueList[Work | ItemMapping] = field(default_factory=UniqueList)
    parts: UniqueList[Work | ItemMapping] = field(default_factory=UniqueList)  # e.g. its arias
    composition_year: int | None = None
    language: str | None = None  # ISO 639-3 code of the sung text's language, for vocal works
    musical_key: str | None = None  # e.g. "C minor"
    # in movement order; only filled when the work's page is requested
    movements: list[WorkMovement] = field(default_factory=list)
    movements_from_musicbrainz: bool = False  # whether the movements are those MusicBrainz lists


@dataclass(kw_only=True)
class RecordingHeading(DataClassDictMixin):
    """The heading a recording shows under on the page of the work it was requested for."""

    kind: RecordingHeadingKind
    work: ItemMapping | None = None  # the work a work heading stands for
    movement: int | None = None  # the number of the movement a movement heading stands for
    order: int = 0  # position of the heading on the page
    rank: int = 0  # position of the recording under the heading


@dataclass(kw_only=True)
class RecordingCoverage(DataClassDictMixin):
    """What part of the work a recording holds, on the page of the work it was requested for."""

    kind: RecordingCoverageKind
    movement: int | None = None  # the number of the movement it holds whole or pieces of
    held: int = 0  # the number of pieces or movements it holds, 0 for a whole movement
    # the number of pieces or movements there are, 0 when unknown or for a whole movement
    total: int = 0


@dataclass(kw_only=True)
class Recording(DataClassDictMixin):
    """
    One performance of a Work, grouping the tracks that hold its movements.

    Recordings are not stored as media items; the server builds them on request.
    """

    key: str  # stable identifier of this grouping
    work: ItemMapping
    parent_work: ItemMapping | None = None  # the work that `work` is a part of
    tracks: list[Track] = field(default_factory=list)  # in movement order
    credits: list[Credit] = field(default_factory=list)  # performers, composer excluded
    year: int | None = None
    # every album the recording appears on, the album its tracks come from first
    albums: list[ItemMapping] = field(default_factory=list)
    duration: float = 0  # total of all movements, in seconds
    movement_numbers: list[int] = field(default_factory=list)  # the movements it covers
    # whether it covers every movement, only known when the work's movements are MusicBrainz's
    complete: bool | None = None
    # the movements of its work it covers, only when that work is a part of the requested work,
    # such as an act of an opera, and it covers only some of them, such as two arias
    part_movements: list[WorkMovement] = field(default_factory=list)
    # the heading it shows under, only when requested for a work's page
    heading: RecordingHeading | None = None
    # the number of the movement of the requested work that is the part it is of, such as its act
    part: int | None = None
    # what it holds when that is not the whole work, None also when that is not known; only when
    # requested for a work's page
    coverage: RecordingCoverage | None = None
    # the movement numbers each track counts towards on the requested work's page, by track uri
    track_movements: dict[str, list[int]] = field(default_factory=dict)
    # the name each track shows under on the requested work's page, by track uri
    track_names: dict[str, str] = field(default_factory=dict)


@dataclass(kw_only=True)
class Playlist(_LocalizableTitle, MediaItem):
    """Model for a playlist."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.PLAYLIST
    owner: str = ""
    is_editable: bool = False
    # When True, the playlist is provider-driven and endless: tracks are yielded on demand
    # via the provider's get_dynamic_playlist_tracks method instead of being pre-loaded.
    # Examples: Apple Music Artist Stations, Deezer Flow.
    is_dynamic: bool = False

    # The playlist may support only a single, or a mix of multiple media types,
    # limited to the entries in PLAYLIST_SUPPORTED_MEDIATYPES.
    supported_mediatypes: set[MediaType] = field(default_factory=lambda: {MediaType.TRACK})
    # access: who this playlist serves. Only Music Assistant's own (builtin) playlists carry a
    # record; None means everyone: a playlist without a record, or a playlist of a music
    # service, which follows the access of that service. Its owner is a user id, unrelated
    # to the display name in `owner` above.
    access: PlaylistAccess | None = None

    def __post_init__(self) -> None:
        """Run some basic sanity checks after init."""
        super().__post_init__()
        # Media types that cannot be in a playlist are dropped instead of rejected. That
        # covers types added after this version, which deserialize to UNKNOWN here: a
        # newer server must never make the playlist fail to parse, as that takes the
        # entire listing down with it.
        self.supported_mediatypes &= PLAYLIST_SUPPORTED_MEDIATYPES
        if not self.supported_mediatypes:
            self.supported_mediatypes = {MediaType.TRACK}


@dataclass(kw_only=True)
class Radio(_LocalizableTitle, MediaItem):
    """Model for a radio station."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.RADIO
    duration: float | None = None
    # When True the tracklist changes on every fetch (get_dynamic_radio_tracks)
    # and the queue keeps refilling from it.
    is_dynamic: bool = False
    # When True playback never ends: a broadcast stream (not is_dynamic) or a
    # continuous dynamic feed (is_dynamic). When False the station is finite: a fixed
    # tracklist paged through get_radio_tracks (not is_dynamic) or a dynamic feed that
    # ends once exhausted (is_dynamic); either way the queue plays it out and ends.
    is_endless: bool = True

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Adjust dict object after it has been serialized."""
        self._resolve_translation(d)
        # TEMP 2025-03-14: convert None duration to fake number for backwards compatibility
        d["duration"] = d.get("duration") or 0
        return d


@dataclass(kw_only=True)
class Audiobook(MediaItem):
    """Model for an Audiobook."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    publisher: str | None = None
    # type hint order matters below for our get_serializable_value helper
    authors: UniqueList[Artist | ItemMapping | str] = field(default_factory=UniqueList)
    narrators: UniqueList[Artist | ItemMapping | str] = field(default_factory=UniqueList)
    duration: float = 0
    # resume point info
    # set to None if unknown/unsupported by provider
    # which will let MA fallback to an internal resume point
    fully_played: bool | None = None
    resume_position_ms: int | None = None
    resume_position_timestamp: datetime | None = None

    media_type: MediaType = MediaType.AUDIOBOOK

    @property
    def artist_str(self) -> str:
        """Return (combined) author string for audiobook."""
        return "/".join(a.name if isinstance(a, Artist | ItemMapping) else a for a in self.authors)


@dataclass(kw_only=True)
class Podcast(_LocalizableName, MediaItem):
    """Model for a Podcast."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    publisher: str | None = None
    total_episodes: int | None = None
    media_type: MediaType = MediaType.PODCAST


@dataclass(kw_only=True)
class PodcastEpisode(MediaItem):
    """Model for a Podcast Episode."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    position: int  # sort position (set to 0 if unknown)
    podcast: Podcast | ItemMapping
    duration: float = 0
    # the publisher's own episode and season number, None when it does not number them
    episode_number: int | None = None
    season: int | None = None

    # resume point info
    # set to None if unknown/unsupported by provider
    # which will let MA fallback to an internal resume point
    fully_played: bool | None = None
    resume_position_ms: int | None = None
    resume_position_timestamp: datetime | None = None

    media_type: MediaType = MediaType.PODCAST_EPISODE


M = TypeVar("M", bound="MediaItemType")
UniqueListItems = UniqueList  # to define the SerializationStrategy or only for this UniqueList


class CollectionItemSerializationStrategy(SerializationStrategy):
    """Serialization strategy for items in a collection."""

    def serialize(self, value: UniqueListItems[MediaItemType]) -> list[dict[str, Any]]:
        """Serialize."""
        return [x.to_dict() for x in value]

    def deserialize(self, value: list[dict[str, Any]]) -> UniqueListItems[MediaItemType]:
        """Deserialize."""
        from . import media_from_dict

        # ruff: noqa: PLC0415
        return cast("UniqueList[MediaItemType]", UniqueList(media_from_dict(x) for x in value))


@dataclass(kw_only=True)
class MediaCollection[M](MediaItem):
    """Model for a Collection of MediaItems."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    items: UniqueListItems[M] = field(default_factory=UniqueListItems)
    metadata: MediaCollectionMetadata = field(default_factory=MediaCollectionMetadata)
    media_type: MediaType = MediaType.COLLECTION

    class Config:
        """Config."""

        serialization_strategy = {UniqueListItems: CollectionItemSerializationStrategy()}
        # ruff: noqa: RUF012


@dataclass(kw_only=True)
class SoundEffect(_LocalizableName, MediaItem):
    """Model for a Sound Effect."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    duration: float = 0
    media_type: MediaType = MediaType.SOUND_EFFECT


@dataclass(kw_only=True)
class AudioSource(MediaItem):
    """
    Model for a live audio source, delivered by a provider with ProviderFeature.AUDIO_SOURCE.

    Examples include an AirPlay receiver, Spotify Connect device,
    DLNA renderer, VBAN receiver, or a hardware bridge favorite.

    Conceptually behaves like a live media item (similar to Radio):
    enqueued as a single queue item, streamed continuously, with
    optional metadata updates pushed by the owning provider.
    """

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    media_type: MediaType = MediaType.AUDIO_SOURCE

    # a live source has no fixed duration; kept for QueueItem compatibility
    duration: float | None = None

    # capability flags drive which control buttons the UI shows
    # and which commands the player controller proxies to the plugin
    can_play_pause: bool = False
    can_seek: bool = False
    can_next_previous: bool = False
    # the source orders its own content, so shuffle/repeat reach its session
    can_shuffle: bool = False
    can_repeat: bool = False

    # whether this source allows only a single concurrent consumer
    # True (default) = MA fans the single stream out via sync-group machinery
    # when multiple players target the same source
    # False = plugin is responsible for serving independent streams per consumer
    exclusive: bool = True

    # whether the plugin can initiate playback itself
    # (e.g. the Spotify app picking MA as a device)
    allow_external_trigger: bool = False

    # whether MA can initiate playback of this source on demand
    # (e.g. user selects the source from the UI / Live Inputs).
    # False = source is only reachable via external trigger (passive receivers
    # like a microphone or AirPlay-receiver target). The streams controller
    # filters user-initiated browse listings on this flag, and the owning
    # plugin's get_stream_details must raise (AudioError) when it cannot
    # actually acquire the upstream producer.
    can_initiate: bool = False

    # whether audio analysis providers may be offered the audio of this source
    # True = a live input the user feeds in (e.g. a line-in or turntable)
    # False (default) = e.g. what a streaming service delivers to a receiver
    allow_audio_analysis: bool = False

    # the service account the session is paired to, once known/verified
    # (e.g. the Spotify user id); used to gate playback redirects
    account_id: str | None = None

    # the player this source belongs to, such as the player whose input it is or
    # the player a receiver runs for; None = it belongs to no player.
    # A provider may give the id of one of the player's protocols; the server
    # resolves it to the player before it sends the source to a client.
    owner_player_id: str | None = None


@dataclass(kw_only=True)
class BrowseFolder(_LocalizableTitle, _MediaItemBase):
    """Representation of a Folder used in Browse (which contains media items)."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    # mediatype is always folder for browse folders
    # independent of the actual content mediatype(s)
    media_type: MediaType = MediaType.FOLDER

    # path: the path (in uri style) to/for this browse folder
    path: str = ""
    image: MediaItemImage | None = None
    is_playable: bool = False

    def __post_init__(self) -> None:
        """Call after init."""
        super().__post_init__()
        if not self.path:
            self.path = f"{self.provider}://{self.item_id}"


def _deserialize_recommendation_items(
    raw: list[dict[str, Any]],
) -> UniqueList[MediaItem | ItemMapping | BrowseFolder]:
    """Deserialize RecommendationFolder items using media_type discrimination."""
    media_type_class_map: dict[str, type[MediaItem]] = {
        MediaType.ARTIST: Artist,
        MediaType.ALBUM: Album,
        MediaType.TRACK: Track,
        MediaType.RADIO: Radio,
        MediaType.PLAYLIST: Playlist,
        MediaType.AUDIOBOOK: Audiobook,
        MediaType.PODCAST: Podcast,
        MediaType.PODCAST_EPISODE: PodcastEpisode,
        MediaType.GENRE: Genre,
        MediaType.WORK: Work,
        MediaType.AUDIO_SOURCE: AudioSource,
        MediaType.COLLECTION: MediaCollection,
    }
    result: list[MediaItem | ItemMapping | BrowseFolder] = []
    for item in raw:
        if "provider_mappings" not in item:
            if item.get("media_type") in (MediaType.FOLDER, "folder"):
                result.append(BrowseFolder.from_dict(item))
            else:
                result.append(ItemMapping.from_dict(item))
        elif cls := media_type_class_map.get(item.get("media_type", "")):
            result.append(cls.from_dict(item))
        else:
            result.append(ItemMapping.from_dict(item))
    return UniqueList(result)


@dataclass(kw_only=True)
class RecommendationFolder(BrowseFolder):
    """Representation of a Recommendation folder."""

    __hash__ = _MediaItemBase.__hash__
    __eq__ = _MediaItemBase.__eq__

    # mediatype is always folder for recommendation folders
    # independent of the actual content mediatype(s)
    media_type: MediaType = MediaType.FOLDER

    is_playable: bool = False
    icon: str | None = None  # optional material design icon name
    items: UniqueList[MediaItemType | ItemMapping | BrowseFolder] = field(
        default_factory=UniqueList,
        metadata=field_options(deserialize=_deserialize_recommendation_items),
    )
    subtitle: str | None = None  # optional subtitle for the recommendation
    type: RecommendationFolderType = RecommendationFolderType.DEFAULT
    # the client hides a row that is off by default until the user turns it on; a provider
    # only turns on the rows the core team agreed to show every user. Only meaningful on
    # the descriptor (rows) response.
    enabled_by_default: bool = False
    # whether this row's items endpoint accepts a source-provider filter
    supports_provider_filter: bool = False
    # whether this row's items endpoint can leave out fully played items
    supports_hide_played: bool = False

    @property
    def _translation_group(self) -> str:
        """Own namespace: media_type is FOLDER (shared with BrowseFolder), so override it."""
        return "recommendations"


# some type aliases
# NOTE: BrowseFolder is not part of the MediaItemType alias, as it lacks
# provider mappings, i.e. we do not map a provider item to a BrowseFolder.
MediaItemType = (
    Artist
    | Album
    | Track
    | Work
    | Radio
    | Playlist
    | Audiobook
    | Podcast
    | PodcastEpisode
    | SoundEffect
    | Genre
    | AudioSource
    | MediaCollection
)
PlayableMediaItemType = Track | Radio | Audiobook | PodcastEpisode | SoundEffect | AudioSource
