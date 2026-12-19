from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from app.core.events import SLABreachedEvent
from .schemas import SLARead


class SLAService:
    HOURS = {"high": 2, "medium": 8, "low": 24}

    def __init__(self, repository, tickets, bus, context=None):
        self.repository, self.tickets, self.bus, self.context = repository, tickets, bus, context

    async def handle_created(self, event):
        existing = await self.repository.get_for_ticket(event.ticket_id)
        if existing:
            return SLARead.model_validate(existing)
        created = event.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        record = await self.repository.create(ticket_id=event.ticket_id,
                                              deadline_at=created + timedelta(hours=self.HOURS[event.priority]))
        return SLARead.model_validate(record)

    async def read(self, ticket_id, user):
        await self.tickets.read(ticket_id, user)
        record = await self.repository.get_for_ticket(ticket_id)
        if record is None:
            raise HTTPException(404, "Срок для заявки не найден")
        return SLARead.model_validate(record)

    async def check_overdue(self, now=None):
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        result = []
        for record in await self.repository.expired(now):
            ticket = await self.tickets.get_ticket_by_id(record.ticket_id)
            if ticket.status in ("resolved", "closed"):
                continue
            if await self.repository.mark_breached(record.id):
                dto = SLARead.model_validate(record)
                dto.is_breached = True
                await self.bus.publish(SLABreachedEvent(ticket.id, ticket.author_id, dto.deadline_at), self.context)
                result.append(dto)
        return result
