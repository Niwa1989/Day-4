from fastapi import HTTPException
from app.core.events import TicketCreatedEvent, TicketStatusChangedEvent
from .schemas import CommentRead, TicketRead


class TicketService:
    def __init__(self, repository, users, bus, context=None):
        self.repository, self.users, self.bus, self.context = repository, users, bus, context

    async def get_ticket_by_id(self, ticket_id):
        ticket = await self.repository.get(ticket_id)
        if ticket is None:
            raise HTTPException(404, "Заявка не найдена")
        return TicketRead.model_validate(ticket)

    @staticmethod
    def check_access(ticket, user):
        if user.role == "client" and ticket.author_id != user.id:
            raise HTTPException(403, "Нет доступа к этой заявке")

    async def read(self, ticket_id, user):
        ticket = await self.get_ticket_by_id(ticket_id)
        self.check_access(ticket, user)
        return ticket

    async def list(self, user, **filters):
        author_id = user.id if user.role == "client" else None
        return [TicketRead.model_validate(t) for t in await self.repository.list(author_id=author_id, **filters)]

    async def create(self, data, user):
        if user.role != "client":
            raise HTTPException(403, "Заявку создаёт клиент")
        ticket = await self.repository.create(**data.model_dump(), author_id=user.id)
        result = TicketRead.model_validate(ticket)
        await self.bus.publish(TicketCreatedEvent(result.id, result.author_id, result.priority, result.created_at), self.context)
        return result

    async def assign(self, ticket_id, assignee_id, actor):
        if actor.role not in ("agent", "admin") or (actor.role == "agent" and actor.id != assignee_id):
            raise HTTPException(403, "Назначать других исполнителей может администратор")
        assignee = await self.users.get_user_by_id(assignee_id)
        if assignee.role != "agent" or not assignee.is_active:
            raise HTTPException(422, "Исполнитель должен быть активным агентом")
        ticket = await self.repository.get(ticket_id)
        if ticket is None:
            raise HTTPException(404, "Заявка не найдена")
        if ticket.status not in ("new", "in_progress"):
            raise HTTPException(409, "Нельзя назначить исполнителя завершённой заявки")
        if actor.role == "agent" and ticket.assignee_id not in (None, actor.id):
            raise HTTPException(403, "Заявка уже назначена другому агенту")
        old_status = ticket.status
        if not await self.repository.transition(ticket, "in_progress", assignee_id):
            raise HTTPException(409, "Заявка уже изменена, обновите данные")
        if old_status != ticket.status:
            await self.bus.publish(TicketStatusChangedEvent(ticket.id, ticket.author_id, old_status, ticket.status), self.context)
        return TicketRead.model_validate(ticket)

    async def change_status(self, ticket_id, status, actor):
        ticket = await self.repository.get(ticket_id)
        if ticket is None:
            raise HTTPException(404, "Заявка не найдена")
        self.check_access(ticket, actor)
        if actor.role == "client" and not (ticket.status == "resolved" and status == "closed"):
            raise HTTPException(403, "Клиент может только закрыть решённую заявку")
        if actor.role == "agent" and ticket.assignee_id != actor.id:
            raise HTTPException(403, "Изменять статус может назначенный агент")
        allowed = {"new": set(), "in_progress": {"resolved"}, "resolved": {"closed"}, "closed": set()}
        if status not in allowed[ticket.status]:
            raise HTTPException(409, "Недопустимый переход статуса")
        old_status = ticket.status
        if not await self.repository.transition(ticket, status, ticket.assignee_id):
            raise HTTPException(409, "Заявка уже изменена, обновите данные")
        await self.bus.publish(TicketStatusChangedEvent(ticket.id, ticket.author_id, old_status, status), self.context)
        return TicketRead.model_validate(ticket)

    async def add_comment(self, ticket_id, data, user):
        ticket = await self.read(ticket_id, user)
        if ticket.status == "closed":
            raise HTTPException(409, "Закрытая заявка недоступна для комментариев")
        return CommentRead.model_validate(await self.repository.add_comment(ticket_id=ticket_id, author_id=user.id, text=data.text))

    async def comments(self, ticket_id, user):
        await self.read(ticket_id, user)
        return [CommentRead.model_validate(c) for c in await self.repository.comments(ticket_id)]
