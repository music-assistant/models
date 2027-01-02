"""Tests for the Player and PlayerMedia models (serialization/back-compat)."""

from music_assistant_models.audio_processing import ActiveSourceAudioDetails, AudioOutputDetails
from music_assistant_models.enums import (
    ChannelLayout,
    ContentType,
    CrossfadeMode,
    IdentifierType,
    MediaType,
    PlayerType,
    ProtocolRole,
    RepeatMode,
    SleepTimerMode,
    SpeakerChannel,
)
from music_assistant_models.media_items import AudioFormat
from music_assistant_models.player import (
    DeviceInfo,
    Player,
    PlayerMedia,
    PlayerProtocolInfo,
    PlayerSource,
)


def _media() -> PlayerMedia:
    return PlayerMedia(uri="library://track/1", media_type=MediaType.TRACK, duration=300)


def _player() -> Player:
    return Player(
        player_id="test_player",
        provider="test_provider",
        type=PlayerType.PLAYER,
        name="Test Player",
        available=True,
        device_info=DeviceInfo(),
    )


def test_player_type_source_resolves() -> None:
    """The SOURCE member resolves; an unknown value falls back to UNKNOWN."""
    assert PlayerType("source") is PlayerType.SOURCE
    assert PlayerType("does-not-exist") is PlayerType.UNKNOWN


def test_player_type_controller_resolves() -> None:
    """The CONTROLLER member resolves."""
    assert PlayerType("controller") is PlayerType.CONTROLLER


def test_player_type_multi_channel_resolves() -> None:
    """The MULTI_CHANNEL member resolves, and so does the STEREO_PAIR of an older server."""
    assert PlayerType("multi_channel") is PlayerType.MULTI_CHANNEL
    assert PlayerType("stereo_pair") is PlayerType.STEREO_PAIR


def test_channel_layout_roundtrip_and_legacy_payload() -> None:
    """The layout roundtrips, an unknown layout falls back and older payloads lack the key."""
    player = _player()
    assert player.channel_layout is None
    player.channel_layout = ChannelLayout.LAYOUT_5_1
    payload = player.to_dict()
    assert payload["channel_layout"] == "5.1"
    assert Player.from_dict(payload).channel_layout is ChannelLayout.LAYOUT_5_1
    payload["channel_layout"] = "22.2"
    assert Player.from_dict(payload).channel_layout is ChannelLayout.UNKNOWN
    payload.pop("channel_layout")
    assert Player.from_dict(payload).channel_layout is None


def test_speaker_channel_names_and_unknown() -> None:
    """A speaker channel uses the spec's name, and an unknown name falls back."""
    assert SpeakerChannel("front_left") is SpeakerChannel.FRONT_LEFT
    assert SpeakerChannel("lfe") is SpeakerChannel.LFE
    assert SpeakerChannel("top_rear_right") is SpeakerChannel.TOP_REAR_RIGHT
    assert SpeakerChannel("wide_left") is SpeakerChannel.UNKNOWN


def test_stream_duration_defaults_to_none() -> None:
    """Media that plays from the start has no separate stream length."""
    assert _media().stream_duration is None


def test_stream_duration_serialize_roundtrip() -> None:
    """A seeked item keeps the full duration and the shorter stream length apart."""
    media = _media()
    media.stream_duration = 120
    restored = PlayerMedia.from_dict(media.to_dict())
    assert restored.duration == 300
    assert restored.stream_duration == 120


def test_payload_without_stream_duration_key_deserializes() -> None:
    """Payloads from older servers without the stream_duration key still deserialize."""
    legacy = _media().to_dict()
    legacy.pop("stream_duration", None)
    assert PlayerMedia.from_dict(legacy).stream_duration is None


def test_queue_session_id_is_not_serialized() -> None:
    """The queue session id is server-internal and must never reach a client."""
    media = _media()
    media.queue_session_id = "abcd1234"
    assert "queue_session_id" not in media.to_dict()


