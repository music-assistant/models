"""Model(s) for Player."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from mashumaro import DataClassDictMixin, field_options

from .audio_processing import ActiveSourceAudioDetails
from .constants import EXTRA_ATTRIBUTES_TYPES, PLAYER_CONTROL_NONE
from .enums import (
    ChannelLayout,
    IdentifierType,
    MediaType,
    PlaybackState,
    PlayerFeature,
    PlayerType,
    ProtocolRole,
    RepeatMode,
    SleepTimerMode,
)
from .media_items import MediaItemPalette
from .queue_ids import client_queue_id
from .translations import resolve_translation, translations_active
from .unique_list import UniqueList


@dataclass
class OutputProtocol(DataClassDictMixin):
    """
    Represents an output protocol for a player.

    This provides a unified view of all ways to play audio to a device:
    - Native output (if player supports PLAY_MEDIA)
    - Protocol outputs (AirPlay, Chromecast, DLNA, etc.)
    - Derived transports riding on another output (e.g. Sendspin over AirPlay)
    """

    output_protocol_id: str  # Unique ID: "native" or protocol id
    name: str  # Display name, e.g. "Sonos" or "AirPlay"
    protocol_domain: str  # e.g., "airplay", "dlna"

    is_native: bool = False  # True if this is the player's native output
    priority: int = 100  # Lower = more preferred (native = 0 if supported)
    available: bool = True  # Whether this output protocol is currently available
    derived_from: str | None = None  # output_protocol_id of the base output, if derived


@dataclass
class PlayerProtocolInfo(DataClassDictMixin):
    """
    Represents a protocol attached to a player.

    A player is made up of one or more protocols (e.g. the native protocol of the device
    plus AirPlay and Chromecast), each with its own role within the player.
    """

    protocol_id: str  # Unique ID of the protocol (its own id, not the player id)
    domain: str  # Domain of the protocol's provider, e.g. "airplay", "sonos"
    provider: str  # instance_id of the protocol's provider
    role: ProtocolRole
    available: bool = True  # Whether this protocol is currently available
    active: bool = False  # Whether this protocol is the player's current playback path


@dataclass
class DeviceInfo(DataClassDictMixin):
    """
    Model for a player's device info.

    Contains device metadata and connection identifiers.
    """

    model: str = "Unknown model"
    manufacturer: str = "Unknown Manufacturer"
    software_version: str | None = None
    model_id: str | None = None
    manufacturer_id: str | None = None

    # Identifiers for device identification and protocol player linking
    # Maps IdentifierType to value (e.g., MAC_ADDRESS -> "AA:BB:CC:DD:EE:FF")
    identifiers: dict[IdentifierType, str] = field(default_factory=dict)

    @property
    def ip_address(self) -> str | None:
        """Get IP address from identifiers."""
        return self.identifiers.get(IdentifierType.IP_ADDRESS)

    @ip_address.setter
    def ip_address(self, value: str | None) -> None:
        """Set IP address in identifiers."""
        if not value:
            self.identifiers.pop(IdentifierType.IP_ADDRESS, None)
        else:
            self.identifiers[IdentifierType.IP_ADDRESS] = value

    @property
    def mac_address(self) -> str | None:
        """Get MAC address from identifiers."""
        return self.identifiers.get(IdentifierType.MAC_ADDRESS)

    @mac_address.setter
    def mac_address(self, value: str | None) -> None:
        """Set MAC address in identifiers."""
        if not value:
            self.identifiers.pop(IdentifierType.MAC_ADDRESS, None)
        else:
            # Normalize MAC address to uppercase with colons
            value = value.upper().replace("-", ":")
            self.identifiers[IdentifierType.MAC_ADDRESS] = value

    def add_identifier(
        self,
        identifier_type: IdentifierType,
        value: str | None,
    ) -> None:
        """Add or update an identifier.

        :param identifier_type: The type of identifier (MAC_ADDRESS, UUID, etc.).
        :param value: The identifier value. If None or empty, removes the identifier.
        """
        if not value:
            self.identifiers.pop(identifier_type, None)
            return
        # Normalize MAC address to uppercase with colons
        if identifier_type == IdentifierType.MAC_ADDRESS:
            value = value.upper().replace("-", ":")
        self.identifiers[identifier_type] = value


@dataclass(kw_only=True)
class PlayerMedia(DataClassDictMixin):
    """Metadata of Media loading/loaded into a player."""

    uri: str  # uri or other identifier of the loaded media - mandatory!
    media_type: MediaType = MediaType.UNKNOWN
    title: str | None = None  # optional
    artist: str | None = None  # optional
    album: str | None = None  # optional
    album_artist: str | None = None  # optional
    image_url: str | None = None  # optional
    palette: MediaItemPalette | None = None  # optional
    duration: float | None = None  # optional
    # optional - length of the audio stream as delivered to the player
    # (differs from duration after a seek on transports whose stream restarts
    # at position zero); None when identical to duration
    stream_duration: float | None = None
    source_id: str | None = None  # optional (ID of the source, may be a queue id)
    queue_item_id: str | None = None  # only present for requests from queue controller
    custom_data: dict[str, Any] | None = None  # optional - must be serializable
    # queue_session_id: playback session that owns this media, used to build and validate
    # the stream URL. Server-internal, so it must never reach a client. Not serialized.
    queue_session_id: str | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )

    # optional - elapsed playback time of the currently playing media
    elapsed_time: float | None = None
    elapsed_time_last_updated: float | None = None  # UTC timestamp

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Name a queue that is the source by the id API clients know it by."""
        if (source_id := d.get("source_id")) is not None:
            d["source_id"] = client_queue_id(source_id)
        return d

    @property
    def corrected_elapsed_time(self) -> float | None:
        """Return the corrected/realtime elapsed time (while playing)."""
        if self.elapsed_time is None or self.elapsed_time_last_updated is None:
            return None
        return self.elapsed_time + (time.time() - self.elapsed_time_last_updated)


