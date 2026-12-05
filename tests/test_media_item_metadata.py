"""Tests for MediaItemMetadata."""

from music_assistant_models.enums import ImageType
from music_assistant_models.media_items.metadata import MediaItemImage, MediaItemMetadata
from music_assistant_models.unique_list import UniqueList


def test_last_musicbrainz_lookup_defaults_to_none() -> None:
    """A metadata blob written before the field existed reads back as never looked up."""
    assert MediaItemMetadata.from_dict({}).last_musicbrainz_lookup is None


def test_update_always_overwrites_last_musicbrainz_lookup() -> None:
    """A newer lookup timestamp replaces the stored one, like last_refresh does."""
    metadata = MediaItemMetadata(last_musicbrainz_lookup=100)
    metadata.update(MediaItemMetadata(last_musicbrainz_lookup=200))
    assert metadata.last_musicbrainz_lookup == 200


def _img(path: str, provider: str, img_type: ImageType = ImageType.THUMB) -> MediaItemImage:
    return MediaItemImage(type=img_type, path=path, provider=provider)


def test_update_drops_a_provider_image_whose_path_changed() -> None:
    """A provider's old cover is dropped when it sends a new one, instead of staying in front."""
    metadata = MediaItemMetadata(
        images=UniqueList([_img("al-old_1", "subsonic"), _img("https://x/a.jpg", "fanarttv")])
    )
    metadata.update(MediaItemMetadata(images=UniqueList([_img("al-new_1", "subsonic")])))
    assert [x.path for x in metadata.images or []] == ["https://x/a.jpg", "al-new_1"]


def test_update_keeps_the_other_image_types_of_the_provider() -> None:
    """A payload with only a thumb (such as an album stub in a track) keeps the fanart."""
    metadata = MediaItemMetadata(
        images=UniqueList(
            [_img("thumb_old", "spotify"), _img("fanart_1", "spotify", ImageType.FANART)]
        )
    )
    metadata.update(MediaItemMetadata(images=UniqueList([_img("thumb_new", "spotify")])))
    assert [x.path for x in metadata.images or []] == ["fanart_1", "thumb_new"]


def test_update_appends_images_of_a_new_provider() -> None:
    """Images from a provider not stored before go after the stored ones, as before."""
    metadata = MediaItemMetadata(images=UniqueList([_img("al-1", "subsonic")]))
    metadata.update(MediaItemMetadata(images=UniqueList([_img("https://x/b.jpg", "fanarttv")])))
    assert [x.path for x in metadata.images or []] == ["al-1", "https://x/b.jpg"]


def test_update_with_the_same_images_changes_nothing() -> None:
    """A refresh that brings the stored images again keeps them once and in order."""
    stored = [_img("al-1", "subsonic"), _img("https://x/a.jpg", "fanarttv")]
    metadata = MediaItemMetadata(images=UniqueList(stored))
    metadata.update(MediaItemMetadata(images=UniqueList(list(stored))))
    assert metadata.images == stored


def test_update_fills_images_when_none_are_stored() -> None:
    """Images are set when the stored metadata has none."""
    metadata = MediaItemMetadata()
    metadata.update(MediaItemMetadata(images=UniqueList([_img("al-1", "subsonic")])))
    assert [x.path for x in metadata.images or []] == ["al-1"]


def test_update_keeps_the_order_of_the_new_images() -> None:
    """New images that repeat a stored one keep the order they were sent in."""
    stored = _img("old_cover", "builtin")
    metadata = MediaItemMetadata(images=UniqueList([stored]))
    metadata.update(MediaItemMetadata(images=UniqueList([_img("new_cover", "generator"), stored])))
    assert [x.path for x in metadata.images or []] == ["new_cover", "old_cover"]
