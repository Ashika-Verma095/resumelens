"""Tests for bounded per-IP request and concurrency limits."""

from app.limiting import ConcurrencyGate, RateLimiter, resolve_client_ip


def test_rate_limiter_allows_under_limit_and_blocks_over_limit() -> None:
    now = [100.0]
    limiter = RateLimiter(2, 3, clock=lambda: now[0])

    assert limiter.check("192.0.2.10") == (True, 0)
    assert limiter.check("192.0.2.10") == (True, 0)
    allowed, retry_after = limiter.check("192.0.2.10")
    assert not allowed
    assert retry_after == 60


def test_rate_limit_window_resets_and_expired_keys_are_purged() -> None:
    now = [0.0]
    limiter = RateLimiter(1, 2, clock=lambda: now[0], max_clients=2)

    assert limiter.check("192.0.2.1")[0]
    assert not limiter.check("192.0.2.1")[0]
    now[0] = 60.0
    assert limiter.check("192.0.2.1")[0]
    now[0] = 86_460.0
    assert limiter.check("192.0.2.3")[0]


def test_daily_limit_returns_day_retry_after() -> None:
    now = [10.0]
    limiter = RateLimiter(2, 2, clock=lambda: now[0])

    assert limiter.check("192.0.2.10")[0]
    assert limiter.check("192.0.2.10")[0]
    now[0] = 70.0
    allowed, retry_after = limiter.check("192.0.2.10")
    assert not allowed
    assert retry_after == 86_340


def test_forwarded_for_is_ignored_by_default() -> None:
    assert resolve_client_ip("192.0.2.5", "203.0.113.4") == "192.0.2.5"


def test_forwarded_for_uses_trusted_suffix_from_right() -> None:
    assert resolve_client_ip(
        "192.0.2.5", "198.51.100.99, 203.0.113.8, 203.0.113.9", 2
    ) == "203.0.113.8"
    assert resolve_client_ip("192.0.2.5", "203.0.113.8", 2) == "192.0.2.5"


def test_concurrency_gate_does_not_queue_and_releases() -> None:
    gate = ConcurrencyGate(1)

    assert gate.try_acquire()
    assert not gate.try_acquire()
    assert gate.active == 1
    gate.release()
    assert gate.active == 0
    assert gate.try_acquire()
    gate.release()