@dataclass
class PlayerSource(DataClassDictMixin):
    """Model for a player source."""

    id: str
    name: str
    # passive: this source can not be selected/activated by MA/the user
    passive: bool = False
    # is_input: an input of a device, such as Line-in, TV or Optical,
    # not an app, a service or a preset the device can switch to
    is_input: bool = False
    # owner_player_id: the player this source belongs to when that is not the player
    # that lists it, such as the line-in of another speaker of the same system
    owner_player_id: str | None = None
    # can_play_pause: this source can be paused and resumed
    can_play_pause: bool = False
    # can_seek: this source can be seeked
    can_seek: bool = False
    # can_next_previous: this source can be skipped to next/previous item
    can_next_previous: bool = False
    # can_shuffle/can_repeat: this source orders its own content, so the
    # commands below reach the session producing the audio
    can_shuffle: bool = False
    can_repeat: bool = False
    # the ordering the source reports for itself; None = it has not said
    shuffle_enabled: bool | None = None
    repeat_mode: RepeatMode | None = None
    # the service account this source is signed in to, once established (e.g. a
    # Spotify user id). Lives here as well as on AudioSource because a source the
    # device runs natively has no AudioSource to carry it. None = not established,
    # in which case anything gated on the account matching must refuse rather
    # than guess.
    account_id: str | None = None

    def __hash__(self) -> int:
        """Return custom hash."""
        return hash(self.id)


