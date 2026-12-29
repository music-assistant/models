"""Tests for the UniqueList."""

from music_assistant_models.unique_list import UniqueList


def test_init_drops_duplicates() -> None:
    """Test that duplicates passed to the constructor are dropped."""
    assert UniqueList([1, 2, 1, 3, 2]) == [1, 2, 3]


def test_append_skips_existing_item() -> None:
    """Test that appending an item already in the list does nothing."""
    items = UniqueList([1, 2])
    items.append(1)
    items.append(3)
    assert items == [1, 2, 3]


def test_extend_skips_duplicates() -> None:
    """Test that extend skips items already in the list or repeated in the input."""
    items = UniqueList([1, 2])
    items.extend([2, 3, 3, 4, 3])
    assert items == [1, 2, 3, 4]


def test_extend_with_generator() -> None:
    """Test that extend accepts a one-shot iterable."""
    items = UniqueList([1])
    items.extend(x for x in (1, 2, 2))
    assert items == [1, 2]


def test_set_drops_duplicates() -> None:
    """Test that set replaces the items and drops duplicates."""
    items = UniqueList([1, 2])
    items.set(["a", "b", "a"])
    assert items == ["a", "b"]
