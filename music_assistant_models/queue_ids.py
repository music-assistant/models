"""The id API clients know a queue by, filled in during outbound API serialization."""

from __future__ import annotations

from collections.abc import Callable
from contextvars import ContextVar

# ContextVar set by the Music Assistant server during outbound API serialization.
# Inside the server a queue has an id of its own, while an API client knows a queue by
# the id of the player it plays on. When set, the __post_serialize__ hooks of PlayerQueue,
# QueueItem, PlayerQueueConfig, PlayerMedia and Player pass every id that may name a queue
# to the resolver, which returns the id for the client. It returns an id that names no
# queue as it is. The object_id of a queue event is left to the server, which filters
# events on that id before it serializes them.
CLIENT_QUEUE_ID_RESOLVER: ContextVar[Callable[[str], str] | None] = ContextVar(
    "client_queue_id_resolver", default=None
)


def client_queue_id(queue_id: str) -> str:
    """
    Return the id API clients know a queue by.

    Returns the given id when no resolver is set (e.g. non-API serialization).

    :param queue_id: The id of a queue, or of another source of a player.
    """
    resolver = CLIENT_QUEUE_ID_RESOLVER.get()
    if resolver is None:
        return queue_id
    return resolver(queue_id)
