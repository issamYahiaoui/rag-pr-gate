"""Reranker port backed by a chat model: it grades each candidate passage against the query.

The model sees the query and the top `window` candidates, numbered, and returns a relevance
grade per number as structured output, validated by Pydantic. Candidates the model leaves out
get grade 0; ties keep the order the retriever produced, so a model that grades everything
the same changes nothing. `fake_rerank_model` stands in for the model offline.
"""

from __future__ import annotations

import itertools
import re

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from rag_pr_gate.adapters.rag_agent import last_user_prompt
from rag_pr_gate.domain.models import ScoredChunk
from rag_pr_gate.domain.text import tokenize

MAX_GRADE = 10
DEFAULT_WINDOW = 20
PASSAGE_CHARS = 1200


class Grade(BaseModel):
    n: int = Field(description="The passage number, as given in brackets")
    relevance: int = Field(
        ge=0, le=MAX_GRADE, description="10 when the passage directly answers the query"
    )


class Grades(BaseModel):
    grades: list[Grade]


RERANK_INSTRUCTIONS = f"""You rank documentation passages for a search query.
Grade every numbered passage from 0 to {MAX_GRADE}: {MAX_GRADE} when it directly answers the
query, 5 when it is on the topic but does not answer it, 0 when it is unrelated.
Return one grade per passage number."""

_QUERY = re.compile(r"^Query: (.*)$", re.MULTILINE)
_PASSAGE = re.compile(r"^\[(\d+)\] (.*?)(?=^\[\d+\] |\Z)", re.MULTILINE | re.DOTALL)


def rerank_prompt(query: str, candidates: list[ScoredChunk]) -> str:
    blocks: list[str] = []
    for n, item in enumerate(candidates, start=1):
        heading = f"{item.chunk.heading}\n" if item.chunk.heading else ""
        blocks.append(f"[{n}] {heading}{item.chunk.text[:PASSAGE_CHARS]}")
    return f"Query: {query}\n\nPassages:\n" + "\n\n".join(blocks)


class ModelReranker:
    def __init__(self, model: Model, window: int = DEFAULT_WINDOW) -> None:
        self._window = window
        self._agent = Agent(
            model, output_type=Grades, instructions=RERANK_INSTRUCTIONS, name="reranker"
        )

    async def rerank(self, query: str, candidates: list[ScoredChunk], k: int) -> list[ScoredChunk]:
        head, tail = candidates[: self._window], candidates[self._window :]
        if not head:
            return []
        result = await self._agent.run(rerank_prompt(query, head))
        grades = {g.n: g.relevance for g in result.output.grades}
        graded = [(grades.get(n, 0), n, item) for n, item in enumerate(head, start=1)]
        graded.sort(key=lambda g: (-g[0], g[1]))
        ranked = [ScoredChunk(item.chunk, grade / MAX_GRADE) for grade, _, item in graded]
        return (ranked + [ScoredChunk(c.chunk, 0.0) for c in tail])[:k]


def fake_grades(prompt: str) -> Grades:
    """Grade by how many query terms and adjacent query-term pairs each passage contains."""
    match = _QUERY.search(prompt)
    terms = tokenize(match.group(1)) if match else []
    pairs = set(itertools.pairwise(terms))
    wanted = len(set(terms)) + len(pairs)
    grades: list[Grade] = []
    for found in _PASSAGE.finditer(prompt):
        words = tokenize(found.group(2))
        hits = len(set(terms) & set(words)) + len(pairs & set(itertools.pairwise(words)))
        relevance = round(MAX_GRADE * hits / wanted) if wanted else 0
        grades.append(Grade(n=int(found.group(1)), relevance=relevance))
    return Grades(grades=grades)


def _grade(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    prompt, _ = last_user_prompt(messages)
    args = fake_grades(prompt).model_dump()
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])


def fake_rerank_model() -> FunctionModel:
    """A deterministic stand-in for the reranking model. No network, no key."""
    return FunctionModel(_grade, model_name="fake-rerank")
