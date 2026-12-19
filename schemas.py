from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Priority = Literal["low", "medium", "high"]


class TaskCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    priority: Priority = "medium"


class TaskUpdate(TaskCreate):
    priority: Priority
    completed: bool


class TaskRead(TaskCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    completed: bool
    created_at: datetime


class Stats(BaseModel):
    total: int
    completed: int
    pending: int
