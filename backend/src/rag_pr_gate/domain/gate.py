"""Compare an eval report against the base branch and decide whether the gate passes."""

from __future__ import annotations

from dataclasses import dataclass

from rag_pr_gate.domain.evaluation import METRICS

LABELS = {
    "recall_at_k": "Recall@k",
    "mrr": "MRR",
    "citation_correctness": "Citation correctness",
    "faithfulness": "Faithfulness",
}


@dataclass(frozen=True, slots=True)
class MetricDelta:
    metric: str
    base: float | None
    head: float
    threshold: float

    @property
    def delta(self) -> float | None:
        return None if self.base is None else round(self.head - self.base, 4)

    @property
    def failed(self) -> bool:
        return self.delta is not None and self.delta < -self.threshold


@dataclass(frozen=True, slots=True)
class GateResult:
    deltas: tuple[MetricDelta, ...]
    changed_cases: tuple[tuple[str, str], ...]

    @property
    def passed(self) -> bool:
        return not any(d.failed for d in self.deltas)


def compare(
    base: dict[str, float] | None,
    head: dict[str, float],
    threshold: float,
    base_cases: dict[str, float] | None = None,
    head_cases: dict[str, float] | None = None,
) -> GateResult:
    """`*_cases` map case id to recall@k so the comment can list cases that flipped."""
    deltas = tuple(
        MetricDelta(m, None if base is None else base.get(m), head[m], threshold) for m in METRICS
    )
    changed: list[tuple[str, str]] = []
    if base_cases is not None and head_cases is not None:
        for cid in sorted(set(base_cases) & set(head_cases)):
            before, after = base_cases[cid], head_cases[cid]
            if before != after:
                changed.append((cid, "found" if after > before else "lost"))
    return GateResult(deltas, tuple(changed))


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _fmt_delta(d: MetricDelta) -> str:
    if d.delta is None:
        return "new"
    mark = " ❌" if d.failed else ""
    return f"{d.delta:+.3f}{mark}"


def render_markdown(result: GateResult, k: int, cases: int, commit: str = "") -> str:
    verdict = "passed" if result.passed else "failed"
    lines = [
        "<!-- rag-pr-gate -->",
        f"### Retrieval gate {verdict}",
        "",
        f"{cases} eval cases, k={k}" + (f", commit `{commit[:7]}`" if commit else "") + ".",
        "",
        "| Metric | main | this PR | Δ |",
        "|---|---:|---:|---:|",
    ]
    lines += [
        f"| {LABELS[d.metric]} | {_fmt(d.base)} | {_fmt(d.head)} | {_fmt_delta(d)} |"
        for d in result.deltas
    ]
    threshold = result.deltas[0].threshold if result.deltas else 0.0
    lines += ["", f"A drop of more than {threshold:.3f} in any metric fails the gate."]
    if result.changed_cases:
        lines += ["", "<details><summary>Cases whose recall changed</summary>", ""]
        lines += [f"- `{cid}`: {change}" for cid, change in result.changed_cases]
        lines += ["", "</details>"]
    return "\n".join(lines) + "\n"
