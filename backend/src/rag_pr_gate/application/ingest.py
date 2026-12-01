"""Use case: load documents, chunk them, and index the chunks."""

from __future__ import annotations

from dataclasses import dataclass

from rag_pr_gate.application.ports import DocumentSource, Retriever
from rag_pr_gate.domain.chunking import ChunkingStrategy
from rag_pr_gate.domain.models import Chunk, Document


@dataclass(frozen=True, slots=True)
class IngestResult:
    documents: int
    chunks: int


def chunk_documents(documents: list[Document], chunker: ChunkingStrategy) -> list[Chunk]:
    return [chunk for doc in documents for chunk in chunker.split(doc)]


class IngestCorpus:
    def __init__(self, source: DocumentSource, chunker: ChunkingStrategy, retriever: Retriever):
        self._source = source
        self._chunker = chunker
        self._retriever = retriever

    async def __call__(self) -> IngestResult:
        documents = self._source.load()
        chunks = chunk_documents(documents, self._chunker)
        await self._retriever.index(chunks)
        return IngestResult(documents=len(documents), chunks=len(chunks))
