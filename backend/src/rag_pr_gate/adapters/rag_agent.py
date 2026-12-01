"""The answering agent: a Pydantic AI agent with one `search_docs` tool.

The same agent serves the streamed chat endpoint and the eval, so the citations the eval scores
are the citations a user sees.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelRequest, ToolReturnPart, UserPromptPart
from pydantic_ai.models import Model

from rag_pr_gate.application.ports import Retriever
from rag_pr_gate.domain.citations import parse_citations
from rag_pr_gate.domain.models import Answer, Chunk

SEARCH_TOOL = "search_docs"

INSTRUCTIONS = """You answer questions about the documentation in the index.
Call the search_docs tool exactly once with the user's question.
Answer only from the returned passages, in at most three sentences.
After each claim, cite the passage it comes from as [n], where n is the passage number.
If the passages do not contain the answer, say that the documentation does not cover it."""


class Passage(BaseModel):
    """What the tool returns and the UI renders as a citation."""

    n: int
    chunk_id: str
    doc_id: str
    heading: str
    text: str


def to_passages(chunks: Sequence[Chunk]) -> list[Passage]:
    return [
        Passage(n=i, chunk_id=c.chunk_id, doc_id=c.doc_id, heading=c.heading, text=c.text)
        for i, c in enumerate(chunks, start=1)
    ]


def build_rag_agent(model: Model, retriever: Retriever, k: int) -> Agent[None, str]:
    agent = Agent(model, instructions=INSTRUCTIONS, name="gatekeeper")

    @agent.tool_plain(name=SEARCH_TOOL)
    async def search_docs(query: str) -> list[Passage]:  # pyright: ignore[reportUnusedFunction]
        """Search the documentation index and return numbered passages."""
        return to_passages([s.chunk for s in await retriever.retrieve(query, k)])

    return agent


def last_user_prompt(messages: Sequence[ModelMessage]) -> tuple[str, int]:
    """The text of the latest user prompt and the index of the message that holds it."""
    for i in range(len(messages) - 1, -1, -1):
        message = messages[i]
        if isinstance(message, ModelRequest):
            for part in message.parts:
                if isinstance(part, UserPromptPart):
                    content = part.content
                    text = (
                        content
                        if isinstance(content, str)
                        else " ".join(c for c in content if isinstance(c, str))
                    )
                    return text, i
    return "", -1


def passages_since(messages: Sequence[ModelMessage], index: int) -> list[Passage] | None:
    """Passages returned by `search_docs` after message `index`, if the tool has run."""
    found: list[Passage] | None = None
    for message in messages[index + 1 :]:
        if isinstance(message, ModelRequest):
            for part in message.parts:
                if isinstance(part, ToolReturnPart) and part.tool_name == SEARCH_TOOL:
                    found = _coerce(part.content)
    return found


def _coerce(content: object) -> list[Passage]:
    if isinstance(content, list):
        items: list[object] = list(content)  # pyright: ignore[reportUnknownArgumentType]
        return [p if isinstance(p, Passage) else Passage.model_validate(p) for p in items]
    return []


class PydanticAIAnswerer:
    def __init__(self, agent: Agent[None, str], retriever: Retriever) -> None:
        self._agent = agent
        self._retriever = retriever

    async def answer(self, question: str) -> Answer:
        result = await self._agent.run(question)
        messages = result.all_messages()
        _, index = last_user_prompt(messages)
        passages = passages_since(messages, index) or []
        chunks = tuple(
            self._retriever.get(p.chunk_id) or Chunk(p.chunk_id, p.doc_id, p.text, 0, 0, p.heading)
            for p in passages
        )
        return Answer(result.output, chunks, parse_citations(result.output, chunks))
