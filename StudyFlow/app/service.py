import logging
from sqlalchemy import func, select
from .models import Task

logger = logging.getLogger("studyflow")


def get_task(db, task_id):
    return db.get(Task, task_id)


def get_tasks(db, completed=None, q=None, priority=None):
    query = select(Task)
    if completed is not None:
        query = query.where(Task.completed == completed)
    if q:
        query = query.where(func.casefold(Task.title).contains(q.casefold(), autoescape=True))
    if priority:
        query = query.where(Task.priority == priority)
    return db.scalars(query.order_by(Task.id.desc())).all()


def create_task(db, data):
    task = Task(**data.model_dump())
    db.add(task)
    db.flush()
    db.refresh(task)
    logger.info("Task created id=%s priority=%s", task.id, task.priority)
    return task


def update_task(db, task_id, data):
    task = db.get(Task, task_id)
    if task is None:
        return None
    for field, value in data.model_dump().items():
        setattr(task, field, value)
    db.flush()
    logger.info("Task updated id=%s completed=%s", task.id, task.completed)
    return task


def delete_task(db, task_id):
    task = db.get(Task, task_id)
    if task is None:
        return False
    db.delete(task)
    db.flush()
    logger.info("Task deleted id=%s", task_id)
    return True


def get_stats(db):
    total = db.scalar(select(func.count()).select_from(Task))
    completed = db.scalar(select(func.count()).select_from(Task).where(Task.completed.is_(True)))
    return {"total": total, "completed": completed, "pending": total - completed}