@dataclass
class PlayerSoundMode(DataClassDictMixin):
    """Model for a player sound mode."""

    id: str
    name: str
    # passive: this sound mode can not be selected/activated by MA/the user
    passive: bool = False

    # optional translation key
    # defaults to id
    translation_key: str = ""
    # translation_owner: namespace ("provider.<domain>"/"core.<domain>") the sound mode's
    # strings resolve under; stamped by the player provider/controller. Not serialized.
    translation_owner: str | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )

    def __hash__(self) -> int:
        """Return custom hash."""
        return hash(self.id)

    def __post_init__(self) -> None:
        """Run some basic sanity checks after init."""
        if not self.translation_key:
            self.translation_key = self.id

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Localize the sound mode name from its translation_key when a resolver is active."""
        localized = resolve_translation(
            f"sound_mode.{self.translation_key}.name", owner=self.translation_owner
        )
        if localized is not None:
            d["name"] = localized
        # translation_key is kept on the wire: the Home Assistant integration relies on it
        # as a stable identifier, so (unlike other models) it is not stripped here.
        return d


class PlayerOptionType(StrEnum):
    """Enum for the type of a Player Option."""

    BOOLEAN = "boolean"
    INTEGER = "integer"
    FLOAT = "float"
    STRING = "string"


PlayerOptionValueType = bool | float | int | str

PlayerOptionTypeMap: dict[PlayerOptionType, type[PlayerOptionValueType]] = {
    PlayerOptionType.BOOLEAN: bool,
    PlayerOptionType.STRING: str,
    PlayerOptionType.INTEGER: int,
    PlayerOptionType.FLOAT: float,
}


@dataclass
class PlayerOptionEntry(DataClassDictMixin):
    """A single choice."""

    key: str
    name: str
    type: PlayerOptionType

    value: PlayerOptionValueType
    # translation_key: optional translation key for this PlayerOptionEntry
    # defaults to key
    translation_key: str = ""

    def __hash__(self) -> int:
        """Return custom hash."""
        return hash(self.key)

    def __post_init__(self) -> None:
        """Run some basic sanity checks after init."""
        if not self.translation_key:
            self.translation_key = self.key


@dataclass(kw_only=True)
class PlayerOption(DataClassDictMixin):
    """
    Model for a PlayerOption.

    The PlayerOption must also have the current state of itself.
    """

    key: str
    name: str
    type: PlayerOptionType

    # translation_key: optional translation key for this PlayerOption
    # defaults to key
    translation_key: str = ""
    # translation_params: optional parameters for the translation key
    translation_params: list[str] | None = None
    # translation_owner: namespace ("provider.<domain>"/"core.<domain>") the option's
    # strings resolve under; stamped by the player provider/controller. Not serialized.
    translation_owner: str | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )

    # current value of the option, see PlayerOptionValueType for serialization order.
    value: PlayerOptionValueType
    read_only: bool = False  # can the user adjust the option?

    # optional min/max value range for int/float (writeable) values
    min_value: float | int | None = None
    max_value: float | int | None = None
    step: float | int | None = None

    options: list[PlayerOptionEntry] | None = None

    def __hash__(self) -> int:
        """Return custom hash."""
        return hash(self.key)

    def __post_init__(self) -> None:
        """Run some basic sanity checks after init."""
        if not self.translation_key:
            self.translation_key = self.key

        # Basic type checks
        if not isinstance(self.value, PlayerOptionTypeMap[self.type]):
            raise TypeError(
                f"Value {self.value} must be of type {PlayerOptionTypeMap[self.type]} "
                "if type is {self.type}"
            )

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Localize the option name and option titles when a resolver is active."""
        base = f"player_options.{self.translation_key}"
        localized = resolve_translation(
            f"{base}.name", owner=self.translation_owner, params=self.translation_params
        )
        if localized is not None:
            d["name"] = localized
        for option_dict, option in zip(d.get("options") or [], self.options or [], strict=False):
            option_name = resolve_translation(
                f"{base}.options.{option.translation_key}", owner=self.translation_owner
            )
            if option_name is not None:
                option_dict["name"] = option_name
        # translation_key is kept on the wire (the Home Assistant integration relies on it as a
        # stable identifier); only the resolution input is stripped from localized API output.
        if translations_active():
            d.pop("translation_params", None)
        return d


