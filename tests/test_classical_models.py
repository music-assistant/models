"""Tests for classical-music model additions: Credit, Work, Recording and related fields."""

from music_assistant_models.enums import (
    ArtistRole,
    ExternalID,
    MediaType,
    Period,
    RecordingCoverageKind,
    RecordingHeadingKind,
    WorkType,
)
from music_assistant_models.media_items import (
    Album,
    Artist,
    ArtistSummary,
    ClassicalComposer,
    ClassicalComposerFilters,
    ClassicalInstrument,
    ClassicalPerformer,
    ClassicalPerformerFilters,
    ClassicalWorkEntry,
    ClassicalWorkFilters,
    Credit,
    ItemMapping,
    ItemMappingSummary,
    RecommendationFolder,
    Recording,
    RecordingCoverage,
    RecordingHeading,
    Track,
    TrackSummary,
    Work,
    WorkMovement,
    WorkSummary,
    media_from_dict,
)
from music_assistant_models.unique_list import UniqueList


def _artist_mapping(name: str, item_id: str = "1") -> ItemMapping:
    """Build a minimal artist ItemMapping for tests."""
    return ItemMapping(
        item_id=item_id,
        provider="test",
        name=name,
        media_type=MediaType.ARTIST,
    )


def test_work_construction_and_mbid_roundtrip() -> None:
    """Work supports MusicBrainz Work MBID via external_ids and the mbid property."""
    work = Work(
        item_id="w1",
        provider="test",
        name="Symphony No. 5 in C minor, Op. 67",
        provider_mappings=set(),
        catalog_numbers=["Op. 67"],
        work_type=WorkType.SYMPHONY,
    )
    work.mbid = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    assert work.mbid == "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    assert (ExternalID.MB_WORK, "f47ac10b-58cc-4372-a567-0e02b2c3d479") in work.external_ids


def test_work_roundtrips_via_media_from_dict() -> None:
    """media_from_dict dispatches MediaType.WORK to Work.from_dict correctly."""
    work = Work(
        item_id="w1",
        provider="test",
        name="Brandenburg Concerto No. 5",
        provider_mappings=set(),
        work_type=WorkType.CONCERTO,
    )
    restored = media_from_dict(work.to_dict())
    assert isinstance(restored, Work)
    assert restored.name == "Brandenburg Concerto No. 5"
    assert restored.work_type == WorkType.CONCERTO


def test_track_composers_filter_by_role() -> None:
    """Track.composers holds only the artists credited as composer."""
    composer = _artist_mapping("Beethoven", "a1")
    conductor = _artist_mapping("Karajan", "a2")
    soloist = _artist_mapping("Heifetz", "a3")
    performer = _artist_mapping("Section Violinist", "a4")

    track = Track(
        item_id="t1",
        provider="test",
        name="Symphony No. 5: I. Allegro con brio",
        provider_mappings=set(),
        credits=[
            Credit(artist=composer, role=ArtistRole.COMPOSER, position=0),
            Credit(artist=conductor, role=ArtistRole.CONDUCTOR, position=0),
            Credit(artist=soloist, role=ArtistRole.SOLOIST, instrument="violin", position=0),
            Credit(artist=performer, role=ArtistRole.PERFORMER, instrument=None, position=1),
        ],
    )

    assert track.composers == [composer]


def test_track_credits_returned_in_position_order() -> None:
    """Credits added out of position order are returned sorted by position within their role."""
    a1 = _artist_mapping("Composer1", "a1")
    a2 = _artist_mapping("Composer2", "a2")
    a3 = _artist_mapping("Composer3", "a3")

    track = Track(
        item_id="t1",
        provider="test",
        name="Some Work",
        provider_mappings=set(),
        credits=[
            Credit(artist=a3, role=ArtistRole.COMPOSER, position=2),
            Credit(artist=a1, role=ArtistRole.COMPOSER, position=0),
            Credit(artist=a2, role=ArtistRole.COMPOSER, position=1),
        ],
    )
    assert track.composers == [a1, a2, a3]


