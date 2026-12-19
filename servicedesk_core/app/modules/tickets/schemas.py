from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Priority = Literal["low", "medium", "high"]
Status = Literal["new", "in_progress", "resolved", "closed"]


class TicketCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=5000)
    priority: Priority = "medium"


class TicketRead(TicketCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: Status
    author_id: int
    assignee_id: int | None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def utc(cls, value):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class Assignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assignee_id: int = Field(gt=0)


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status


class CommentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: str = Field(min_length=1, max_length=2000)


class CommentRead(CommentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket_id: int
    author_id: int
    created_at: datetime
