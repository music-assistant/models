"""Model(s) for streamdetails."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from mashumaro import DataClassDictMixin, field_options, pass_through

from .audio_processing import AudioProcessingChain
from .enums import MediaType, StreamType, VolumeNormalizationMode
from .media_items import AudioFormat

StreamMetadataUpdateCallback = Callable[["StreamDetails", int], Awaitable[None]]


@dataclass
class StreamMetadata(DataClassDictMixin):
    """
    Metadata of a live broadcast / media stream.

    This is used, for example, to provide information about the currently playing
    track on a radio station. A provider may use this to expose additional
    metadata about the stream.
    """

    # mandatory fields
    title: str

    # optional fields
    artist: str | None = None
    album: str | None = None
    image_url: str | None = None
    duration: float | None = None
    description: str | None = None
    uri: str | None = None
    elapsed_time: float | None = None
    elapsed_time_last_updated: float | None = None  # UTC timestamp

    @property
    def corrected_elapsed_time(self) -> float | None:
        """Return the corrected/realtime elapsed time (while playing)."""
        if self.elapsed_time is None or self.elapsed_time_last_updated is None:
            return None
        return self.elapsed_time + (time.time() - self.elapsed_time_last_updated)


@dataclass
class MultiPartPath:
    """
    Model for a multipart path.

    Used when a stream is split into multiple parts, e.g. chapters.
    """

    path: str
    # use the duration field to specify the duration of this part
    # for more efficient seeking
    duration: float | None = None


@dataclass
class TailOverlap:
    """How much of an item's tail may play over the start of the queue item after it."""

    duration: float  # seconds of this item's tail that play over the next item's start
    next_queue_item_id: str  # the queue item the overlap was planned against


