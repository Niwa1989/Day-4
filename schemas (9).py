from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    recipient_id: int
    message: str
    channel: Literal["console", "email"]
    sent_at: datetime
