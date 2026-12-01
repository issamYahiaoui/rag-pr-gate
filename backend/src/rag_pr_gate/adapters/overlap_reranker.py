"""Deterministic reranker: orders candidates by query-term coverage, ties by prior rank."""

from __future__ import annotations

from rag_pr_gate.domain.models import ScoredChunk
from rag_pr_gate.domain.text import tokenize


class OverlapReranker:
    async def rerank(self, query: str, candidates: list[ScoredChunk], k: int) -> list[ScoredChunk]:
        terms = set(tokenize(query))
        if not terms:
            return candidates[:k]

        def coverage(item: ScoredChunk) -> float:
            return len(terms & set(tokenize(item.chunk.text))) / len(terms)

        ranked = sorted(enumerate(candidates), key=lambda p: (-coverage(p[1]), p[0]))
        return [ScoredChunk(item.chunk, coverage(item)) for _, item in ranked[:k]]
