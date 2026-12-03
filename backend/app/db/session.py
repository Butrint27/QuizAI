"""Synchronous pooled database access; one transactional session per operation."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.exceptions import DatabaseConflict, DatabaseUnavailable
from app.db import models  # noqa: F401


def build_engine(settings: Settings) -> Engine:
    if settings.database_url is None:
        raise DatabaseUnavailable("DATABASE_URL is missing from backend/.env.")
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=5,
        pool_recycle=1800,
        connect_args={
            "connect_timeout": 5,
            "options": "-c timezone=UTC -c search_path=public -c statement_timeout=5000",
        },
        hide_parameters=True,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return build_engine(Settings())


def dispose_engine() -> None:
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_engine.cache_clear()


@contextmanager
def transaction(engine: Engine | None = None) -> Iterator[Session]:
    session = sessionmaker(
        bind=engine if engine is not None else get_engine(), expire_on_commit=False
    )()
    try:
        yield session
        session.commit()
    except IntegrityError:
        session.rollback()
        raise DatabaseConflict(
            "The change conflicts with an existing record or academic integrity rule."
        ) from None
    except SQLAlchemyError:
        session.rollback()
        raise DatabaseUnavailable(
            "Database operation failed. Retry when the database is available."
        ) from None
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
