import pytest

from rag_pr_gate.domain.citations import parse_citations
from rag_pr_gate.domain.evaluation import (
    CaseResult,
    EvalCase,
    EvidenceNotFoundError,
    citation_correctness,
    is_relevant,
    locate_evidence,
    recall_at_k,
    reciprocal_rank,
    summarise,
)
from rag_pr_gate.domain.models import Answer, Chunk, Document

TEXT = "Intro paragraph. The default timeout is five seconds. Outro."
DOC = Document("t.md", "T", TEXT)
CASE = EvalCase(
    "q01", "What is the default timeout?", "5s", "t.md", "The default timeout is five seconds."
)


def at(cid: str, start: int, end: int, doc: str = "t.md") -> Chunk:
    return Chunk(cid, doc, TEXT[start:end], start, end)


def test_locate_evidence_and_relevance() -> None:
    span = locate_evidence(CASE, {"t.md": DOC})
    assert TEXT[span.start : span.end] == CASE.evidence
    assert is_relevant(at("x", 0, 40), span)
    assert not is_relevant(at("y", 0, 20), span)
    assert not is_relevant(at("z", 0, 60, doc="other.md"), span)


def test_missing_evidence_is_an_error() -> None:
    bad = EvalCase("q02", "q", "a", "t.md", "not in the text at all")
    with pytest.raises(EvidenceNotFoundError):
        locate_evidence(bad, {"t.md": DOC})


def test_recall_and_reciprocal_rank() -> None:
    span = locate_evidence(CASE, {"t.md": DOC})
    ranked = [at("a", 0, 16), at("b", 17, 53)]
    assert recall_at_k(ranked, span, 1) == 0.0
    assert recall_at_k(ranked, span, 2) == 1.0
    assert reciprocal_rank(ranked, span) == 0.5


def test_citation_correctness_requires_every_citation_to_hit() -> None:
    span = locate_evidence(CASE, {"t.md": DOC})
    good, bad = at("b", 17, 53), at("a", 0, 16)
    passages = (good, bad)
    assert (
        citation_correctness(Answer("x [1]", passages, parse_citations("x [1]", passages)), span)
        == 1.0
    )
    assert (
        citation_correctness(
            Answer("x [1][2]", passages, parse_citations("x [1][2]", passages)), span
        )
        == 0.0
    )
    assert citation_correctness(Answer("x", passages), span) == 0.0


def test_parse_citations_ignores_unknown_and_duplicate_markers() -> None:
    passages = (at("a", 0, 5), at("b", 5, 10))
    cites = parse_citations("one [2] two [2] three [7] four [1]", passages)
    assert [(c.marker, c.chunk_id) for c in cites] == [(2, "b"), (1, "a")]


def test_summarise() -> None:
    r = CaseResult("q", 1.0, 0.5, 1.0, 0.0, (), ())
    s = CaseResult("p", 0.0, 0.0, 0.0, 1.0, (), ())
    assert summarise([r, s]) == {
        "recall_at_k": 0.5,
        "mrr": 0.25,
        "citation_correctness": 0.5,
        "faithfulness": 0.5,
    }
    assert summarise([])["mrr"] == 0.0
