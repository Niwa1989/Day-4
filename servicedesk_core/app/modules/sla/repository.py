from sqlalchemy import select, update
from .models import SLARecord


class SLARepository:
    def __init__(self, db):
        self.db = db

    async def get_for_ticket(self, ticket_id):
        return await self.db.scalar(select(SLARecord).where(SLARecord.ticket_id == ticket_id))

    async def create(self, **fields):
        record = SLARecord(**fields)
        self.db.add(record)
        await self.db.flush()
        await self.db.refresh(record)
        return record

    async def expired(self, now):
        return (await self.db.scalars(select(SLARecord).where(
            SLARecord.is_breached.is_(False), SLARecord.deadline_at <= now).order_by(SLARecord.id))).all()

    async def mark_breached(self, record_id):
        result = await self.db.execute(update(SLARecord).where(
            SLARecord.id == record_id, SLARecord.is_breached.is_(False)).values(is_breached=True))
        await self.db.flush()
        return result.rowcount == 1