def test_track_classical_fields_default_to_none() -> None:
    """Work / movement_* / credits default sensibly for non-classical tracks."""
    track = Track(
        item_id="t1",
        provider="test",
        name="Pop song",
        provider_mappings=set(),
    )
    assert track.work is None
    assert track.movement_number is None
    assert track.movement_total is None
    assert track.movement_name is None
    assert track.credits == []


def test_artistrole_unknown_falls_back_to_performer() -> None:
    """ArtistRole._missing_ returns PERFORMER for forward compatibility."""
    assert ArtistRole("not_a_real_role") == ArtistRole.PERFORMER


def test_worktype_unknown_falls_back_to_other() -> None:
    """WorkType._missing_ returns OTHER for forward compatibility."""
    assert WorkType("not_a_real_type") == WorkType.OTHER


def test_artistrole_serializes_to_string_value() -> None:
    """ArtistRole serializes to its plain string value and deserializes back."""
    credit = Credit(artist=_artist_mapping("Karajan"), role=ArtistRole.CONDUCTOR)
    payload = credit.to_dict()
    assert payload["role"] == "conductor"
    assert Credit.from_dict(payload).role is ArtistRole.CONDUCTOR


def test_credit_roundtrip() -> None:
    """Credit survives to_dict/from_dict, including instrument and position."""
    credit = Credit(
        artist=_artist_mapping("Heifetz"),
        role=ArtistRole.SOLOIST,
        instrument="violin",
        position=2,
    )
    restored = Credit.from_dict(credit.to_dict())
    assert isinstance(restored.artist, ItemMapping)
    assert restored.to_dict() == credit.to_dict()


def test_credit_instrument_label_defaults_to_empty() -> None:
    """The instrument label of a credit defaults to empty and round-trips."""
    credit = Credit(artist=_artist_mapping("Pavarotti"), role=ArtistRole.SOLOIST)
    assert credit.instrument_label == ""
    credit.instrument_label = "tenor"
    assert Credit.from_dict(credit.to_dict()).instrument_label == "tenor"


def test_work_full_roundtrip() -> None:
    """Work round-trips losslessly with composers, MusicBrainz Work ID and all its fields."""
    work = Work(
        item_id="w1",
        provider="test",
        name="Requiem in D minor, K. 626",
        provider_mappings=set(),
        composers=UniqueList([_artist_mapping("Mozart", "a1"), _artist_mapping("Süssmayr", "a2")]),
        catalog_numbers=["K. 626"],
        work_type=WorkType.MASS,
        parent_work=ItemMapping(
            item_id="w0", provider="test", name="Parent", media_type=MediaType.WORK
        ),
        composition_year=1791,
        language="lat",
        musical_key="D minor",
    )
    work.add_external_id(ExternalID.MB_WORK, "f47ac10b-58cc-4372-a567-0e02b2c3d479")
    payload = work.to_dict()
    restored = Work.from_dict(payload)
    assert [x.name for x in restored.composers] == ["Mozart", "Süssmayr"]
    assert restored.mbid == "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    assert restored.composition_year == 1791
    assert restored.language == "lat"
    assert restored.musical_key == "D minor"
    assert restored.to_dict() == payload


def test_track_and_album_defaults_serialize_cleanly() -> None:
    """Non-classical tracks and albums serialize the new fields as empty defaults."""
    track = Track(item_id="t1", provider="test", name="Pop song", provider_mappings=set())
    track_payload = track.to_dict()
    assert track_payload["credits"] == []
    assert track_payload["work"] is None
    assert track_payload["movement_number"] is None
    assert track_payload["is_classical"] is False
    assert Track.from_dict(track_payload).to_dict() == track_payload

    album = Album(item_id="al1", provider="test", name="Pop album", provider_mappings=set())
    album_payload = album.to_dict()
    assert "credits" not in album_payload
    assert album_payload["is_classical"] is False
    assert Album.from_dict(album_payload).to_dict() == album_payload


