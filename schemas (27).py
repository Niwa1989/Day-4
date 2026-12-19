from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field

Role = Literal["client", "agent", "admin"]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120, pattern=r"\S")


class StaffCreate(UserCreate):
    role: Literal["client", "agent"] = "agent"


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
