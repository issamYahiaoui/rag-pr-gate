"""Decorator that adds a span and a latency metric around any Retriever."""

from __future__ import annotations

from opentelemetry import trace

from rag_pr_gate.adapters.telemetry import timed_retrieval
from rag_pr_gate.application.ports import Retriever
from rag_pr_gate.domain.models import Chunk, ScoredChunk

_tracer = trace.get_tracer("rag-pr-gate")


class InstrumentedRetriever:
    def __init__(self, inner: Retriever) -> None:
        self._inner = inner
        self.name = inner.name

    async def index(self, chunks: list[Chunk]) -> None:
        await self._inner.index(chunks)

    def get(self, chunk_id: str) -> Chunk | None:
        return self._inner.get(chunk_id)

    async def retrieve(self, query: str, k: int) -> list[ScoredChunk]:
        with (
            _tracer.start_as_current_span(f"retrieve {self.name}") as span,
            timed_retrieval(self.name),
        ):
            results = await self._inner.retrieve(query, k)
            span.set_attribute("gatekeeper.retriever", self.name)
            span.set_attribute("gatekeeper.k", k)
            span.set_attribute("gatekeeper.results", len(results))
            return results
