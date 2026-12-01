"""Request and response models for the HTTP API (Pydantic v2)."""

from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl

from rag_pr_gate.domain.models import Chunk


class RetrieveRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=5, ge=1, le=50)


class PassageOut(BaseModel):
    chunk_id: str
    doc_id: str
    heading: str
    text: str
    start: int
    end: int
    score: float | None = None

    @classmethod
    def of(cls, chunk: Chunk, score: float | None = None) -> PassageOut:
        return cls(
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            heading=chunk.heading,
            text=chunk.text,
            start=chunk.start,
            end=chunk.end,
            score=score,
        )


class RetrieveResponse(BaseModel):
    retriever: str
    passages: list[PassageOut]


class IngestUrlRequest(BaseModel):
    url: HttpUrl


class IngestResponse(BaseModel):
    documents: int
    chunks: int


class Health(BaseModel):
    status: str
    retriever: str
    provider: str
    chunks: int
