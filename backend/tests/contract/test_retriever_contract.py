"""Both retrievers, each backed by Qdrant, with and without a reranker, pass the same contract."""

from collections.abc import Callable

import pytest

from rag_pr_gate.adapters.fake_embedder import HashingEmbedder
from rag_pr_gate.adapters.hybrid_retriever import HandRolledHybridRetriever
from rag_pr_gate.adapters.llamaindex_retriever import LlamaIndexRetriever
from rag_pr_gate.adapters.model_reranker import ModelReranker, fake_rerank_model
from rag_pr_gate.adapters.qdrant_store import QdrantVectorStore, open_client
from rag_pr_gate.application.ports import Retriever
from rag_pr_gate.domain.models import Chunk

TEXTS = {
    "proxy": "Configure an HTTP proxy with the proxy argument on the client.",
    "timeout": "The default timeout is five seconds for network inactivity.",
    "http2": "HTTP/2 support is optional and needs the h2 package installed.",
    "auth": "Basic authentication takes a username and password tuple.",
    "ssl": "SSL verification uses certifi certificates by default.",
    "hooks": "Event hooks run on request and response events.",
}
CHUNKS = [Chunk(f"d.md#{i}", "d.md", t, 0, len(t)) for i, t in enumerate(TEXTS.values())]


def handrolled() -> Retriever:
    embedder = HashingEmbedder()
    return HandRolledHybridRetriever(embedder, QdrantVectorStore.connect(":memory:", "t", 256))


def handrolled_model_rerank() -> Retriever:
    embedder = HashingEmbedder()
    store = QdrantVectorStore.connect(":memory:", "t", 256)
    return HandRolledHybridRetriever(embedder, store, ModelReranker(fake_rerank_model()))


def llamaindex() -> Retriever:
    return LlamaIndexRetriever(HashingEmbedder(), open_client(":memory:"), "t")


FACTORIES = pytest.mark.parametrize(
    "make",
    [handrolled, handrolled_model_rerank, llamaindex],
    ids=["handrolled", "handrolled-model-rerank", "llamaindex"],
)


@FACTORIES
async def test_finds_the_matching_chunk_first(make: Callable[[], Retriever]) -> None:
    r = make()
    await r.index(CHUNKS)
    results = await r.retrieve("What is the default timeout?", 3)
    assert results[0].chunk.chunk_id == "d.md#1"


@FACTORIES
async def test_returns_at_most_k_sorted_by_score(make: Callable[[], Retriever]) -> None:
    r = make()
    await r.index(CHUNKS)
    results = await r.retrieve("client proxy authentication", 2)
    assert 0 < len(results) <= 2
    scores = [s.score for s in results]
    assert scores == sorted(scores, reverse=True)


@FACTORIES
async def test_is_deterministic(make: Callable[[], Retriever]) -> None:
    r = make()
    await r.index(CHUNKS)
    first = [s.chunk.chunk_id for s in await r.retrieve("ssl certificates", 4)]
    second = [s.chunk.chunk_id for s in await r.retrieve("ssl certificates", 4)]
    assert first == second


@FACTORIES
async def test_get_returns_indexed_chunks(make: Callable[[], Retriever]) -> None:
    r = make()
    await r.index(CHUNKS)
    assert r.get("d.md#2") == CHUNKS[2]
    assert r.get("missing") is None


@FACTORIES
async def test_reindex_replaces_previous_chunks(make: Callable[[], Retriever]) -> None:
    r = make()
    await r.index(CHUNKS)
    await r.index(CHUNKS[:1])
    results = await r.retrieve("timeout seconds", 5)
    assert {s.chunk.chunk_id for s in results} <= {"d.md#0"}
    assert r.get("d.md#1") is None


@FACTORIES
async def test_empty_index_returns_nothing(make: Callable[[], Retriever]) -> None:
    r = make()
    await r.index([])
    assert await r.retrieve("anything", 3) == []
