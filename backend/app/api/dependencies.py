from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.db.session import transaction


def get_session() -> Iterator[Session]:
    with transaction() as session:
        yield session