def test_track_credits_roundtrip() -> None:
    """Populated credits and movement fields on tracks round-trip losslessly."""
    classical_credits = [
        Credit(artist=_artist_mapping("Beethoven", "a1"), role=ArtistRole.COMPOSER),
        Credit(artist=_artist_mapping("Karajan", "a2"), role=ArtistRole.CONDUCTOR),
        Credit(artist=_artist_mapping("Berliner Philharmoniker", "a3"), role=ArtistRole.ORCHESTRA),
    ]
    track = Track(
        item_id="t1",
        provider="test",
        name="Symphony No. 5: I. Allegro con brio",
        provider_mappings=set(),
        credits=classical_credits,
        work=ItemMapping(
            item_id="w1", provider="test", name="Symphony No. 5", media_type=MediaType.WORK
        ),
        movement_number=1,
        movement_total=4,
        movement_name="I. Allegro con brio",
        is_classical=True,
    )
    track_payload = track.to_dict()
    restored_track = Track.from_dict(track_payload)
    assert [x.artist.name for x in restored_track.credits] == [
        x.artist.name for x in classical_credits
    ]
    assert restored_track.work is not None
    assert restored_track.work.media_type == MediaType.WORK
    assert restored_track.to_dict() == track_payload


def test_artist_classical_fields_roundtrip() -> None:
    """Artist.period and is_classical round-trip."""
    artist = Artist(
        item_id="a1",
        provider="test",
        name="Bach",
        provider_mappings=set(),
        period=Period.BAROQUE,
        is_classical=True,
    )
    payload = artist.to_dict()
    assert payload["period"] == "baroque"
    restored = Artist.from_dict(payload)
    assert restored.period is Period.BAROQUE
    assert restored.is_classical is True


def test_artist_unknown_period_deserializes_to_unknown() -> None:
    """A period value unknown to this version deserializes to UNKNOWN instead of failing."""
    payload = Artist(item_id="a1", provider="test", name="X", provider_mappings=set()).to_dict()
    payload["period"] = "not_a_real_period"
    assert Artist.from_dict(payload).period is Period.UNKNOWN


def test_work_related_works_roundtrip() -> None:
    """The related works of a Work round-trip as slim works with composers, or as mappings."""
    arrangement = Work(
        item_id="w2",
        provider="library",
        name="Symphony No. 5 (piano transcription)",
        provider_mappings=set(),
        composers=UniqueList([_artist_mapping("Beethoven", "a1")]),
    )
    work = Work(
        item_id="w1",
        provider="library",
        name="Symphony No. 5",
        provider_mappings=set(),
        arrangement_of=UniqueList(
            [ItemMapping(item_id="w0", provider="test", name="Sketch", media_type=MediaType.WORK)]
        ),
        arrangements=UniqueList([arrangement]),
        parts=UniqueList(
            [Work(item_id="w3", provider="library", name="I.", provider_mappings=set())]
        ),
    )
    payload = work.to_dict()
    restored = Work.from_dict(payload)
    assert isinstance(restored.arrangement_of[0], ItemMapping)
    assert isinstance(restored.arrangements[0], Work)
    assert [x.name for x in restored.arrangements[0].composers] == ["Beethoven"]
    assert isinstance(restored.parts[0], Work)
    assert restored.to_dict() == payload


def test_work_movements_roundtrip() -> None:
    """A Work's movements and the movements stored in its metadata round-trip."""
    movements = [
        WorkMovement(number=1, name="I. Allegro con brio", mbid="m1"),
        WorkMovement(number=2, name="II. Andante con moto"),
        WorkMovement(number=3, name='No. 6 "Che gelida manina"', parent=1, work_id="49"),
        WorkMovement(number=4, name="Aria", parent=1, under_part=True),
        WorkMovement(
            number=5,
            name='IVa. "Da versammelten sich" (excerpt)',
            short_name="IVa. Da versammelten sich",
            excerpt=True,
        ),
    ]
    work = Work(
        item_id="w1",
        provider="library",
        name="Symphony No. 5",
        provider_mappings=set(),
        movements=movements,
        movements_from_musicbrainz=True,
    )
    work.metadata.movements = movements
    payload = work.to_dict()
    restored = Work.from_dict(payload)
    assert restored.movements == movements
    assert restored.movements_from_musicbrainz is True
    assert restored.metadata.movements == movements
    assert restored.to_dict() == payload
    bare = Work(item_id="w2", provider="library", name="Bare", provider_mappings=set())
    assert bare.movements == []
    assert bare.movements_from_musicbrainz is False
    assert bare.metadata.movements is None
    bare_movement = WorkMovement.from_dict({"number": 1, "name": "I"})
    assert bare_movement.under_part is False
    assert (bare_movement.short_name, bare_movement.excerpt) == (None, False)


