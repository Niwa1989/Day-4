from pathlib import Path
import secrets
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    app_name: str = "ServiceDesk Core"
    database_url: str = "sqlite+aiosqlite:///" + (ROOT / "servicedesk.db").as_posix()
    jwt_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(48), min_length=32)
    token_minutes: int = Field(default=60, ge=1, le=1440)
    log_path: str = str(ROOT / "servicedesk.log")
