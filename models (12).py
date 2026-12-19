from datetime import datetime
from sqlalchemy import Boolean, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


class SLARecord(Base):
    __tablename__ = "sla_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    is_breached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
