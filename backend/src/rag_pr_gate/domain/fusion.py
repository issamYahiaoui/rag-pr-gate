"""Reciprocal rank fusion of several ranked lists."""

from rag_pr_gate.domain.models import Chunk, ScoredChunk


def reciprocal_rank_fusion(
    rankings: list[list[ScoredChunk]], k: int, constant: int = 60
) -> list[ScoredChunk]:
    scores: dict[str, float] = {}
    chunks: dict[str, Chunk] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            cid = item.chunk.chunk_id
            chunks[cid] = item.chunk
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (constant + rank + 1)
    ordered = sorted(scores, key=lambda cid: (-scores[cid], cid))
    return [ScoredChunk(chunks[cid], scores[cid]) for cid in ordered[:k]]
