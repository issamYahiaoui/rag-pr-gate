"""Eval cases, relevance, and the retrieval and citation metrics.

Relevance is defined on character spans, not chunk ids, so the eval set survives any change
of chunking strategy: a chunk is relevant when it covers enough of the case's evidence span.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import fmean

from rag_pr_gate.domain.models import Answer, Chunk, Document


@dataclass(frozen=True, slots=True)
class EvalCase:
    case_id: str
    question: str
    answer: str
    doc_id: str
    evidence: str


@dataclass(frozen=True, slots=True)
class EvidenceSpan:
    doc_id: str
    start: int
    end: int


class EvidenceNotFoundError(ValueError):
    """The eval case quotes text that is not in its source document."""


def locate_evidence(case: EvalCase, documents: dict[str, Document]) -> EvidenceSpan:
    doc = documents.get(case.doc_id)
    if doc is None:
        raise EvidenceNotFoundError(f"{case.case_id}: unknown document {case.doc_id}")
    start = doc.text.find(case.evidence)
    if start < 0:
        raise EvidenceNotFoundError(f"{case.case_id}: evidence not found in {case.doc_id}")
    return EvidenceSpan(case.doc_id, start, start + len(case.evidence))


def is_relevant(chunk: Chunk, span: EvidenceSpan, min_share: float = 0.5) -> bool:
    """True when the chunk covers at least `min_share` of the evidence span."""
    if chunk.doc_id != span.doc_id:
        return False
    overlap = min(chunk.end, span.end) - max(chunk.start, span.start)
    return overlap > 0 and overlap >= min_share * (span.end - span.start)


def recall_at_k(ranked: list[Chunk], span: EvidenceSpan, k: int) -> float:
    return 1.0 if any(is_relevant(c, span) for c in ranked[:k]) else 0.0


def reciprocal_rank(ranked: list[Chunk], span: EvidenceSpan) -> float:
    for rank, chunk in enumerate(ranked, start=1):
        if is_relevant(chunk, span):
            return 1.0 / rank
    return 0.0


def citation_correctness(answer: Answer, span: EvidenceSpan) -> float:
    """1.0 when at least one citation exists and every citation points at the evidence."""
    cited = answer.cited_chunks
    if not cited:
        return 0.0
    return 1.0 if all(is_relevant(c, span, min_share=0.25) for c in cited) else 0.0


@dataclass(frozen=True, slots=True)
class CaseResult:
    case_id: str
    recall_at_k: float
    reciprocal_rank: float
    citation_correctness: float
    faithfulness: float
    retrieved: tuple[str, ...]
    cited: tuple[str, ...]


METRICS = ("recall_at_k", "mrr", "citation_correctness", "faithfulness")


def summarise(results: list[CaseResult]) -> dict[str, float]:
    if not results:
        return dict.fromkeys(METRICS, 0.0)
    return {
        "recall_at_k": round(fmean(r.recall_at_k for r in results), 4),
        "mrr": round(fmean(r.reciprocal_rank for r in results), 4),
        "citation_correctness": round(fmean(r.citation_correctness for r in results), 4),
        "faithfulness": round(fmean(r.faithfulness for r in results), 4),
    }
