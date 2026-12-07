"""Embedder backed by any OpenAI-compatible embeddings endpoint, through Pydantic AI.

With a budget guard, each call is refused once the monthly budget is used up and the tokens the
provider reports are charged to it.
"""

from __future__ import annotations

import httpx2
from pydantic_ai.embeddings import Embedder as PAIEmbedder
from pydantic_ai.embeddings.openai import OpenAIEmbeddingModel
from pydantic_ai.embeddings.result import EmbeddingResult
from pydantic_ai.providers.openai import OpenAIProvider

from rag_pr_gate.application.budget import BudgetGuard


class OpenAICompatibleEmbedder:
    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str,
        dimensions: int,
        http_client: httpx2.AsyncClient | None = None,
        *,
        guard: BudgetGuard | None = None,
    ) -> None:
        provider = OpenAIProvider(base_url=base_url, api_key=api_key, http_client=http_client)
        self._embedder = PAIEmbedder(OpenAIEmbeddingModel(model, provider=provider))
        self._dims = dimensions
        self._guard = guard

    @property
    def dimensions(self) -> int:
        return self._dims

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self._check()
        result = self._charge(await self._embedder.embed_documents(texts))
        return [list(v) for v in result.embeddings]

    async def embed_query(self, text: str) -> list[float]:
        self._check()
        result = self._charge(await self._embedder.embed_query(text))
        return list(result.embeddings[0])

    def _check(self) -> None:
        if self._guard:
            self._guard.ensure_available()

    def _charge(self, result: EmbeddingResult) -> EmbeddingResult:
        if self._guard:
            self._guard.charge_embedding(result.usage.input_tokens)
        return result
