class DatabaseUnavailable(RuntimeError):
    """Safe public error with no connection string or driver exception details."""


class SchemaMismatch(RuntimeError):
    """Schema or migration revision does not match this application."""


class DatabaseConflict(RuntimeError):
    """A constraint rejected a change; no driver details may escape."""
