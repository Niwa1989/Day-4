from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.modules.users.schemas import UserRead
from app.modules.users.service import current_user, require_role
from .schemas import SLARead

router = APIRouter(prefix="/api/sla", tags=["SLA"])


def get_sla(request: Request, db: AsyncSession = Depends(get_db)):
    return request.app.state.services(db).sla


@router.get("/ticket/{ticket_id}", response_model=SLARead)
async def read(ticket_id: int, user: UserRead = Depends(current_user), service=Depends(get_sla)):
    return await service.read(ticket_id, user)


@router.post("/check", response_model=list[SLARead])
async def check(user: UserRead = Depends(require_role("agent", "admin")), service=Depends(get_sla)):
    return await service.check_overdue()
