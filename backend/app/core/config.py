from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", extra="ignore", hide_input_in_errors=True
    )
    app_name: str = "QuizAI"
    app_env: str = "development"
    database_url: SecretStr | None = None
    jwt_secret_key: SecretStr
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:2b"
    ollama_timeout_seconds: int = Field(default=180, ge=1, le=900)
    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8000, ge=1, le=65535)
    ollama_load_timeout_seconds: int = Field(default=180, ge=30, le=300)
    ollama_connect_timeout_seconds: int = Field(default=5, ge=1, le=30)
    ollama_context_size: int = Field(default=2048, ge=1024, le=32768)
    ollama_output_token_limit: int = Field(default=1024, ge=128, le=8192)
    ollama_batch_size: int = Field(default=1, ge=1, le=10)
    ollama_retry_limit: int = Field(default=3, ge=1, le=3)
    ollama_num_threads: int = Field(default=2, ge=1, le=64)
    ollama_keep_alive_seconds: int = Field(default=120, ge=0, le=1800)
    ollama_think: bool = False
    cors_origins: list[str] = ["http://localhost:5173"]
    school_timezone: str = "Europe/Belgrade"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)

    @field_validator("database_url")
    @classmethod
    def validate_database(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            url = make_url(value.get_secret_value())
            valid = (
                url.drivername == "postgresql+psycopg"
                and url.database == "quizai"
                and url.host in ("localhost", "127.0.0.1")
                and url.port in (None, 5432)
                and bool(url.username)
            )
        except (ArgumentError, ValueError):
            valid = False
        if not valid:
            raise ValueError(
                "DATABASE_URL must use PostgreSQL/Psycopg and the local quizai database."
            )
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if len(raw) < 64 or raw.lower().startswith(("change", "placeholder")):
            raise ValueError(
                "Run python -m scripts.initialize to initialize JWT signing configuration."
            )
        return value
