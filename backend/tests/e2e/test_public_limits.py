"""The limits a public deployment runs with: per-client rate, body size, wall time, no ingest."""

import asyncio
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from rag_pr_gate.api.app import create_app
from rag_pr_gate.api.limits import PublicLimitsMiddleware
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.rate_limit import SlidingWindowLimiter


@pytest.fixture(scope="module")
def public() -> Iterator[TestClient]:
    settings = Settings(
        rate_limit_per_minute=3,
        max_body_bytes=2_000,
        client_ip_header="cf-connecting-ip",
        ingest_enabled=False,
    )
    with TestClient(create_app(settings)) as c:
        yield c


def _retrieve(client: TestClient, ip: str) -> int:
    response = client.post(
        "/api/retrieve", json={"query": "timeout"}, headers={"cf-connecting-ip": ip}
    )
    return response.status_code


def test_a_client_over_its_rate_gets_429_and_others_do_not(public: TestClient) -> None:
    assert [_retrieve(public, "203.0.113.1") for _ in range(3)] == [200, 200, 200]
    response = public.post(
        "/api/retrieve", json={"query": "timeout"}, headers={"cf-connecting-ip": "203.0.113.1"}
    )
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert _retrieve(public, "203.0.113.2") == 200


def test_health_is_not_rate_limited(public: TestClient) -> None:
    headers = {"cf-connecting-ip": "203.0.113.3"}
    assert all(public.get("/health", headers=headers).status_code == 200 for _ in range(10))


def test_an_oversized_body_is_refused(public: TestClient) -> None:
    response = public.post(
        "/api/retrieve",
        json={"query": "x" * 1_990, "k": 3},
        headers={"cf-connecting-ip": "203.0.113.4"},
    )
    assert response.status_code == 413


def test_ingest_can_be_turned_off(public: TestClient) -> None:
    response = public.post(
        "/api/ingest",
        json={"url": "https://example.com/a.md"},
        headers={"cf-connecting-ip": "203.0.113.5"},
    )
    assert response.status_code == 403


def _slow_app(delay_s: float, stream: bool) -> FastAPI:
    app = FastAPI()

    async def chunks() -> object:
        yield b"first "
        await asyncio.sleep(delay_s)
        yield b"never"

    @app.post("/api/slow")
    async def slow() -> object:  # pyright: ignore[reportUnusedFunction]
        if stream:
            return StreamingResponse(chunks())  # pyright: ignore[reportArgumentType]
        await asyncio.sleep(delay_s)
        return {"ok": True}

    app.add_middleware(PublicLimitsMiddleware, limiter=SlidingWindowLimiter(limit=0), timeout_s=0.1)
    return app


def test_a_slow_request_times_out_with_504() -> None:
    with TestClient(_slow_app(5, stream=False)) as client:
        assert client.post("/api/slow").status_code == 504


def test_a_slow_stream_is_cut_at_the_time_limit() -> None:
    with TestClient(_slow_app(5, stream=True)) as client:
        response = client.post("/api/slow")
    assert response.status_code == 200
    assert response.text == "first "
