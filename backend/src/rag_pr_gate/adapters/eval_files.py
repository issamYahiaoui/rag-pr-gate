"""Reads the eval set and reads and writes reports, validated with Pydantic."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from rag_pr_gate.domain.evaluation import EvalCase


class EvalCaseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^q\d{2,}$")
    question: str = Field(min_length=5)
    answer: str = Field(min_length=1)
    doc_id: str
    evidence: str = Field(min_length=20)

    def to_domain(self) -> EvalCase:
        return EvalCase(self.id, self.question, self.answer, self.doc_id, self.evidence)


def load_cases(path: Path) -> list[EvalCase]:
    lines = [line for line in path.read_text().splitlines() if line.strip()]
    return [EvalCaseIn.model_validate_json(line).to_domain() for line in lines]


class CaseOut(BaseModel):
    case_id: str
    recall_at_k: float
    reciprocal_rank: float
    citation_correctness: float
    faithfulness: float

    def scores(self) -> dict[str, float]:
        """Per-case scores keyed by the summary metric they average into."""
        return {
            "recall_at_k": self.recall_at_k,
            "mrr": self.reciprocal_rank,
            "citation_correctness": self.citation_correctness,
            "faithfulness": self.faithfulness,
        }


class ReportIn(BaseModel):
    """The fields of a saved report that the gate needs."""

    schema_version: str
    retriever: str
    k: int
    metrics: dict[str, float]
    duration_s: float
    cases: list[CaseOut]

    def case_recall(self) -> dict[str, float]:
        return {c.case_id: c.recall_at_k for c in self.cases}

    def case_scores(self) -> dict[str, dict[str, float]]:
        return {c.case_id: c.scores() for c in self.cases}


def read_report(path: Path) -> ReportIn:
    return ReportIn.model_validate_json(path.read_text())


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n")
