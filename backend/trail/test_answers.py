"""What the answering agent did for each eval case, scored by trajassert.

Each case runs the same agent the chat endpoint serves, once per retriever, and checks four
things about the run: it searched once, with the user's question, got a passage holding the
evidence back, and cited only passages that hold it. The suite score (share of checks passed)
is what the gate workflow compares with the base branch.
"""

from __future__ import annotations

import pytest
from trajassert import load_pydantic_ai
from trajassert.pytest_plugin import AgentRun

from rag_pr_gate.adapters.eval_files import load_cases
from rag_pr_gate.adapters.rag_agent import SEARCH_TOOL
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.evaluation import EvalCase, locate_evidence
from trail.conftest import RETRIEVERS, Gate
from trail.evidence_judge import CITED, RETRIEVED, EvidenceJudge

CASES = load_cases(Settings().eval_file)


@pytest.mark.parametrize("retriever", RETRIEVERS)
@pytest.mark.parametrize("case", CASES, ids=[c.case_id for c in CASES])
def test_answer(agent_run: AgentRun, gate: Gate, retriever: str, case: EvalCase) -> None:
    indexed = gate.indexed[retriever]
    result = gate.runner.run(indexed.container.agent.run(case.question))
    trajectory = load_pydantic_ai(
        result.all_messages_json(), task_id=case.case_id, run_id=f"{retriever}-{case.case_id}"
    )
    span = locate_evidence(case, indexed.documents)
    (
        agent_run(trajectory, judge=EvidenceJudge(indexed.container.retriever.get, span))
        .called(SEARCH_TOOL, times=1)
        .tool_args(SEARCH_TOOL, where={"query": case.question})
        .fact(RETRIEVED.key, RETRIEVED.text)
        .fact(CITED.key, CITED.text)
    )
