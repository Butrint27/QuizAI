import pytest
from pydantic import SecretStr

from app.core.config import Settings


@pytest.fixture
def settings():
    return Settings(
        _env_file=None, jwt_secret_key=SecretStr("s" * 86), database_url=None
    )
