from rag_pr_gate.adapters.fake_embedder import HashingEmbedder
from rag_pr_gate.adapters.hybrid_retriever import HandRolledHybridRetriever
from rag_pr_gate.adapters.llamaindex_retriever import LlamaIndexRetriever
from rag_pr_gate.adapters.overlap_reranker import OverlapReranker
from rag_pr_gate.adapters.qdrant_store import QdrantVectorStore, open_client
from rag_pr_gate.domain.models import Chunk, ScoredChunk

CHUNKS = [
    Chunk(f"a.md#{i}", "a.md", t, i * 10, i * 10 + len(t), "H")
    for i, t in enumerate(["alpha beta", "gamma delta", "beta gamma"])
]


async def test_upsert_search_scroll_and_reset() -> None:
    embedder = HashingEmbedder()
    store = QdrantVectorStore.connect(":memory:", "c", embedder.dimensions)
    await store.upsert(CHUNKS, await embedder.embed_documents([c.text for c in CHUNKS]))
    hits = await store.search(await embedder.embed_query("gamma delta"), 1)
    assert hits[0].chunk == CHUNKS[1]
    assert await store.all_chunks() == sorted(CHUNKS, key=lambda c: c.chunk_id)
    await store.reset()
    assert await store.all_chunks() == []


async def test_hybrid_restore_rebuilds_bm25_from_the_store() -> None:
    embedder = HashingEmbedder()
    store = QdrantVectorStore.connect(":memory:", "c", embedder.dimensions)
    await HandRolledHybridRetriever(embedder, store).index(CHUNKS)
    fresh = HandRolledHybridRetriever(embedder, store)
    assert await fresh.restore() == 3
    assert fresh.get("a.md#2") == CHUNKS[2]


async def test_llamaindex_restore_reads_its_index_back_from_qdrant() -> None:
    embedder = HashingEmbedder()
    client = open_client(":memory:")
    await LlamaIndexRetriever(embedder, client, "li").index(CHUNKS)
    fresh = LlamaIndexRetriever(embedder, client, "li")
    assert await fresh.restore() == 3
    assert fresh.get("a.md#2") == CHUNKS[2]
    hits = await fresh.retrieve("gamma delta", 1)
    assert hits[0].chunk == CHUNKS[1]


async def test_llamaindex_restore_of_a_missing_collection_is_empty() -> None:
    fresh = LlamaIndexRetriever(HashingEmbedder(), open_client(":memory:"), "none")
    assert await fresh.restore() == 0
    assert await fresh.retrieve("anything", 3) == []


async def test_both_retrievers_share_one_qdrant_in_separate_collections() -> None:
    embedder = HashingEmbedder()
    client = open_client(":memory:")
    store = QdrantVectorStore(client, "c", embedder.dimensions)
    await HandRolledHybridRetriever(embedder, store).index(CHUNKS)
    await LlamaIndexRetriever(embedder, client, "c-llamaindex").index(CHUNKS[:1])
    assert len(await store.all_chunks()) == 3
    collections = {c.name for c in (await client.get_collections()).collections}
    assert collections == {"c", "c-llamaindex"}


async def test_reranker_orders_by_query_coverage() -> None:
    candidates = [ScoredChunk(c, 1.0) for c in CHUNKS]
    ranked = await OverlapReranker().rerank("beta gamma", candidates, 2)
    assert ranked[0].chunk.chunk_id == "a.md#2"
    assert len(ranked) == 2


async def test_fake_embedder_is_deterministic_and_normalised() -> None:
    e = HashingEmbedder(dims=64)
    a, b = await e.embed_query("hello world"), await e.embed_query("hello world")
    assert a == b
    assert abs(sum(v * v for v in a) - 1.0) < 1e-9
