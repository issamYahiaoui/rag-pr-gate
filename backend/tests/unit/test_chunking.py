import itertools

import pytest

from rag_pr_gate.domain.chunking import FixedSizeChunker, MarkdownHeadingChunker, make_chunker
from rag_pr_gate.domain.models import Document

DOC = Document(
    "guide.md",
    "Guide",
    "# Guide\n\nIntro text here.\n\n## Install\n\nRun pip.\n\n"
    "```python\n# not a heading\nx = 1\n```\n\n"
    "## Use\n\nCall it.\n",
)


def test_markdown_chunks_follow_headings_and_keep_offsets() -> None:
    chunks = MarkdownHeadingChunker(max_chars=500).split(DOC)
    assert [c.heading for c in chunks] == ["Guide", "Install", "Use"]
    for c in chunks:
        assert DOC.text[c.start : c.end] == c.text
    assert "# not a heading" in chunks[1].text


def test_markdown_splits_long_sections() -> None:
    long_doc = Document("l.md", "L", "## Long\n\n" + "word " * 400)
    chunks = MarkdownHeadingChunker(max_chars=300).split(long_doc)
    assert len(chunks) > 1
    assert all(len(c.text) <= 300 for c in chunks)
    assert all(c.heading == "Long" for c in chunks)


def test_fixed_windows_overlap_and_cover_the_document() -> None:
    doc = Document("f.md", "F", " ".join(f"w{i}" for i in range(500)))
    chunks = FixedSizeChunker(size=200, overlap=40).split(doc)
    assert chunks[0].start == 0
    assert chunks[-1].end == len(doc.text)
    for a, b in itertools.pairwise(chunks):
        assert b.start < a.end
        assert doc.text[b.start - 1] == " "


def test_chunk_ids_are_stable_and_unique() -> None:
    chunks = FixedSizeChunker(size=50, overlap=10).split(DOC)
    ids = [c.chunk_id for c in chunks]
    assert len(set(ids)) == len(ids)
    assert ids == [c.chunk_id for c in FixedSizeChunker(size=50, overlap=10).split(DOC)]


def test_registry_rejects_unknown_strategy() -> None:
    assert make_chunker("fixed", 400).name == "fixed"
    with pytest.raises(ValueError, match="unknown chunker"):
        make_chunker("semantic", 400)


def test_invalid_sizes_are_rejected() -> None:
    with pytest.raises(ValueError, match="size"):
        FixedSizeChunker(size=10, overlap=10)