def test_work_summary_roundtrip() -> None:
    """WorkSummary round-trips and omits None-valued keys, also in nested related items."""
    summary = WorkSummary(
        item_id="w1",
        provider="library",
        name="Symphony No. 5",
        composers=UniqueList(
            [
                ItemMappingSummary(
                    item_id="a1", provider="library", name="Beethoven", media_type=MediaType.ARTIST
                )
            ]
        ),
        catalog_numbers=["Op. 67"],
        work_type=WorkType.SYMPHONY,
        composition_year=1808,
        parts=UniqueList(
            [
                ItemMappingSummary(
                    item_id="w2", provider="library", name="I. Allegro", media_type=MediaType.WORK
                )
            ]
        ),
    )
    payload = summary.to_dict()
    assert payload["media_type"] == "work"
    assert not [k for k, v in payload.items() if v is None]
    assert not [k for k, v in payload["composers"][0].items() if v is None]
    assert not [k for k, v in payload["parts"][0].items() if v is None]
    restored = WorkSummary.from_dict(payload)
    assert restored.to_dict() == payload
    assert isinstance(media_from_dict(payload), Work)


def test_recording_roundtrip() -> None:
    """Recording round-trips with its parent work, movement tracks, credits and albums."""
    tracks = [
        Track(
            item_id=f"t{number}",
            provider="test",
            name=f"Movement {number}",
            provider_mappings=set(),
            duration=600,
            movement_number=number,
        )
        for number in (1, 2)
    ]
    recording = Recording(
        key="w1:karajan:1963",
        work=ItemMapping(
            item_id="w1", provider="test", name="Symphony No. 5", media_type=MediaType.WORK
        ),
        parent_work=ItemMapping(
            item_id="w0", provider="test", name="Symphonies", media_type=MediaType.WORK
        ),
        tracks=tracks,
        credits=[Credit(artist=_artist_mapping("Karajan"), role=ArtistRole.CONDUCTOR)],
        year=1963,
        albums=[
            ItemMapping(item_id="al1", provider="test", name="Album", media_type=MediaType.ALBUM),
            ItemMapping(item_id="al2", provider="test", name="Reissue", media_type=MediaType.ALBUM),
        ],
        duration=1200,
        movement_numbers=[1, 2],
        complete=False,
        part_movements=[WorkMovement(number=6, name="Che gelida manina", mbid="m6")],
    )
    payload = recording.to_dict()
    restored = Recording.from_dict(payload)
    assert [x.movement_number for x in restored.tracks] == [1, 2]
    assert restored.credits[0].role is ArtistRole.CONDUCTOR
    assert [x.name for x in restored.albums] == ["Album", "Reissue"]
    assert restored.parent_work is not None
    assert restored.parent_work.name == "Symphonies"
    assert restored.movement_numbers == [1, 2]
    assert restored.complete is False
    assert [x.name for x in restored.part_movements] == ["Che gelida manina"]
    assert restored.to_dict() == payload
    assert Recording.from_dict({**payload, "parent_work": None}).parent_work is None
    assert Recording.from_dict({**payload, "complete": None}).complete is None
    del payload["part_movements"]
    assert Recording.from_dict(payload).part_movements == []


