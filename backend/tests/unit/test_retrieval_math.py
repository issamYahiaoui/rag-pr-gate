from rag_pr_gate.domain.bm25 import BM25Index
from rag_pr_gate.domain.fusion import reciprocal_rank_fusion
from rag_pr_gate.domain.models import Chunk, ScoredChunk
from rag_pr_gate.domain.text import split_sentences, tokenize


def chunk(cid: str, text: str) -> Chunk:
    return Chunk(cid, "d.md", text, 0, len(text))


def test_tokenize_drops_stopwords_and_case() -> None:
    assert tokenize("How do I set The Timeout?") == ["set", "timeout"]


def test_split_sentences() -> None:
    assert split_sentences("One. Two!\n\nThree") == ["One.", "Two!", "Three"]


def test_bm25_ranks_the_matching_chunk_first() -> None:
    index = BM25Index([chunk("a", "proxies and proxy routing"), chunk("b", "timeouts on clients")])
    results = index.search("client timeout settings", 5)
    assert [r.chunk.chunk_id for r in results] == ["b"]


def test_bm25_on_empty_index() -> None:
    assert BM25Index([]).search("anything", 3) == []


def test_rrf_rewards_agreement() -> None:
    a, b, c = chunk("a", "a"), chunk("b", "b"), chunk("c", "c")
    fused = reciprocal_rank_fusion(
        [[ScoredChunk(a, 1), ScoredChunk(b, 0.5)], [ScoredChunk(b, 9), ScoredChunk(c, 1)]], k=3
    )
    assert [f.chunk.chunk_id for f in fused] == ["b", "a", "c"]
