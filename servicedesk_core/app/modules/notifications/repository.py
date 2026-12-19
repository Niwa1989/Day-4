from sqlalchemy import select
from .models import NotificationLog


class NotificationRepository:
    def __init__(self, db):
        self.db = db

    async def create(self, **fields):
        item = NotificationLog(**fields)
        self.db.add(item)
        await self.db.flush()
        await self.db.refresh(item)
        return item

    async def list(self, recipient_id=None, limit=50, offset=0):
        statement = select(NotificationLog)
        if recipient_id is not None:
            statement = statement.where(NotificationLog.recipient_id == recipient_id)
        return (await self.db.scalars(statement.order_by(NotificationLog.id.desc()).offset(offset).limit(limit))).all()
