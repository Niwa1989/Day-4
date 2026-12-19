from sqlalchemy import select
from .models import User


class UserRepository:
    def __init__(self, db):
        self.db = db

    async def get_by_id(self, user_id):
        return await self.db.get(User, user_id)

    async def get_by_email(self, email):
        return await self.db.scalar(select(User).where(User.email == email))

    async def create(self, **fields):
        user = User(**fields)
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user
