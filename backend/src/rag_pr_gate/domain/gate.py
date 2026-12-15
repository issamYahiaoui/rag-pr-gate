"""Compare an eval report against the base branch and decide whether the gate passes."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from rag_pr_gate.domain.bootstrap import (
    DEFAULT_RESAMPLES,
    Interval,
    bootstrap_mean,
    paired_differences,
)
from rag_pr_gate.domain.case_changes import CaseChange, CaseScores, case_changes
from rag_pr_gate.domain.evaluation import METRICS

LABELS = {
    "recall_at_k": "Recall@k",
    "mrr": "MRR",
    "citation_correctness": "Citation correctness",
    "faithfulness": "Faithfulness",
}

RETRIEVER_LABELS = {"handrolled": "Hand-rolled hybrid", "llamaindex": "LlamaIndex"}

__all__ = [
    "LABELS",
    "RETRIEVER_LABELS",
    "CaseScores",
    "GateResult",
    "MetricDelta",
    "RetrieverGate",
    "compare",
    "render_comment",
    "render_markdown",
]


@dataclass(frozen=True, slots=True)
class MetricDelta:
    metric: str
    base: float | None
    head: float
    threshold: float
    interval: Interval | None = None
    """95% bootstrap interval of the delta, or of the head value when there is no base."""

    @property
    def delta(self) -> float | None:
        return None if self.base is None else round(self.head - self.base, 4)

    @property
    def failed(self) -> bool:
        return self.delta is not None and self.delta < -self.threshold

    @property
    def within_noise(self) -> bool:
        """A drop whose interval still contains zero: resampling the cases can erase it."""
        return (
            self.delta is not None
            and self.delta < 0
            and self.interval is not None
            and self.interval.contains(0.0)
        )


@dataclass(frozen=True, slots=True)
class GateResult:
    deltas: tuple[MetricDelta, ...]
    changed_cases: tuple[tuple[str, str], ...]
    paired_cases: int = 0
    """Cases the intervals were resampled from; 0 when no per-case scores were given."""
    case_changes: tuple[CaseChange, ...] = ()
    """Every case whose scores moved, with its question; empty without per-case scores."""

    @property
    def passed(self) -> bool:
        return not any(d.failed for d in self.deltas)


@dataclass(frozen=True, slots=True)
class RetrieverGate:
    """One retriever's gate result, with the size of the eval it came from."""

    retriever: str
    result: GateResult
    k: int
    cases: int

    @property
    def label(self) -> str:
        return RETRIEVER_LABELS.get(self.retriever, self.retriever)


def compare(
    base: dict[str, float] | None,
    head: dict[str, float],
    threshold: float,
    base_cases: dict[str, float] | None = None,
    head_cases: dict[str, float] | None = None,
    *,
    base_scores: CaseScores | None = None,
    head_scores: CaseScores | None = None,
    questions: dict[str, str] | None = None,
) -> GateResult:
    """`*_cases` map case id to recall@k so the comment can list cases that flipped.

    `*_scores` hold every metric per case; with them each delta gets a paired bootstrap
    interval, without a base the head value gets a plain one, and with both the comment lists
    every case that changed, with its question from `questions` (case id to question).
    """
    deltas = tuple(
        MetricDelta(
            m,
            None if base is None else base.get(m),
            head[m],
            threshold,
            _interval(m, base_scores if base is not None else None, head_scores),
        )
        for m in METRICS
    )
    changed: list[tuple[str, str]] = []
    if base_cases is not None and head_cases is not None:
        for cid in sorted(set(base_cases) & set(head_cases)):
            before, after = base_cases[cid], head_cases[cid]
            if before != after:
                changed.append((cid, "found" if after > before else "lost"))
    detail = (
        case_changes(base_scores, head_scores, questions)
        if base is not None and base_scores is not None and head_scores is not None
        else ()
    )
    return GateResult(deltas, tuple(changed), _paired_count(base, base_scores, head_scores), detail)


def _metric_column(metric: str, scores: CaseScores) -> dict[str, float]:
    return {cid: values[metric] for cid, values in scores.items() if metric in values}


def _interval(metric: str, base: CaseScores | None, head: CaseScores | None) -> Interval | None:
    if head is None:
        return None
    head_column = _metric_column(metric, head)
    if base is None:
        return bootstrap_mean(list(head_column.values()))
    return bootstrap_mean(paired_differences(_metric_column(metric, base), head_column))


def _paired_count(
    base: dict[str, float] | None, base_scores: CaseScores | None, head_scores: CaseScores | None
) -> int:
    if head_scores is None:
        return 0
    if base is None:
        return len(head_scores)
    return 0 if base_scores is None else len(set(base_scores) & set(head_scores))


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _fmt_delta(d: MetricDelta) -> str:
    if d.delta is None:
        return "new"
    mark = " ❌" if d.failed else ""
    return f"{d.delta:+.3f}{mark}"


