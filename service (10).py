import logging
from .schemas import NotificationRead

logger = logging.getLogger("servicedesk")


class NotificationService:
    def __init__(self, repository):
        self.repository = repository

    async def send(self, recipient_id, message):
        item = await self.repository.create(recipient_id=recipient_id, message=message, channel="console")
        logger.info("Notification recipient=%s message=%s", recipient_id, message)
        return NotificationRead.model_validate(item)

    async def handle_created(self, event):
        return await self.send(event.author_id, f"Заявка #{event.ticket_id} принята, приоритет {event.priority}.")

    async def handle_status(self, event):
        return await self.send(event.author_id, f"Заявка #{event.ticket_id}: {event.old_status} -> {event.new_status}.")

    async def handle_breached(self, event):
        return await self.send(event.author_id, f"Нарушен срок SLA заявки #{event.ticket_id}: {event.deadline_at.isoformat()}.")

    async def list(self, user, limit=50, offset=0):
        # A regular employee does not read other people's notification journals.
        recipient = None if user.role == "admin" else user.id
        return [NotificationRead.model_validate(n) for n in await self.repository.list(recipient_id=recipient, limit=limit, offset=offset)]
