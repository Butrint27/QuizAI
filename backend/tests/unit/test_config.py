import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///quizai",
        "postgresql+psycopg://postgres:private@localhost/other",
        "not-a-url",
        "postgresql+psycopg://postgres:private@remote/quizai",
    ],
)
def test_invalid_urls_do_not_leak_secrets(url):
    with pytest.raises(ValidationError) as raised:
        Settings(_env_file=None, jwt_secret_key="s" * 86, database_url=url)
    assert "private" not in str(raised.value)
    assert url not in str(raised.value)


def test_private_config_loading(tmp_path):
    path = tmp_path / ".env"
    path.write_text(
        "JWT_SECRET_KEY='"
        + "s" * 86
        + "'\nDATABASE_URL='postgresql+psycopg://postgres:private@localhost:5432/quizai'\n"
    )
    config = Settings(_env_file=path)
    assert config.database_url.get_secret_value().endswith("/quizai")
    assert "private" not in repr(config)


def test_missing_database_is_supported_for_liveness(settings):
    assert settings.database_url is None


@pytest.mark.parametrize("secret", ["short", "placeholder" + "s" * 80])
def test_invalid_secret(secret):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key=secret)
