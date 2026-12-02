"""The LlamaIndex retriever: VectorStoreIndex plus BM25Retriever, fused by QueryFusionRetriever.

Embeddings come from the same Embedder port as the hand-rolled retriever and are attached to
the nodes and the query bundle, so LlamaIndex never calls an embedding model of its own and
the two retrievers differ only in their retrieval logic.
"""

from __future__ import annotations

from llama_index.core import VectorStoreIndex
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.llms import MockLLM
from llama_index.core.retrievers import QueryFusionRetriever
from llama_index.core.retrievers.fusion_retriever import FUSION_MODES
from llama_index.core.schema import BaseNode, NodeWithScore, QueryBundle, TextNode
from llama_index.retrievers.bm25 import BM25Retriever

from rag_pr_gate.application.ports import Embedder
from rag_pr_gate.domain.fusion import DEFAULT_CANDIDATES
from rag_pr_gate.domain.models import Chunk, ScoredChunk

_META = ["doc_id", "start", "end", "heading"]


def _to_node(chunk: Chunk, vector: list[float]) -> TextNode:
    return TextNode(
        id_=chunk.chunk_id,
        text=chunk.text,
        embedding=vector,
        metadata={
            "doc_id": chunk.doc_id,
            "start": chunk.start,
            "end": chunk.end,
            "heading": chunk.heading,
        },
        excluded_embed_metadata_keys=_META,
        excluded_llm_metadata_keys=_META,
    )


def _to_scored(item: NodeWithScore, chunks: dict[str, Chunk]) -> ScoredChunk:
    return ScoredChunk(chunks[item.node.node_id], float(item.score or 0.0))


class LlamaIndexRetriever:
    name = "llamaindex"

    def __init__(self, embedder: Embedder, candidates: int = DEFAULT_CANDIDATES) -> None:
        self._embedder = embedder
        self._candidates = candidates
        self._fusion: QueryFusionRetriever | None = None
        self._by_id: dict[str, Chunk] = {}

    async def index(self, chunks: list[Chunk]) -> None:
        self._by_id = {c.chunk_id: c for c in chunks}
        if not chunks:
            self._fusion = None
            return
        vectors = await self._embedder.embed_documents([c.text for c in chunks])
        nodes: list[BaseNode] = [_to_node(c, v) for c, v in zip(chunks, vectors, strict=True)]
        index = VectorStoreIndex(
            nodes, embed_model=MockEmbedding(embed_dim=self._embedder.dimensions)
        )
        n = self._candidates
        self._fusion = QueryFusionRetriever(
            [
                index.as_retriever(similarity_top_k=n),
                BM25Retriever.from_defaults(nodes=nodes, similarity_top_k=n),  # pyright: ignore[reportUnknownMemberType] - untyped classmethod in the package
            ],
            llm=MockLLM(),
            mode=FUSION_MODES.RECIPROCAL_RANK,
            num_queries=1,
            similarity_top_k=n,
            use_async=True,
        )

    def get(self, chunk_id: str) -> Chunk | None:
        return self._by_id.get(chunk_id)

    async def retrieve(self, query: str, k: int) -> list[ScoredChunk]:
        if self._fusion is None:
            return []
        vector = await self._embedder.embed_query(query)
        results = await self._fusion.aretrieve(QueryBundle(query, embedding=vector))
        ranked = sorted(results, key=lambda r: (-(r.score or 0.0), r.node.node_id))
        return [_to_scored(r, self._by_id) for r in ranked[:k]]
