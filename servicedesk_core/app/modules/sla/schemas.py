from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, field_validator


class SLARead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket_id: int
    deadline_at: datetime
    is_breached: bool

    @field_validator("deadline_at")
    @classmethod
    def utc(cls, value):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
