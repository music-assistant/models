"""Statistics models for Music Assistant."""

from __future__ import annotations

from dataclasses import dataclass, field

from mashumaro.mixins.orjson import DataClassORJSONMixin

from music_assistant_models.media_items import ItemMapping


@dataclass(kw_only=True, eq=False)
class PlayHistoryItem(ItemMapping):
    """A completed play with its media reference, event ID and Unix timestamp."""

    event_id: int
    played_at: float  # Unix seconds
    artists: list[ItemMapping] = field(default_factory=list)


@dataclass(kw_only=True)
class TopItemResult(DataClassORJSONMixin):
    """A top played item with its ItemMapping and play count."""

    item: ItemMapping
    play_count: int
    listening_seconds: float | None = None  # estimated, set by commands that report it
    artists: list[ItemMapping] | None = None  # a track's artists, set by commands that include them


@dataclass(kw_only=True)
class TopItem(DataClassORJSONMixin):
    """An item with aggregated play statistics."""

    item_id: str
    provider: str
    media_type: str
    play_count: int
    total_seconds: float
    first_played: float
    last_played: float


@dataclass(kw_only=True)
class DailyStats(DataClassORJSONMixin):
    """Listening statistics for a single day."""

    date: str  # YYYY-MM-DD
    seconds_listened: float
    tracks_played: int
    unique_artists: int


@dataclass(kw_only=True)
class ListeningSummary(DataClassORJSONMixin):
    """Aggregated listening statistics for a time period.

    The listening time is an estimate: each completed play counts at the length of its track.
    The unique counts only cover plays that resolve to a library item.
    """

    period: str
    period_start: float
    period_end: float
    total_listening_seconds: float
    total_plays: int
    unique_tracks: int
    unique_albums: int
    unique_artists: int
    top_genre: str | None = None


@dataclass(kw_only=True)
class DistributionItem(DataClassORJSONMixin):
    """A single item in a distribution chart (e.g., genre or artist distribution)."""

    name: str
    value: int


@dataclass(kw_only=True)
class TimeSeriesPoint(DataClassORJSONMixin):
    """A single point in a time series chart."""

    timestamp: str  # ISO 8601 date string
    value: int


@dataclass(kw_only=True)
class HeatmapPoint(DataClassORJSONMixin):
    """A single point in a heatmap (e.g., listening activity by hour and weekday)."""

    hour: int  # 0-23
    weekday: int  # 0-6 (Monday=0)
    value: int


@dataclass(kw_only=True)
class ListeningTimeItem(DataClassORJSONMixin):
    """An item with total listening time (e.g., artist or genre listening time)."""

    name: str
    minutes: float
    item: ItemMapping | None = None  # the artist when grouped by artist, None for a genre


@dataclass(kw_only=True)
class SeasonalWrap(DataClassORJSONMixin):
    """A recap of one user's listening over a finished three-month season.

    summary.period, the ISO date of the season's first day, identifies the wrap;
    summary.period_start and summary.period_end bound the season.
    """

    summary: ListeningSummary
    days_listened: int  # days with at least one play
    longest_streak: int  # longest run of consecutive days with a play
    busiest_day: TimeSeriesPoint  # the day with the most plays
    top_artists: list[TopItemResult]  # ranked, each with listening_seconds
    top_tracks: list[TopItemResult]  # ranked, each with artists
    genres: list[DistributionItem]  # plays per genre
    decades: list[DistributionItem]  # plays per release decade
    listening_activity: list[HeatmapPoint]  # plays per hour and weekday
    # the season before, only when the user's history covers it
    previous_summary: ListeningSummary | None = None
    # artists first played this season, only when the history reaches back far enough to tell
    new_artists: int | None = None
    top_new_artist: TopItemResult | None = None  # the most played of the new artists