def test_queue_session_id_is_not_serialized_on_a_player() -> None:
    """Players are what clients actually read, so the nested payload must be clean too."""
    media = _media()
    media.queue_session_id = "abcd1234"
    player = _player()
    player.current_media = media
    assert "queue_session_id" not in player.to_dict()["current_media"]


def test_queue_session_id_is_kept_out_of_repr() -> None:
    """The value must not surface through logging that prints the media."""
    media = _media()
    media.queue_session_id = "abcd1234"
    assert "abcd1234" not in repr(media)


def test_private_defaults_to_false() -> None:
    """A player is only private when its provider marks it as such."""
    assert _player().private is False


def test_private_serialize_roundtrip() -> None:
    """A private player keeps the flag across serialization."""
    player = _player()
    player.private = True
    assert Player.from_dict(player.to_dict()).private is True


def test_payload_without_private_key_deserializes() -> None:
    """Payloads from older servers without the private key still deserialize."""
    legacy = _player().to_dict()
    legacy.pop("private", None)
    assert Player.from_dict(legacy).private is False


def test_grouping_locked_serialize_roundtrip() -> None:
    """The grouping lock is off by default and is kept across serialization."""
    player = _player()
    assert player.to_dict()["grouping_locked"] is False
    player.grouping_locked = True
    assert Player.from_dict(player.to_dict()).grouping_locked is True


def test_payload_without_grouping_locked_key_deserializes() -> None:
    """Payloads from older servers without the grouping_locked key still deserialize."""
    legacy = _player().to_dict()
    legacy.pop("grouping_locked")
    assert Player.from_dict(legacy).grouping_locked is False


def test_active_source_audio_serializes_as_explicit_null() -> None:
    """A player without active source audio details serializes an explicit null.

    Merged PLAYER_UPDATED snapshots rely on the key being present so stale
    details are cleared rather than left untouched.
    """
    serialized = _player().to_dict()
    assert "active_source_audio" in serialized
    assert serialized["active_source_audio"] is None


def test_active_source_audio_roundtrip() -> None:
    """Populated active source audio details survive a round-trip."""
    player = _player()
    player.active_source_audio = ActiveSourceAudioDetails(
        input_format=AudioFormat(content_type=ContentType.FLAC, codec_type=ContentType.FLAC),
        crossfade_mode=CrossfadeMode.SOURCE,
        outputs=[AudioOutputDetails(player_ids=["test_player"])],
    )

    restored = Player.from_dict(player.to_dict())

    assert restored.active_source_audio == player.active_source_audio
    assert restored.active_source_audio.crossfade_mode is CrossfadeMode.SOURCE


def test_payload_without_active_source_audio_key_deserializes() -> None:
    """Payloads from older servers without the key still deserialize to None."""
    legacy = _player().to_dict()
    legacy.pop("active_source_audio", None)
    assert Player.from_dict(legacy).active_source_audio is None


def test_sleep_timer_mode_roundtrip_and_legacy_payload() -> None:
    """The mode roundtrips, an unknown mode falls back and older payloads lack the key."""
    player = _player()
    player.sleep_timer_mode = SleepTimerMode.END_OF_CHAPTER
    payload = player.to_dict()
    assert Player.from_dict(payload).sleep_timer_mode is SleepTimerMode.END_OF_CHAPTER
    payload["sleep_timer_mode"] = "end_of_universe"
    assert Player.from_dict(payload).sleep_timer_mode is SleepTimerMode.UNKNOWN
    payload.pop("sleep_timer_mode")
    assert Player.from_dict(payload).sleep_timer_mode is None


def test_player_source_ordering_defaults() -> None:
    """A source orders nothing and reports no ordering state until it says so."""
    source = PlayerSource(id="airplay", name="AirPlay")
    assert source.can_shuffle is False
    assert source.can_repeat is False
    # None rather than a default: an ordering source that has not reported yet
    # must not read as "shuffle off"
    assert source.shuffle_enabled is None
    assert source.repeat_mode is None
    assert source.account_id is None


