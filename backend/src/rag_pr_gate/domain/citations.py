"""Parse `[n]` citation markers and resolve them to passages."""

import re

from rag_pr_gate.domain.models import Chunk, Citation

_MARKER = re.compile(r"\[(\d+)\]")


def parse_citations(text: str, passages: tuple[Chunk, ...]) -> tuple[Citation, ...]:
    """Markers are 1-based positions in `passages`. Unknown markers are dropped."""
    seen: list[Citation] = []
    for match in _MARKER.finditer(text):
        n = int(match.group(1))
        if 1 <= n <= len(passages) and all(c.marker != n for c in seen):
            seen.append(Citation(marker=n, chunk_id=passages[n - 1].chunk_id))
    return tuple(seen)
