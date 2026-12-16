"""VectorStore on Qdrant. `location=":memory:"` runs Qdrant's local mode in-process."""

from __future__ import annotations

import uuid

from qdrant_client import AsyncQdrantClient, models

from rag_pr_gate.domain.models import Chunk, ScoredChunk

_NAMESPACE = uuid.UUID("6f1c1d8e-6c1b-4f8e-9d55-1a3f0b2c9e77")


def point_id(chunk_id: str) -> str:
    """Qdrant ids are UUIDs or integers; chunk ids are `path#n`, so derive a stable UUID."""
    return str(uuid.uuid5(_NAMESPACE, chunk_id))


def open_client(location: str) -> AsyncQdrantClient:
    """`:memory:` runs Qdrant in-process; anything else is a server URL."""
    if location == ":memory:":
        return AsyncQdrantClient(location=":memory:")
    return AsyncQdrantClient(url=location)


def _to_payload(chunk: Chunk) -> dict[str, object]:
    return {
        "chunk_id": chunk.chunk_id,
        "doc_id": chunk.doc_id,
        "text": chunk.text,
        "start": chunk.start,
        "end": chunk.end,
        "heading": chunk.heading,
    }


def _from_payload(payload: dict[str, object] | None) -> Chunk:
    p = payload or {}
    return Chunk(
        chunk_id=str(p["chunk_id"]),
        doc_id=str(p["doc_id"]),
        text=str(p["text"]),
        start=int(str(p["start"])),
        end=int(str(p["end"])),
        heading=str(p.get("heading", "")),
    )


class QdrantVectorStore:
    def __init__(self, client: AsyncQdrantClient, collection: str, dimensions: int) -> None:
        self._client = client
        self._collection = collection
        self._dims = dimensions

    @classmethod
    def connect(cls, location: str, collection: str, dimensions: int) -> QdrantVectorStore:
        return cls(open_client(location), collection, dimensions)

    async def _ensure(self) -> None:
        if not await self._client.collection_exists(self._collection):
            await self._client.create_collection(
                self._collection,
                vectors_config=models.VectorParams(
                    size=self._dims, distance=models.Distance.COSINE
                ),
            )

    async def reset(self) -> None:
        if await self._client.collection_exists(self._collection):
            await self._client.delete_collection(self._collection)
        await self._ensure()

    async def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        await self._ensure()
        points = [
            models.PointStruct(id=point_id(c.chunk_id), vector=v, payload=_to_payload(c))
            for c, v in zip(chunks, vectors, strict=True)
        ]
        for i in range(0, len(points), 256):
            await self._client.upsert(self._collection, points=points[i : i + 256])

    async def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        await self._ensure()
        response = await self._client.query_points(
            self._collection, query=vector, limit=k, with_payload=True
        )
        return [ScoredChunk(_from_payload(p.payload), p.score) for p in response.points]

    async def all_chunks(self) -> list[Chunk]:
        await self._ensure()
        chunks: list[Chunk] = []
        offset: models.ExtendedPointId | None = None  # scroll cursor
        while True:
            records, cursor = await self._client.scroll(
                self._collection, limit=256, offset=offset, with_payload=True
            )
            chunks += [_from_payload(r.payload) for r in records]
            offset = cursor if isinstance(cursor, int | str) else None
            if offset is None:
                return sorted(chunks, key=lambda c: c.chunk_id)
