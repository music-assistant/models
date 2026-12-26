"""Tests for the Playlist model."""

from music_assistant_models.enums import MediaType
from music_assistant_models.media_items import Playlist


def _playlist(**kwargs: object) -> Playlist:
    """Build a minimal playlist, as a provider would hand one over."""
    return Playlist(
        item_id="1",
        provider="builtin",
        name="Test Playlist",
        provider_mappings=set(),
        **kwargs,  # type: ignore[arg-type]
    )


def test_folder_defaults_to_none() -> None:
    """A playlist written before folders existed reads back as unfiled."""
    playlist = Playlist.from_dict(
        {"item_id": "1", "provider": "builtin", "name": "Old", "provider_mappings": []}
    )
    assert playlist.folder is None
    assert playlist.media_type == MediaType.PLAYLIST


def test_folder_round_trips() -> None:
    """A folder name survives serialization, like every other Playlist field."""
    playlist = _playlist(folder="Trips")
    assert Playlist.from_dict(playlist.to_dict()) == playlist
    assert Playlist.from_dict(playlist.to_dict()).folder == "Trips"