def _fmt_interval(d: MetricDelta) -> str:
    if d.interval is None:
        return "n/a"
    signed = d.base is not None
    low, high = (
        (f"{d.interval.low:+.3f}", f"{d.interval.high:+.3f}")
        if signed
        else (f"{d.interval.low:.3f}", f"{d.interval.high:.3f}")
    )
    note = ", inside the noise" if d.within_noise else ""
    return f"[{low}, {high}]{note}"


def _interval_note(result: GateResult) -> list[str]:
    if not result.paired_cases:
        return []
    paired = any(d.base is not None for d in result.deltas)
    what = "the delta, resampling the per-case difference" if paired else "each value"
    return [
        "",
        f"95% CI: bootstrap interval of {what} over {result.paired_cases} cases "
        f"({DEFAULT_RESAMPLES} seeded resamples, percentile method). "
        "A drop whose interval contains 0 is inside the noise: drawing a different set of "
        "questions could erase it. The threshold still decides the gate.",
    ]


def render_markdown(result: GateResult, k: int, cases: int, commit: str = "") -> str:
    """The comment for a single retriever."""
    return render_comment([RetrieverGate("", result, k, cases)], commit)


def render_comment(gates: Sequence[RetrieverGate], commit: str = "") -> str:
    """One sticky comment for every gated retriever: a table each, failing if any one fails.

    With a single retriever the comment has no per-retriever headings.
    """
    if not gates:
        raise ValueError("render_comment needs at least one retriever")
    verdict = "passed" if all(g.result.passed for g in gates) else "failed"
    sizes = {(g.cases, g.k) for g in gates}
    lines = ["<!-- rag-pr-gate -->", f"### Retrieval gate {verdict}", ""]
    summary = f"{gates[0].cases} eval cases, k={gates[0].k}" if len(sizes) == 1 else ""
    if len(gates) > 1:
        names = ", ".join(g.label for g in gates)
        summary = f"{summary}, " if summary else ""
        summary += f"{len(gates)} retrievers ({names})"
    lines.append(summary + (f", commit `{commit[:7]}`" if commit else "") + ".")
    for gate in gates:
        if len(gates) > 1:
            lines += ["", f"#### {gate.label}: {'passed' if gate.result.passed else 'failed'}"]
            if len(sizes) > 1:
                lines += ["", f"{gate.cases} eval cases, k={gate.k}."]
        lines += ["", *_metric_table(gate.result)]
        if gate.result.case_changes:
            lines += _case_table(gate.result.case_changes, gate.k)
        elif gate.result.changed_cases:
            lines += ["", "<details><summary>Cases whose recall changed</summary>", ""]
            lines += [f"- `{cid}`: {change}" for cid, change in gate.result.changed_cases]
            lines += ["", "</details>"]
    threshold = gates[0].result.deltas[0].threshold if gates[0].result.deltas else 0.0
    scope = "any metric of any retriever" if len(gates) > 1 else "any metric"
    lines += ["", f"A drop of more than {threshold:.3f} in {scope} fails the gate."]
    lines += _interval_note(
        next((g.result for g in gates if g.result.paired_cases), gates[0].result)
    )
    return "\n".join(lines) + "\n"


def _metric_table(result: GateResult) -> list[str]:
    return [
        "| Metric | main | this PR | Δ | 95% CI |",
        "|---|---:|---:|---:|---:|",
        *(
            f"| {LABELS[d.metric]} | {_fmt(d.base)} | {_fmt(d.head)} | {_fmt_delta(d)} "
            f"| {_fmt_interval(d)} |"
            for d in result.deltas
        ),
    ]


def _fmt_rank(rank: int | None, k: int) -> str:
    return f"not in top {k}" if rank is None else str(rank)


def _cell(text: str) -> str:
    """Keep a question on one table row: no pipes or line breaks."""
    return " ".join(text.split()).replace("|", "\\|")


def _case_table(changes: tuple[CaseChange, ...], k: int) -> list[str]:
    worse = sum(c.direction == "worse" for c in changes)
    better = sum(c.direction == "better" for c in changes)
    mixed = len(changes) - worse - better
    counts = f"{worse} worse, {better} better" + (f", {mixed} mixed" if mixed else "")
    lines = [
        "",
        f"<details><summary>{len(changes)} cases changed ({counts})</summary>",
        "",
        "Evidence rank is the position of the first retrieved passage that covers the case's "
        "evidence.",
        "",
        "| Case | Question | Evidence rank, main → this PR | What changed |",
        "|---|---|---|---|",
    ]
    for c in changes:
        rank = f"{_fmt_rank(c.rank_before, k)} → {_fmt_rank(c.rank_after, k)}"
        notes = ", ".join(c.notes()) or "rank only"
        lines.append(f"| `{c.case_id}` {c.direction} | {_cell(c.question)} | {rank} | {notes} |")
    return [*lines, "", "</details>"]
