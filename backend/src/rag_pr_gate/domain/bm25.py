"""Okapi BM25 over an in-memory list of chunks."""

from __future__ import annotations

import math
from collections import Counter

from rag_pr_gate.domain.models import Chunk, ScoredChunk
from rag_pr_gate.domain.text import tokenize


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.chunks = list(chunks)
        self._tfs = [Counter(tokenize(c.text)) for c in self.chunks]
        self._lengths = [sum(tf.values()) for tf in self._tfs]
        self._avg_len = (sum(self._lengths) / len(self._lengths)) if self._lengths else 0.0
        df: Counter[str] = Counter()
        for tf in self._tfs:
            df.update(tf.keys())
        n = len(self.chunks)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int) -> list[ScoredChunk]:
        terms = tokenize(query)
        scored: list[ScoredChunk] = []
        for chunk, tf, length in zip(self.chunks, self._tfs, self._lengths, strict=True):
            score = 0.0
            for term in terms:
                freq = tf.get(term, 0)
                if not freq:
                    continue
                norm = freq + self.k1 * (1 - self.b + self.b * length / (self._avg_len or 1))
                score += self._idf[term] * freq * (self.k1 + 1) / norm
            if score > 0:
                scored.append(ScoredChunk(chunk, score))
        scored.sort(key=lambda s: (-s.score, s.chunk.chunk_id))
        return scored[:k]
