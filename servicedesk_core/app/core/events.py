from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TicketCreatedEvent:
    ticket_id: int
    author_id: int
    priority: str
    created_at: datetime


@dataclass(frozen=True)
class TicketStatusChangedEvent:
    ticket_id: int
    author_id: int
    old_status: str
    new_status: str


@dataclass(frozen=True)
class SLABreachedEvent:
    ticket_id: int
    author_id: int
    deadline_at: datetime


class EventBus:
    """In-process sequential delivery in the caller's database transaction."""
    def __init__(self):
        self._subscribers = defaultdict(list)

    def subscribe(self, event_type, handler):
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)

    async def publish(self, event, context):
        for handler in self._subscribers[type(event)]:
            await handler(event, context)
