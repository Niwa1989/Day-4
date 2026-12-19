from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from .repository import UserRepository
import jwt
from pwdlib import PasswordHash
from .schemas import UserRead

password_hash = PasswordHash.recommended()
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/users/login")


class UserService:
    def __init__(self, repository, settings):
        self.repository = repository
        self.settings = settings

    async def register(self, data, role="client"):
        email = str(data.email).casefold()
        if await self.repository.get_by_email(email):
            raise HTTPException(409, "Email уже зарегистрирован")
        user = await self.repository.create(email=email, full_name=data.full_name.strip(),
                                            hashed_password=password_hash.hash(data.password), role=role)
        return UserRead.model_validate(user)

    async def get_user_by_id(self, user_id):
        user = await self.repository.get_by_id(user_id)
        if user is None:
            raise HTTPException(404, "Пользователь не найден")
        return UserRead.model_validate(user)

    async def authenticate(self, email, password):
        user = await self.repository.get_by_email(email.casefold())
        if user is None or not user.is_active or not password_hash.verify(password, user.hashed_password):
            raise HTTPException(401, "Неверный email или пароль", headers={"WWW-Authenticate": "Bearer"})
        now = datetime.now(timezone.utc)
        return jwt.encode({"sub": str(user.id), "iat": now,
                           "exp": now + timedelta(minutes=self.settings.token_minutes)},
                          self.settings.jwt_secret, algorithm="HS256")

    async def from_token(self, token):
        try:
            claims = jwt.decode(token, self.settings.jwt_secret, algorithms=["HS256"],
                                options={"require": ["sub", "exp", "iat"]})
            user_id = int(claims["sub"])
        except (jwt.PyJWTError, ValueError, TypeError):
            raise HTTPException(401, "Недействительный токен", headers={"WWW-Authenticate": "Bearer"})
        user = await self.repository.get_by_id(user_id)
        if user is None or not user.is_active:
            raise HTTPException(401, "Пользователь неактивен", headers={"WWW-Authenticate": "Bearer"})
        return UserRead.model_validate(user)


def get_users(request: Request, db: AsyncSession = Depends(get_db)):
    return UserService(UserRepository(db), request.app.state.settings)


async def current_user(token: str = Depends(oauth2), users: UserService = Depends(get_users)):
    return await users.from_token(token)


def require_role(*roles):
    async def check(user: UserRead = Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403, "Недостаточно прав")
        return user
    return check

