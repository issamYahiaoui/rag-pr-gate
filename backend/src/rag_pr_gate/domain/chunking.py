"""Chunking strategies. Each one turns a document into chunks with exact character offsets."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Protocol

from rag_pr_gate.domain.models import Chunk, Document


class ChunkingStrategy(Protocol):
    name: str

    def split(self, document: Document) -> list[Chunk]: ...


def _make_chunk(doc: Document, index: int, start: int, end: int, heading: str = "") -> Chunk:
    return Chunk(
        chunk_id=f"{doc.doc_id}#{index}",
        doc_id=doc.doc_id,
        text=doc.text[start:end],
        start=start,
        end=end,
        heading=heading,
    )


def _word_window_spans(text: str, offset: int, size: int, overlap: int) -> list[tuple[int, int]]:
    """Windows of at most `size` characters that start and end on whitespace."""
    spans: list[tuple[int, int]] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", start + size // 2, end)
            end = cut if cut > start else end
        spans.append((offset + start, offset + end))
        if end >= len(text):
            break
        nxt = max(end - overlap, start + 1)
        space = text.find(" ", nxt)
        start = space + 1 if 0 <= space < end else nxt
    return spans


class FixedSizeChunker:
    """Fixed-size character windows with overlap, cut at word boundaries."""

    name = "fixed"

    def __init__(self, size: int = 800, overlap: int = 100) -> None:
        if size <= 0 or not 0 <= overlap < size:
            raise ValueError("size must be positive and overlap in [0, size)")
        self.size = size
        self.overlap = overlap

    def split(self, document: Document) -> list[Chunk]:
        spans = _word_window_spans(document.text, 0, self.size, self.overlap)
        return [
            _make_chunk(document, i, s, e)
            for i, (s, e) in enumerate(spans)
            if document.text[s:e].strip()
        ]


_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
_FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)


def _headings(text: str) -> list[tuple[int, str]]:
    """Markdown headings outside fenced code blocks (where `#` starts a comment)."""
    fences = [(m.start(), m.end()) for m in _FENCE.finditer(text)]
    return [
        (m.start(), m.group(2))
        for m in _HEADING.finditer(text)
        if not any(s <= m.start() < e for s, e in fences)
    ]


class MarkdownHeadingChunker:
    """One chunk per Markdown section; long sections fall back to word windows."""

    name = "markdown"

    def __init__(self, max_chars: int = 1200, overlap: int = 100) -> None:
        if max_chars <= 0:
            raise ValueError("max_chars must be positive")
        self.max_chars = max_chars
        self.overlap = overlap

    def _sections(self, text: str) -> list[tuple[int, int, str]]:
        marks = _headings(text)
        if not marks or marks[0][0] != 0:
            marks.insert(0, (0, ""))
        bounds = [*(m[0] for m in marks[1:]), len(text)]
        return [(start, end, heading) for (start, heading), end in zip(marks, bounds, strict=True)]

    def split(self, document: Document) -> list[Chunk]:
        chunks: list[Chunk] = []
        for start, end, heading in self._sections(document.text):
            body = document.text[start:end]
            if not body.strip():
                continue
            spans = (
                [(start, end)]
                if len(body) <= self.max_chars
                else _word_window_spans(body, start, self.max_chars, self.overlap)
            )
            for s, e in spans:
                if document.text[s:e].strip():
                    chunks.append(_make_chunk(document, len(chunks), s, e, heading))
        return chunks


CHUNKERS: dict[str, Callable[[int], ChunkingStrategy]] = {
    "fixed": lambda size: FixedSizeChunker(size=size, overlap=size // 8),
    "markdown": lambda size: MarkdownHeadingChunker(max_chars=size, overlap=size // 8),
}


def make_chunker(name: str, size: int) -> ChunkingStrategy:
    """Registry lookup so a chunking strategy is a config value."""
    try:
        return CHUNKERS[name](size)
    except KeyError as exc:
        raise ValueError(f"unknown chunker {name!r}; choose from {sorted(CHUNKERS)}") from exc
