from typing import Any

from trajassert import Trajectory
from trajassert.domain.facts import Fact

from rag_pr_gate.domain.evaluation import EvidenceSpan
from rag_pr_gate.domain.models import Chunk
from trail.evidence_judge import CITED, RETRIEVED, EvidenceJudge

TEXT = "Intro paragraph. The default timeout is five seconds. Outro."
SPAN = EvidenceSpan("t.md", 17, 53)
CHUNKS = {
    "intro": Chunk("intro", "t.md", TEXT[0:16], 0, 16),
    "timeout": Chunk("timeout", "t.md", TEXT[17:53], 17, 53),
}


def passage(n: int, chunk_id: str) -> dict[str, Any]:
    chunk = CHUNKS[chunk_id]
    return {"n": n, "chunk_id": chunk_id, "doc_id": "t.md", "heading": "", "text": chunk.text}


def run(answer: str, returned: list[dict[str, Any]] | None) -> Trajectory:
    steps: list[dict[str, Any]] = [{"index": 0, "type": "llm_call", "name": "fake"}]
    if returned is not None:
        steps.append(
            {
                "index": 1,
                "type": "tool_call",
                "name": "search_docs",
                "arguments": {"query": "timeout?"},
                "result": returned,
            }
        )
    return Trajectory.model_validate(
        {
            "schema_version": "1",
            "run_id": "r",
            "task_id": "q01",
            "harness": "pydantic-ai",
            "model": "fake",
            "steps": steps,
            "final_answer": answer,
            "stop_reason": "completed",
        }
    )


def facts(trajectory: Trajectory) -> dict[str, Fact]:
    judge = EvidenceJudge(CHUNKS.get, SPAN)
    return {f.key: f for f in judge.extract(trajectory, [RETRIEVED, CITED])}


def test_evidence_returned_and_cited() -> None:
    found = facts(run("Five seconds [2].", [passage(1, "intro"), passage(2, "timeout")]))
    assert found[RETRIEVED.key].value
    assert found[CITED.key].value
    assert found[CITED.key].evidence_step == 1


def test_evidence_returned_but_the_wrong_passage_cited() -> None:
    found = facts(run("Five seconds [1].", [passage(1, "intro"), passage(2, "timeout")]))
    assert found[RETRIEVED.key].value
    assert not found[CITED.key].value


def test_one_wrong_citation_among_right_ones_fails_the_citation_fact() -> None:
    found = facts(run("Five [2], intro [1].", [passage(1, "intro"), passage(2, "timeout")]))
    assert not found[CITED.key].value


def test_evidence_not_returned() -> None:
    found = facts(run("No idea [1].", [passage(1, "intro")]))
    assert not found[RETRIEVED.key].value
    assert not found[CITED.key].value


def test_no_search_means_no_evidence_and_no_citation() -> None:
    found = facts(run("Five seconds [1].", None))
    assert not found[RETRIEVED.key].value
    assert not found[CITED.key].value
    assert found[RETRIEVED.key].evidence_step is None
