from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.core.config import Settings


def now():
    return datetime.now(UTC)


def school_zone():
    name = Settings().school_timezone
    return ZoneInfo("Europe/Belgrade" if name == "Europe/Pristina" else name)
