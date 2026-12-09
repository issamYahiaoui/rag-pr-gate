"""An MCP server with one tool, `search_docs`, over the configured retriever.

The tool returns the same numbered passages the chat agent sees, so an agent in another
harness can cite `[n]` exactly as the built-in agent does. It is a thin transport: it validates
the arguments, calls the `Retriever` port and maps the result.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from rag_pr_gate.adapters.rag_agent import SEARCH_TOOL, Passage, to_passages
from rag_pr_gate.application.ingest import IngestCorpus
from rag_pr_gate.bootstrap import Container, chunker_for
from rag_pr_gate.domain.budget import BudgetExceededError

log = logging.getLogger("rag_pr_gate.mcp")

INSTRUCTIONS = """Search the indexed documentation with search_docs.
Each passage has a number n; cite it as [n] after the claim it supports."""

MAX_QUERY_CHARS = 2000
MAX_K = 50


class SearchResults(BaseModel):
    """What `search_docs` returns: the retriever that ran and its passages, best first."""

    retriever: str
    passages: list[Passage]


def build_mcp_server(container: Container) -> FastMCP:
    """Index the configured corpus on start-up and serve `search_docs` over it."""
    retriever = container.retriever
    default_k = container.settings.top_k

    @asynccontextmanager
    async def lifespan(_: FastMCP) -> AsyncGenerator[None]:
        chunker = chunker_for(container.settings)
        try:
            result = await IngestCorpus(container.source, chunker, retriever)()
        except BudgetExceededError as exc:  # answer with refusals instead of failing to start
            log.warning("starting without an index: %s", exc)
        else:
            log.info("indexed %d chunks with %s", result.chunks, retriever.name)
        yield

    server = FastMCP("gatekeeper", instructions=INSTRUCTIONS, lifespan=lifespan)

    @server.tool(
        name=SEARCH_TOOL,
        annotations=ToolAnnotations(
            title="Search the docs",
            read_only_hint=True,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def search_docs(  # pyright: ignore[reportUnusedFunction]
        query: Annotated[
            str,
            Field(min_length=1, max_length=MAX_QUERY_CHARS, description="What to look for"),
        ],
        k: Annotated[int, Field(ge=1, le=MAX_K, description="How many passages to return")] = (
            default_k
        ),
    ) -> SearchResults:
        """Search the documentation index and return numbered passages, best first."""
        try:
            scored = await retriever.retrieve(query, k)
        except BudgetExceededError as exc:
            raise ToolError(f"{exc}; try again next month") from exc
        return SearchResults(
            retriever=retriever.name, passages=to_passages([s.chunk for s in scored])
        )

    return server