@dataclass
class Player(DataClassDictMixin):
    """Representation of (the state of) a player within Music Assistant."""

    player_id: str
    provider: str  # instance_id of the player provider
    type: PlayerType
    name: str
    available: bool
    device_info: DeviceInfo
    supported_features: set[PlayerFeature] = field(default_factory=set)
    playback_state: PlaybackState = PlaybackState.IDLE
    elapsed_time: float | None = None
    elapsed_time_last_updated: float | None = None
    powered: bool | None = None
    volume_level: int | None = None
    volume_muted: bool | None = None

    # group_members: List of player group member id's or synced child`s.
    # - If this player is a dedicated group player,
    #   returns all child id's of the players in the group.
    # - If this is a syncgroup of players from the same platform (e.g. sonos),
    #   this will return the id's of players synced to this player,
    #   and this will include the player's own id (as first item in the list).
    group_members: UniqueList[str] = field(default_factory=UniqueList)

    # static_group_members: List of player group member id's that can not be ungrouped.
    static_group_members: UniqueList[str] = field(default_factory=UniqueList)

    # can_group_with: return set of player_id's this player can group/sync with
    can_group_with: set[str] = field(default_factory=set)

    # grouping_locked: if the provider keeps the grouping of this player read-only,
    # so it takes no members and can not be added to a group either
    grouping_locked: bool = False

    # synced_to: player_id of the player this player is currently synced to
    # also referred to as "sync leader"; the id as the device reports it
    # when that leader is not a known player
    synced_to: str | None = None

    # return active sound mode for this player
    active_sound_mode: str | None = None

    # sound_mode_list: return list of available (native) sound modes for this player
    sound_mode_list: UniqueList[PlayerSoundMode] = field(default_factory=UniqueList)

    # options: return list of available (native) player options for this player
    options: UniqueList[PlayerOption] = field(default_factory=UniqueList)

    # active_source: return active source (id) for this player
    # this can be a player native source id as defined in 'source list'
    # or a Music Assistant queue id, if Music Assistant is the active source.
    # A synced or grouped player has the active source of the player it follows.
    active_source: str | None = None

    # source_list: return list of available (native) sources for this player
    source_list: UniqueList[PlayerSource] = field(default_factory=UniqueList)

    # active_group: return player_id of the active group for this player (if any):
    # a group player, powered on or active, that has this player as a member
    active_group: str | None = None

    # current_media: return current active/loaded item on the player
    # this may be a MA queue item, url, uri or some provider specific string
    # includes metadata if supported by the provider/player
    current_media: PlayerMedia | None = None

    # enabled: if the player is enabled
    # a disabled player is hidden in the UI and updates will not be processed
    # nor will it be added to the HA integration
    enabled: bool = True

    # hide_in_ui: if the player should be hidden in the UI
    hide_in_ui: bool = False

    # private: if the player must not be offered to other clients as a playback
    # or grouping target, because it belongs to a single device (a web/app client)
    # or is an internal anchor. Not user configurable, unlike hide_in_ui.
    private: bool = False

    # expose_to_ha: if the player should be exposed to Home Assistant
    # if set to False, the player will not be added to the HA integration
    expose_to_ha: bool = True

    # icon: identifier from the shared Music Assistant icon set
    # (https://github.com/music-assistant/shared-icons) - clients render
    # the artwork for this id and fall back to "speaker" for unknown ids
    icon: str = "speaker"

    # group_volume: if the player is a player group or syncgroup master,
    # this will return the volume of the loudest (powered on) child player
    # if not a group player, this is just the player's volume
    # None if no child players support volume control
    group_volume: int | None = None

    # group_volume_muted: if the player is a player group or syncgroup master,
    # this will return True if all child players are muted, False if none is.
    # None if they differ or no child players support mute control.
    group_volume_muted: bool | None = None

    # extra_attributes: additional (player specific) attributes for this player
    extra_attributes: dict[str, EXTRA_ATTRIBUTES_TYPES] = field(default_factory=dict)

    # power_control: the power control of this player: "native", "fake", "none" or the id
    # of a player control; the one picked in the player config, else "native" if the
    # player supports power, else "none"
    power_control: str = PLAYER_CONTROL_NONE

    # volume_control: where a volume command for this player goes right now: "native",
    # "fake", "none" or the id of a protocol or player control; the one picked in the
    # player config, else resolved automatically
    volume_control: str = PLAYER_CONTROL_NONE

    # mute_control: where a mute command for this player goes right now,
    # with the same values as volume_control
    mute_control: str = PLAYER_CONTROL_NONE

    # output_protocols: all output methods of this player, sorted by priority
    # Includes native output (if PLAY_MEDIA supported) + protocol outputs,
    # also those that are not available right now (see their available flag)
    output_protocols: list[OutputProtocol] = field(default_factory=list)

    # active_output_protocol: which output protocol is currently being used for playback
    # Can be "native" or a protocol id
    # None means no playback in progress or native playback without explicit selection
    active_output_protocol: str | None = None

    # needs_setup: if True, the player needs to be set up before it can be used
    needs_setup: bool = False
    # setup_reason: short (translatable) slug describing why the player needs setup
    # (e.g. "pairing_required", "password_required"); None when no setup is needed
    setup_reason: str | None = None

    # has_setup_flow: if True, one of the protocols of this player offers an
    # interactive setup flow that can also be re-run on demand (reconfigure/re-pair),
    # regardless of whether setup is currently needed
    has_setup_flow: bool = False

    # sleep_timer_expires_at: unix (utc) timestamp at which the active sleep timer will
    # stop playback, or None if it has none (see sleep_timer_mode for whether one is set)
    sleep_timer_expires_at: float | None = None
    # sleep_timer_mode: the point at which the active sleep timer stops playback, or None if
    # no sleep timer is set. For a mode other than DURATION, sleep_timer_expires_at is an
    # estimate while playing and None while paused.
    sleep_timer_mode: SleepTimerMode | None = None

    # active_source_audio: effective audio details reported for the currently active
    # (external) source, or None if the active source is Music Assistant itself or no
    # details are available yet
    active_source_audio: ActiveSourceAudioDetails | None = None

    # legacy_ids: former player id's of this player (e.g. of a player merged into it),
    # which the server still resolves to this player
    legacy_ids: list[str] = field(default_factory=list)

    # last_seen: unix (utc) timestamp at which the player was last seen available
    last_seen: float | None = None

    # unavailable_since: unix (utc) timestamp since when the device of the player can not
    # be reached, or None while it can. It follows the device, not available: a player
    # switched off at its power control can be available while this is set.
    unavailable_since: float | None = None

    # protocols: the protocols this player is made up of, with their role and state
    protocols: list[PlayerProtocolInfo] = field(default_factory=list)

    # channel_layout: how the speakers of a multi-channel player are laid out,
    # None for a player that is no set of speakers or whose layout is not known
    channel_layout: ChannelLayout | None = None

    #############################################################################
    # helper methods and properties                                             #
    #############################################################################

    @property
    def corrected_elapsed_time(self) -> float | None:
        """Return the corrected/realtime elapsed time."""
        if self.elapsed_time is None or self.elapsed_time_last_updated is None:
            return None
        if self.playback_state == PlaybackState.PLAYING:
            return self.elapsed_time + (time.time() - self.elapsed_time_last_updated)
        return self.elapsed_time

    @property
    def current_item_id(self) -> str | None:
        """Return current_item_id from current_media (if exists)."""
        if self.current_media:
            return self.current_media.queue_item_id or self.current_media.uri
        return None

    @classmethod
    def __post_serialize__(cls, d: dict[str, Any]) -> dict[str, Any]:
        """Adjust dict object after it has been serialized."""
        # TEMP 2025-03-15: convert power to boolean for backwards compatibility
        # Remove this once the HA integration is updated to handle this
        if d["powered"] is None and d["power_control"] == PLAYER_CONTROL_NONE:
            d["powered"] = True
        # add alias for display_name for backwards compatibility
        d["display_name"] = d["name"]
        # add alias for state for backwards compatibility
        d["state"] = d["playback_state"]
        # TEMP: ensure group_volume is not None for backwards
        # compatibility with older versions of the HA integration
        if d.get("group_volume") is None:
            d["group_volume"] = 0
        # a queue that is the active source goes by the id API clients know it by
        if (active_source := d.get("active_source")) is not None:
            d["active_source"] = client_queue_id(active_source)
        return d

    @classmethod
    def __pre_deserialize__(cls, d: dict[Any, Any]) -> dict[Any, Any]:
        """Adjust object before it will be deserialized."""
        # add alias for playback_state for backwards compatibility
        if "playback_state" not in d and "state" in d:
            d["playback_state"] = d["state"]
        # add alias for name for backwards compatibility
        if "name" not in d and "display_name" in d:
            d["name"] = d["display_name"]
        return d
