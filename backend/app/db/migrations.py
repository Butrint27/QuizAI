from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.config import ROOT


def migration_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


def expected_revision() -> str:
    return ScriptDirectory.from_config(migration_config()).get_current_head()