def test_player_source_ordering_roundtrip() -> None:
    """The ordering capability and reported state survive a round-trip."""
    original = PlayerSource(
        id="spotify://audio_source/main",
        name="Spotify Connect",
        can_shuffle=True,
        can_repeat=True,
        shuffle_enabled=True,
        repeat_mode=RepeatMode.ALL,
        account_id="spotify-user-1",
    )
    data = original.to_dict()
    restored = PlayerSource.from_dict(data)
    assert restored.to_dict() == data
    assert restored.shuffle_enabled is True
    assert restored.repeat_mode is RepeatMode.ALL
    assert restored.account_id == "spotify-user-1"


def test_player_source_payload_without_ordering_keys() -> None:
    """Payloads from servers predating the ordering fields still deserialize."""
    data = PlayerSource(id="line-in", name="Line In").to_dict()
    for key in (
        "can_shuffle",
        "can_repeat",
        "shuffle_enabled",
        "repeat_mode",
        "account_id",
    ):
        data.pop(key, None)
    restored = PlayerSource.from_dict(data)
    assert restored.can_shuffle is False
    assert restored.shuffle_enabled is None
    assert restored.repeat_mode is None
    assert restored.account_id is None


def test_player_split_fields_serialize_with_defaults() -> None:
    """A player serializes the player split keys with their defaults."""
    serialized = _player().to_dict()
    assert serialized["legacy_ids"] == []
    assert serialized["last_seen"] is None
    assert serialized["unavailable_since"] is None
    assert serialized["protocols"] == []


def test_player_split_fields_roundtrip() -> None:
    """Legacy ids, timestamps and protocols survive a round-trip."""
    player = _player()
    player.legacy_ids = ["old_player_id"]
    player.last_seen = 1700000000.0
    player.unavailable_since = 1700000100.0
    player.protocols = [
        PlayerProtocolInfo(
            protocol_id="airplay_aabbccddeeff",
            domain="airplay",
            provider="airplay--abc",
            role=ProtocolRole.AUDIO,
            available=False,
            active=True,
        )
    ]

    restored = Player.from_dict(player.to_dict())

    assert restored.legacy_ids == ["old_player_id"]
    assert restored.last_seen == 1700000000.0
    assert restored.unavailable_since == 1700000100.0
    assert restored.protocols == player.protocols
    assert restored.protocols[0].role is ProtocolRole.AUDIO


def test_payload_without_player_split_keys_deserializes() -> None:
    """Payloads from older servers without the player split keys still deserialize."""
    legacy = _player().to_dict()
    for key in ("legacy_ids", "last_seen", "unavailable_since", "protocols"):
        legacy.pop(key)
    player = Player.from_dict(legacy)
    assert player.legacy_ids == []
    assert player.last_seen is None
    assert player.unavailable_since is None
    assert player.protocols == []


def test_player_protocol_info_defaults_and_unknown_role() -> None:
    """A protocol is available and inactive by default; an unknown role falls back."""
    info = PlayerProtocolInfo.from_dict(
        {
            "protocol_id": "proto",
            "domain": "dlna",
            "provider": "dlna--abc",
            "role": "does-not-exist",
        }
    )
    assert info.available is True
    assert info.active is False
    assert info.role is ProtocolRole.UNKNOWN


def test_identifier_type_zone_roundtrip() -> None:
    """The ZONE identifier survives a round-trip through the device info."""
    device_info = DeviceInfo()
    device_info.add_identifier(IdentifierType.ZONE, "192.168.1.10:11000")
    restored = DeviceInfo.from_dict(device_info.to_dict())
    assert restored.identifiers == {IdentifierType.ZONE: "192.168.1.10:11000"}
    assert IdentifierType("zone") is IdentifierType.ZONE
