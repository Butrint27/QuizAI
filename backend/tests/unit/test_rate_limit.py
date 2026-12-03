from unittest.mock import patch

from app.core.rate_limit import AuthLimiter


def test_limiter_bounds_attempts_and_allows_retry_after_window():
    limiter = AuthLimiter(limit=2, window=60)
    with patch("app.core.rate_limit.monotonic", side_effect=[1, 2, 3, 64]):
        assert limiter.allow("client")
        assert limiter.allow("client")
        assert not limiter.allow("client")
        assert limiter.allow("client")
