"""Deterministic embedder for tests, CI and the keyless demo.

Feature hashing of word tokens and character trigrams into a fixed number of dimensions.
It captures lexical similarity only, which is enough to exercise the dense path.
"""

from __future__ import annotations

import asyncio
import hashlib
import math

from rag_pr_gate.domain.text import tokenize


def _bucket(feature: str, dims: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    return value % dims, 1.0 if (value >> 63) & 1 else -1.0


class HashingEmbedder:
    def __init__(self, dims: int = 256, delay_s: float = 0.0) -> None:
        self._dims = dims
        self.delay_s = delay_s
        self.calls = 0

    @property
    def dimensions(self) -> int:
        return self._dims

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self._dims
        for token in tokenize(text):
            features = [token] + [token[i : i + 3] for i in range(max(len(token) - 2, 0))]
            for feature in features:
                index, sign = _bucket(feature, self._dims)
                vec[index] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    async def _wait(self) -> None:
        self.calls += 1
        if self.delay_s:
            await asyncio.sleep(self.delay_s)

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        await self._wait()
        return [self._vector(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        await self._wait()
        return self._vector(text)
