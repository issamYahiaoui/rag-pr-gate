"""A deterministic stand-in for the chat model, built on Pydantic AI's FunctionModel.

Turn one: call `search_docs` with the user's question. Turn two: answer with the passage
sentence that best answers the question (see `extractive`), cited as [n]. No network, no key.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel

from rag_pr_gate.adapters.extractive import pick_sentence
from rag_pr_gate.adapters.rag_agent import SEARCH_TOOL, Passage, last_user_prompt, passages_since

NO_ANSWER = "The documentation passages I found do not cover this."


def compose_answer(question: str, passages: list[Passage], considered: int = 3) -> str:
    choice = pick_sentence(question, [(p.n, p.text) for p in passages[:considered]])
    return choice.render() if choice else NO_ANSWER


def _respond(messages: list[ModelMessage]) -> tuple[str, str | None]:
    """Returns (question, answer); answer is None when the tool still has to run."""
    question, index = last_user_prompt(messages)
    passages = passages_since(messages, index)
    if passages is None:
        return question, None
    return question, compose_answer(question, passages)


def _complete(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    question, answer = _respond(messages)
    if answer is None:
        return ModelResponse(parts=[ToolCallPart(SEARCH_TOOL, {"query": question})])
    return ModelResponse(parts=[TextPart(answer)])


async def _stream(
    messages: list[ModelMessage], info: AgentInfo
) -> AsyncIterator[str | DeltaToolCalls]:
    question, answer = _respond(messages)
    if answer is None:
        args = json.dumps({"query": question})
        yield {0: DeltaToolCall(name=SEARCH_TOOL, json_args=args)}
        return
    words = answer.split(" ")
    for i, word in enumerate(words):
        yield word if i == 0 else " " + word


def fake_chat_model() -> FunctionModel:
    return FunctionModel(_complete, stream_function=_stream, model_name="fake-extractive")
