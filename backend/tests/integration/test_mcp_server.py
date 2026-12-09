"""An MCP client lists `search_docs` and gets cited passages back, in memory and over stdio."""

import shutil
import sys
from collections.abc import AsyncIterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.client.transports import FastMCPTransport, StdioTransport
from fastmcp.exceptions import ToolError

from rag_pr_gate.adapters.instrumented_retriever import InstrumentedRetriever
from rag_pr_gate.bootstrap import build_container
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.budget import BudgetExceededError
from rag_pr_gate.domain.models import Chunk, ScoredChunk
from rag_pr_gate.mcp_server.server import build_mcp_server

QUESTION = "How do I enable HTTP/2 support?"
MemoryClient = Client[FastMCPTransport]


@pytest.fixture
async def client() -> AsyncIterator[MemoryClient]:
    server = build_mcp_server(build_container(Settings()))
    async with Client(server) as c:
        yield c


async def test_lists_search_docs_as_a_read_only_tool(client: MemoryClient) -> None:
    tools = {t.name: t for t in await client.list_tools()}
    assert set(tools) == {"search_docs"}
    tool = tools["search_docs"]
    assert tool.annotations is not None
    assert tool.annotations.read_only_hint is True
    assert tool.input_schema["required"] == ["query"]
    assert tool.output_schema is not None


async def test_returns_numbered_passages_from_the_indexed_corpus(client: MemoryClient) -> None:
    result = await client.call_tool("search_docs", {"query": QUESTION, "k": 3})
    data = result.structured_content
    assert data is not None
    assert data["retriever"] == "handrolled"
    passages = data["passages"]
    assert [p["n"] for p in passages] == [1, 2, 3]
    assert passages[0]["doc_id"].startswith("httpx/")
    assert "http2" in passages[0]["text"].lower().replace("/", "")


async def test_k_defaults_to_the_configured_top_k(client: MemoryClient) -> None:
    result = await client.call_tool("search_docs", {"query": QUESTION})
    assert result.structured_content is not None
    assert len(result.structured_content["passages"]) == Settings().top_k


@pytest.mark.parametrize("arguments", [{"query": ""}, {"query": "x", "k": 0}, {"k": 3}])
async def test_rejects_invalid_arguments(
    client: MemoryClient, arguments: dict[str, object]
) -> None:
    with pytest.raises(ToolError):
        await client.call_tool("search_docs", arguments)


class SpentRetriever:
    """A retriever whose embedding calls are refused because the monthly budget is used up."""

    name = "spent"

    async def index(self, chunks: list[Chunk]) -> None:
        raise BudgetExceededError("2026-12", Decimal("5"), 60)

    async def retrieve(self, query: str, k: int) -> list[ScoredChunk]:
        raise BudgetExceededError("2026-12", Decimal("5"), 60)

    def get(self, chunk_id: str) -> Chunk | None:
        return None


async def test_a_used_up_budget_starts_the_server_and_refuses_each_call() -> None:
    container = replace(
        build_container(Settings()), retriever=InstrumentedRetriever(SpentRetriever())
    )
    async with Client(build_mcp_server(container)) as c:
        with pytest.raises(ToolError, match="monthly budget"):
            await c.call_tool("search_docs", {"query": QUESTION})


async def test_gate_mcp_serves_the_tool_over_stdio() -> None:
    gate = shutil.which("gate") or str(Path(sys.executable).with_name("gate"))
    transport = StdioTransport(command=gate, args=["mcp", "--top-k", "2"], keep_alive=False)
    async with Client(transport) as stdio:
        assert [t.name for t in await stdio.list_tools()] == ["search_docs"]
        result = await stdio.call_tool("search_docs", {"query": QUESTION})
    assert result.structured_content is not None
    assert len(result.structured_content["passages"]) == 2
