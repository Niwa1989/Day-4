from datetime import datetime, timedelta, timezone
from sqlalchemy import select
import pytest
from app.core.events import TicketCreatedEvent
from app.modules.sla.models import SLARecord
from app.modules.tickets.models import Ticket
from app.modules.notifications.models import NotificationLog


async def create_ticket(client, accounts, **fields):
    response = await client.post("/api/tickets", json={"title": "Не работает принтер", "priority": "high", **fields}, headers=accounts["client"]["headers"])
    assert response.status_code == 201, response.text
    return response.json()


async def test_register_login_and_role_protection(client):
    data = {"email": "new@example.com", "password": "valid-pass-123", "full_name": "Новый клиент"}
    response = await client.post("/api/users/register", json=data)
    assert response.status_code == 201 and response.json()["role"] == "client"
    assert "hashed_password" not in response.json() and "password" not in response.json()
    assert (await client.post("/api/users/register", json=data)).status_code == 409
    assert (await client.post("/api/users/register", json={**data, "email": "admin2@example.com", "role": "admin"})).status_code == 422
    assert (await client.post("/api/users/login", data={"username": data["email"], "password": "incorrect"})).status_code == 401
    token = (await client.post("/api/users/login", data={"username": data["email"], "password": data["password"]})).json()["access_token"]
    assert (await client.get("/api/users/me", headers={"Authorization": "Bearer " + token})).json()["email"] == data["email"]
    assert (await client.get("/api/users/me", headers={"Authorization": "Bearer invalid"})).status_code == 401


@pytest.mark.parametrize("priority,hours", [("high", 2), ("medium", 8), ("low", 24)])
async def test_creation_sla_and_notification(client, accounts, priority, hours):
    ticket = await create_ticket(client, accounts, priority=priority)
    sla = await client.get(f"/api/sla/ticket/{ticket['id']}", headers=accounts["client"]["headers"])
    assert sla.status_code == 200
    deadline = datetime.fromisoformat(sla.json()["deadline_at"])
    created = datetime.fromisoformat(ticket["created_at"])
    assert (deadline - created).total_seconds() == hours * 3600
    notifications = (await client.get("/api/notifications", headers=accounts["client"]["headers"])).json()
    assert len(notifications) == 1 and "принята" in notifications[0]["message"]


async def test_full_lifecycle_comments_and_isolation(client, accounts):
    ticket = await create_ticket(client, accounts)
    path = f"/api/tickets/{ticket['id']}"
    client_headers = accounts["client"]["headers"]
    agent_headers = accounts["agent"]["headers"]
    assert (await client.get(path, headers=accounts["other"]["headers"])).status_code == 403
    assert (await client.get("/api/tickets", headers=accounts["other"]["headers"])).json() == []
    assert (await client.get(f"/api/sla/ticket/{ticket['id']}", headers=accounts["other"]["headers"])).status_code == 403
    assert (await client.patch(path + "/assign", json={"assignee_id": accounts["agent"]["user"].id}, headers=client_headers)).status_code == 403
    assigned = await client.patch(path + "/assign", json={"assignee_id": accounts["agent"]["user"].id}, headers=agent_headers)
    assert assigned.status_code == 200 and assigned.json()["status"] == "in_progress"
    assert (await client.post(path + "/comments", json={"text": "Проверяем соединение"}, headers=agent_headers)).status_code == 201
    assert len((await client.get(path + "/comments", headers=client_headers)).json()) == 1
    assert (await client.patch(path + "/status", json={"status": "closed"}, headers=agent_headers)).status_code == 409
    assert (await client.patch(path + "/status", json={"status": "resolved"}, headers=agent_headers)).status_code == 200
    assert (await client.patch(path + "/status", json={"status": "closed"}, headers=client_headers)).status_code == 200
    assert (await client.post(path + "/comments", json={"text": "late"}, headers=client_headers)).status_code == 409
    assert len((await client.get("/api/notifications", headers=client_headers)).json()) == 4
    assert (await client.get("/api/notifications", headers=accounts["other"]["headers"])).json() == []


async def test_sla_scan_once_and_skip_resolved(client, application, accounts):
    pending = await create_ticket(client, accounts)
    resolved = await create_ticket(client, accounts, title="Уже решено")
    async with application.state.session_factory() as db:
        rows = (await db.scalars(select(SLARecord))).all()
        for row in rows:
            row.deadline_at = datetime.now(timezone.utc) - timedelta(hours=1)
        item = await db.get(Ticket, resolved["id"])
        item.status = "resolved"
        await db.commit()
    assert (await client.post("/api/sla/check", headers=accounts["client"]["headers"])).status_code == 403
    first = await client.post("/api/sla/check", headers=accounts["agent"]["headers"])
    assert first.status_code == 200 and len(first.json()) == 1
    assert first.json()[0]["ticket_id"] == pending["id"]
    assert (await client.post("/api/sla/check", headers=accounts["agent"]["headers"])).json() == []
    notices = (await client.get("/api/notifications", headers=accounts["client"]["headers"])).json()
    assert sum("Нарушен срок" in n["message"] for n in notices) == 1


