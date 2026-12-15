from rag_pr_gate.domain.evaluation import METRICS
from rag_pr_gate.domain.gate import (
    CaseScores,
    GateResult,
    RetrieverGate,
    compare,
    render_comment,
    render_markdown,
)

BASE = {"recall_at_k": 0.8, "mrr": 0.6, "citation_correctness": 0.7, "faithfulness": 0.9}


def test_gate_passes_within_threshold() -> None:
    head = BASE | {"recall_at_k": 0.79}
    assert compare(BASE, head, 0.02).passed


def test_gate_fails_on_a_drop_beyond_threshold() -> None:
    head = BASE | {"citation_correctness": 0.6}
    result = compare(BASE, head, 0.02)
    assert not result.passed
    assert [d.metric for d in result.deltas if d.failed] == ["citation_correctness"]


def test_first_run_without_base_passes() -> None:
    result = compare(None, BASE, 0.02)
    assert result.passed
    assert all(d.delta is None for d in result.deltas)


def test_markdown_lists_deltas_and_flipped_cases() -> None:
    result = compare(
        BASE, BASE | {"mrr": 0.5}, 0.02, {"q1": 1.0, "q2": 0.0}, {"q1": 0.0, "q2": 1.0}
    )
    text = render_markdown(result, k=5, cases=2, commit="abcdef123")
    assert "### Retrieval gate failed" in text
    assert "| MRR | 0.600 | 0.500 | -0.100 ❌ |" in text
    assert "`q1`: lost" in text
    assert "`q2`: found" in text
    assert "`abcdef1`" in text


def _scores(recall: list[float]) -> CaseScores:
    """50-case scores where only recall varies; the other metrics are a constant 1.0."""
    return {
        f"q{i:02d}": dict.fromkeys(METRICS, 1.0) | {"recall_at_k": r}
        for i, r in enumerate(recall, start=1)
    }


def _summary(scores: CaseScores) -> dict[str, float]:
    return {m: round(sum(s[m] for s in scores.values()) / len(scores), 4) for m in METRICS}


def _recall(scores: CaseScores) -> dict[str, float]:
    return {cid: s["recall_at_k"] for cid, s in scores.items()}


def _gate(base: CaseScores, head: CaseScores, threshold: float = 0.02) -> GateResult:
    return compare(
        _summary(base),
        _summary(head),
        threshold,
        _recall(base),
        _recall(head),
        base_scores=base,
        head_scores=head,
    )


def test_one_flipped_case_is_a_drop_inside_the_noise() -> None:
    base = _scores([1.0] * 48 + [0.0] * 2)
    head = _scores([1.0] * 47 + [0.0] * 3)
    result = _gate(base, head, threshold=0.01)
    recall = result.deltas[0]
    assert recall.delta == -0.02
    assert recall.interval is not None
    assert recall.interval.contains(0.0)
    assert recall.within_noise
    assert recall.failed, "the threshold still decides the gate"
    text = render_markdown(result, k=5, cases=50)
    assert "| Recall@k | 0.960 | 0.940 | -0.020 ❌ |" in text
    assert "inside the noise" in text
    assert "over 50 cases" in text


def test_a_broad_drop_is_outside_the_noise() -> None:
    base = _scores([1.0] * 50)
    head = _scores([1.0] * 35 + [0.0] * 15)
    recall = _gate(base, head).deltas[0]
    assert recall.interval is not None
    assert recall.interval.high < 0
    assert not recall.within_noise
    assert recall.failed


def test_unchanged_metrics_get_a_zero_interval() -> None:
    base = _scores([1.0] * 45 + [0.0] * 5)
    result = _gate(base, base)
    assert all(d.interval is not None and d.interval.contains(0.0) for d in result.deltas)
    assert not any(d.within_noise for d in result.deltas)
    assert "[+0.000, +0.000]" in render_markdown(result, k=5, cases=50)


def test_without_a_base_the_interval_is_of_the_head_value() -> None:
    head = _scores([1.0] * 45 + [0.0] * 5)
    result = compare(None, _summary(head), 0.02, None, _recall(head), head_scores=head)
    recall = result.deltas[0]
    assert recall.interval is not None
    assert recall.interval.low < 0.9 < recall.interval.high
    assert result.paired_cases == 50
    assert "bootstrap interval of each value" in render_markdown(result, k=5, cases=50)


def test_without_per_case_scores_the_interval_is_not_shown() -> None:
    text = render_markdown(compare(BASE, BASE, 0.02), k=5, cases=2)
    assert "| n/a |" in text
    assert "95% CI:" not in text


def _two_retrievers(llamaindex_head: dict[str, float]) -> list[RetrieverGate]:
    return [
        RetrieverGate("handrolled", compare(BASE, BASE, 0.02), k=5, cases=50),
        RetrieverGate("llamaindex", compare(BASE, llamaindex_head, 0.02), k=5, cases=50),
    ]


def test_comment_has_one_table_per_retriever() -> None:
    text = render_comment(_two_retrievers(BASE))
    assert "### Retrieval gate passed" in text
    assert "50 eval cases, k=5, 2 retrievers (Hand-rolled hybrid, LlamaIndex)." in text
    assert "#### Hand-rolled hybrid: passed" in text
    assert "#### LlamaIndex: passed" in text
    assert text.count("| Metric | main | this PR | Δ | 95% CI |") == 2
    assert text.index("#### Hand-rolled hybrid") < text.index("#### LlamaIndex")
    assert "in any metric of any retriever fails the gate" in text


def test_one_retriever_dropping_fails_the_whole_comment() -> None:
    text = render_comment(_two_retrievers(BASE | {"mrr": 0.5}))
    assert "### Retrieval gate failed" in text
    assert "#### Hand-rolled hybrid: passed" in text
    assert "#### LlamaIndex: failed" in text
    llamaindex = text[text.index("#### LlamaIndex") :]
    assert "| MRR | 0.600 | 0.500 | -0.100 ❌ |" in llamaindex
    assert "❌" not in text[: text.index("#### LlamaIndex")]


def test_retrievers_with_different_eval_sizes_state_each_size() -> None:
    gates = [
        RetrieverGate("handrolled", compare(BASE, BASE, 0.02), k=5, cases=50),
        RetrieverGate("llamaindex", compare(BASE, BASE, 0.02), k=3, cases=50),
    ]
    text = render_comment(gates)
    assert "50 eval cases, k=5." in text
    assert "50 eval cases, k=3." in text


def test_a_single_retriever_comment_has_no_retriever_headings() -> None:
    gate = RetrieverGate("handrolled", compare(BASE, BASE, 0.02), k=5, cases=50)
    text = render_comment([gate])
    assert "####" not in text
    assert text == render_markdown(gate.result, k=5, cases=50)
