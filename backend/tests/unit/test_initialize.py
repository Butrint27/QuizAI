import stat

from dotenv import dotenv_values

from scripts.initialize import initialize


def test_initialization_preserves_secret_and_credentials(tmp_path):
    path = tmp_path / ".env"
    path.write_text("DATABASE_URL='postgresql+psycopg://private-configuration'\n")
    initialize(path)
    initial = dotenv_values(path)
    initialize(path)
    assert dotenv_values(path) == initial
    assert len(initial["JWT_SECRET_KEY"]) >= 64
    assert initial["DATABASE_URL"] == "postgresql+psycopg://private-configuration"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_missing_secret_is_generated_and_placeholder_replaced(tmp_path):
    path = tmp_path / ".env"
    path.write_text("JWT_SECRET_KEY='placeholder" + "x" * 80 + "'\n")
    initialize(path)
    assert not dotenv_values(path)["JWT_SECRET_KEY"].startswith("placeholder")


def test_database_missing_fails_without_creating_database(settings):
    import pytest

    from app.core.exceptions import DatabaseUnavailable
    from scripts.initialize import initialize_database

    with pytest.raises(DatabaseUnavailable, match="DATABASE_URL"):
        initialize_database(settings)


def test_migration_failure_is_safe(settings):
    from unittest.mock import MagicMock, patch

    import pytest
    from sqlalchemy.exc import OperationalError

    from app.core.exceptions import DatabaseUnavailable
    from scripts.initialize import initialize_database

    engine = MagicMock()
    connection = engine.begin.return_value.__enter__.return_value
    connection.scalar.return_value = "quizai"
    with (
        patch("app.db.session.build_engine", return_value=engine),
        patch("sqlalchemy.inspect") as inspector,
        patch(
            "alembic.command.upgrade",
            side_effect=OperationalError(
                "secret", {}, Exception("credential-sentinel")
            ),
        ),
    ):
        inspector.return_value.get_table_names.return_value = []
        with pytest.raises(DatabaseUnavailable) as raised:
            initialize_database(settings)
        assert "secret" not in str(raised.value)
        assert "credential-sentinel" not in str(raised.value)
    engine.dispose.assert_called_once()


def test_successful_migration_and_cleanup(settings):
    from unittest.mock import MagicMock, patch

    from scripts.initialize import initialize_database

    engine = MagicMock()
    connection = engine.begin.return_value.__enter__.return_value
    connection.scalar.return_value = "quizai"
    with (
        patch("app.db.session.build_engine", return_value=engine),
        patch("sqlalchemy.inspect") as inspector,
        patch("alembic.command.upgrade") as upgrade,
        patch("app.db.diagnostics.verify_schema", return_value=True),
        patch("app.db.diagnostics.check_database") as check,
        patch("alembic.migration.MigrationContext") as context,
        patch("app.db.migrations.expected_revision", return_value="head"),
    ):
        inspector.return_value.get_table_names.return_value = []
        context.configure.return_value.get_current_revision.return_value = "head"
        check.return_value.ready = True
        initialize_database(settings)
    upgrade.assert_called_once()
    engine.dispose.assert_called_once()


def test_unexpected_tables_abort_before_migration(settings):
    from unittest.mock import MagicMock, patch

    import pytest

    from app.core.exceptions import SchemaMismatch
    from scripts.initialize import initialize_database

    engine = MagicMock()
    engine.begin.return_value.__enter__.return_value.scalar.return_value = "quizai"
    with (
        patch("app.db.session.build_engine", return_value=engine),
        patch("sqlalchemy.inspect") as inspector,
        patch("alembic.command.upgrade") as upgrade,
    ):
        inspector.return_value.get_table_names.return_value = ["unrelated_records"]
        with pytest.raises(SchemaMismatch):
            initialize_database(settings)
    upgrade.assert_not_called()
    engine.dispose.assert_called_once()


def test_literal_environment_values_preserved(tmp_path):
    path = tmp_path / ".env"
    path.write_text("PRIVATE_VALUE='${UNCHANGED}'\n")
    initialize(path)
    assert dotenv_values(path, interpolate=False)["PRIVATE_VALUE"] == "${UNCHANGED}"
