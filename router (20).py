from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.modules.users.schemas import UserRead
from app.modules.users.service import current_user
from .schemas import Assignment, CommentCreate, CommentRead, Priority, Status, StatusChange, TicketCreate, TicketRead

router = APIRouter(prefix="/api/tickets", tags=["Заявки"])


def get_tickets(request: Request, db: AsyncSession = Depends(get_db)):
    return request.app.state.services(db).tickets


@router.post("", response_model=TicketRead, status_code=201)
async def create(data: TicketCreate, user: UserRead = Depends(current_user), service=Depends(get_tickets)):
    return await service.create(data, user)


@router.get("", response_model=list[TicketRead])
async def list_tickets(status: Status | None = None, priority: Priority | None = None,
                       offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
                       user: UserRead = Depends(current_user), service=Depends(get_tickets)):
    return await service.list(user, status=status, priority=priority, offset=offset, limit=limit)


@router.get("/{ticket_id}", response_model=TicketRead)
async def read(ticket_id: int, user: UserRead = Depends(current_user), service=Depends(get_tickets)):
    return await service.read(ticket_id, user)


@router.patch("/{ticket_id}/assign", response_model=TicketRead)
async def assign(ticket_id: int, data: Assignment, user: UserRead = Depends(current_user), service=Depends(get_tickets)):
    return await service.assign(ticket_id, data.assignee_id, user)


@router.patch("/{ticket_id}/status", response_model=TicketRead)
async def change_status(ticket_id: int, data: StatusChange, user: UserRead = Depends(current_user), service=Depends(get_tickets)):
    return await service.change_status(ticket_id, data.status, user)


@router.post("/{ticket_id}/comments", response_model=CommentRead, status_code=201)
async def comment(ticket_id: int, data: CommentCreate, user: UserRead = Depends(current_user), service=Depends(get_tickets)):
    return await service.add_comment(ticket_id, data, user)


@router.get("/{ticket_id}/comments", response_model=list[CommentRead])
async def comments(ticket_id: int, user: UserRead = Depends(current_user), service=Depends(get_tickets)):
    return await service.comments(ticket_id, user)
