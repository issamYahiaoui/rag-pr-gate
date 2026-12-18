"""A deterministic judge that answers two questions about a run from the eval set's evidence.

trajassert's `fact()` checks ask a judge yes/no questions about a trajectory and decide pass or
fail in code. This judge reads the passages `search_docs` returned and the citations in the
final answer, and scores them with the same span-based relevance as `gate eval`, so the facts
agree with recall@k and citation correctness on the same run. No model is called.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from trajassert import Trajectory
from trajassert.domain.facts import Fact, Question

from rag_pr_gate.adapters.rag_agent import SEARCH_TOOL, Passage
from rag_pr_gate.domain.citations import parse_citations
from rag_pr_gate.domain.evaluation import EvidenceSpan, citation_correctness, is_relevant
from rag_pr_gate.domain.models import Answer, Chunk

RETRIEVED = Question("retrieved_evidence", "Did search_docs return a passage with the evidence?")
CITED = Question("cited_evidence", "Does every citation point at a passage with the evidence?")


class EvidenceJudge:
    def __init__(self, lookup: Callable[[str], Chunk | None], span: EvidenceSpan) -> None:
        self._lookup = lookup  # chunk id -> indexed chunk with its offsets
        self._span = span

    def extract(self, trajectory: Trajectory, questions: Sequence[Question]) -> list[Fact]:
        step = next((s for s in trajectory.steps if s.name == SEARCH_TOOL), None)
        chunks = self._chunks(step.result if step else None)
        index = step.index if step else None
        answer_text = trajectory.final_answer or ""
        answer = Answer(answer_text, chunks, parse_citations(answer_text, chunks))
        values = {
            RETRIEVED.key: any(is_relevant(c, self._span) for c in chunks),
            CITED.key: citation_correctness(answer, self._span) == 1.0,
        }
        return [Fact(q.key, values[q.key], evidence_step=index) for q in questions]

    def _chunks(self, result: object) -> tuple[Chunk, ...]:
        """The returned passages as chunks with their offsets, in the order the model saw them."""
        if not isinstance(result, list):
            return ()
        passages = [Passage.model_validate(item) for item in result]  # pyright: ignore[reportUnknownVariableType]
        return tuple(
            self._lookup(p.chunk_id) or Chunk(p.chunk_id, p.doc_id, p.text, 0, 0, p.heading)
            for p in passages
        )
