from rag_pr_gate.domain.gate import compare, render_markdown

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
