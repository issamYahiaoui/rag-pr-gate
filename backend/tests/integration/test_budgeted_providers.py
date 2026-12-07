"""The budget wrappers around real providers: charge what the provider reports, then refuse."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal

import httpx2
import pytest
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from rag_pr_gate.adapters.budgeted_model import BudgetedModel
from rag_pr_gate.adapters.pydantic_ai_embedder import OpenAICompatibleEmbedder
from rag_pr_gate.adapters.spend_ledger import InMemorySpendLedger
from rag_pr_gate.application.budget import BudgetGuard
from rag_pr_gate.domain.budget import BudgetExceededError, MonthlyBudget, Prices

# One dollar per million tokens, so a call of 400k tokens costs $0.40.
PRICES = Prices(Decimal(1), Decimal(1), Decimal(1))


def _guard(limit: str) -> BudgetGuard:
    return BudgetGuard(
        MonthlyBudget(Decimal(limit)),
        PRICES,
        InMemorySpendLedger(),
        lambda: datetime(2026, 12, 7, tzinfo=UTC),
    )


def _reply(_: list[ModelMessage], __: AgentInfo) -> ModelResponse:
    return ModelResponse(
        parts=[TextPart("ok")], usage=RequestUsage(input_tokens=300_000, output_tokens=100_000)
    )


async def _stream(_: list[ModelMessage], __: AgentInfo) -> AsyncIterator[str]:
    yield "o"
    yield "k"


async def test_requests_are_charged_and_refused_once_the_budget_is_used_up() -> None:
    guard = _guard("1")
    agent = Agent(BudgetedModel(FunctionModel(_reply), guard))
    assert (await agent.run("a")).output == "ok"
    assert (await agent.run("b")).output == "ok"
    assert guard.spent_this_month() == Decimal("0.8")
    await agent.run("c")  # crosses the cap: it was allowed to start
    with pytest.raises(BudgetExceededError):
        await agent.run("d")
    assert guard.spent_this_month() == Decimal("1.2")


async def test_streamed_requests_are_charged_too() -> None:
    guard = _guard("1")
    model = BudgetedModel(FunctionModel(stream_function=_stream), guard)
    async with Agent(model).run_stream("a question") as result:
        assert await result.get_output() == "ok"
    assert guard.spent_this_month() > 0


async def test_a_zero_budget_never_reaches_the_provider() -> None:
    calls: list[str] = []

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        calls.append("called")
        return _reply(messages, info)

    with pytest.raises(BudgetExceededError):
        await Agent(BudgetedModel(FunctionModel(reply), _guard("0"))).run("a")
    assert calls == []


async def test_the_embedder_charges_reported_tokens_and_then_refuses() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raw: object = json.loads(request.content)["input"]
        inputs: list[object] = raw if isinstance(raw, list) else [raw]  # pyright: ignore[reportUnknownVariableType]
        data = [{"object": "embedding", "index": i, "embedding": [0.1]} for i in range(len(inputs))]
        usage = {"prompt_tokens": 600_000, "total_tokens": 600_000}
        return httpx2.Response(
            200, json={"object": "list", "data": data, "model": "m", "usage": usage}
        )

    guard = _guard("1")
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    embedder = OpenAICompatibleEmbedder("m", "http://gateway.test/v1", "k", 1, client, guard=guard)
    await embedder.embed_documents(["a", "b"])
    await embedder.embed_query("q")
    assert guard.spent_this_month() == Decimal("1.2")
    with pytest.raises(BudgetExceededError):
        await embedder.embed_query("q")
