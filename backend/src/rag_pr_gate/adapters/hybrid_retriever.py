"""The hand-rolled retriever: dense search in a VectorStore plus BM25, fused with RRF."""

from __future__ import annotations

from rag_pr_gate.application.ports import Embedder, Reranker, VectorStore
from rag_pr_gate.domain.bm25 import BM25Index
from rag_pr_gate.domain.fusion import DEFAULT_CANDIDATES, reciprocal_rank_fusion
from rag_pr_gate.domain.models import Chunk, ScoredChunk


class HandRolledHybridRetriever:
    name = "handrolled"

    def __init__(
        self,
        embedder: Embedder,
        store: VectorStore,
        reranker: Reranker | None = None,
        candidates: int = DEFAULT_CANDIDATES,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._reranker = reranker
        self._candidates = candidates
        self._bm25 = BM25Index([])
        self._by_id: dict[str, Chunk] = {}

    async def index(self, chunks: list[Chunk]) -> None:
        await self._store.reset()
        if chunks:
            vectors = await self._embedder.embed_documents([c.text for c in chunks])
            await self._store.upsert(chunks, vectors)
        self._load(chunks)

    async def restore(self) -> int:
        """Rebuild the in-memory BM25 index from the vector store after a restart."""
        chunks = await self._store.all_chunks()
        self._load(chunks)
        return len(chunks)

    def _load(self, chunks: list[Chunk]) -> None:
        self._bm25 = BM25Index(chunks)
        self._by_id = {c.chunk_id: c for c in chunks}

    def get(self, chunk_id: str) -> Chunk | None:
        return self._by_id.get(chunk_id)

    async def retrieve(self, query: str, k: int) -> list[ScoredChunk]:
        n = max(k, self._candidates)
        dense = await self._store.search(await self._embedder.embed_query(query), n)
        sparse = self._bm25.search(query, n)
        fused = reciprocal_rank_fusion([dense, sparse], n)
        if self._reranker is not None:
            return await self._reranker.rerank(query, fused, k)
        return fused[:k]
