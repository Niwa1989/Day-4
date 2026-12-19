from fastapi.testclient import TestClient
import pytest
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app("sqlite://", log_path=tmp_path / "test.log")
    with TestClient(app) as client:
        yield client


def test_crud_and_stats(client):
    assert client.get("/api/stats").json() == {"total": 0, "completed": 0, "pending": 0}
    created = client.post("/api/tasks", json={"title": "  Изучить FastAPI  ", "priority": "high"})
    assert created.status_code == 201
    task = created.json()
    assert task["title"] == "Изучить FastAPI"
    assert task["completed"] is False
    assert client.get(f"/api/tasks/{task['id']}").json() == task
    edited = client.put(f"/api/tasks/{task['id']}", json={"title": "Отчёт", "description": "Готово", "priority": "low", "completed": True})
    assert edited.status_code == 200 and edited.json()["completed"] is True
    assert client.get("/api/stats").json() == {"total": 1, "completed": 1, "pending": 0}
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    assert client.get("/api/tasks").json() == []
    assert client.get(f"/api/tasks/{task['id']}").status_code == 404


@pytest.mark.parametrize("data", [
    {"title": ""}, {"title": " \t\n "}, {"title": "x" * 121},
    {"title": "Valid", "priority": "urgent"}, {"title": "Valid", "description": "x" * 1001},
    {"title": "Valid", "unexpected": True},
])
def test_validation(client, data):
    assert client.post("/api/tasks", json=data).status_code == 422
    assert client.get("/api/tasks").json() == []


def test_filters_unicode_and_literal_search(client):
    for title, priority in [("Отчёт 100%", "high"), ("Доклад", "medium"), ("Практика", "low")]:
        assert client.post("/api/tasks", json={"title": title, "priority": priority}).status_code == 201
    assert len(client.get("/api/tasks?q=ОТЧЁТ").json()) == 1
    assert len(client.get("/api/tasks?q=%25").json()) == 1
    assert len(client.get("/api/tasks?priority=low&completed=false").json()) == 1
    assert client.get("/api/tasks?completed=true").json() == []


def test_missing_records(client):
    assert client.delete("/api/tasks/999").status_code == 404
    assert client.put("/api/tasks/999", json={"title": "Missing", "priority": "low", "completed": False}).status_code == 404


def test_restart_persistence_and_log(tmp_path):
    url = "sqlite:///" + (tmp_path / "persist.db").as_posix()
    log = tmp_path / "events.log"
    with TestClient(create_app(url, log)) as first:
        assert first.post("/api/tasks", json={"title": "Сохранится после перезапуска"}).status_code == 201
    with TestClient(create_app(url, log)) as second:
        assert second.get("/api/tasks").json()[0]["title"] == "Сохранится после перезапуска"
    assert "Task created" in log.read_text(encoding="utf-8")


def test_static_and_docs(client):
    assert "StudyFlow" in client.get("/").text
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/docs").status_code == 200
    assert "/api/stats" in client.get("/openapi.json").json()["paths"]
