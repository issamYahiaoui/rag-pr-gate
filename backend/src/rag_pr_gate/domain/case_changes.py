"""Which eval cases changed between two reports, and how, for the PR comment.

A summary delta says that retrieval got worse; the cases say where. A case is listed when any of
its scores moved: the evidence passage entered or left the top k, its rank moved, the answer's
citations started or stopped pointing at it, or the judge scored the answer differently.

The rank is read back from the reciprocal rank both reports already store, so a report written
by an older version of the gate can still be the base.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

CaseScores = dict[str, dict[str, float]]
"""Case id to that case's score per metric, keyed like `METRICS`."""

Direction = Literal["worse", "better", "mixed"]


def evidence_rank(reciprocal_rank: float) -> int | None:
    """1-based rank of the first relevant passage, or `None` when it is not in the top k."""
    return round(1 / reciprocal_rank) if reciprocal_rank > 0 else None


@dataclass(frozen=True, slots=True)
class CaseChange:
    case_id: str
    question: str
    base: dict[str, float]
    head: dict[str, float]

    @property
    def rank_before(self) -> int | None:
        return evidence_rank(self.base.get("mrr", 0.0))

    @property
    def rank_after(self) -> int | None:
        return evidence_rank(self.head.get("mrr", 0.0))

    def moved(self, metric: str) -> float:
        """`head - base` for one metric; 0.0 when either report lacks it."""
        if metric not in self.base or metric not in self.head:
            return 0.0
        return round(self.head[metric] - self.base[metric], 4)

    @property
    def direction(self) -> Direction:
        moves = [self.moved(m) for m in self.base]
        if all(m <= 0 for m in moves):
            return "worse"
        if all(m >= 0 for m in moves):
            return "better"
        return "mixed"

    def notes(self) -> list[str]:
        """What changed, in words: recall, citations and faithfulness (rank has its own column)."""
        notes: list[str] = []
        recall = self.moved("recall_at_k")
        if recall:
            notes.append("evidence found" if recall > 0 else "evidence lost")
        citation = self.moved("citation_correctness")
        if citation:
            notes.append("citations now correct" if citation > 0 else "citations now wrong")
        faithfulness = self.moved("faithfulness")
        if faithfulness:
            notes.append(f"faithfulness {faithfulness:+.2f}")
        return notes


_ORDER: dict[Direction, int] = {"worse": 0, "mixed": 1, "better": 2}


def case_changes(
    base: CaseScores, head: CaseScores, questions: dict[str, str] | None = None
) -> tuple[CaseChange, ...]:
    """Cases scored in both reports whose scores differ, regressions first, then by case id."""
    questions = questions or {}
    changes = [
        CaseChange(cid, questions.get(cid, ""), base[cid], head[cid])
        for cid in sorted(set(base) & set(head))
        if any(base[cid].get(m) != v for m, v in head[cid].items())
    ]
    return tuple(sorted(changes, key=lambda c: _ORDER[c.direction]))