@dataclass(kw_only=True)
class StreamDetails(DataClassDictMixin):
    """Model for streamdetails."""

    # NOTE: the actual provider/itemid of the streamdetails may differ
    # from the connected media_item due to track linking etc.
    # the streamdetails are only used to provide details about the content
    # that is (going to be) streamed.

    #############################################################################
    # mandatory fields                                                          #
    #############################################################################
    provider: str
    item_id: str
    audio_format: AudioFormat
    media_type: MediaType = MediaType.TRACK
    stream_type: StreamType = StreamType.CUSTOM

    #############################################################################
    # optional fields                                                           #
    #############################################################################

    # duration of the item to stream, copied from media_item if omitted
    duration: float | None = None

    # total size in bytes of the item, calculated at eof when omitted
    size: int | None = None

    # stream metadata: radio/live streams can optionally set/use this field
    # to set the metadata of the playing media during the stream
    stream_metadata: StreamMetadata | None = None

    # Complete audio processing chain; None until resolved by the server.
    audio_processing: AudioProcessingChain | None = None

    #############################################################################
    # the fields below will only be used server-side and not sent to the client #
    #############################################################################

    # path: url or (local accessible) path to the stream (if not custom stream)
    # this field should be set by the provider when creating the streamdetails
    # unless the stream is a custom stream
    # if the stream consists of multiple parts, this may also be a list of MultiPartPath
    path: str | list[MultiPartPath] | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    # data: provider specific data (not exposed externally)
    # this info is for example used to pass along details to the get_audio_stream
    # this field may be set by the provider when creating the streamdetails
    data: Any = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    # decoded_audio_format: the format MA actually receives on the input side.
    # Set this when the upstream provider/daemon decodes the original source
    # before handing it to MA (e.g. Spotify Connect / AirPlay receivers pipe
    # raw PCM into MA after their own decode). The streams controller passes
    # this to ffmpeg so it can read the input correctly, while audio_format
    # keeps describing the original source for display purposes.
    # Leave None when the on-the-wire format equals audio_format.
    decoded_audio_format: AudioFormat | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    # extra_input_args: any additional input args to pass along to ffmpeg
    # this field may be set by the provider when creating the streamdetails
    extra_input_args: list[str] = field(
        default_factory=list,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    # decryption_key: decryption key for encrypted streams (used with StreamType.ENCRYPTED_HTTP)
    # this field may be set by the provider when creating the streamdetails
    decryption_key: str | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    # allow_seek: bool to indicate that the content can/may be seeked
    # If set to False, seeking will be completely disabled.
    # NOTE: this is automatically disabled for duration-less streams (e/g. radio)
    allow_seek: bool = field(
        default=False,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # can_seek: bool to indicate that the custom audio stream can be seeked
    # if set to False, and allow seek is set to True, the core logic will attempt
    # to seek in the incoming (bytes)stream, which is not a guarantee it will work.
    # If allow_seek is also set to False, seeking will be completely disabled.
    can_seek: bool = field(
        default=False,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # verify_ssl: bool to indicate that the certificate of an https source must be verified.
    # A provider with a verify_ssl setting passes its value; the server then skips the
    # certificate check in ffmpeg and ffprobe for this source when it is False.
    verify_ssl: bool = field(
        default=True,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # is_realtime: bool to indicate that the source hands over its audio just-in-time,
    # at (about) playback pace, instead of delivering it as fast as the connection allows.
    # Radio streams and live audio sources are always realtime; a music provider should
    # set this when its audio arrives from a paced source such as a local daemon.
    # The server skips optimizations that assume a source can be read ahead of playback.
    is_realtime: bool = field(
        default=False,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # needs_pacing: bool to indicate that a live audio source (MediaType.AUDIO_SOURCE) can
    # deliver its audio faster than playback, such as a decoder or a sink that is read on
    # demand. The server then holds it to playback speed, so no audio piles up ahead of the
    # player. A source that a sender pushes at playback pace (a receiver) leaves it off.
    needs_pacing: bool = field(
        default=False,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # tail_overlap: lets the tail of this item play over the start of the next queue item,
    # with that item ducked under it (a DJ talking over a song's intro). Set by the provider
    # that created the streamdetails; the server applies it at a flow stream boundary.
    tail_overlap: TailOverlap | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # expiration: time in seconds until the streamdetails expire
    expiration: int = field(
        default=600,  # 10 minutes
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # stream metadata update callback
    # optional (async) callback that will be called to update the stream metadata
    # it will be passed the streamdetails object and the elapsed time in seconds
    stream_metadata_update_callback: StreamMetadataUpdateCallback | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    # interval in seconds to call the stream metadata update callback
    stream_metadata_update_interval: int = field(
        default=5,  # 5 seconds
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    #############################################################################
    # the fields below will be set/controlled by the streamcontroller           #
    #############################################################################
    loudness: float | None = None
    loudness_album: float | None = None
    prefer_album_loudness: bool = False
    volume_normalization_mode: VolumeNormalizationMode | None = None
    volume_normalization_gain_correct: float | None = None
    target_loudness: float | None = None

    # the fields below are managed by the queue/stream controller and may not be set by providers
    fade_in: bool = field(
        default=False,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    seek_position: float = field(
        default=0,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    queue_id: str | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    # the playback session these details were resolved for, so a teardown can tell the
    # audio it owns from the audio a session that started after it owns
    queue_session_id: str | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    seconds_streamed: float | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    stream_error: bool | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    buffer: Any = field(  # for in-memory buffering of stream data
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    created_at: float = field(
        default_factory=time.time,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )
    stream_metadata_last_updated: float | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    def __str__(self) -> str:
        """Return pretty printable string of object."""
        return self.uri

    @property
    def uri(self) -> str:
        """Return uri representation of item."""
        return f"{self.provider}://{self.media_type.value}/{self.item_id}"

    @property
    def stream_title(self) -> str | None:
        """
        Return stream title representation of item.

        Provided for backwards compatibility reasons.
        """
        if self.stream_metadata:
            if self.stream_metadata.artist:
                return f"{self.stream_metadata.artist} - {self.stream_metadata.title}"
            return self.stream_metadata.title
        return None

    @stream_title.setter
    def stream_title(self, value: str) -> None:
        """Set stream title representation of item."""
        if " - " in value:
            artist, title = value.split(" - ", 1)
            self.stream_metadata = StreamMetadata(title=title, artist=artist)
        else:
            self.stream_metadata = StreamMetadata(title=value)

    def __post_serialize__(self, d: dict[Any, Any]) -> dict[Any, Any]:
        """Execute action(s) on serialization."""
        # add alias for stream_title for backwards compatibility
        d["stream_title"] = self.stream_title
        return d