def test_recording_heading_roundtrip() -> None:
    """A recording's heading on its work's page round-trips and is absent by default."""
    work = ItemMapping(item_id="w2", provider="library", name="Act I", media_type=MediaType.WORK)
    recording = Recording(
        key="w2:abbado:1980",
        work=work,
        heading=RecordingHeading(kind=RecordingHeadingKind.WORK, work=work, order=1, rank=2),
    )
    payload = recording.to_dict()
    restored = Recording.from_dict(payload)
    assert restored.heading is not None
    assert restored.heading.kind is RecordingHeadingKind.WORK
    assert restored.heading.work == work
    assert restored.heading.movement is None
    assert (restored.heading.order, restored.heading.rank) == (1, 2)
    assert restored.to_dict() == payload
    del payload["heading"]
    assert Recording.from_dict(payload).heading is None


def test_recording_page_structure_roundtrip() -> None:
    """A recording's part, coverage, track movements and names round-trip, empty by default."""
    recording = Recording(
        key="w2:abbado:1980",
        work=ItemMapping(item_id="w2", provider="library", name="Act I", media_type=MediaType.WORK),
        part=1,
        coverage=RecordingCoverage(
            kind=RecordingCoverageKind.MOVEMENT_PIECES, movement=1, held=2, total=9
        ),
        track_movements={"library://track/1": [2, 1], "library://track/2": [3]},
        track_names={"library://track/1": "Che gelida manina!"},
    )
    payload = recording.to_dict()
    restored = Recording.from_dict(payload)
    assert restored.part == 1
    assert restored.coverage == recording.coverage
    assert restored.track_movements == {"library://track/1": [2, 1], "library://track/2": [3]}
    assert restored.track_names == {"library://track/1": "Che gelida manina!"}
    assert restored.to_dict() == payload
    for key in ("part", "coverage", "track_movements", "track_names"):
        del payload[key]
    bare = Recording.from_dict(payload)
    assert (bare.part, bare.coverage, bare.track_movements, bare.track_names) == (
        None,
        None,
        {},
        {},
    )


def test_recommendation_folder_deserializes_work_items() -> None:
    """A Work inside a recommendation row comes back as a Work, not a bare mapping."""
    work = Work(item_id="w1", provider="library", name="Symphony No. 5", provider_mappings=set())
    folder = RecommendationFolder(
        item_id="works", provider="library", name="Works", items=UniqueList([work])
    )
    restored = RecommendationFolder.from_dict(folder.to_dict())
    assert isinstance(restored.items[0], Work)


def test_track_summary_work_omits_none_keys() -> None:
    """TrackSummary carries its work as a slim mapping without None-valued keys."""
    summary = TrackSummary(
        item_id="t1",
        provider="library",
        name="I. Allegro con brio",
        work=ItemMappingSummary(
            item_id="w1", provider="library", name="Symphony No. 5", media_type=MediaType.WORK
        ),
    )
    payload = summary.to_dict()
    assert not [k for k, v in payload["work"].items() if v is None]
    assert TrackSummary.from_dict(payload).to_dict() == payload


def test_classical_tag_roundtrip() -> None:
    """The classical tag in track metadata defaults to None and round-trips."""
    track = Track(item_id="t1", provider="test", name="Track", provider_mappings=set())
    assert track.metadata.classical_tag is None
    track.metadata.classical_tag = True
    assert Track.from_dict(track.to_dict()).metadata.classical_tag is True


