"""Judge port implementations: a deterministic overlap judge and an LLM judge."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models import Model

from rag_pr_gate.domain.models import Answer
from rag_pr_gate.domain.text import split_sentences, tokenize

_MARKER = re.compile(r"\[\d+\]")


class OverlapJudge:
    """Share of answer sentences whose terms mostly appear in the cited passages."""

    def __init__(self, min_coverage: float = 0.6) -> None:
        self.min_coverage = min_coverage

    async def faithfulness(self, question: str, answer: Answer) -> float:
        cited = answer.cited_chunks
        if not cited:
            return 0.0
        support = set(tokenize(" ".join(c.text for c in cited)))
        sentences = [s for s in split_sentences(_MARKER.sub("", answer.text)) if tokenize(s)]
        if not sentences:
            return 0.0
        supported = sum(
            1
            for s in sentences
            if len(set(tokenize(s)) & support) / len(set(tokenize(s))) >= self.min_coverage
        )
        return supported / len(sentences)


class Verdict(BaseModel):
    score: float = Field(ge=0.0, le=1.0, description="1 when every claim is supported")
    reason: str


JUDGE_INSTRUCTIONS = """You grade whether an answer is supported by the passages it cites.
Score 1.0 if every claim is supported by the passages, 0.0 if none is, and in between otherwise."""


class LLMJudge:
    def __init__(self, model: Model) -> None:
        self._agent = Agent(
            model, output_type=Verdict, instructions=JUDGE_INSTRUCTIONS, name="judge"
        )

    async def faithfulness(self, question: str, answer: Answer) -> float:
        cited = answer.cited_chunks
        if not cited:
            return 0.0
        passages = "\n\n".join(f"[{i}] {c.text}" for i, c in enumerate(cited, start=1))
        prompt = f"Question: {question}\n\nAnswer: {answer.text}\n\nPassages:\n{passages}"
        result = await self._agent.run(prompt)
        return result.output.score
