from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from .repository import UserRepository
from .schemas import StaffCreate, Token, UserCreate, UserRead
from .service import UserService, get_users, current_user, require_role

router = APIRouter(prefix="/api/users", tags=["Пользователи"])
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/users/login")


@router.post("/register", response_model=UserRead, status_code=201)
async def register(data: UserCreate, users: UserService = Depends(get_users)):
    return await users.register(data)


@router.post("/login", response_model=Token)
async def login(form: OAuth2PasswordRequestForm = Depends(), users: UserService = Depends(get_users)):
    return Token(access_token=await users.authenticate(form.username, form.password))


@router.get("/me", response_model=UserRead)
async def me(user: UserRead = Depends(current_user)):
    return user


@router.post("/staff", response_model=UserRead, status_code=201)
async def create_staff(data: StaffCreate, user: UserRead = Depends(require_role("admin")),
                       users: UserService = Depends(get_users)):
    return await users.register(data, role=data.role)
