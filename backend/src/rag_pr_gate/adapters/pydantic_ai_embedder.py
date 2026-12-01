"""Embedder backed by any OpenAI-compatible embeddings endpoint, through Pydantic AI."""

from __future__ import annotations

import httpx2
from pydantic_ai.embeddings import Embedder as PAIEmbedder
from pydantic_ai.embeddings.openai import OpenAIEmbeddingModel
from pydantic_ai.providers.openai import OpenAIProvider


class OpenAICompatibleEmbedder:
    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str,
        dimensions: int,
        http_client: httpx2.AsyncClient | None = None,
    ) -> None:
        provider = OpenAIProvider(base_url=base_url, api_key=api_key, http_client=http_client)
        self._embedder = PAIEmbedder(OpenAIEmbeddingModel(model, provider=provider))
        self._dims = dimensions

    @property
    def dimensions(self) -> int:
        return self._dims

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        result = await self._embedder.embed_documents(texts)
        return [list(v) for v in result.embeddings]

    async def embed_query(self, text: str) -> list[float]:
        result = await self._embedder.embed_query(text)
        return list(result.embeddings[0])
