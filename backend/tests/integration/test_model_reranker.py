from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from rag_pr_gate.adapters.fake_embedder import HashingEmbedder
from rag_pr_gate.adapters.hybrid_retriever import HandRolledHybridRetriever
from rag_pr_gate.adapters.model_reranker import (
    ModelReranker,
    fake_grades,
    fake_rerank_model,
    rerank_prompt,
)
from rag_pr_gate.adapters.rag_agent import last_user_prompt
from rag_pr_gate.bootstrap import _retriever  # pyright: ignore[reportPrivateUsage]
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.models import Chunk, ScoredChunk

TEXTS = [
    "Proxies are set with the proxy argument.",
    "The default timeout is five seconds.",
    "Timeouts can be disabled entirely.",
]
CANDIDATES = [
    ScoredChunk(Chunk(f"d.md#{i}", "d.md", t, 0, len(t)), 1.0 / (i + 1))
    for i, t in enumerate(TEXTS)
]


def _grading(grades: list[dict[str, int]], seen: list[str] | None = None) -> FunctionModel:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if seen is not None:
            seen.append(last_user_prompt(messages)[0])
        tool = info.output_tools[0].name
        return ModelResponse(parts=[ToolCallPart(tool, {"grades": grades})])

    return FunctionModel(respond)


def _ids(items: list[ScoredChunk]) -> list[str]:
    return [i.chunk.chunk_id for i in items]


async def test_orders_by_the_model_grade_and_scales_scores() -> None:
    model = _grading([{"n": 1, "relevance": 2}, {"n": 2, "relevance": 9}, {"n": 3, "relevance": 5}])
    ranked = await ModelReranker(model).rerank("default timeout", CANDIDATES, 2)
    assert _ids(ranked) == ["d.md#1", "d.md#2"]
    assert [r.score for r in ranked] == [0.9, 0.5]


async def test_ungraded_passages_score_zero_and_ties_keep_retriever_order() -> None:
    model = _grading([{"n": 3, "relevance": 4}])
    ranked = await ModelReranker(model).rerank("q", CANDIDATES, 3)
    assert _ids(ranked) == ["d.md#2", "d.md#0", "d.md#1"]
    assert [r.score for r in ranked] == [0.4, 0.0, 0.0]


async def test_only_the_window_goes_to_the_model() -> None:
    seen: list[str] = []
    model = _grading([{"n": 2, "relevance": 10}], seen)
    ranked = await ModelReranker(model, window=2).rerank("q", CANDIDATES, 3)
    assert _ids(ranked) == ["d.md#1", "d.md#0", "d.md#2"]
    assert "[2] " in seen[0]
    assert "[3] " not in seen[0]


async def test_no_candidates_skips_the_model() -> None:
    seen: list[str] = []
    assert await ModelReranker(_grading([], seen)).rerank("q", [], 3) == []
    assert seen == []


def test_fake_grades_reward_query_terms_and_adjacent_pairs() -> None:
    grades = fake_grades(rerank_prompt("default timeout", CANDIDATES)).grades
    assert [(g.n, g.relevance) for g in grades] == [(1, 0), (2, 10), (3, 3)]


async def test_fake_model_reranks_through_the_agent() -> None:
    ranked = await ModelReranker(fake_rerank_model()).rerank("default timeout", CANDIDATES, 3)
    assert _ids(ranked) == ["d.md#1", "d.md#2", "d.md#0"]


def test_settings_select_the_model_reranker() -> None:
    settings = Settings(rerank=True, reranker="model")
    retriever = _retriever(settings, HashingEmbedder(), None)
    assert isinstance(retriever, HandRolledHybridRetriever)
    assert isinstance(retriever._reranker, ModelReranker)  # pyright: ignore[reportPrivateUsage]
