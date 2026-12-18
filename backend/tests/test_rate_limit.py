"""Kiểm tra giới hạn đăng nhập trong bộ nhớ với đồng hồ giả."""

from __future__ import annotations

from app.auth.rate_limit import LoginRateLimiter, login_rate_limit_key


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_blocks_after_max_attempts() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(max_attempts=3, window_seconds=60, clock=clock)
    key = login_rate_limit_key("SinhVien@Example.com ", "127.0.0.1")
    assert limiter.register_attempt(key) is None
    assert limiter.register_attempt(key) is None
    assert limiter.register_attempt(key) is None
    retry_after = limiter.register_attempt(key)
    assert retry_after == 60
    clock.advance(30)
    assert limiter.register_attempt(key) == 30


def test_window_slides_after_expiry() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(max_attempts=2, window_seconds=10, clock=clock)
    key = login_rate_limit_key("a@example.com", "127.0.0.1")
    limiter.register_attempt(key)
    clock.advance(5)
    limiter.register_attempt(key)
    clock.advance(6)
    assert limiter.register_attempt(key) is None


def test_keys_are_independent() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(max_attempts=1, window_seconds=60, clock=clock)
    first = login_rate_limit_key("a@example.com", "127.0.0.1")
    second = login_rate_limit_key("a@example.com", "10.0.0.2")
    other_email = login_rate_limit_key("b@example.com", "127.0.0.1")
    assert limiter.register_attempt(first) is None
    assert limiter.register_attempt(second) is None
    assert limiter.register_attempt(other_email) is None
    assert limiter.register_attempt(first) == 60


def test_email_is_normalized_in_key() -> None:
    assert login_rate_limit_key(" A@Example.COM ", "127.0.0.1") == "a@example.com|127.0.0.1"


def test_reset_clears_only_one_key() -> None:
    clock = FakeClock()
    limiter = LoginRateLimiter(max_attempts=1, window_seconds=60, clock=clock)
    first = login_rate_limit_key("a@example.com", "127.0.0.1")
    second = login_rate_limit_key("b@example.com", "127.0.0.1")
    limiter.register_attempt(first)
    limiter.register_attempt(second)
    limiter.reset(first)
    assert limiter.register_attempt(first) is None
    assert limiter.register_attempt(second) == 60
