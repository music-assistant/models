"""Tests for the elapsed time of player media and stream metadata."""

from typing import Any

import pytest

from music_assistant_models.player import PlayerMedia
from music_assistant_models.streamdetails import StreamMetadata

# each entry: the model and the other arguments it needs
_MODELS: list[tuple[type[Any], dict[str, Any]]] = [
    (PlayerMedia, {"uri": "test://track/1"}),
    (StreamMetadata, {"title": "Item"}),
]


@pytest.mark.parametrize(("model", "kwargs"), _MODELS)
def test_fraction_survives_roundtrip(model: type[Any], kwargs: dict[str, Any]) -> None:
    """An elapsed time keeps its fraction of a second through a serialize round-trip."""
    item = model(**kwargs, elapsed_time=32.9)
    assert model.from_dict(item.to_dict()).elapsed_time == 32.9


@pytest.mark.parametrize(("model", "kwargs"), _MODELS)
def test_whole_number_loads_as_float(model: type[Any], kwargs: dict[str, Any]) -> None:
    """An elapsed time in whole seconds, as older data holds it, loads as a float."""
    payload = {**model(**kwargs).to_dict(), "elapsed_time": 32}
    elapsed_time = model.from_dict(payload).elapsed_time
    assert elapsed_time == 32
    assert isinstance(elapsed_time, float)
