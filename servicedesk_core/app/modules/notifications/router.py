from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.modules.users.schemas import UserRead
from app.modules.users.service import current_user
from .schemas import NotificationRead

router = APIRouter(prefix="/api/notifications", tags=["Уведомления"])


@router.get("", response_model=list[NotificationRead])
async def list_notifications(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                             user: UserRead = Depends(current_user), db: AsyncSession = Depends(get_db)):
    return await request.app.state.services(db).notifications.list(user, limit=limit, offset=offset)
