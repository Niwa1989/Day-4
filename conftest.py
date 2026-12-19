from pathlib import Path
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from app.core.config import Settings
from app.main import create_app
from app.modules.users.schemas import UserCreate


@pytest_asyncio.fixture
async def application(tmp_path):
    settings = Settings(database_url="sqlite+aiosqlite://", jwt_secret="test-only-key-" * 4,
                        log_path=str(tmp_path / "test.log"), _env_file=None)
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        yield app


@pytest_asyncio.fixture
async def client(application):
    async with AsyncClient(transport=ASGITransport(app=application), base_url="http://test") as client:
        yield client


@pytest_asyncio.fixture
async def accounts(application, client):
    result = {}
    for role, name in [("client", "client"), ("client", "other"), ("agent", "agent"), ("admin", "admin")]:
        async with application.state.session_factory() as db:
            data = UserCreate(email=f"{name}@example.com", password="test-pass-123", full_name=name)
            user = await application.state.services(db).users.register(data, role=role)
            await db.commit()
        response = await client.post("/api/users/login", data={"username": data.email, "password": data.password})
        assert response.status_code == 200
        result[name] = {"user": user, "headers": {"Authorization": "Bearer " + response.json()["access_token"]}}
    return result
