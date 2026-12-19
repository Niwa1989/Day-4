from sqlalchemy import select, update
from .models import Comment, Ticket


class TicketRepository:
    def __init__(self, db):
        self.db = db

    async def create(self, **fields):
        ticket = Ticket(**fields)
        self.db.add(ticket)
        await self.db.flush()
        await self.db.refresh(ticket)
        return ticket

    async def get(self, ticket_id):
        return await self.db.get(Ticket, ticket_id)

    async def list(self, author_id=None, status=None, priority=None, offset=0, limit=20):
        statement = select(Ticket)
        if author_id is not None:
            statement = statement.where(Ticket.author_id == author_id)
        if status:
            statement = statement.where(Ticket.status == status)
        if priority:
            statement = statement.where(Ticket.priority == priority)
        return (await self.db.scalars(statement.order_by(Ticket.id.desc()).offset(offset).limit(limit))).all()

    async def save(self, ticket):
        await self.db.flush()
        return ticket

    async def transition(self, ticket, status, assignee_id):
        # Compare the state read earlier; do not overwrite a concurrent change.
        result = await self.db.execute(update(Ticket).where(
            Ticket.id == ticket.id, Ticket.status == ticket.status,
            Ticket.assignee_id == ticket.assignee_id).values(
                status=status, assignee_id=assignee_id).execution_options(synchronize_session=False))
        if result.rowcount != 1:
            return False
        await self.db.refresh(ticket)
        return True

    async def add_comment(self, **fields):
        comment = Comment(**fields)
        self.db.add(comment)
        await self.db.flush()
        await self.db.refresh(comment)
        return comment

    async def comments(self, ticket_id):
        return (await self.db.scalars(select(Comment).where(Comment.ticket_id == ticket_id).order_by(Comment.id))).all()
