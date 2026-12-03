"""A per-client request budget over a sliding window. Pure: the caller passes the clock."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Decision:
    allowed: bool
    retry_after_s: int = 0


@dataclass(slots=True)
class SlidingWindowLimiter:
    """At most `limit` requests per client in any `window_s` seconds. `limit=0` allows all."""

    limit: int
    window_s: float = 60.0
    max_clients: int = 10_000
    _hits: dict[str, deque[float]] = field(default_factory=dict[str, "deque[float]"])

    def check(self, client: str, now: float) -> Decision:
        if self.limit <= 0:
            return Decision(allowed=True)
        hits = self._hits.get(client)
        if hits is None:
            self._evict(now)
            hits = self._hits.setdefault(client, deque())
        while hits and hits[0] <= now - self.window_s:
            hits.popleft()
        if len(hits) >= self.limit:
            wait = hits[0] + self.window_s - now
            return Decision(allowed=False, retry_after_s=max(1, int(wait + 0.999)))
        hits.append(now)
        return Decision(allowed=True)

    def _evict(self, now: float) -> None:
        """Drop idle clients so memory stays bounded however many addresses call."""
        if len(self._hits) < self.max_clients:
            return
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - self.window_s]:
            del self._hits[key]
        while len(self._hits) >= self.max_clients:
            del self._hits[next(iter(self._hits))]
