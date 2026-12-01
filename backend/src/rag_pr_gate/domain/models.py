"""Entities and value objects. Pure data, no I/O."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Document:
    """A source document. `doc_id` is its path relative to the corpus root."""

    doc_id: str
    title: str
    text: str


@dataclass(frozen=True, slots=True)
class Chunk:
    """A contiguous span of a document. `start` and `end` are character offsets."""

    chunk_id: str
    doc_id: str
    text: str
    start: int
    end: int
    heading: str = ""


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    chunk: Chunk
    score: float


@dataclass(frozen=True, slots=True)
class Citation:
    """A `[n]` marker in an answer and the chunk it points at."""

    marker: int
    chunk_id: str


@dataclass(frozen=True, slots=True)
class Answer:
    text: str
    passages: tuple[Chunk, ...]
    citations: tuple[Citation, ...] = field(default=())

    @property
    def cited_chunks(self) -> tuple[Chunk, ...]:
        by_id = {p.chunk_id: p for p in self.passages}
        return tuple(by_id[c.chunk_id] for c in self.citations if c.chunk_id in by_id)
