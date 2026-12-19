from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from .database import Base, get_db, make_engine, make_sessions
from .schemas import Priority, Stats, TaskCreate, TaskRead, TaskUpdate
from . import service

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).parent / "static"


def create_app(database_url=None, log_path=None):
    url = database_url or os.getenv("DATABASE_URL", "sqlite:///" + (ROOT / "studyflow.db").as_posix())
    engine = make_engine(url)
    logger = logging.getLogger("studyflow")
    logger.setLevel(logging.INFO)

    @asynccontextmanager
    async def lifespan(app):
        handler = logging.FileHandler(log_path or ROOT / "studyflow.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        Base.metadata.create_all(engine)
        logger.info("StudyFlow started")
        try:
            yield
        finally:
            logger.info("StudyFlow stopped")
            logger.removeHandler(handler)
            handler.close()
            engine.dispose()

    app = FastAPI(title="StudyFlow", version="1.0.0", lifespan=lifespan)
    app.state.engine = engine
    app.state.session_factory = make_sessions(engine)

    @app.get("/api/tasks", response_model=list[TaskRead], tags=["Задачи"])
    def list_tasks(completed: bool | None = None, q: str | None = Query(None, max_length=120),
                   priority: Priority | None = None, db: Session = Depends(get_db)):
        return service.get_tasks(db, completed, q, priority)

    @app.get("/api/tasks/{task_id}", response_model=TaskRead, tags=["Задачи"])
    def read_task(task_id: int, db: Session = Depends(get_db)):
        task = service.get_task(db, task_id)
        if task is None:
            raise HTTPException(404, "Задача не найдена")
        return task

    @app.post("/api/tasks", response_model=TaskRead, status_code=201, tags=["Задачи"])
    def add_task(data: TaskCreate, db: Session = Depends(get_db)):
        return service.create_task(db, data)

    @app.put("/api/tasks/{task_id}", response_model=TaskRead, tags=["Задачи"])
    def edit_task(task_id: int, data: TaskUpdate, db: Session = Depends(get_db)):
        task = service.update_task(db, task_id, data)
        if task is None:
            raise HTTPException(404, "Задача не найдена")
        return task

    @app.delete("/api/tasks/{task_id}", status_code=204, tags=["Задачи"])
    def remove_task(task_id: int, db: Session = Depends(get_db)):
        if not service.delete_task(db, task_id):
            raise HTTPException(404, "Задача не найдена")
        return Response(status_code=204)

    @app.get("/api/stats", response_model=Stats, tags=["Статистика"])
    def stats(db: Session = Depends(get_db)):
        return service.get_stats(db)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