async def test_pagination_filters_errors_and_admin(client, accounts):
    await create_ticket(client, accounts, priority="low")
    await create_ticket(client, accounts, priority="high")
    headers = accounts["client"]["headers"]
    assert len((await client.get("/api/tickets?priority=low&status=new", headers=headers)).json()) == 1
    assert len((await client.get("/api/tickets?offset=1&limit=1", headers=headers)).json()) == 1
    for url, code in [("/api/tickets?limit=0", 422), ("/api/tickets/9999", 404)]:
        response = await client.get(url, headers=headers)
        assert response.status_code == code and "error" in response.json()
    assert (await client.get("/api/tickets")).status_code == 401
    assert (await client.post("/api/users/staff", json={"email": "staff@example.com", "password": "staff-pass-123", "full_name": "Сотрудник"}, headers=headers)).status_code == 403
    response = await client.post("/api/users/staff", json={"email": "staff@example.com", "password": "staff-pass-123", "full_name": "Сотрудник"}, headers=accounts["admin"]["headers"])
    assert response.status_code == 201 and response.json()["role"] == "agent"
    response = await client.post("/api/tickets", json={"title": "   "}, headers=headers)
    assert response.status_code == 422 and response.json()["error"]["code"] == "validation_error"


async def test_event_failure_rolls_back_ticket_sla_and_notice(client, application, accounts):
    from httpx import ASGITransport, AsyncClient

    async def fail(event, context):
        raise RuntimeError("Injected subscriber failure")

    application.state.event_bus.subscribe(TicketCreatedEvent, fail)
    async with AsyncClient(transport=ASGITransport(app=application, raise_app_exceptions=False), base_url="http://test") as unsafe_client:
        response = await unsafe_client.post("/api/tickets", json={"title": "rollback"}, headers=accounts["client"]["headers"])
        assert response.status_code == 500
    async with application.state.session_factory() as db:
        assert (await db.scalars(select(Ticket))).all() == []
        assert (await db.scalars(select(SLARecord))).all() == []
        assert (await db.scalars(select(NotificationLog))).all() == []


async def test_docs_and_expired_token(client, application):
    import jwt
    token = jwt.encode({"sub": "1", "iat": datetime.now(timezone.utc) - timedelta(hours=2),
                        "exp": datetime.now(timezone.utc) - timedelta(hours=1)}, application.state.settings.jwt_secret, algorithm="HS256")
    assert (await client.get("/api/users/me", headers={"Authorization": "Bearer " + token})).status_code == 401
    assert (await client.get("/docs")).status_code == 200
    assert (await client.get("/redoc")).status_code == 200
    assert "/api/tickets" in (await client.get("/openapi.json")).json()["paths"]


async def test_restart_persists_ticket_sla_and_notifications(tmp_path):
    from httpx import ASGITransport, AsyncClient
    from app.main import create_app
    from app.core.config import Settings
    settings = Settings(database_url="sqlite+aiosqlite:///" + (tmp_path / "persist.db").as_posix(),
                        jwt_secret="persistence-test-secret-" * 3, log_path=str(tmp_path / "events.log"), _env_file=None)
    first = create_app(settings)
    async with first.router.lifespan_context(first):
        async with AsyncClient(transport=ASGITransport(app=first), base_url="http://test") as c:
            assert (await c.post("/api/users/register", json={"email": "persist@example.com", "full_name": "Persistence", "password": "persist-pass-123"})).status_code == 201
            token = (await c.post("/api/users/login", data={"username": "persist@example.com", "password": "persist-pass-123"})).json()["access_token"]
            headers = {"Authorization": "Bearer " + token}
            ticket = (await c.post("/api/tickets", json={"title": "После перезапуска", "priority": "high"}, headers=headers)).json()
    second = create_app(settings)
    async with second.router.lifespan_context(second):
        async with AsyncClient(transport=ASGITransport(app=second), base_url="http://test") as c:
            assert (await c.get(f"/api/tickets/{ticket['id']}", headers=headers)).json()["title"] == "После перезапуска"
            assert (await c.get(f"/api/sla/ticket/{ticket['id']}", headers=headers)).status_code == 200
            assert len((await c.get("/api/notifications", headers=headers)).json()) == 1


async def test_inactive_account_cannot_use_existing_token(client, application, accounts):
    from app.modules.users.models import User
    async with application.state.session_factory() as db:
        user = await db.get(User, accounts["client"]["user"].id)
        user.is_active = False
        await db.commit()
    assert (await client.get("/api/users/me", headers=accounts["client"]["headers"])).status_code == 401
