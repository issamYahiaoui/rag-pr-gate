from rag_pr_gate.domain.case_changes import CaseChange, case_changes, evidence_rank
from rag_pr_gate.domain.evaluation import METRICS
from rag_pr_gate.domain.gate import compare, render_markdown

HIT = {"recall_at_k": 1.0, "mrr": 1.0, "citation_correctness": 1.0, "faithfulness": 1.0}


def _summary(scores: dict[str, dict[str, float]]) -> dict[str, float]:
    return {m: round(sum(s[m] for s in scores.values()) / len(scores), 4) for m in METRICS}


def test_rank_is_read_back_from_the_reciprocal_rank() -> None:
    assert evidence_rank(1.0) == 1
    assert evidence_rank(1 / 3) == 3
    assert evidence_rank(0.0) is None


def test_only_cases_whose_scores_moved_are_listed_regressions_first() -> None:
    base = {"q01": HIT, "q02": HIT | {"mrr": 0.5}, "q03": HIT, "q04": HIT}
    head = {
        "q01": HIT,
        "q02": HIT,
        "q03": HIT | {"recall_at_k": 0.0, "mrr": 0.0, "citation_correctness": 0.0},
        "q04": HIT | {"mrr": 0.5, "faithfulness": 1.0},
    }
    changes = case_changes(base, head, {"q03": "How do I stream?"})
    assert [(c.case_id, c.direction) for c in changes] == [
        ("q03", "worse"),
        ("q04", "worse"),
        ("q02", "better"),
    ]
    lost = changes[0]
    assert lost.question == "How do I stream?"
    assert (lost.rank_before, lost.rank_after) == (1, None)
    assert lost.notes() == ["evidence lost", "citations now wrong"]
    assert (changes[1].rank_before, changes[1].rank_after) == (1, 2)
    assert changes[1].notes() == []


def test_a_case_that_gains_and_loses_is_mixed() -> None:
    change = CaseChange("q01", "", HIT | {"mrr": 0.5}, HIT | {"citation_correctness": 0.0})
    assert change.direction == "mixed"
    assert change.notes() == ["citations now wrong"]


def test_cases_missing_from_one_report_are_skipped() -> None:
    assert case_changes({"q01": HIT}, {"q02": HIT | {"mrr": 0.0}}) == ()


def test_comment_lists_each_changed_case_with_its_question_and_ranks() -> None:
    base = {"q01": HIT, "q02": HIT | {"mrr": 1 / 3}, "q03": HIT}
    head = {
        "q01": HIT | {"recall_at_k": 0.0, "mrr": 0.0},
        "q02": HIT,
        "q03": HIT,
    }
    result = compare(
        _summary(base),
        _summary(head),
        0.02,
        base_scores=base,
        head_scores=head,
        questions={"q01": "Can I set a timeout | per request?", "q02": "How do I retry?"},
    )
    text = render_markdown(result, k=5, cases=3)
    assert "2 cases changed (1 worse, 1 better)" in text
    assert "| `q01` worse | Can I set a timeout \\| per request? | 1 → not in top 5 " in text
    assert "| evidence lost |" in text
    assert "| `q02` better | How do I retry? | 3 → 1 | rank only |" in text
    assert "q03" not in text
    assert text.index("`q01`") < text.index("`q02`")


def test_no_case_table_without_a_base() -> None:
    head = {"q01": HIT}
    result = compare(None, _summary(head), 0.02, head_scores=head, questions={"q01": "Why?"})
    assert result.case_changes == ()
    assert "cases changed" not in render_markdown(result, k=5, cases=1)
