"""The LlamaIndex retriever: VectorStoreIndex on Qdrant plus BM25Retriever, fused by
QueryFusionRetriever.

Vectors live in Qdrant through LlamaIndex's own `QdrantVectorStore`, in a collection of their
own on the same Qdrant as the hand-rolled retriever, so both are compared on the same store and
the index survives a restart (`restore`). Embeddings come from the same Embedder port as the
hand-rolled retriever and are attached to the nodes and the query bundle, so LlamaIndex never
calls an embedding model of its own and the two retrievers differ only in their retrieval logic.
"""

from __future__ import annotations

from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.llms import MockLLM
from llama_index.core.retrievers import QueryFusionRetriever
from llama_index.core.retrievers.fusion_retriever import FUSION_MODES
from llama_index.core.schema import BaseNode, NodeWithScore, QueryBundle, TextNode
from llama_index.retrievers.bm25 import BM25Retriever
from llama_index.vector_stores.qdrant import QdrantVectorStore as LlamaQdrantStore
from qdrant_client import AsyncQdrantClient, models

from rag_pr_gate.adapters.qdrant_store import point_id
from rag_pr_gate.application.ports import Embedder
from rag_pr_gate.domain.fusion import DEFAULT_CANDIDATES
from rag_pr_gate.domain.models import Chunk, ScoredChunk

_META = ["chunk_id", "doc_id", "start", "end", "heading"]
_PAGE = 256


def _to_node(chunk: Chunk, vector: list[float]) -> TextNode:
    return TextNode(
        id_=point_id(chunk.chunk_id),
        text=chunk.text,
        embedding=vector,
        metadata={
            "chunk_id": chunk.chunk_id,
            "doc_id": chunk.doc_id,
            "start": chunk.start,
            "end": chunk.end,
            "heading": chunk.heading,
        },
        excluded_embed_metadata_keys=_META,
        excluded_llm_metadata_keys=_META,
    )


def _to_chunk(node: BaseNode) -> Chunk:
    m = node.metadata
    return Chunk(
        chunk_id=str(m["chunk_id"]),
        doc_id=str(m["doc_id"]),
        text=node.get_content(),
        start=int(m["start"]),
        end=int(m["end"]),
        heading=str(m.get("heading", "")),
    )


def _chunk_id(item: NodeWithScore) -> str:
    return str(item.node.metadata["chunk_id"])


class LlamaIndexRetriever:
    name = "llamaindex"

    def __init__(
        self,
        embedder: Embedder,
        client: AsyncQdrantClient,
        collection: str,
        candidates: int = DEFAULT_CANDIDATES,
    ) -> None:
        self._embedder = embedder
        self._client = client
        self._collection = collection
        self._store = LlamaQdrantStore(
            collection_name=collection, aclient=client, index_doc_id=False
        )
        self._candidates = candidates
        self._fusion: QueryFusionRetriever | None = None
        self._by_id: dict[str, Chunk] = {}

    async def index(self, chunks: list[Chunk]) -> None:
        if await self._client.collection_exists(self._collection):
            await self._store.aclear()
        nodes: list[BaseNode] = []
        if chunks:
            vectors = await self._embedder.embed_documents([c.text for c in chunks])
            nodes = [_to_node(c, v) for c, v in zip(chunks, vectors, strict=True)]
            await self._store.async_add(nodes)
        self._load(nodes)

    async def restore(self) -> int:
        """Rebuild BM25 and the chunk lookup from the nodes stored in Qdrant after a restart."""
        nodes = await self._stored_nodes()
        self._load(nodes)
        return len(nodes)

    async def _stored_nodes(self) -> list[BaseNode]:
        if not await self._client.collection_exists(self._collection):
            return []
        nodes: list[BaseNode] = []
        offset: models.ExtendedPointId | None = None  # scroll cursor
        while True:
            records, cursor = await self._client.scroll(
                self._collection, limit=_PAGE, offset=offset, with_payload=True
            )
            nodes += self._store.parse_to_query_result(records).nodes or []
            offset = cursor if isinstance(cursor, int | str) else None
            if offset is None:
                return nodes

    def _load(self, nodes: list[BaseNode]) -> None:
        self._by_id = {chunk.chunk_id: chunk for chunk in map(_to_chunk, nodes)}
        self._fusion = self._fuse(nodes) if nodes else None

    def _fuse(self, nodes: list[BaseNode]) -> QueryFusionRetriever:
        index = VectorStoreIndex(
            nodes=[],
            storage_context=StorageContext.from_defaults(vector_store=self._store),
            embed_model=MockEmbedding(embed_dim=self._embedder.dimensions),
        )
        n = self._candidates
        bm25 = BM25Retriever.from_defaults(  # pyright: ignore[reportUnknownMemberType] - untyped classmethod in the package
            nodes=sorted(nodes, key=lambda node: str(node.metadata["chunk_id"])),
            similarity_top_k=n,
        )
        return QueryFusionRetriever(
            [index.as_retriever(similarity_top_k=n), bm25],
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
        ranked = sorted(results, key=lambda r: (-(r.score or 0.0), _chunk_id(r)))
        return [ScoredChunk(self._by_id[_chunk_id(r)], float(r.score or 0.0)) for r in ranked[:k]]