def test_classical_rows_roundtrip() -> None:
    """The classical list rows round-trip with their summaries, roles and counts."""
    artist = ArtistSummary(item_id="a1", provider="library", name="Herbert von Karajan")
    work = WorkSummary(item_id="w1", provider="library", name="Symphony No. 5")
    composer = ClassicalComposer(artist=artist, work_count=9, recording_count=12, country="AT")
    performer = ClassicalPerformer(
        artist=artist,
        main_role=ArtistRole.CONDUCTOR,
        roles=[ArtistRole.CONDUCTOR, ArtistRole.SOLOIST],
        instruments=["piano", "harpsichord"],
        work_count=3,
        recording_count=4,
    )
    entry = ClassicalWorkEntry(work=work, recording_count=7, part_names=["Aria", "Duet"])

    for row in (composer, performer, entry):
        assert type(row).from_dict(row.to_dict()).to_dict() == row.to_dict()
    assert ClassicalPerformer.from_dict(performer.to_dict()).roles == [
        ArtistRole.CONDUCTOR,
        ArtistRole.SOLOIST,
    ]
    assert ClassicalPerformer.from_dict(performer.to_dict()).instruments == ["piano", "harpsichord"]
    assert ClassicalPerformer(artist=artist, main_role=ArtistRole.ORCHESTRA).instruments == []
    assert ClassicalWorkEntry.from_dict(entry.to_dict()).part_names == ["Aria", "Duet"]
    assert ClassicalComposer.from_dict(composer.to_dict()).country == "AT"
    assert ClassicalWorkEntry(work=work).part_names == []


def test_classical_filter_values_roundtrip() -> None:
    """The filter values of the classical lists round-trip, empty when nothing is present."""
    composers = ClassicalComposerFilters(
        periods=[Period.BAROQUE], countries=["AT", "DE"], country_unknown=True
    )
    performers = ClassicalPerformerFilters(
        roles=[ArtistRole.CONDUCTOR, ArtistRole.SOLOIST],
        instruments=[ClassicalInstrument(name="piano", performer_count=3)],
        voices=[ClassicalInstrument(name="soprano", performer_count=2)],
    )
    works = ClassicalWorkFilters(
        periods=[Period.CLASSICAL],
        work_types=[WorkType.SYMPHONY],
        work_type_unknown=True,
        earliest_year=1720,
        latest_year=1809,
    )

    for values in (composers, performers, works):
        assert type(values).from_dict(values.to_dict()) == values
    assert ClassicalWorkFilters.from_dict(works.to_dict()).work_types == [WorkType.SYMPHONY]
    assert ClassicalWorkFilters() == ClassicalWorkFilters(
        periods=[], work_types=[], work_type_unknown=False, earliest_year=None, latest_year=None
    )
    assert ClassicalComposerFilters().countries == []
    assert ClassicalPerformerFilters.from_dict(performers.to_dict()).voices == [
        ClassicalInstrument(name="soprano", performer_count=2)
    ]
    assert ClassicalPerformerFilters().instruments == []


def test_track_work_roundtrips_as_full_work_or_mapping() -> None:
    """A track's work keeps its form: a provider's full work, or a mapping to a library work."""
    parent = ItemMapping(
        item_id="La bohème", provider="spotify", name="La bohème", media_type=MediaType.WORK
    )
    composer = _artist_mapping("Giacomo Puccini")
    full = Work(
        item_id="La bohème, Act I",
        provider="spotify",
        name="La bohème, Act I",
        provider_mappings=set(),
        composers=UniqueList([composer]),
        parent_work=parent,
    )
    mapping = ItemMapping(item_id="7", provider="library", name="Work", media_type=MediaType.WORK)

    with_full = Track.from_dict(
        Track(
            item_id="t1", provider="spotify", name="x", provider_mappings=set(), work=full
        ).to_dict()
    )
    with_mapping = Track.from_dict(
        Track(
            item_id="t2", provider="library", name="x", provider_mappings=set(), work=mapping
        ).to_dict()
    )

    assert isinstance(with_full.work, Work)
    assert with_full.work.parent_work == parent
    assert [x.name for x in with_full.work.composers] == ["Giacomo Puccini"]
    assert type(with_mapping.work) is ItemMapping
    assert with_mapping.work.item_id == "7"


def test_recording_with_unknown_kinds_is_read() -> None:
    """A recording with a heading and coverage kind of a newer version is still read."""
    assert RecordingHeading.from_dict({"kind": "future"}).kind == RecordingHeadingKind.OTHER
    assert RecordingCoverage.from_dict({"kind": "future"}).kind == RecordingCoverageKind.UNKNOWN
