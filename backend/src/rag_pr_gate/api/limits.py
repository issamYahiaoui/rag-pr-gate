"""Limits for a public deployment: requests per client, and wall time per request.

The request body size cap is FastAPI's own `max_body_size`; see `create_app`.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from rag_pr_gate.domain.rate_limit import SlidingWindowLimiter


class PublicLimitsMiddleware:
    """Rate-limits `/api/` requests per client and caps how long any request may run.

    The client is the socket peer, or the value of `client_ip_header` when the service sits
    behind a proxy that sets it (Cloudflare sets `cf-connecting-ip` and overwrites any value a
    caller sends). Nothing about the request body is read or recorded.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        limiter: SlidingWindowLimiter,
        timeout_s: float,
        client_ip_header: str | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app = app
        self.limiter = limiter
        self.timeout_s = timeout_s
        self.client_ip_header = client_ip_header.lower() if client_ip_header else None
        self.clock = clock

    def client_of(self, scope: Scope) -> str:
        if self.client_ip_header:
            value = Headers(scope=scope).get(self.client_ip_header)
            if value:
                return value.strip()
        client = scope.get("client")
        return str(client[0]) if client else "unknown"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if str(scope["path"]).startswith("/api/") and scope["method"] != "OPTIONS":
            decision = self.limiter.check(self.client_of(scope), self.clock())
            if not decision.allowed:
                response = JSONResponse(
                    {"detail": "Too many requests. Try again in a minute."},
                    status_code=429,
                    headers={"retry-after": str(decision.retry_after_s)},
                )
                await response(scope, receive, send)
                return
        await self._with_timeout(scope, receive, send)

    async def _with_timeout(self, scope: Scope, receive: Receive, send: Send) -> None:
        started = False

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            async with asyncio.timeout(self.timeout_s):
                await self.app(scope, receive, tracking_send)
        except TimeoutError:
            if started:  # end the stream where it is
                await send({"type": "http.response.body", "body": b"", "more_body": False})
                return
            response = JSONResponse({"detail": "The request took too long."}, status_code=504)
            await response(scope, receive, send)
