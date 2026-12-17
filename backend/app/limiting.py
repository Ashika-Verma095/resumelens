"""Small in-memory request limiter and non-queueing concurrency gate."""

from collections import OrderedDict, deque
import ipaddress
import math
import threading
import time
from collections.abc import Callable


MAX_TRACKED_CLIENTS = 10_000
DAY_SECONDS = 86_400.0
MINUTE_SECONDS = 60.0


def resolve_client_ip(
    peer_ip: str | None,
    forwarded_for: str | None,
    trusted_proxy_count: int = 0,
) -> str:
    """Use the direct peer unless configured proxies provide a trusted hop chain."""
    direct = _normalize_ip(peer_ip)
    if trusted_proxy_count <= 0 or not forwarded_for:
        return direct
    hops = [part.strip() for part in forwarded_for.split(",")]
    if len(hops) < trusted_proxy_count:
        return direct
    # The trusted suffix is appended by proxies; select its leftmost address.
    candidate = _normalize_ip(hops[-trusted_proxy_count])
    return candidate if candidate != "unknown" else direct


def _normalize_ip(value: str | None) -> str:
    """Return a normalized IP literal or a safe shared fallback key."""
    if not value:
        return "unknown"
    try:
        return ipaddress.ip_address(value.strip()).compressed
    except ValueError:
        return "unknown"


class RateLimiter:
    """Rolling per-IP minute/day limits with bounded state and injectable time."""

    def __init__(
        self,
        per_minute: int = 10,
        per_day: int = 100,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_clients: int = MAX_TRACKED_CLIENTS,
    ) -> None:
        if per_minute < 1 or per_day < per_minute or max_clients < 1:
            raise ValueError("Rate limits and client capacity must be positive and consistent.")
        self._per_minute = per_minute
        self._per_day = per_day
        self._clock = clock
        self._max_clients = max_clients
        self._events: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def check(self, client_ip: str) -> tuple[bool, int]:
        """Record an allowed request or return its Retry-After delay in seconds."""
        now = self._clock()
        with self._lock:
            self._purge_expired(now)
            events = self._events.get(client_ip)
            if events is None:
                if len(self._events) >= self._max_clients:
                    # Reject unknown keys rather than evict active limits and allow bypass.
                    return False, 60
                events = deque()
                self._events[client_ip] = events
            else:
                self._events.move_to_end(client_ip)

            minute_events = [stamp for stamp in events if now - stamp < MINUTE_SECONDS]
            day_events = list(events)
            waits: list[float] = []
            if len(minute_events) >= self._per_minute:
                waits.append(minute_events[-self._per_minute] + MINUTE_SECONDS - now)
            if len(day_events) >= self._per_day:
                waits.append(day_events[-self._per_day] + DAY_SECONDS - now)
            if waits:
                return False, max(1, math.ceil(max(waits)))

            events.append(now)
            return True, 0

    def _purge_expired(self, now: float) -> None:
        """Remove daily-expired events and empty client records."""
        expired: list[str] = []
        for client_ip, events in self._events.items():
            while events and now - events[0] >= DAY_SECONDS:
                events.popleft()
            if not events:
                expired.append(client_ip)
        for client_ip in expired:
            del self._events[client_ip]


class ConcurrencyGate:
    """Atomically track in-flight analyses without making excess callers wait."""

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("Concurrency capacity must be positive.")
        self.capacity = capacity
        self._active = 0
        self._lock = threading.Lock()

    def try_acquire(self) -> bool:
        """Acquire a slot immediately or report that all slots are occupied."""
        with self._lock:
            if self._active >= self.capacity:
                return False
            self._active += 1
            return True

    def release(self) -> None:
        """Release a slot after the underlying analysis worker has finished."""
        with self._lock:
            if self._active <= 0:
                raise RuntimeError("Concurrency gate released without an active slot.")
            self._active -= 1

    @property
    def active(self) -> int:
        """Expose active work count for observability and tests."""
        with self._lock:
            return self._active
