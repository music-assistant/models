"""Model(s) for PlayerQueue."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from mashumaro import DataClassDictMixin

from .constants import EXTRA_ATTRIBUTES_TYPES
from .enums import PlaybackState, RepeatMode
from .media_items import ItemMapping
from .queue_ids import client_queue_id
from .queue_item import QueueItem


@dataclass
class PlayLogEntry:
    """Representation of a PlayLogEntry within Music Assistant."""

    queue_item_id: str
    duration: float | None = None
    seconds_streamed: float | None = None
    # Captured media-time offset for this playback; None means it was not recorded.
    seek_position: float | None = None


@dataclass
class PlayerQueue(DataClassDictMixin):
    """Representation of (the state of) a PlayerQueue within Music Assistant."""

    queue_id: str
    active: bool
    display_name: str
    available: bool
    items: int
    shuffle_enabled: bool = False
    repeat_mode: RepeatMode = RepeatMode.OFF
    crossfade_enabled: bool = False
    autoplay_enabled: bool = False
    # audio overlay: a looping sound effect mixed into this queue's playback.
    # overlay_source holds the selected sound effect (kept when the overlay is
    # disabled so it can be re-enabled with the same sound), overlay_volume is
    # the overlay loudness relative to the music in percent (100 = equally loud).
    overlay_enabled: bool = False
    overlay_source: ItemMapping | None = None
    overlay_volume: int = 100
    # smart_fades_active: whether the queue's effective crossfade is currently smart crossfade
    # (i.e. crossfade is on, smart is preferred, and smart fades are available). Derived at runtime
    # by the server, read-only and not persisted; lets clients show a smart-fades indicator.
    smart_fades_active: bool = False
    # crossfade_available: whether crossfade can be switched on for this queue with the playback
    # method of its player. Derived at runtime by the server, read-only and not persisted; when
    # False, clients show the crossfade toggle as unavailable (the server refuses to enable it).
    crossfade_available: bool = True
    # smart_shuffle_active: True when smart shuffle is in effect (enabled and shuffle on, or
    # radio mode active). Derived at runtime by the server, read-only and not persisted; lets
    # clients show the indicator and disable the plain shuffle toggle.
    smart_shuffle_active: bool = False

    # current_index: index that is active (e.g. being played) by the player
    current_index: int | None = None
    # index_in_buffer: index that has been preloaded/buffered by the player
    index_in_buffer: int | None = None
    # last_locked_index: the items up to and including this index are held by the player and can't
    # be moved or removed; None while nothing is locked. Derived at runtime by the server, read-only
    # and not persisted.
    last_locked_index: int | None = None
    # ended: True when the queue played all the way to its end and is waiting to be restarted.
    # Set by the server and cleared as soon as playback starts or the items change. The playback
    # position is deliberately left on the last item, so this flag is what tells a finished queue
    # apart from one that is merely stopped on that item.
    ended: bool = False

    elapsed_time: float = 0
    elapsed_time_last_updated: float = field(default_factory=time.time)
    # playback_speed in effect at elapsed_time_last_updated
    # Used to calculate the corrected elapsed time to advance the wallcloack delta in media-time
    playback_speed: float = 1.0
    state: PlaybackState = PlaybackState.IDLE
    current_item: QueueItem | None = None
    next_item: QueueItem | None = None
    # sources: the parent items the queue is playing from — regular media items and/or dynamic
    # playlists (radio playlists, provider stations).
    # When `is_dynamic` the queue dynamically fills from these.
    sources: list[ItemMapping] = field(default_factory=list)

    flow_mode: bool = False
    resume_pos: int = 0
    # True when the queue is in dynamic mode (one or more dynamic sources); set by the server.
    # Implies autoplay and smart shuffle are active.
    is_dynamic: bool = False
    # extra_attributes: additional attributes for this player_queue to store/forward
    # additional data that is not part of the standard model
    # must be serializable types only
    extra_attributes: dict[str, EXTRA_ATTRIBUTES_TYPES] = field(default_factory=dict)

    @classmethod
    def __pre_deserialize__(cls, d: dict[str, Any]) -> dict[str, Any]:
        """Accept the legacy `dont_stop_the_music_enabled` / `radio_source` keys."""
        if "autoplay_enabled" not in d and "dont_stop_the_music_enabled" in d:
            d["autoplay_enabled"] = d["dont_stop_the_music_enabled"]
        if "sources" not in d and "radio_source" in d:
            d["sources"] = d["radio_source"]
        return d

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Mirror the deprecated `dont_stop_the_music_enabled` / `radio_source` keys."""
        d["dont_stop_the_music_enabled"] = d["autoplay_enabled"]
        d["radio_source"] = []
        d["queue_id"] = client_queue_id(d["queue_id"])
        return d

    @property
    def corrected_elapsed_time(self) -> float:
        """Return the corrected/realtime elapsed time."""
        if self.state == PlaybackState.PLAYING:
            return self.elapsed_time + (
                (time.time() - self.elapsed_time_last_updated) * self.playback_speed
            )
        return self.elapsed_time
