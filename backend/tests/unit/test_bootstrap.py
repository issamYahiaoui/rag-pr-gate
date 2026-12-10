import pytest

from rag_pr_gate.domain.bootstrap import Interval, bootstrap_mean, paired_differences


def test_interval_is_deterministic_for_the_same_input() -> None:
    values = [1.0] * 45 + [0.0] * 5
    assert bootstrap_mean(values) == bootstrap_mean(values)


def test_interval_brackets_the_mean() -> None:
    values = [1.0] * 45 + [0.0] * 5
    interval = bootstrap_mean(values)
    assert interval is not None
    assert interval.low < 0.9 < interval.high
    assert interval.low >= 0.0
    assert interval.high <= 1.0


def test_constant_values_give_a_zero_width_interval() -> None:
    assert bootstrap_mean([1.0] * 50) == Interval(1.0, 1.0)


def test_empty_values_give_no_interval() -> None:
    assert bootstrap_mean([]) is None


def test_more_cases_give_a_narrower_interval() -> None:
    small = bootstrap_mean([1.0, 0.0] * 10)
    large = bootstrap_mean([1.0, 0.0] * 200)
    assert small is not None
    assert large is not None
    assert (large.high - large.low) < (small.high - small.low)


def test_invalid_confidence_is_rejected() -> None:
    with pytest.raises(ValueError, match="confidence"):
        bootstrap_mean([1.0], confidence=1.0)


def test_paired_differences_use_only_shared_cases_in_id_order() -> None:
    base = {"q01": 1.0, "q02": 0.0, "q03": 1.0}
    head = {"q02": 1.0, "q01": 0.0, "q04": 1.0}
    assert paired_differences(base, head) == [-1.0, 1.0]
