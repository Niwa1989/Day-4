from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from pathlib import Path
import ast
import pytest
from app.core.config import Settings
from app.core.events import EventBus, TicketCreatedEvent
from app.modules.users.schemas import UserCreate, UserRead
from app.modules.users.service import UserService
from app.modules.tickets.schemas import TicketCreate
from app.modules.tickets.service import TicketService
from app.modules.sla.service import SLAService
from app.modules.notifications.service import NotificationService


async def test_users_service_with_mock():
    repo = AsyncMock()
    repo.get_by_email.return_value = None
    repo.create.return_value = SimpleNamespace(id=1, email="unit@example.com", full_name="Unit", role="client", is_active=True)
    service = UserService(repo, Settings(_env_file=None))
    result = await service.register(UserCreate(email="unit@example.com", full_name="Unit", password="unit-pass-123"))
    assert result.role == "client"
    assert repo.create.call_args.kwargs["hashed_password"] != "unit-pass-123"
    assert repo.create.call_args.kwargs["role"] == "client"


async def test_tickets_service_event_with_mock():
    repo, users, bus = AsyncMock(), AsyncMock(), AsyncMock()
    repo.create.return_value = SimpleNamespace(id=5, title="Сеть", description="", priority="high", status="new", author_id=1, assignee_id=None, created_at=datetime.now(timezone.utc))
    service = TicketService(repo, users, bus)
    actor = UserRead(id=1, email="u@example.com", full_name="User", role="client", is_active=True)
    result = await service.create(TicketCreate(title="Сеть", priority="high"), actor)
    assert result.id == 5
    assert isinstance(bus.publish.call_args.args[0], TicketCreatedEvent)


async def test_sla_service_with_mock():
    repo, tickets, bus = AsyncMock(), AsyncMock(), AsyncMock()
    repo.get_for_ticket.return_value = None
    now = datetime.now(timezone.utc)
    repo.create.return_value = SimpleNamespace(id=1, ticket_id=5, deadline_at=now + timedelta(hours=2), is_breached=False)
    service = SLAService(repo, tickets, bus)
    dto = await service.handle_created(TicketCreatedEvent(5, 1, "high", now))
    assert dto.deadline_at == now + timedelta(hours=2)
    assert repo.create.call_args.kwargs["deadline_at"] == dto.deadline_at
    repo.expired.return_value = [repo.create.return_value]
    tickets.get_ticket_by_id.return_value = SimpleNamespace(id=5, author_id=1, status="closed")
    assert await service.check_overdue(now + timedelta(hours=3)) == []
    repo.mark_breached.assert_not_awaited()


async def test_notifications_service_with_mock():
    repo = AsyncMock()
    repo.create.return_value = SimpleNamespace(id=1, recipient_id=2, message="Тест", channel="console", sent_at=datetime.now(timezone.utc))
    result = await NotificationService(repo).send(2, "Тест")
    assert result.message == "Тест"
    repo.create.assert_awaited_once_with(recipient_id=2, message="Тест", channel="console")


async def test_event_subscription_is_idempotent():
    handler = AsyncMock()
    bus = EventBus()
    bus.subscribe(TicketCreatedEvent, handler)
    bus.subscribe(TicketCreatedEvent, handler)
    event = TicketCreatedEvent(1, 2, "low", datetime.now(timezone.utc))
    await bus.publish(event, None)
    handler.assert_awaited_once_with(event, None)


def test_no_cross_module_model_or_repository_imports():
    root = Path(__file__).resolve().parents[1] / "app" / "modules"
    for path in root.rglob("*.py"):
        own_module = path.relative_to(root).parts[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app.modules."):
                parts = node.module.split(".")
                assert parts[2] == own_module or parts[3] in ("schemas", "service"), (path, node.module)
