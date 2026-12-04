"""Local configuration. Secrets are persisted once and never returned by APIs."""

import os
import secrets
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]


def initialize_secrets():
    path = ROOT / ".env"
    # Exclusive lock prevents two reload workers from generating different signing keys.
    import fcntl

    with path.open("a+", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        file.seek(0)
        values = dotenv_values(stream=file)
        missing = [
            key
            for key in ("JWT_SECRET_KEY", "SCHOOL_ACCESS_CODE")
            if not os.getenv(key) and not values.get(key)
        ]
        if missing:
            file.seek(0, 2)
            file.write(
                "\n"
                + "\n".join(
                    f"{key}={secrets.token_urlsafe(64 if key == 'JWT_SECRET_KEY' else 24)}"
                    for key in missing
                )
                + "\n"
            )
            file.flush()
            os.fsync(file.fileno())
    path.chmod(0o600)


initialize_secrets()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", extra="ignore", hide_input_in_errors=True
    )
    app_name: str = "QuizAI V2"
    app_env: str = "development"
    database_url: SecretStr
    jwt_secret_key: SecretStr
    school_access_code: SecretStr
    school_timezone: str = "Europe/Pristina"
    cors_origins: list[str] = ["http://localhost:5173"]
    access_token_expire_minutes: int = Field(default=120, ge=5, le=1440)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:1.7b-q4_K_M"
    ollama_context_size: int = Field(default=2048, ge=1024, le=4096)
    ollama_output_token_limit: int = Field(default=2048, ge=512, le=4096)
    ollama_timeout_seconds: int = Field(default=180, ge=10, le=300)
    ollama_num_threads: int = Field(default=2, ge=1, le=4)
    background_enabled: bool = True

    @field_validator("database_url")
    @classmethod
    def local_database(cls, value):
        url = make_url(value.get_secret_value())
        if (
            url.drivername != "postgresql+psycopg"
            or url.database != "quizai"
            or url.host not in ("localhost", "127.0.0.1")
            or url.port not in (None, 5432)
        ):
            raise ValueError("Use the existing local PostgreSQL quizai database.")
        return value

    @field_validator("school_timezone")
    @classmethod
    def timezone_exists(cls, value):
        ZoneInfo("Europe/Belgrade" if value == "Europe/Pristina" else value)
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def secret_length(cls, value):
        if len(value.get_secret_value()) < 64:
            raise ValueError("JWT signing secret must contain at least 64 characters.")
        return value
