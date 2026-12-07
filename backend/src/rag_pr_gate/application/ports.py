"""Ports: the interfaces the use cases depend on. Adapters implement them."""

from __future__ import annotations

from decimal import Decimal
from typing import Protocol

from rag_pr_gate.domain.models import Answer, Chunk, Document, ScoredChunk


class Embedder(Protocol):
    @property
    def dimensions(self) -> int: ...

    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class VectorStore(Protocol):
    async def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...

    async def search(self, vector: list[float], k: int) -> list[ScoredChunk]: ...

    async def all_chunks(self) -> list[Chunk]: ...

    async def reset(self) -> None: ...


class Retriever(Protocol):
    """Both retrievers implement this and pass the same contract tests."""

    name: str

    async def index(self, chunks: list[Chunk]) -> None: ...

    async def retrieve(self, query: str, k: int) -> list[ScoredChunk]: ...

    def get(self, chunk_id: str) -> Chunk | None: ...


class Reranker(Protocol):
    async def rerank(
        self, query: str, candidates: list[ScoredChunk], k: int
    ) -> list[ScoredChunk]: ...


class Answerer(Protocol):
    """Answers a question with `[n]` citations to retrieved passages."""

    async def answer(self, question: str) -> Answer: ...


class Judge(Protocol):
    """Scores how well an answer is supported by the passages it cites, in [0, 1]."""

    async def faithfulness(self, question: str, answer: Answer) -> float: ...


class DocumentSource(Protocol):
    def load(self) -> list[Document]: ...


class SpendLedger(Protocol):
    """Model spend in US dollars per calendar month (`YYYY-MM`)."""

    def spent(self, month: str) -> Decimal: ...

    def add(self, month: str, usd: Decimal) -> None: ...
