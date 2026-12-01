"""Use case: run the eval set through a retriever and an answerer and score it."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass

from rag_pr_gate.application.ports import Answerer, Judge, Retriever
from rag_pr_gate.domain.evaluation import (
    CaseResult,
    EvalCase,
    citation_correctness,
    locate_evidence,
    recall_at_k,
    reciprocal_rank,
    summarise,
)
from rag_pr_gate.domain.models import Document


@dataclass(frozen=True, slots=True)
class EvalReport:
    retriever: str
    k: int
    metrics: dict[str, float]
    cases: list[CaseResult]
    duration_s: float

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": "1",
            "retriever": self.retriever,
            "k": self.k,
            "metrics": self.metrics,
            "duration_s": round(self.duration_s, 3),
            "cases": [asdict(c) for c in self.cases],
        }


class RunEval:
    def __init__(self, retriever: Retriever, answerer: Answerer, judge: Judge, k: int) -> None:
        self._retriever = retriever
        self._answerer = answerer
        self._judge = judge
        self._k = k

    async def _run_case(self, case: EvalCase, documents: dict[str, Document]) -> CaseResult:
        span = locate_evidence(case, documents)
        ranked = [s.chunk for s in await self._retriever.retrieve(case.question, self._k)]
        answer = await self._answerer.answer(case.question)
        return CaseResult(
            case_id=case.case_id,
            recall_at_k=recall_at_k(ranked, span, self._k),
            reciprocal_rank=reciprocal_rank(ranked, span),
            citation_correctness=citation_correctness(answer, span),
            faithfulness=await self._judge.faithfulness(case.question, answer),
            retrieved=tuple(c.chunk_id for c in ranked),
            cited=tuple(c.chunk_id for c in answer.cited_chunks),
        )

    async def __call__(self, cases: list[EvalCase], documents: list[Document]) -> EvalReport:
        by_id = {d.doc_id: d for d in documents}
        started = time.perf_counter()
        results = [await self._run_case(case, by_id) for case in cases]
        return EvalReport(
            retriever=self._retriever.name,
            k=self._k,
            metrics=summarise(results),
            cases=results,
            duration_s=time.perf_counter() - started,
        )
