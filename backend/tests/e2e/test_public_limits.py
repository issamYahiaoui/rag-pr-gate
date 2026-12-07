"""The limits a public deployment runs with: per-client rate, body size, wall time, no ingest,
and a monthly budget for real model calls."""

import asyncio
from collections.abc import Iterator
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from rag_pr_gate.adapters.spend_ledger import InMemorySpendLedger
from rag_pr_gate.api.app import create_app
from rag_pr_gate.api.limits import PublicLimitsMiddleware
from rag_pr_gate.application.budget import BudgetGuard
from rag_pr_gate.bootstrap import build_container
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.budget import MonthlyBudget, Prices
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


def _chat_body(question: str) -> dict[str, object]:
    return {
        "trigger": "submit-message",
        "id": "chat-budget",
        "messages": [{"id": "m1", "role": "user", "parts": [{"type": "text", "text": question}]}],
    }


def _metered_app(limit_usd: str, rate_limit: int = 60) -> tuple[FastAPI, BudgetGuard]:
    """The public app with its fake model metered as if it were a real provider."""
    settings = Settings(rate_limit_per_minute=rate_limit, client_ip_header="cf-connecting-ip")
    guard = BudgetGuard(
        MonthlyBudget(Decimal(limit_usd)),
        Prices(Decimal(1000), Decimal(1000), Decimal(0)),
        InMemorySpendLedger(),
    )
    return create_app(container=build_container(settings, guard=guard)), guard


def test_chat_is_refused_once_the_monthly_budget_is_used_up() -> None:
    app, guard = _metered_app("0.5")
    headers = {"cf-connecting-ip": "203.0.113.20"}
    with TestClient(app) as client:
        first = client.post("/api/chat", json=_chat_body("What is the timeout?"), headers=headers)
        assert first.status_code == 200
        assert guard.spent_this_month() > 0
        refused = None
        for _ in range(20):
            response = client.post("/api/chat", json=_chat_body("Proxies?"), headers=headers)
            if response.status_code != 200:
                refused = response
                break
        assert refused is not None
        assert refused.status_code == 503
        assert "budget" in refused.json()["detail"]
        assert int(refused.headers["retry-after"]) > 0
        assert client.get("/health").status_code == 200


def test_chat_from_one_address_is_rate_limited_with_a_429() -> None:
    app, _ = _metered_app("100", rate_limit=2)
    headers = {"cf-connecting-ip": "203.0.113.21"}
    with TestClient(app) as client:
        statuses = [
            client.post("/api/chat", json=_chat_body("Proxies?"), headers=headers).status_code
            for _ in range(3)
        ]
    assert statuses == [200, 200, 429]


def test_the_server_starts_and_refuses_when_the_budget_is_already_used_up() -> None:
    app, _ = _metered_app("0")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        refused = client.post("/api/chat", json=_chat_body("Proxies?"))
        assert refused.status_code == 503
