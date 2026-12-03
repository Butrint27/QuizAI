from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.exc import OperationalError

from app.core.exceptions import DatabaseUnavailable
from app.db.session import build_engine, transaction


def test_missing_database_is_safe(settings):
    with pytest.raises(DatabaseUnavailable, match="DATABASE_URL is missing"):
        build_engine(settings)


def test_engine_pool_and_secret_handling(settings):
    settings.database_url = "unused"
    from pydantic import SecretStr

    settings.database_url = SecretStr(
        "postgresql+psycopg://postgres:private@localhost:5432/quizai"
    )
    with patch("app.db.session.create_engine") as create:
        build_engine(settings)
    options = create.call_args.kwargs
    assert options["pool_pre_ping"] is True
    assert options["hide_parameters"] is True
    assert options["pool_size"] == 5
    assert options["connect_args"]["connect_timeout"] == 5


@pytest.mark.parametrize(
    "failure",
    [
        None,
        ValueError("business failure"),
        OperationalError("private", {}, Exception("secret")),
    ],
)
def test_transaction_commit_rollback_and_close(failure):
    session = MagicMock()
    with patch("app.db.session.sessionmaker", return_value=lambda: session):
        if failure is None:
            with transaction(MagicMock()) as actual:
                assert actual is session
            session.commit.assert_called_once()
            session.rollback.assert_not_called()
        else:
            with (
                pytest.raises(
                    DatabaseUnavailable
                    if isinstance(failure, OperationalError)
                    else ValueError
                ) as raised,
                transaction(MagicMock()),
            ):
                raise failure
            session.rollback.assert_called_once()
            assert "secret" not in str(raised.value)
        session.close.assert_called_once()


def test_failed_commit_rolls_back():
    session = MagicMock()
    session.commit.side_effect = OperationalError("private", {}, Exception("secret"))
    with (
        patch("app.db.session.sessionmaker", return_value=lambda: session),
        pytest.raises(DatabaseUnavailable),
        transaction(MagicMock()),
    ):
        pass
    session.rollback.assert_called_once()
    session.close.assert_called_once()


def test_constraint_error_rolls_back_as_safe_conflict():
    from sqlalchemy.exc import IntegrityError

    from app.core.exceptions import DatabaseConflict

    session = MagicMock()
    session.commit.side_effect = IntegrityError(
        "credential-sentinel", {}, Exception("driver-secret")
    )
    with (
        patch("app.db.session.sessionmaker", return_value=lambda: session),
        pytest.raises(DatabaseConflict) as raised,
        transaction(MagicMock()),
    ):
        pass
    assert "credential-sentinel" not in str(raised.value)
    assert "driver-secret" not in str(raised.value)
    session.rollback.assert_called_once()
    session.close.assert_called_once()
