"""Tests for the word-level lyrics models."""

from music_assistant_models.enums import LyricsKind, PlayerFeature
from music_assistant_models.media_items.metadata import (
    MediaItemLyrics,
    MediaItemLyricsAgent,
    MediaItemLyricsLine,
    MediaItemLyricsWord,
    MediaItemMetadata,
)


def _document() -> MediaItemLyrics:
    return MediaItemLyrics(
        kind=LyricsKind.MAIN,
        language="en",
        agents=[MediaItemLyricsAgent(id="lead", role="main")],
        lines=[
            MediaItemLyricsLine(
                text="We're no strangers to love",
                start=18.89,
                end=22.82,
                agent_id="lead",
                words=[
                    MediaItemLyricsWord(text="We're ", start=18.89, end=19.25),
                    MediaItemLyricsWord(text="no ", start=19.25, end=19.53),
                    MediaItemLyricsWord(text="strangers ", start=19.53, end=20.07),
                    MediaItemLyricsWord(text="to ", start=20.07, end=20.33),
                    MediaItemLyricsWord(text="love", start=20.33, end=22.82),
                ],
            )
        ],
    )


def test_lyrics_document_roundtrip() -> None:
    """A document serializes with its enum value and parses back unchanged."""
    document = _document()
    payload = document.to_dict()
    assert payload["kind"] == "main"
    assert payload["lines"][0]["words"][0] == {
        "text": "We're ",
        "start": 18.89,
        "end": 19.25,
    }
    assert MediaItemLyrics.from_dict(payload) == document


def test_line_only_document() -> None:
    """A line-only document leaves words and missing timing unset."""
    document = MediaItemLyrics.from_dict({"kind": "main", "lines": [{"text": "no timing"}]})
    assert document.lines[0].words is None
    assert document.lines[0].start is None
    assert document.agents is None


def test_unknown_lyrics_kind() -> None:
    """Unknown source values map to the fallback member."""
    assert LyricsKind("karaoke") is LyricsKind.UNKNOWN


def test_accurate_time_player_feature() -> None:
    """The player capability exists next to the other timing features."""
    assert PlayerFeature("accurate_time") is PlayerFeature.ACCURATE_TIME


def test_metadata_word_lyrics_roundtrip() -> None:
    """The metadata field survives a serialization roundtrip."""
    metadata = MediaItemMetadata(word_lyrics=[_document()])
    restored = MediaItemMetadata.from_dict(metadata.to_dict())
    assert restored.word_lyrics == [_document()]


def test_metadata_update_fills_missing_word_lyrics() -> None:
    """An update fills an empty word lyrics slot as a whole document."""
    updated = MediaItemLyrics(lines=[MediaItemLyricsLine(text="new")])
    metadata = MediaItemMetadata()
    metadata.update(MediaItemMetadata(word_lyrics=[updated]))
    assert metadata.word_lyrics == [updated]


def test_metadata_update_keeps_existing_word_lyrics() -> None:
    """An update does not replace stored word lyrics, even with an empty list."""
    original = _document()
    updated = MediaItemLyrics(lines=[MediaItemLyricsLine(text="new")])
    metadata = MediaItemMetadata(word_lyrics=[original])
    metadata.update(MediaItemMetadata(word_lyrics=[updated]))
    assert metadata.word_lyrics == [original]
    metadata.update(MediaItemMetadata(word_lyrics=[]))
    assert metadata.word_lyrics == [original]


def test_metadata_without_word_lyrics() -> None:
    """Metadata written before the field existed still parses."""
    metadata = MediaItemMetadata.from_dict({"lyrics": "plain"})
    assert metadata.lyrics == "plain"
    assert metadata.word_lyrics is None
