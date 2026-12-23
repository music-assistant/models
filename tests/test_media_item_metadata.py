"""Tests for MediaItemMetadata."""

from music_assistant_models.enums import RecordingSource
from music_assistant_models.media_items.metadata import MediaItemMetadata, WorkMovement


def test_last_musicbrainz_lookup_defaults_to_none() -> None:
    """A metadata blob written before the field existed reads back as never looked up."""
    assert MediaItemMetadata.from_dict({}).last_musicbrainz_lookup is None


def test_update_always_overwrites_last_musicbrainz_lookup() -> None:
    """A newer lookup timestamp replaces the stored one, like last_refresh does."""
    metadata = MediaItemMetadata(last_musicbrainz_lookup=100)
    metadata.update(MediaItemMetadata(last_musicbrainz_lookup=200))
    assert metadata.last_musicbrainz_lookup == 200


def test_update_always_overwrites_last_musicbrainz_recording_lookup() -> None:
    """A newer recording lookup timestamp replaces the stored one, like the other markers."""
    metadata = MediaItemMetadata(last_musicbrainz_recording_lookup=100)
    metadata.update(MediaItemMetadata(last_musicbrainz_recording_lookup=200))
    assert metadata.last_musicbrainz_recording_lookup == 200


def test_update_keeps_a_stored_recording_year() -> None:
    """An update fills an empty recording year and keeps a stored one."""
    metadata = MediaItemMetadata()
    metadata.update(MediaItemMetadata(recording_year=1962))
    metadata.update(MediaItemMetadata(recording_year=1977))
    assert metadata.recording_year == 1962
    assert MediaItemMetadata.from_dict({"recording_year": 1986}).recording_year == 1986


def test_update_keeps_a_stored_recording_source() -> None:
    """An update fills an empty recording source and keeps a stored one."""
    metadata = MediaItemMetadata()
    metadata.update(MediaItemMetadata(recording_source=RecordingSource.SEARCH))
    metadata.update(MediaItemMetadata(recording_source=RecordingSource.ISRC))
    assert metadata.recording_source == RecordingSource.SEARCH
    stored = MediaItemMetadata.from_dict({"recording_source": "tag"})
    assert stored.recording_source == RecordingSource.TAG
    assert MediaItemMetadata.from_dict({}).recording_source is None


def test_unknown_recording_source_reads_as_a_name_search() -> None:
    """A recording source a newer version stored reads as the least trusted one."""
    stored = MediaItemMetadata.from_dict({"recording_source": "something_new"})
    assert stored.recording_source == RecordingSource.SEARCH


def test_update_keeps_the_stored_movements_as_a_whole() -> None:
    """An update fills empty movements and never adds single movements to stored ones."""
    movements = [WorkMovement(number=1, name="Allegro"), WorkMovement(number=2, name="Lento")]
    metadata = MediaItemMetadata()
    metadata.update(MediaItemMetadata(movements=movements))
    metadata.update(MediaItemMetadata(movements=[WorkMovement(number=1, name="Alegro")]))
    assert metadata.movements == movements
